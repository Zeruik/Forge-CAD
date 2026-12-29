"""Two optional box cuts driven by semantic circle roles on a dimensioned plate."""
from . import catalog, features as f, outline

FORMAT = "forge.routing/1"
DEFAULT = {"window": {"length": "34", "width": "12", "drop": "27"},
           "channel": {"extension": "10", "width": "6", "rise": "23", "depth": "3"}}


def require(ok, en, zh, field=None):
    if not ok:
        raise catalog.DesignError(en, zh, field)


def dimensions(role, raw):
    require(type(raw) is dict and raw.keys() == DEFAULT[role].keys(),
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
    require(type(graph) is dict and graph.get("format") == FORMAT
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
    cuts, saved = {}, {"format": FORMAT}
    for role in DEFAULT:
        if role not in graph:
            continue
        saved[role] = graph[role].copy() if type(graph[role]) is dict else None
        d = dimensions(role, saved[role])
        through = role == "window"
        width = d["width"]
        if through:
            key, en, zh = "cable_window", "Through window", "贯穿矩形窗"
            length, depth = d["length"], h
            x, y = (left+right-length)/2, y0-d["drop"]-width/2
        else:
            key, en, zh = "tie_channel", "Blind channel", "平底盲槽"
            length, depth = right-left+2*d["extension"], d["depth"]
            x, y = left-d["extension"], y0+d["rise"]-width/2
            require(h-depth >= 1-1e-9, "channel.depth · leave at least 1 mm of floor.",
                    "channel.depth · 槽底至少保留 1 mm。", "channel.depth")
            require(length > width, "Channel length must exceed width.", "槽长必须大于槽宽。")
        require(key not in ref["owners"] and all(it["id"] != key for it in design["features"]),
                key+" · reserved identifier.", key+" · 标识已占用。")
        outline.require_room(points, key, x, y, length=length, width=width)
        region = f.Region(x, y, length, width, h-depth)

        def clearance(gap, other):
            names = f"{key} ↔ {other}"
            require(gap >= 1-1e-9, names+" · leave a 1 mm gap. Adjust offset or width.",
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
        v, removed = plan["volume"], length*width*depth
        center = [x+length/2, y+width/2, h-depth/2]
        ref["centroid"] = [(v*c-removed*a)/(v-removed) for c, a in zip(ref["centroid"], center)]
        ref["area"] += 2*(length+width)*depth - (2*length*width if through else 0)
        plan["volume"] -= removed
    require(len(plan["ops"]) <= 32, "Reduce cuts to 32 operations.", "请将操作总数减少至 32 以内。")
    design.update(format=f.V11, routing=saved)
    data = f.encode(design)
    f._check(len(data) <= f.DESIGN_LIMIT-256, "limit", "document")
    spec.update(fingerprint=f.sha(data), routing={**saved, "xyz_lwd_mm": cuts})
    return spec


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
        result.update(format=f.V11, routing={"format": FORMAT, **{k: request[k] for k in DEFAULT if k in request}})
    return f.compile_design(result)["design"]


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
