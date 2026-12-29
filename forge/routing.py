"""Two optional box cuts driven by semantic circle roles on a dimensioned plate."""
from copy import deepcopy
import math

from . import catalog, features as f, inclined, outline

FORMAT = "forge.routing/1"
ROUND = "forge.routing/2"
DEGREES = "forge.routing/5"
ANGLED = "forge.routing/4"
VERTICAL = "forge.routing/3"
SIDE = {"offset": "20", "center_y": "106", "length": "60", "width": "8", "depth": "5"}
DEFAULT = {"window": {"length": "34", "width": "12", "drop": "27"},
           "channel": {"extension": "10", "width": "6", "rise": "23", "depth": "3"}}


def require(ok, en, zh, field=None):
    if not ok:
        raise catalog.DesignError(en, zh, field)


def dimensions(role, raw, vertical=False):
    require(type(raw) is dict and raw.keys() == (SIDE if vertical else DEFAULT[role]).keys(),
            f"{role} · supply exactly the driving dimensions.",
            f"{role} · 请仅提供完整驱动尺寸。")
    result = {}
    for name, value in raw.items():
        field = role + "." + name
        try:
            mm = catalog.length_mm(value) if type(value) is str and len(value) <= 32 else 0
        except catalog.DesignError:
            mm = 0
        require(1 <= mm <= 600, field+" · enter 1–600 mm.", field+" · 请输入 1–600 mm。", field)
        result[name] = mm
    return result


def compile_layout(doc):
    source = doc.copy()
    graph = source.pop("routing", None)
    vertical = doc.get("format") == f.V13
    angled = doc.get("format") in (f.V14, f.V15)
    rounded = angled or vertical or doc.get("format") == f.V12
    expected = {f.V11: FORMAT, f.V12: ROUND, f.V13: VERTICAL, f.V14: ANGLED, f.V15: DEGREES}[doc["format"]]
    require(type(graph) is dict and graph.get("format") == expected
            and (not rounded or "channel" in graph)
            and set() < graph.keys()-{"format"} <= DEFAULT.keys() and "ports" in source,
            "Window or channel requires both ports.", "矩形窗或盲槽必须引用双圆。")
    source["format"] = f.V10
    spec = f.compile_design(source)
    design, plan, ref = spec["design"], spec["plan"], spec["reference"]
    points = design["features"][0]["points"]
    ports = spec["ports"]["x_y_d_mm"]
    left, y0, _ = ports["port_left"]
    right = ports["port_right"][0]
    h = plan["bounds"][5]
    cuts, saved = {}, {"format": graph["format"]}
    for role in DEFAULT:
        if role not in graph:
            continue
        saved[role] = deepcopy(graph[role]) if type(graph[role]) is dict else None
        curved = rounded and role == "channel"
        raw = saved[role]
        if curved:
            require(raw is not None and raw.get("ends") == "round",
                    "Specify round ends.", "必须明确指定圆端。")
            raw = {k: v for k, v in raw.items() if k != "ends"}
        tilted = curved and angled
        side = curved and (vertical or angled)
        if side:
            require(raw.pop("axis", None) == ("inclined" if tilted else "vertical"),
                    "Check the channel axis.", "请核对槽方向。")
            if tilted:
                slope = raw.pop("slope", None)
                if expected == DEGREES:
                    require(inclined.is_angle(slope), "From +X use ±10–80°, one decimal. Example -42.5deg.",
                            "从 +X 起算，绝对角度 10–80°，保留一位小数。如 -42.5deg。", "channel.slope")
                else:
                    require(slope in inclined.SLOPES, "Choose 3:4, 3:-4 or a signed angle such as -42.5deg.",
                            "请选择 3:4、3:-4 或带方向的角度，如 -42.5deg。", "channel.slope")
                ux, uy = inclined.direction(slope)
            link = raw.pop("datum", None)
            i = outline.stop_index(points, link, design["features"][0]["id"])
            a, b = points[i:i+2]
            require(a[0] == b[0] and link["id"] == datum_id(link["profile"]),
                    "Reselect a vertical channel edge.", "请重新选择竖向槽基准边。")
        d = dimensions(role, raw, side)
        through = role == "window"
        width = d["width"]
        if through:
            key, en, zh = "cable_window", "Through window", "贯穿矩形窗"
            length, depth = d["length"], h
            x, y = (left+right-length)/2, y0-d["drop"]-width/2
        else:
            key, en, zh = "tie_channel", "Blind channel", "平底盲槽"
            depth = d["depth"]
            if side:
                length = d["length"]
                x = a[0] + (-1 if b[1] > a[1] else 1)*d["offset"] - width/2
                y = d["center_y"] - length/2
                low, high = sorted((a[1], b[1]))
                extent = ((length-width)*abs(uy)+width if tilted else length)/2
                require(low+1 <= d["center_y"]-extent+1e-9 and d["center_y"]+extent <= high-1+1e-9,
                        f"E{i+1} · keep both tips 1 mm inside the selected segment. Reselect or shorten.",
                        f"E{i+1} · 两端须在所选边段内各留 1 mm。请重选或缩短。", "channel.center_y")
            else:
                length = right-left+2*d["extension"]
                x, y = left-d["extension"], y0+d["rise"]-width/2
            require(h-depth >= 1-1e-9, "channel.depth · leave at least 1 mm of floor.",
                    "channel.depth · 槽底至少保留 1 mm。", "channel.depth")
            require(length > width, "Channel length must exceed width.", "槽长必须大于槽宽。")
        require(key not in ref["owners"] and all(it["id"] != key for it in design["features"]),
                key+" · reserved identifier.", key+" · 标识已占用。")
        # A round slot is the radius-neighbourhood of a finite segment.
        radius = width/2 if curved else 0
        if curved:
            en, zh = "Round-ended blind channel", "圆端盲槽"
            require(length-width >= 1, "channel.width · keep a straight span of at least 1 mm.",
                    "channel.width · 须保留至少 1 mm 直段。", "channel.width")
            span = length-width
            if tilted:
                en, zh = "Sloping round channel", "斜向圆端槽"
                cx, cy = x+radius, d["center_y"]
                x, y = cx-length/2, cy-radius
            elif side:
                length, width = width, length
        if tilted:
            region = inclined.Spine(cx, cy, span, slope)
            region.require_inside(points, radius)
        else:
            region = f.Region(x+radius, y+radius, length-2*radius, width-2*radius, h-depth)
            outline.require_room(points, key, region.x, region.y, radius, region.length, region.width)

        def clearance(gap, other):
            names = f"{key} ↔ {other}"
            require(gap-radius >= 1-1e-9, names+" · leave a 1 mm gap. Adjust offset or width.",
                    names+" · 间隙需达 1 mm，请调整偏移或宽度。")

        for tag, bore in ref["bores"].items():
            clearance(region.distance(*bore["center"][:2])-bore["radius"], tag)
        for op in plan["ops"][1:]:
            if op["shape"] == "box":
                clearance(region.distance(*op["origin"][:2], *op["size"][:2]), op["id"])
        ref["owners"][key] = design["features"][0]["id"]
        cuts[key] = [x, y, h-depth, length, width, depth]
        plan["ops"].append(catalog._box(key, en, zh, (x, y, -1 if through else h-depth),
                                        (length, width, depth+(2 if through else 1)), "cut"))
        plan["checks"].append({"en": en+" · web ≥ 1 mm", "zh": zh+" · 余量 ≥ 1 mm"})
        footprint, perimeter = length*width, 2*(length+width)
        if curved:
            plan["ops"][-1]["shape"] = "vertical_channel" if side else "round_channel"
            if tilted:
                # Operation dimensions are local. The report uses the actual world envelope.
                plan["ops"][-1].update(shape="inclined_channel", slope=slope)
                dx, dy = ux*span+width, abs(uy)*span+width
                cuts[key] = [cx-dx/2, cy-dy/2, h-depth, dx, dy, depth]
            footprint = span*2*radius + math.pi*radius**2
            perimeter = 2*span + math.tau*radius
        v, removed = plan["volume"], footprint*depth
        center = [x+length/2, y+width/2, h-depth/2]
        ref["centroid"] = [(v*c-removed*a)/(v-removed) for c, a in zip(ref["centroid"], center)]
        ref["area"] += perimeter*depth - (2*length*width if through else 0)
        plan["volume"] -= removed
    require(len(plan["ops"]) <= 32, "Reduce cuts to 32 operations.", "请将操作总数减少至 32 以内。")
    design.update(format=doc["format"], routing=saved)
    data = f.encode(design)
    f._check(len(data) <= f.DESIGN_LIMIT-256, "limit", "document")
    spec.update(fingerprint=f.sha(data), routing={**saved, "xyz_lwd_mm": cuts})
    return spec


def datum_id(profile):
    return "stop:"+f.sha(f.encode(["tie_channel", profile]))[:32]


def apply(doc, request):
    spec = f.compile_design(doc)
    require("ports" in doc and type(request) is dict and request.get("revision") == spec["fingerprint"],
            "Reopen the plate with twin ports and check its revision.", "请重开双圆板，核对修订。")
    result = spec["design"]
    if set(request) == {"revision", "remove"} and request["remove"] is True and "routing" in result:
        result.pop("routing")
        result["format"] = f.V10
    else:
        require(set() < request.keys()-{"revision"} <= DEFAULT.keys(),
                "Specify a window or channel.", "请指定矩形窗或盲槽。")
        groups = {k: request[k] for k in DEFAULT if k in request}
        channel = groups.get("channel")
        rounded = False
        if type(channel) is dict and ("ends" in channel or doc["format"] in (f.V12, f.V13, f.V14, f.V15)):
            require(channel.get("ends") in ("round", "square"),
                    "Choose round or square ends explicitly.", "请明确选择圆端或方端。")
            rounded = channel["ends"] == "round"
            if not rounded:
                groups["channel"] = {k: v for k, v in channel.items() if k != "ends"}
        if rounded and channel.get("axis") in ("vertical", "inclined"):
            edge = next((e for e in outline.edge_table(spec)
                         if e["axis"] == "X" and e["ref"] == channel.get("edge")), None)
            require(edge is not None and "datum" not in channel,
                    "Select a vertical edge of this revision.", "请选择当前修订的竖直边。")
            profile = result["features"][0]["id"]
            values = channel.copy()
            del values["edge"]
            values["datum"] = dict(id=datum_id(profile), profile=profile,
                                   start=edge["start"], end=edge["end"])
            groups["channel"] = values
            tilt = channel["axis"] == "inclined"
            version, schema = (f.V13, VERTICAL)
            if tilt:
                version, schema = ((f.V14, ANGLED) if channel.get("slope") in inclined.SLOPES
                                   else (f.V15, DEGREES))
            result.update(format=version, routing={"format": schema, **groups})
        else:
            result.update(format=f.V12 if rounded else f.V11,
                          routing={"format": ROUND if rounded else FORMAT, **groups})
    return f.compile_design(result)["design"]


def verify_channel_stl(spec, stl):
    """Read the two actual slot rims in a Forge binary STL, without loading OCCT."""
    import struct
    x, y, floor, length, width, depth = spec["routing"]["xyz_lwd_mm"]["tie_channel"]
    vertical = spec["design"]["format"] == f.V13
    angled = spec["design"]["format"] in (f.V14, f.V15)
    if angled:
        op = spec["plan"]["ops"][-1]
        x, y = op["origin"][:2]
        length, width = op["size"][:2]
    if vertical:
        x, y, length, width = y, x, width, length
    r = width/2
    left, right, cy, top = x+r, x+length-r, y+r, floor+depth
    # Up to 600 mm in binary32. Filter out other cuts using the 1 mm web.
    tol = .0001
    points, edges = set(), set()
    volumes = []
    for facet in struct.iter_unpack("<12fH", memoryview(stl)[84:]):
        a, b, c = facet[3:6], facet[6:9], facet[9:12]
        u, v, w = b
        i, j, k = c
        volumes.append(a[0]*(v*k-w*j)+a[1]*(w*i-u*k)+a[2]*(u*j-v*i))
        for p, q in ((a, b), (b, c), (c, a)):
            if vertical:
                p, q = (p[1], p[0], p[2]), (q[1], q[0], q[2])
            if angled:
                p = inclined.rotate(op, *p, inverse=True)
                q = inclined.rotate(op, *q, inverse=True)
            px, py, pz = p
            dx = max(left-px, px-right, 0)
            if abs(math.hypot(dx, py-cy)-r) <= tol and min(abs(pz-floor), abs(pz-top)) <= tol:
                points.add(p)
                edges.add((p, q))
    require(abs(math.fsum(volumes)/6/spec["plan"]["volume"]-1) <= .0005,
            "Invalid channel STL volume.", "槽体网格体积错误。")

    def check(valid):
        require(valid, "Check the round channel rims, radius and depth.",
                "请核对圆端槽边界、半径和深度。")

    rims = []
    for z in (floor, top):
        arcs = []
        for center, sign in ((left, -1), (right, 1)):
            arc = sorted((p for p in points if abs(p[2]-z) <= tol and sign*(p[0]-center) >= -tol),
                         key=lambda p: math.atan2(p[1]-cy, sign*(p[0]-center)))
            check(len(arc) >= 3 and math.dist(arc[0], (center, y, z)) <= tol
                  and math.dist(arc[-1], (center, y+width, z)) <= tol)
            for p, q in zip(arc, arc[1:]):
                check((p, q) in edges and math.dist(p, q) <= .31*r)
            arcs.append(arc)
        for index in (0, -1):
            check((arcs[0][index], arcs[1][index]) in edges)
        rims.append(arcs[0]+arcs[1])
    check(len(rims[0]) == len(rims[1]) and len(points) == 2*len(rims[0]))
    for low, high in zip(*rims):
        check((low, high) in edges and math.dist(low[:2], high[:2]) <= tol)


def cable_box():
    """Single-piece desktop tray with a solid rear cable strip."""
    from . import feature_history as history, ports, sketch_linear
    points = [[0, 0], [200, 0], [200, 150], [0, 150], [0, 0]]
    doc = history.set_outline(f.plate(200, 150, 24), points)
    doc = sketch_linear.apply(doc, sketch_linear.fixed(points))
    doc, _ = history.append(doc, "pocket", None, dict(x="8", y="8", length="184", width="56", depth="20"))
    doc = ports.apply(doc, dict(revision=f.compile_design(doc)["fingerprint"],
                                rules=["L + R = E2 + E4", "R - L = 60", "Y - E3 = -46",
                                       "DL = 24", "DR = 18"]))
    return apply(doc, dict(revision=f.compile_design(doc)["fingerprint"], **DEFAULT))


def previous_sizes(timeline):
    """Suggest only dimensions from the active branch of this same port pair."""
    from .projects import decode
    found = {}
    for data in reversed(timeline.revisions[:timeline.cursor]):
        prior = decode(data, f.DESIGN_LIMIT)
        if "ports" not in prior:
            break
        for key in DEFAULT:
            if key in prior.get("routing", {}):
                found.setdefault(key, prior["routing"][key])
        if len(found) == len(DEFAULT):
            break
    return found
