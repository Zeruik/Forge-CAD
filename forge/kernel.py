"""Exact, offline Forge geometry worker.

Only the checked catalog plan enters this module. The output directory is
private staging space. A caller must publish files only after build returns.
All lengths use millimetres, areas mm², volumes mm³.
"""

from __future__ import annotations

import io
import math
import re
import struct
from pathlib import Path

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Message import Message, Message_Fail
from OCP.STEPControl import STEPControl_ManifoldSolidBrep, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import (
    TopAbs_EDGE, TopAbs_FACE, TopAbs_FORWARD, TopAbs_IN, TopAbs_OUT, TopAbs_REVERSED,
    TopAbs_SHELL, TopAbs_SOLID,
)
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.collections import List_TopoDS_Shape

# Limits apply even if an internal caller bypasses catalog.plan().
_MAX_OPS = 32
_MAX_TRIANGLES = 60_000
_MAX_MM = 10_000
_LINEAR = 0.01            # absolute, mm
_ANGULAR = 0.15           # radians
_BOUND_TOL = 1e-5         # mm, B-rep and STEP
_STL_VOLUME_TOL = 0.0005   # relative, after binary32 rounding


class KernelError(ValueError):
    """An error safe to report without revealing paths or native diagnostics."""


def _require(condition, message):
    if not condition:
        raise KernelError(message)


def _number(n, lower=-_MAX_MM, upper=_MAX_MM):
    return type(n) in (int, float) and lower <= n <= upper and math.isfinite(n)


def _vector(v, size=3, lower=-_MAX_MM):
    return isinstance(v, (list, tuple)) and len(v) == size and all(_number(i, lower) for i in v)


def _validate(plan):
    ops = plan.get("ops")
    _require(isinstance(ops, list) and 1 <= len(ops) <= _MAX_OPS, "Invalid feature count.")
    _require(_number(plan.get("volume"), 1e-6, _MAX_MM**3), "Invalid analytic volume.")
    bounds = plan.get("bounds")
    _require(_vector(bounds, 6) and all(bounds[i] < bounds[i+3] for i in range(3)),
             "Invalid design bounds.")
    ids = set()
    for i, op in enumerate(ops):
        key = op.get("id")
        _require(isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key)
                 and key not in ids, "Invalid or duplicate feature identifier.")
        ids.add(key)
        action = op.get("action")
        _require(action == "add" or (i and action == "cut"), "Invalid solid operation.")
        _require(_vector(op.get("origin")), "Invalid feature origin.")
        if op.get("shape") == "box":
            _require(_vector(op.get("size"), lower=0.001), "Invalid box dimensions.")
        elif op.get("shape") in ("round_channel", "vertical_channel", "inclined_channel"):
            _require(key == "tie_channel" and action == "cut" and _vector(op.get("size"), lower=1)
                     and (op["size"][0]-op["size"][1]) * (-1 if op["shape"] == "vertical_channel" else 1) >= 1
                     and op["origin"][2] >= 1-1e-9
                     and abs(op["origin"][2]+op["size"][2]-plan["bounds"][5]-1) < 1e-8
                     and op["size"][2] >= 2, "Invalid round channel.")
            if op["shape"] == "inclined_channel":
                from .inclined import SLOPES, is_angle
                _require(op.get("slope") in SLOPES or is_angle(op.get("slope")), "Invalid channel direction.")
        elif op.get("shape") == "outline":
            from .outline import analyze
            _require(i == 0 and _vector(op.get("size"), lower=1), "Invalid extrusion.")
            try:
                bounds = analyze(op.get("points"))[:2]
            except ValueError as exc:
                raise KernelError(str(exc)) from exc
            _require(bounds == tuple(op["size"][:2]), "Outline dimensions mismatch.")
        elif op.get("shape") == "taper":
            _require(i == 0 and _vector(op.get("size"), lower=1)
                     and _vector(op.get("setbacks"), 4, lower=1), "Invalid tapered profile.")
            a, b, c, d = op["setbacks"]
            length, width, _ = op["size"]
            _require(length-max(a, c) >= 1 and width-b-d >= 1, "Collapsed profile.")
        elif op.get("shape") == "cylinder":
            axis = op.get("axis")
            _require(_vector(axis) and math.isclose(math.hypot(*axis), 1.0, abs_tol=1e-8)
                     and _number(op.get("length"), 0.001) and _number(op.get("radius"), 0.001),
                     "Invalid cylinder dimensions or axis.")
        else:
            raise KernelError("Unsupported solid primitive.")


def _explore(shape, kind):
    it = TopExp_Explorer(shape, kind)
    while it.More():
        yield it.Current()
        it.Next()


def _single(shape):
    solids = list(_explore(shape, TopAbs_SOLID))
    _require(len(solids) == 1, "Expected one connected solid.")
    return TopoDS.Solid(solids[0])


def _faces(shape):
    return [TopoDS.Face(face) for face in _explore(shape, TopAbs_FACE)]


def _primitive(op):
    origin = gp_Pnt(*op["origin"])
    if op["shape"] == "box":
        return BRepPrimAPI_MakeBox(origin, *op["size"]).Solid()
    if op["shape"] in ("round_channel", "vertical_channel", "inclined_channel"):
        from OCP.GC import GC_MakeArcOfCircle
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
        x, y, z = op["origin"]
        length, width, height = op["size"]
        vertical = op["shape"] == "vertical_channel"
        if vertical:
            x, y, length, width = y, x, width, length

        def point(a, b, c):
            if op["shape"] == "inclined_channel":
                from .inclined import rotate
                return gp_Pnt(*rotate(op, a, b, c))
            return gp_Pnt(b, a, c) if vertical else gp_Pnt(a, b, c)

        radius = width/2
        a, b = x+radius, x+length-radius
        p, q = point(a, y, z), point(b, y, z)
        u, v = point(b, y+width, z), point(a, y+width, z)
        wire = BRepBuilderAPI_MakeWire()
        for start, tangent, tip, end in ((p, q, x+length, u), (u, v, x, p)):
            wire.Add(BRepBuilderAPI_MakeEdge(start, tangent).Edge())
            arc = GC_MakeArcOfCircle(tangent, point(tip, y+radius, z), end)
            wire.Add(BRepBuilderAPI_MakeEdge(arc.Value()).Edge())
        face = BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()
        return _single(BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, height)).Shape())
    if op["shape"] in ("taper", "outline"):
        x, y, z = op["origin"]
        length, width, height = op["size"]
        if op["shape"] == "outline":
            vertices = op["points"][:-1]
        else:
            a, b, c, d = op["setbacks"]
            vertices = ((0, 0), (length-a, 0), (length, b), (length, width-d), (length-c, width), (0, width))
        wire = BRepBuilderAPI_MakePolygon()
        for u, v in vertices:
            wire.Add(gp_Pnt(x+u, y+v, z))
        wire.Close()
        face = BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()
        return _single(BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, height)).Shape())
    axes = gp_Ax2(origin, gp_Dir(*op["axis"]))
    return BRepPrimAPI_MakeCylinder(axes, op["radius"], op["length"]).Solid()


def _volume_props(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, True, False, False)
    return props


def _area(shape):
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    return props.Mass()


def _lineage(boolean, sources, shape):
    # Match by topology at the same location, ignoring the orientation change
    # when a cutting tool contributes an inward-facing surface. Simplification
    # can merge multiple coplanar faces, so keep *all* contributing features.
    history = []
    for source, keys in sources:
        history.append((source, keys))
        history.extend((f, keys) for f in boolean.Modified(source))
    output = []
    for face in _faces(shape):
        keys = dict.fromkeys(k for f, tags in history if f.IsSame(face) for k in tags)
        _require(keys, "Feature history could not be resolved.")
        output.append((face, list(keys)))
    return output


def _construct(ops):
    solid = _primitive(ops[0])
    tags = [(face, [ops[0]["id"]]) for face in _faces(solid)]
    previous = _volume_props(solid).Mass()
    for op in ops[1:]:
        tool = _primitive(op)
        add = op["action"] == "add"
        boolean = BRepAlgoAPI_Fuse() if add else BRepAlgoAPI_Cut()
        arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
        arguments.Append(solid)
        tools.Append(tool)
        boolean.SetArguments(arguments)
        boolean.SetTools(tools)
        boolean.SetRunParallel(False)
        boolean.SetNonDestructive(True)
        boolean.SetToFillHistory(True)
        boolean.Build()
        _require(boolean.IsDone(), "A Boolean operation failed.")
        boolean.SimplifyResult(True, True)
        solid = _single(boolean.Shape())
        now = _volume_props(solid).Mass()
        change = now - previous if add else previous - now
        _require(now > 0 and change > 1e-8, "Feature has no material effect.")
        previous = now
        tags = _lineage(boolean, tags + [(f, [op["id"]]) for f in _faces(tool)], solid)
    return solid, tags


def _max_error(actual, expected):
    return max(abs(a-b) for a, b in zip(actual, expected, strict=True))


def _measure(solid, plan):
    _require(BRepCheck_Analyzer(solid, True, False, True).IsValid(),
             "Solid failed topology or geometric consistency checks.")
    shells = list(_explore(solid, TopAbs_SHELL))
    _require(len(shells) == 1 and BRep_Tool.IsClosed_s(shells[0]),
             "Expected a single closed shell.")
    classifier = BRepClass3d_SolidClassifier(solid)
    classifier.PerformInfinitePoint(1e-7)
    _require(classifier.State() == TopAbs_OUT, "Solid orientation is inconsistent.")
    props = _volume_props(solid)
    volume, area = props.Mass(), _area(solid)
    _require(volume > 0 and math.isclose(volume, plan["volume"], rel_tol=1e-8, abs_tol=1e-6),
             "Solid volume differs from the analytic design.")
    _require(math.isfinite(area) and area > 0, "Invalid surface area.")
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(solid, box, False, False)
    bounds = [*box.CornerMin().Coord(), *box.CornerMax().Coord()]
    _require(_max_error(bounds, plan["bounds"]) <= _BOUND_TOL,
             "Solid bounds differ from the design.")
    return {"volume": volume, "area": area, "bounds": bounds,
            "centroid": list(props.CentreOfMass().Coord())}


def _describe(face, ids=None):
    surface = BRepAdaptor_Surface(face)
    info = {"area": _area(face), "type": "other"}
    if ids:
        info.update(op=ids[0], ops=ids)
    reversed_face = face.Orientation() == TopAbs_REVERSED
    if surface.GetType() == GeomAbs_Plane:
        plane = surface.Plane()
        sign = -1 if reversed_face == plane.Direct() else 1
        info.update(type="plane", normal=[sign * n for n in plane.Axis().Direction().Coord()])
    elif surface.GetType() == GeomAbs_Cylinder:
        cylinder = surface.Cylinder()
        axis = list(cylinder.Axis().Direction().Coord())
        origin = list(cylinder.Location().Coord())
        v0, v1 = surface.FirstVParameter(), surface.LastVParameter()
        depth = v1 - v0
        u0, u1 = surface.FirstUParameter(), surface.LastUParameter()
        half = math.isclose(u1-u0, math.pi, abs_tol=1e-8)
        sweep = math.pi if half else math.tau
        _require(depth > 0 and abs(u1-u0-sweep) < 1e-8
                 and math.isclose(info["area"], sweep * cylinder.Radius() * depth,
                                             rel_tol=1e-8, abs_tol=1e-6),
                 "Invalid cylindrical wall.")
        info.update(type="cylinder", axis=axis, origin=origin, radius=cylinder.Radius(),
                    depth=depth, center=_along(origin, axis, (v0 + v1) / 2),
                    inward=(reversed_face == cylinder.Direct()))
        if half:
            info.update(type="slot_end", tip=list(surface.Value((u0+u1)/2, (v0+v1)/2).Coord()))
    return info


def _along(point, direction, distance):
    return [p + d * distance for p, d in zip(point, direction, strict=True)]


def _check_channel(faces, plan, solid, *, native):
    ends = [face for face in faces if face["type"] == "slot_end"]
    tools = [op for op in plan["ops"] if op["shape"] in ("round_channel", "vertical_channel", "inclined_channel")]
    _require(len(ends) == 2*len(tools), "Unexpected or missing half-cylinder.")
    if not tools:
        return
    tool, = tools
    x, y, z = tool["origin"]
    length, width, height = tool["size"]
    vertical = tool["shape"] == "vertical_channel"
    if vertical:
        x, y, length, width = y, x, width, length

    def world(a, b, c):
        if tool["shape"] == "inclined_channel":
            from .inclined import rotate
            return rotate(tool, a, b, c)
        return (b, a, c) if vertical else (a, b, c)

    r, depth = width/2, height-1
    y += r
    mid = z+depth/2
    classifier = BRepClass3d_SolidClassifier(solid)

    def sample(u, v, w, state):
        classifier.Perform(gp_Pnt(*world(u, v, w)), 1e-7)
        _require(classifier.State() == state, "Round channel wall or floor differs.")

    for sign, face in zip((-1, 1), sorted(ends, key=lambda f: f["center"][int(vertical)])):
        tip = x if sign < 0 else x+length
        center = tip-sign*r
        _require((not native or face.get("op") == tool["id"]) and face["inward"]
                 and abs(face["axis"][2]) >= 1-1e-9
                 and abs(face["radius"]-r) < _BOUND_TOL and abs(face["depth"]-depth) < _BOUND_TOL
                 and math.dist(face["center"], world(center, y, mid)) < _BOUND_TOL
                 and math.dist(face["tip"], world(tip, y, mid)) < _BOUND_TOL,
                 "Round channel end differs from its design.")
        sample(tip-sign*.02, y, mid, TopAbs_OUT)
        sample(tip+sign*.02, y, mid, TopAbs_IN)
        sample(center, y, z-.02, TopAbs_IN)
        sample(center, y, z+.02, TopAbs_OUT)
        sample(x+length/2, y+sign*(r-.02), mid, TopAbs_OUT)
        sample(x+length/2, y+sign*(r+.02), mid, TopAbs_IN)


def _check_features(faces, plan):
    """Match actual circular faces to their finite tool axes and dimensions."""
    tools = {op["id"]: op for op in plan["ops"] if op["shape"] == "cylinder"}
    circles = [f for f in faces if f["type"] == "cylinder"]
    _require(set(tools) == {f["op"] for f in circles}, "Missing circular feature.")
    for face in circles:
        op = tools[face["op"]]
        offset = [p - o for p, o in zip(face["center"], op["origin"])]
        distance = math.sumprod(offset, op["axis"])
        projected = _along(op["origin"], op["axis"], distance)
        half = face["depth"] / 2
        _require(abs(face["radius"] - op["radius"]) <= _BOUND_TOL
                 and abs(math.sumprod(face["axis"], op["axis"])) >= 1 - 1e-9
                 and math.dist(face["center"], projected) <= _BOUND_TOL
                 and half - _BOUND_TOL <= distance <= op["length"] - half + _BOUND_TOL
                 and face["inward"] == (op["action"] == "cut"),
                 "Circular feature differs from its design axis or size.")
    return circles


def _check_step_features(faces, original):
    # Exchange can reorder faces or reverse their parameter directions. Compare
    # measured finite cylinders, without relying on transient topology indices.
    remaining = list(original)
    for face in faces:
        for i, ref in enumerate(remaining):
            if (face["inward"] == ref["inward"]
                    and abs(face["radius"] - ref["radius"]) <= _BOUND_TOL
                    and abs(face["depth"] - ref["depth"]) <= _BOUND_TOL
                    and math.dist(face["center"], ref["center"]) <= _BOUND_TOL
                    and abs(math.sumprod(face["axis"], ref["axis"])) >= 1 - 1e-9):
                remaining.pop(i)
                break
        else:
            raise KernelError("A STEP circular feature changed.")
    _require(not remaining, "Missing STEP circular feature.")


def _probe(solid, circles):
    """Sample actual solid membership near the catalog's through-bores and bosses."""
    classifier = BRepClass3d_SolidClassifier(solid)
    count = bores = 0

    def sample(xyz, material):
        nonlocal count
        classifier.Perform(gp_Pnt(*xyz), 1e-7)
        _require(classifier.State() == (TopAbs_IN if material else TopAbs_OUT),
                 "Unexpected material at a bore or boss probe.")
        count += 1

    for face in circles:
        center, axis, radius = face["center"], face["axis"], face["radius"]
        # Stay well outside OCCT's classification tolerance and inside the
        # catalog's minimum wall and clearance on either side of the surface.
        margin = min(0.02, radius / 10)
        if face["inward"]:
            sample(center, False)
            for side in (-1, 1):
                sample(_along(center, axis, side * (face["depth"] / 2 + margin)), False)
            face["through"] = True
            bores += 1
        frame = gp_Ax2(gp_Pnt(*center), gp_Dir(*axis))
        for radial in (frame.XDirection().Coord(), frame.YDirection().Coord()):
            for side in (-1, 1):
                sample(_along(center, radial, side * (radius - margin)), not face["inward"])
                sample(_along(center, radial, side * (radius + margin)), face["inward"])
    return {"bore_count": bores, "probe_count": count}


def _mesh(solid, tags, quality):
    linear = _LINEAR / quality**2
    mesher = BRepMesh_IncrementalMesh(solid, linear, False, _ANGULAR / quality, False)
    _require(mesher.IsDone() and mesher.GetStatusFlags() == 0, "Tessellation failed.")
    vertices, triangles, edges, faces = [], [], [], []
    index, seen = {}, []
    for face_id, (face, ids) in enumerate(tags):
        faces.append(_describe(face, ids))
        loc = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, loc)
        _require(mesh and 0 < mesh.NbTriangles() <= _MAX_TRIANGLES - len(triangles),
                 "Missing face mesh or excessive triangle count.")
        transform = loc.Transformation()
        # OCCT indices are 1-based. Weld coincident samples at boundaries of
        # adjoining surfaces and along cylinder seams in world coordinates.
        local = [None]
        for i in range(1, mesh.NbNodes() + 1):
            xyz = mesh.Node(i).Transformed(transform).Coord()
            key = tuple(round(c, 8) for c in xyz)
            if key not in index:
                index[key] = len(vertices)
                vertices.append(list(key))
            local.append(index[key])
        _require(face.Orientation() in (TopAbs_FORWARD, TopAbs_REVERSED),
                 "Unsupported face orientation.")
        reverse = face.Orientation() == TopAbs_REVERSED
        for i in range(1, mesh.NbTriangles() + 1):
            a, b, c = mesh.Triangle(i).Get()
            if reverse:
                b, c = c, b
            triangles.append([local[a], local[b], local[c], face_id])

        # Reuse precisely the same samples as the shaded mesh. Topological
        # seams of periodic faces are neither creases nor design boundaries.
        for item in _explore(face, TopAbs_EDGE):
            edge = TopoDS.Edge(item)
            if BRep_Tool.IsClosed_s(edge, face) or any(edge.IsSame(e) for e in seen):
                continue
            seen.append(edge)
            poly = BRep_Tool.PolygonOnTriangulation_s(edge, mesh, loc)
            _require(poly and poly.NbNodes() >= 2, "Missing edge tessellation.")
            edges.append([vertices[local[poly.Node(i)]] for i in range(1, poly.NbNodes() + 1)])
    return {"vertices": vertices, "triangles": triangles, "edges": edges, "faces": faces}


def _step_bytes(solid):
    writer = STEPControl_Writer()
    _require(writer.Transfer(solid, STEPControl_ManifoldSolidBrep) == IFSelect_RetDone,
             "STEP transfer failed.")
    stream = io.BytesIO()
    _require(writer.WriteStream(stream) == IFSelect_RetDone, "STEP writing failed.")
    # Keep the writer's schema and model. Replace free-form header fields
    # before any file is created, so even staging contains no private metadata.
    _, sep, data = stream.getvalue().partition(b"FILE_SCHEMA(")
    _require(sep and b"MANIFOLD_SOLID_BREP(" in data and b"SI_UNIT(.MILLI.,.METRE.)" in data,
             "Expected a millimetre STEP solid.")
    # The native writer increments its default product label per process.
    # Use a constant product and the Unix epoch in STEP's required timestamp
    # slot. Neither field carries the generation time or machine identity.
    data, products = re.subn(
        rb"(?m)^(#\d+ = PRODUCT\()'[^']*',\s*'[^']*',",
        rb"\g<1>'Forge','Forge solid',", data,
    )
    _require(products == 1, "Expected one STEP product.")
    header = ("ISO-10303-21;\nHEADER;\n"
              "FILE_DESCRIPTION(('Forge solid'),'2;1');\n"
              "FILE_NAME('model.step','1970-01-01T00:00:00+00:00',(''),('TechABJ'),\n"
              "'Open CASCADE Technology','Forge','');\n")
    return header.encode("ascii") + sep + data


def _read_step(data, plan, expected, original):
    reader = STEPControl_Reader()
    _require(reader.ReadStream("model.step", io.BytesIO(data)) == IFSelect_RetDone
             and reader.NbRootsForTransfer() == 1 and reader.TransferRoots() == 1,
             "Could not reopen one STEP shape.")
    solid = _single(reader.OneShape())
    actual = _measure(solid, plan)
    _require(math.isclose(actual["area"], expected["area"], rel_tol=1e-8, abs_tol=1e-6)
             and _max_error(actual["centroid"], expected["centroid"]) <= _BOUND_TOL,
             "STEP surface area or centroid changed.")
    faces = list(map(_describe, _faces(solid)))
    _check_channel(faces, plan, solid, native=False)
    circles = [f for f in faces if f["type"] == "cylinder"]
    _check_step_features(circles, original)
    actual.update(_probe(solid, circles))
    return {"step_" + key: val for key, val in actual.items()}


_STL_HEADER = b"Forge | TechABJ | Coordinates in millimetres".ljust(80)
_FACET = struct.Struct("<12fH")
_POINT = struct.Struct("<3f")


def _cross(a, b, c):
    ux, uy, uz = b[0]-a[0], b[1]-a[1], b[2]-a[2]
    vx, vy, vz = c[0]-a[0], c[1]-a[1], c[2]-a[2]
    return uy*vz - uz*vy, uz*vx - ux*vz, ux*vy - uy*vx


def _mesh_for_export(solid, tags, volume):
    # Through-bores can remove most of a thin plate. Check the *net* signed
    # volume and refine only if needed. The final binary is checked separately.
    mesh = _mesh(solid, tags, 1)
    points = mesh["vertices"]
    estimate = math.fsum(
        math.sumprod(points[i], _cross(points[i], points[j], points[k]))
        for i, j, k, _ in mesh["triangles"]
    ) / 6
    ratio = abs(estimate / volume - 1) / (0.9 * _STL_VOLUME_TOL)
    quality = 1
    if ratio > 1:
        quality = min(4, math.ceil(math.sqrt(ratio)))
        BRepTools.Clean_s(solid)
        mesh = _mesh(solid, tags, quality)
    return mesh, quality


def _stl_bytes(mesh):
    # Compute normals after quantization, from the actual binary32 points.
    points = [_POINT.unpack(_POINT.pack(*p)) for p in mesh["vertices"]]
    out = io.BytesIO()
    out.write(_STL_HEADER)
    out.write(struct.pack("<I", len(mesh["triangles"])))
    for i, j, k, _ in mesh["triangles"]:
        a, b, c = points[i], points[j], points[k]
        cross = _cross(a, b, c)
        norm = math.hypot(*cross)
        _require(norm > 0, "Degenerate STL triangle.")
        out.write(_FACET.pack(*(x/norm for x in cross), *a, *b, *c, 0))
    return out.getvalue()


def _read_stl(data, expected):
    _require(len(data) >= 84 and data[:80] == _STL_HEADER, "Invalid binary STL header.")
    count, = struct.unpack_from("<I", data, 80)
    _require(0 < count <= _MAX_TRIANGLES and len(data) == 84 + _FACET.size * count,
             "Invalid binary STL length.")
    index, directed, terms = {}, {}, []
    for face, record in enumerate(_FACET.iter_unpack(memoryview(data)[84:])):
        _require(record[12] == 0 and all(math.isfinite(v) for v in record),
                 "Invalid STL coordinate or attribute.")
        n, a, b, c = record[:3], record[3:6], record[6:9], record[9:12]
        cross = _cross(a, b, c)
        size = math.hypot(*cross)
        _require(size > 0 and _max_error(n, [x/size for x in cross]) < 1e-5,
                 "Invalid STL winding or facet normal.")
        terms.append(math.sumprod(a, cross))
        i, j, k = (index.setdefault(p, len(index)) for p in (a, b, c))
        for edge in ((i, j), (j, k), (k, i)):
            _require(edge not in directed, "Repeated directed STL edge.")
            directed[edge] = face

    # Each edge must occur exactly twice with opposite winding. Requiring
    # one connected skin also rejects detached or nested closed components.
    neighbors = [[] for _ in range(count)]
    for (i, j), face in directed.items():
        other = directed.get((j, i))
        _require(other is not None, "STL has a free edge.")
        neighbors[face].append(other)
    pending, visited = [0], {0}
    while pending:
        for other in neighbors[pending.pop()]:
            if other not in visited:
                visited.add(other)
                pending.append(other)
    _require(len(visited) == count, "Expected one connected STL skin.")
    volume = math.fsum(terms) / 6
    relative = abs(volume - expected["volume"]) / expected["volume"]
    _require(volume > 0 and relative <= _STL_VOLUME_TOL, "STL volume differs from solid.")
    bounds = [fn(axis) for fn in (min, max) for axis in zip(*index)]
    error = _max_error(bounds, expected["bounds"])
    _require(error <= _LINEAR + 0.0001, "STL bounds differ from solid.")
    return {"stl_volume": volume, "stl_bounds": bounds, "stl_max_error_mm": error,
            "stl_facets": count, "stl_relative_error": relative}


def _roundtrip(path, data):
    with path.open("xb") as output:
        output.write(data)
    received = path.read_bytes()
    _require(received == data, "Data changed while writing the export.")
    return received


def build(plan: dict, directory: Path) -> dict:
    """Build the catalog solid and verify the files as read back from disk.

    Use a dedicated, serial worker. OCCT's default messenger is process-wide.
    Only controlled error strings are allowed to leave the worker.
    """
    stage = "Design validation"
    try:
        _validate(plan)
        _require(directory.is_dir() and not directory.is_symlink() and not any(directory.iterdir()),
                 "Expected an empty staging directory.")
        stage = "Solid construction"
        solid, tags = _construct(plan["ops"])
        metrics = _measure(solid, plan)
        stage = "Tessellation"
        mesh, quality = _mesh_for_export(solid, tags, metrics["volume"])
        metrics["mesh_quality"] = quality
        stage = "Feature verification"
        _check_channel(mesh["faces"], plan, solid, native=True)
        circles = _check_features(mesh["faces"], plan)
        metrics.update(_probe(solid, circles))
        stage = "STEP export"
        printers = [(p, p.GetTraceLevel()) for p in Message.DefaultMessenger_s().Printers()]
        try:
            for printer, _ in printers:
                printer.SetTraceLevel(Message_Fail)
            step = _roundtrip(directory / "model.step", _step_bytes(solid))
            stage = "STEP verification"
            metrics.update(_read_step(step, plan, metrics, circles))
        finally:
            for printer, level in printers:
                printer.SetTraceLevel(level)
        stage = "STL export"
        stl = _roundtrip(directory / "model.stl", _stl_bytes(mesh))
        stage = "STL verification"
        metrics.update(_read_stl(stl, metrics))
        metrics.update(solids=1, closed=True, valid=True, step_valid=True, stl_valid=True,
                       probes_valid=True)
        return {"mesh": mesh, "metrics": metrics}
    except KernelError:
        raise
    except Exception:
        raise KernelError(f"{stage} failed.") from None
