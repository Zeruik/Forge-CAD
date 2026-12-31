"""Read only the known synthetic exports. No CAD kernel, Forge imports or third-party packages.

STEP here means the linear / circular, planar / cylindrical subset of these two fixtures.
STL here means the oriented binary mesh with coordinates in millimetres.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile


def near(a, b, tol=1e-5):
    assert math.isfinite(a) and abs(a - b) <= tol, (a, b)


def vector(a, b, tol=1e-5):
    assert len(a) == len(b) and math.dist(a, b) <= tol, (a, b)


def unique(actual, expected, tol=0.0001):
    unused = list(actual)
    for spec in expected:
        matches = [value for value in unused if math.dist(value, spec) <= tol]
        assert len(matches) == 1, ("location", spec)
        unused.remove(matches[0])
    assert not unused


def xy(a, b):
    return a[0]*b[1] - a[1]*b[0]


def mean(a, b):
    return tuple((u+v)/2 for u, v in zip(a, b, strict=True))


def path_edges(ring):
    return zip(ring, ring[1:] + ring[:1])


class Step:
    """Walk the exported solid's edge uses, excluding 2D parameter curves and orphan geometry."""

    def __init__(self, data):
        assert data.startswith(b"ISO-10303-21;") and b"SI_UNIT(.MILLI.,.METRE.)" in data
        rows = re.findall(r"#(\d+)\s*=\s*([^;]+);", data.decode("ascii"))
        self.rows = {k: "".join(v.split()) for k, v in rows}
        assert len(rows) == len(self.rows)
        solid, = [k for k, v in self.rows.items() if v.startswith("MANIFOLD_SOLID_BREP(")]
        shell, = self.refs(solid, "MANIFOLD_SOLID_BREP")
        self.faces = self.refs(shell, "CLOSED_SHELL")
        assert self.faces and len(self.faces) == len(set(self.faces))
        assert set(self.faces) == {k for k, v in self.rows.items() if v.startswith("ADVANCED_FACE(")}
        self.edges = Counter()
        self.directions = Counter()
        self.vertices = set()
        self.cylinders = []

    def refs(self, k, *kinds):
        assert self.rows[k].partition("(")[0] in kinds
        return re.findall(r"#(\d+)", self.rows[k])

    def sign(self, k):
        assert self.rows[k].endswith((".T.)", ".F.)"))
        return 1 if self.rows[k].endswith(".T.)") else -1

    def point(self, k, kind="CARTESIAN_POINT"):
        assert self.rows[k].startswith(kind + "('',(")
        p = tuple(map(float, self.rows[k].split("('',(")[1][:-2].split(",")))
        assert len(p) == 3 and all(map(math.isfinite, p))
        return p

    def vertex(self, k):
        coord, = self.refs(k, "VERTEX_POINT")
        point = self.point(coord)
        self.vertices.add(point)
        return point

    def axis(self, k):
        placement, = self.refs(k, "CIRCLE", "CYLINDRICAL_SURFACE", "PLANE")
        center, normal, _ = self.refs(placement, "AXIS2_PLACEMENT_3D")
        n = self.point(normal, "DIRECTION")
        near(math.hypot(*n), 1)
        return self.point(center), n

    def radius(self, k):
        return float(self.rows[k].rsplit(",", 1)[1][:-1])

    def loop(self, bound):
        ref, = self.refs(bound, "FACE_BOUND", "FACE_OUTER_BOUND")
        area, chain, circles = [], [], []
        for use in self.refs(ref, "EDGE_LOOP"):
            edge, = self.refs(use, "ORIENTED_EDGE")
            sign = self.sign(use)
            self.edges[edge] += 1
            self.directions[edge] += sign * self.sign(bound)
            i, j, curve = self.refs(edge, "EDGE_CURVE")
            a, b = self.vertex(i), self.vertex(j)
            chain.append((i, j) if sign > 0 else (j, i))
            if self.rows[curve].startswith(("SURFACE_CURVE(", "SEAM_CURVE(")):
                curve = self.refs(curve, "SURFACE_CURVE", "SEAM_CURVE")[0]
            if self.rows[curve].startswith("LINE("):
                area.append(sign * xy(a, b) / 2)
                continue
            assert self.rows[curve].startswith("CIRCLE(")
            c, n = self.axis(curve)
            r = self.radius(curve)
            near(math.dist(a, c), r)
            near(math.dist(b, c), r)
            if i != j:  # All finite arcs of these fixtures are semicircles.
                vector(mean(a, b), c)
            theta = self.sign(edge) * math.pi * (2 if i == j else 1)
            area.append(sign * (xy(c, b) - xy(c, a) + r*r*theta*n[2]) / 2)
            circles.append((c, r, n, i == j))
        assert chain and all(p[1] == q[0] for p, q in path_edges(chain))
        return abs(math.fsum(area)), circles, [self.vertex(i) for i, _ in chain]

    def measure(self):
        # Divergence theorem with F = (0, 0, z). Vertical walls make no contribution.
        terms = []
        for face in self.faces:
            *bounds, surface = self.refs(face, "ADVANCED_FACE")
            loops = [self.loop(bound) for bound in bounds]
            c, normal = self.axis(surface)
            if self.rows[surface].startswith("PLANE("):
                for _, _, points in loops:
                    for p in points:
                        near(math.fsum((a-b)*n for a, b, n in zip(p, c, normal)), 0)
                if abs(normal[2]) > 1e-9:
                    near(abs(normal[2]), 1)
                    outer, *holes = sorted((a for a, _, _ in loops), reverse=True)
                    assert outer > math.fsum(holes)
                    terms.append(c[2] * normal[2] * self.sign(face) * (outer - math.fsum(holes)))
                continue
            assert self.sign(face) == -1  # only interior cylindrical walls
            axis = 2 if abs(normal[2]) > .5 else 1
            near(abs(normal[axis]), 1)
            radius = self.radius(surface)
            ends = []
            for center, r, n, closed in (arc for _, arcs, _ in loops for arc in arcs):
                near(r, radius)
                near(abs(n[axis]), 1)
                for i in range(3):
                    if i != axis:
                        near(c[i], center[i])
                ends.append((center[axis], closed))
            (lo, full), (hi, same) = sorted(ends)
            assert hi > lo and full == same
            if axis == 1:
                # For full bores along Y, integrate the inward z-normal around the wall.
                assert full
                terms.append(-math.pi * radius**2 * (hi-lo))
            self.cylinders.append((axis, c[0], c[3-axis], radius, lo, hi, int(full)))
        assert set(self.edges.values()) == {2} and not any(self.directions.values())
        return math.fsum(terms)


def components(vertices, adjacent):
    remaining = set(vertices)
    while remaining:
        todo = [remaining.pop()]
        part = set()
        while todo:
            here = todo.pop()
            part.add(here)
            for nxt in adjacent(here):
                if nxt in remaining:
                    todo.append(nxt)
                    remaining.remove(nxt)
        yield part


def slot(ring, top):
    """Fit the two straight tangents, then check every sample on the two round ends."""
    segments = sorted(path_edges(ring), key=lambda e: math.dist(*e), reverse=True)
    (a, b), (c, d) = segments[:2]
    span = math.dist(a, b)
    near(span, math.dist(c, d), 0.00005)
    assert math.dist(*segments[2]) < span / 3
    p, q = sorted([mean(a, d), mean(b, c)], key=lambda v: (round(v[0], 4), v[1]))
    near(math.dist(p, q), span, 0.00005)
    radius = math.dist(a, d)/2
    near(math.dist(b, c)/2, radius, 0.00005)
    for point in ring:
        near(min(math.dist(p, point), math.dist(q, point)), radius, 0.00005)
    cx, cy, floor = mean(p, q)
    angle = math.degrees(math.atan2(q[1]-p[1], q[0]-p[0]))
    return cx, cy, angle, radius, top-floor, span+2*radius


class Mesh:
    def __init__(self, data):
        assert struct.unpack_from("<I", data, 80)[0]*50 + 84 == len(data)
        self.faces = [(v[3:6], v[6:9], v[9:12]) for v in struct.iter_unpack("<12fH", data[84:])]
        self.index = {}
        self.vertices = set()
        stars = defaultdict(dict)
        terms = []
        for i, triangle in enumerate(self.faces):
            a, b, c = triangle
            assert len(set(triangle)) == 3
            for u, v in path_edges(triangle):
                assert (u, v) not in self.index
                self.index[u, v] = i
                self.vertices.add(u)
            stars[a][b], stars[b][c], stars[c][a] = c, a, b
            terms.append(a[2]*xy(b, c) + b[2]*xy(c, a) + c[2]*xy(a, b))
        self.volume = math.fsum(terms)/6
        self.euler = len(stars) - len(self.index)//2 + len(self.faces)
        assert all((v, u) in self.index for u, v in self.index)
        assert len(list(components(range(len(self.faces)), self.neighbours))) == 1
        for star in stars.values():
            assert set(star) == set(star.values())
            assert len(list(components(star, lambda u: [star[u]]))) == 1

    def neighbours(self, i):
        return [self.index[v, u] for u, v in path_edges(self.faces[i])]

    def floors(self, top):
        levels = {i for i, tri in enumerate(self.faces)
                  if 0 < tri[0][2] < top and len({p[2] for p in tri}) == 1}
        cuts = []
        for part in components(levels, self.neighbours):
            edges = [(a, b) for i in part for a, b in path_edges(self.faces[i]) if self.index[b, a] not in part]
            border = dict(edges)
            assert len(border) == len(edges) and set(border) == set(border.values())
            head = next(iter(border))
            v = head
            ring = []
            while v in border:
                ring.append(v)
                v = border.pop(v)
            assert v == head and not border
            if len(ring) == 4:
                unique(ring, [(x, y, 4) for x in (8, 192) for y in (8, 64)])
            else:
                assert len(ring) >= 16
                cuts.append(slot(ring, top))
        return sorted(cuts)

    def through(self, spec):
        axis, x, transverse, r, lo, hi, full = spec
        assert full
        for level in (lo, hi):
            rim = {p for p in self.vertices if p[axis] == level
                   and abs(math.hypot(p[0]-x, p[3-axis]-transverse)-r) < 0.00005}
            assert len(rim) > 16
            angles = sorted(rim, key=lambda p: math.atan2(p[3-axis]-transverse, p[0]-x))
            for a, b in path_edges(angles):
                assert (a, b) in self.index and math.dist(a, b) < 0.4*r


def bracket(length, thickness, pitch):
    t = thickness
    volume = length*t*(56+64-t) - 4*math.pi*4**2*t
    bores = []
    for x in ((length-pitch)/2, (length+pitch)/2):
        bores.extend([(2, x, (56-t)/2, 4, 0, t, 1), (1, x, (64+t)/2, 4, 56-t, 56, 1)])
    return (length, 56, 64), volume, bores, [], -6


def tray(length, depth, *, pair=False, inset=24):
    volume = length*150*24 - 184*56*20 - 24*(34*12 + math.pi*(12**2+9**2))
    slots = [(length-inset, 109, -52 if pair else 90, 4, depth, 54)]
    if pair:
        slots.append((inset, 109, 52, 4, depth, 54))
    cylinders = [(2, length/2-30, 104, 12, 0, 24, 1), (2, length/2+30, 104, 9, 0, 24, 1)]
    for x, y, angle, r, d, total in slots:
        arm = total/2-r
        volume -= d*(4*arm*r + math.pi*r*r)
        theta = math.radians(angle)
        for s in (-arm, arm):
            cylinders.append((2, x+s*math.cos(theta), y+s*math.sin(theta), r, 24-d, 24, 0))
    return (length, 150, 24), volume, cylinders, slots, -4


def digest(data):
    return sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))+"\n").encode()


def history(name, schema, cursor, count):
    doc = json.loads(Path(name).read_bytes())
    stored = doc.pop("sha256")
    assert stored == digest(encode(doc)) and doc["format"] == "forge." + schema
    assert doc["cursor"] == cursor and len(doc["revisions"]) == count
    return doc["revisions"]


def histories():
    old = history("old-full.forge", "project/2", 2, 3)
    assert old == history("old-pending.forge", "project/2", 1, 3)
    changed = history("new.forge", "project/2", 3, 4)
    assert changed[:3] == old and changed == history("new-pending.forge", "project/2", 2, 4)
    assert changed[0] == json.loads(Path("legacy.json").read_bytes())
    for doc, (length, t, pitch) in zip(changed[1:], [(96, 6, 60), (104, 6, 68), (120, 7, 82)], strict=True):
        assert doc["params"] == dict(length=length, thickness=t, spacing=pitch, width=56, height=64, hole=8)
        assert doc["sources"]["spacing"] == "derived"
        assert doc["relations"]["spacing"].replace(" ", "") == "length-2*thickness-3*hole"
    single = history("single.json", "feature-history/13", 1, 2)
    assert single == history("old-pending.json", "feature-history/13", 0, 2)
    assert single[0] == json.loads(Path("box.json").read_bytes())
    common = history("compatible.json", "feature-history/13", 3, 4)
    assert single == common[:2]
    both = history("pair.json", "feature-history/16", 4, 5)
    assert both[:4] == common and both == history("hidden.json", "feature-history/16", 3, 5)
    for doc, length, depth in zip(both[1:], (200, 212, 212, 212), (6, 6, 8, 8), strict=True):
        channel = doc["routing"]["channel"]
        assert int(channel["depth"]) == depth and int(channel["offset"]) == 24
        assert channel["datum"] == dict(start=[length, 0], end=[length, 150], profile="outline",
                                       id="stop:"+digest(encode(["tie_channel", "outline"]))[:32])
        assert doc["fields"] == both[0]["fields"] and doc["ports"] == both[0]["ports"]
        assert doc["routing"]["window"] == both[0]["routing"]["window"]
    pair = both[-1]["routing"]
    assert pair["channel"]["slope"] == "-52.0deg"
    assert pair["companion"] == dict(mirror="tie_channel", datum=dict(
        start=[0, 150], end=[0, 0], profile="outline",
        id="stop:"+digest(encode(["companion", "outline"]))[:32]))
    for same in [("new.forge", "rollback.forge", "reinstall.forge", "rollback-session.forge", "reinstall-session.forge"),
                 ("compatible.json", "rollback.json"),
                 ("old-pending.json", "restored-old.json"), ("old-pending.forge", "shared-first.forge"),
                 ("pair.json", "recovered.json", "reopened.json")]:
        assert len({Path(p).read_bytes() for p in same}) == 1
    print("HISTORY verified ordinary 4 revisions and feature 5 revisions, all redo records and both datums", flush=True)


def measure(name, fixture, version, reference):
    bounds, target, cylinders, slots, chi = fixture
    with ZipFile(name + ".zip") as archive:
        assert sorted(archive.namelist()) == ["design.forge", "model.step", "model.stl", "receipt.json"]
        design, step, mesh, info = (archive.read(n) for n in ("design.forge", "model.step", "model.stl", "receipt.json"))
    source = Path(reference).read_bytes()
    if slots:
        doc = json.loads(source)
        if "revisions" in doc:
            doc = doc["revisions"][doc["cursor"]]
        assert json.loads(design) == doc
    elif reference.endswith(".forge"):
        assert design == source
    else:
        assert json.loads(design)["revisions"] == [json.loads(source)]
    model = Step(step)
    volume = model.measure()
    stl = Mesh(mesh)
    assert stl.euler == chi
    near(volume, target, 0.00001)
    near(stl.volume, target, target*0.00015)
    for values in (model.vertices, stl.vertices):
        vector(tuple(map(min, zip(*values))), (0, 0, 0))
        vector(tuple(map(max, zip(*values))), bounds)
        if slots:
            for x in (bounds[0]/2-17, bounds[0]/2+17):
                for y in (71, 83):
                    assert all((x, y, z) in values for z in (0, 24))
            for x in (8, 192):
                for y in (8, 64):
                    assert all((x, y, z) in values for z in (4, 24))
    unique(model.cylinders, cylinders)
    for bore in cylinders:
        if bore[-1]:
            stl.through(bore)
    found = stl.floors(24) if slots else []
    unique(found, slots)
    # Consult the receipt only after all geometry tests used independent references.
    receipt = json.loads(info)
    assert receipt["application"].split(" · ")[0] == "Forge " + version and receipt["unit"] == "mm"
    assert receipt["sha256"] == {"design.forge": digest(design), "model.stl": digest(mesh), "model.step": digest(step)}
    for v in (receipt["reference_volume"], receipt["metrics"]["volume"], receipt["metrics"]["step_volume"]):
        near(v, target)
    near(receipt["metrics"]["stl_volume"], stl.volume)
    signature = dict(design=digest(design), step=digest(step), stl=digest(mesh))
    print("SOLID", json.dumps(dict(example=name, analytic=target, volume_step=volume, volume_stl=stl.volume,
          euler=chi, cylinders=sorted(model.cylinders), slots=found, **signature), sort_keys=True), flush=True)
    return signature, model, stl


def main():
    assert sys.flags.no_site and sys.flags.isolated and not sys.flags.optimize
    histories()
    old, new = "0.2.0rc12", "0.2.0.dev16"
    first = bracket(104, 6, 68)
    current, twin = bracket(120, 7, 82), tray(212, 8, pair=True)
    cases = {
        "early": (first, old, "old-full.forge"),
        "ordinary": (current, new, "new.forge"),
        "ordinary-old": (current, old, "rollback.forge"),
        "ordinary-back": (current, new, "reinstall.forge"),
        "wrong-pitch": (bracket(120, 7, 80), new, "wrong-pitch.json"),
        "single": (tray(200, 6), old, "single.json"),
        "compatible": (tray(212, 8), new, "compatible.json"),
        "rollback": (tray(212, 8), old, "rollback.json"),
        "pair": (twin, new, "pair.json"),
        "reopened": (twin, new, "reopened.json"),
        "rebuilt": (twin, new, "recovered.json"),
        "wrong-inset": (tray(212, 8, pair=True, inset=22), new, "wrong-inset.json"),
    }
    results = {name: measure(name, *args) for name, args in cases.items()}
    for same in [("ordinary", "ordinary-old", "ordinary-back"), ("compatible", "rollback"),
                 ("pair", "reopened", "rebuilt")]:
        assert all(results[n][0] == results[same[0]][0] for n in same)
    for name, correct, checks in [
        ("wrong-pitch", current, lambda m: [m.through(b) for b in current[2]]),
        ("wrong-inset", twin, lambda m: unique(m.floors(24), twin[3])),
    ]:
        _, shape, mesh = results[name]
        near(cases[name][0][1], correct[1])
        for proof in [lambda: unique(shape.cylinders, correct[2]), lambda: checks(mesh)]:
            try:
                proof()
            except AssertionError:
                continue
            raise AssertionError("A misplaced opening was accepted")
        print("CONTROL", name, "equal analytic volume, rejected in STEP and STL", flush=True)


if __name__ == "__main__":
    main()
