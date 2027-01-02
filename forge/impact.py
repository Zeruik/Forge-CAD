"""Read-only impact of a pair of solved cable layouts. No history migration."""
from fractions import Fraction

from . import features, graph as parameter_graph, outline, ports, routing, sketch_linear


def weights(points, rules):
    """Differentiate the five port equations w.r.t. each resolved edge coordinate.

    Port RHS edge terms all have coefficient +1. Solve the same exact matrix
    with one RHS column per referenced edge, without perturbing the geometry.
    """
    system = [ports.equation(text, i, points) for i, text in enumerate(rules)]
    drives = {key: {} for key in (*ports.NAMES, "mid", "pitch")}
    for edge in sorted({j for _, refs in system for j in refs}):
        column = ((row[:-1]+[Fraction(edge in refs)], refs) for row, refs in system)
        values = sketch_linear.eliminate(ports.NAMES, column)
        left, right = values[:2]
        values.extend(((left+right)/2, right-left))
        for key, factor in zip(drives, values):
            if factor:
                drives[key]["E"+str(edge+1)] = str(factor)
    sources = {key: [] for key in drives}
    for i, rule in enumerate(rules):
        column = ((row[:-1]+[Fraction(i == j)], refs) for j, (row, refs) in enumerate(system))
        values = sketch_linear.eliminate(ports.NAMES, column)
        left, right = values[:2]
        values.extend(((left+right)/2, right-left))
        for key, factor in zip(sources, values):
            if factor:
                sources[key].append(rule)
    return drives, sources


def snapshot(doc):
    spec = features.compile_design(doc)
    design = spec["design"]
    rows = {}
    items = {item["id"]: item for item in design["features"]}
    ops = {op["id"]: op for op in spec["plan"]["ops"]}
    height = spec["plan"]["bounds"][5]

    driver = design.get("driver")
    dependencies = parameter_graph.dependencies(driver) if driver else {}

    def record(key, shape, values, sources, **extra):
        rows[key] = dict(shape=shape, mm=values, drivers=sources, **extra)

    for item in items.values():
        if item["type"] == "pocket":
            op = ops[item["id"]]
            rect = items[item["profile"]]
            x, y, z = op["origin"]
            a, b = op["size"][:2]
            drivers = {k: rect[k] for k in ("x", "y", "length", "width", "inset") if k in rect}
            drivers.update({k: item[k] for k in ("depth", "floor") if k in item})
            # Field IDs can stay fixed while an indirect formula changes.
            # Follow only bindings that feed this pocket, including its floor.
            if driver:
                keys = [*drivers.values(), design["features"][1]["height"]]
                # Inset spans derive from stock dimensions, unlike an explicit rectangle.
                stock = design["features"][0]
                if "inset" in rect and stock["type"] in ("rectangle", "taper"):
                    keys.extend((stock["length"], stock["width"]))
                roots = {key: design["fields"][key]["driver"] for key in keys
                         if "driver" in design["fields"][key]}
                if roots:
                    pending = list(roots.values())
                    seen = set()
                    while pending:
                        name = pending.pop()
                        if name not in seen:
                            seen.add(name)
                            pending.extend(dependencies[name])
                    drivers.update({"field."+field: driver["kind"]+"."+root
                                    for field, root in sorted(roots.items())})
                    for name in sorted(seen):
                        expression = driver["relations"].get(name)
                        drivers[driver["kind"]+"."+name] = (
                            "="+expression if expression else driver["sources"][name])
            record("pocket."+item["id"], "pocket", dict(x=x, y=y, length=a, width=b, depth=height-z,
                                                       floor=z), drivers)
    if "ports" not in design:
        return rows
    profile = design["features"][0]
    points = profile["points"]
    rules = design["ports"]["rules"]
    matrix, sources = weights(points, rules)

    def used(*names):
        return sorted({rule for name in names for rule in sources[name]})

    for key, axis in (("port_left", "L"), ("port_right", "R")):
        x, y, d = spec["ports"]["x_y_d_mm"][key]
        record(key, "circle", dict(cx=x, cy=y, diameter=d, depth=height),
               dict(cx=axis, cy="Y", diameter="D"+axis),
               rules=used(axis, "Y", "D"+axis), edges=dict(cx=matrix[axis], cy=matrix["Y"]))
    graph = design.get("routing", {})
    for key, (x, y, z, a, b, depth) in spec.get("routing", {}).get("xyz_lwd_mm", {}).items():
        window = key == "cable_window"
        role = "window" if window else "companion" if key == "companion" else "channel"
        shape = "window" if window else ops[key]["shape"]
        vertical = shape == "vertical_channel"
        size = dict(cx=x+a/2, cy=y+b/2, length=b if vertical else a, width=a if vertical else b,
                    depth=depth, floor=z)
        if shape in ("round_channel", "vertical_channel"):
            size["radius"] = size["width"]/2
        if shape == "inclined_channel":
            from .inclined import direction
            length, width = ops[key]["size"][:2]
            u, v = direction(ops[key]["slope"])
            size.update(length=length, width=width, radius=width/2, dx=(length-width)*u, dy=(length-width)*v)
        if vertical or shape == "inclined_channel":
            link = graph[role]["datum"]
            edge = "E"+str(1+outline.stop_index(points, link, profile["id"]))
            sign = "-" if link["end"][1] > link["start"][1] else "+"
            record(key, shape, size, dict(cx=edge+" "+sign+" offset", cy="center_y", length="length"),
                   edges=dict(cx={edge: "1"}), segment=[link["start"], link["end"]])
            if "mirror" in graph[role]:
                source = graph["channel"]["datum"]
                first = "E"+str(1+outline.stop_index(points, source, profile["id"]))
                rows[key]["drivers"] = dict(cx=edge+" "+sign+" A.offset", cy="A.center_y",
                                            length="A.length", width="A.width", depth="A.depth",
                                            angle="−A.angle", mirror=f"({first} + {edge})/2")
                rows[key]["source_segment"] = [source["start"], source["end"]]
        else:
            refs = dict(cx=matrix["mid"], cy=matrix["Y"])
            if not window:
                refs["length"] = matrix["pitch"]
            record(key, shape, size, dict(cx="(L+R)/2", cy="Y - drop" if window else "Y + rise",
                                         length="length" if window else "R-L + 2×extension"), edges=refs,
                   rules=used("mid", "Y") if window else used("mid", "Y", "pitch"))
        rows[key]["inputs"] = {k: v for k, v in graph[role].items()
                               if k not in ("datum", "ends", "axis")}
        if "mirror" in graph[role]:
            rows[key]["inputs"].update({"A."+k: graph["channel"][k] for k in (*routing.SIDE, "slope")})
    return rows


def compare(before, after):
    old, new = snapshot(before), snapshot(after)
    rows = []
    for key in sorted(old.keys() | new.keys()):
        left, right = old.get(key), new.get(key)
        if not left or not right:
            state = "added" if right else "removed"
        elif left["shape"] != right["shape"] or left["mm"] != right["mm"]:
            state = "geometry"
        elif left != right:
            state = "reference"
        else:
            state = "same"
        links = ("drivers", "edges", "rules", "segment", "source_segment")
        changed = bool(left and right and any(left.get(k) != right.get(k) for k in links))
        rows.append(dict(id=key, state=state, before=left, after=right, drivers_changed=changed))
    return dict(scope="ports-routing-pockets", rows=rows,
                sketch=[d.get("sketch", {}).get("rules", []) for d in (before, after)],
                rules=[d.get("ports", {}).get("rules", []) for d in (before, after)])
