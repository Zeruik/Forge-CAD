"""Explicit splice of a dimensioned orthogonal edge. No geometric matching."""
import re
from uuid import uuid4

from . import catalog, features, outline, sketch_linear as sk

TOKEN = re.compile(sk.EDGE)


def refuse(en, zh):
    raise catalog.DesignError(en, zh)


def rewrite(text, mapping):
    return TOKEN.sub(lambda m: f"E{mapping[int(m[1])-1]+1}", text)


def local_rows(i, n, side, signs, values):
    # Use the preceding edge as a moving origin, including across the loop seam.
    start, end, bottom = i+1, i+3, i+2
    keep, other = (i, i+4) if side == "first" else (i+4, i)
    rows = [f"E{other+1} = E{keep+1}"]
    for (a, b), sign, value in zip(((start, (i-1) % n), (end, start), (bottom, keep)), signs, values):
        if sign < 0:
            a, b = b, a
        rows.append(f"E{a+1} - E{b+1} = {value}")
    return rows


def splice(doc, request):
    spec = features.compile_design(doc)
    result = spec["design"]
    if "sketch" not in result or type(request) is not dict:
        refuse("Use a dimensioned outline.", "请使用已加尺寸的正交轮廓。")
    edges = outline.edge_table(spec)
    i = next((j for j, edge in enumerate(edges) if edge["ref"] == request.get("ref")), None)
    if i is None:
        refuse("Stale edge. Select again.", "边引用已失效，请重选。")
    mode, side = request.get("mode"), request.get("keep")
    split = mode == "split"
    keys = {"ref", "mode", "keep"}
    dims = ("offset", "width", "depth")
    if split:
        keys.update(dims)
    if set(request) != keys or mode not in ("split", "merge") or side not in ("first", "last"):
        refuse("Choose first or last explicitly and check the request.", "请明确选择前段或后段并核对输入。")
    pts = result["features"][0]["points"]
    rules = result["sketch"]["rules"]
    a, b = pts[i:i+2]
    x, y = outline.direction(a, b)
    signs = (x+y, x+y, x-y)
    n = len(edges)
    keep = i if side == "first" else i+4
    mapping = {}
    if split:
        raw = [request[k] for k in dims]
        if any(type(v) is not str or not v.isprintable() for v in raw):
            refuse("Enter three lengths as text.", "请输入三项长度文本。")
        offset, width, depth = map(catalog.length_mm, raw)
        if min(offset, width, depth, abs(a[0]-b[0])+abs(a[1]-b[1])-offset-width) < 1 or n > 16:
            refuse("Leave at least 1 mm per segment and at most 20 edges.",
                   "各段至少保留 1 mm，总边数不得超过 20。")
        def point(t, h):
            return [a[0]+x*t-y*h, a[1]+y*t+x*h]
        inner = [point(offset, 0), point(offset, depth),
                 point(offset+width, depth), point(offset+width, 0)]
        new = pts[:i+1]+inner+pts[i+1:]
        mapping = {j: j if j < i else keep if j == i else j+4 for j in range(n)}
        rows = [rewrite(r, mapping) for r in rules]
        rows.extend(local_rows(i, n+4, side, signs, [v.strip() for v in raw]))
    else:
        if i+4 >= n or n < 8:
            refuse("Select the first shoulder.", "请选择让位口的第一段。")
        segment = [(x, y), (-y, x), (x, y), (y, -x), (x, y)]
        if any(outline.direction(*pts[k:k+2]) != direction
               for k, direction in enumerate(segment, i)):
            refuse("Select the first shoulder of an inward notch.", "请选择内凹口的第一段。")
        # Match only the four local relations. Any additional consumer blocks deletion.
        patterns = local_rows(i, n, side, signs, [""]*3)
        remaining = {p.replace(" ", "") for p in patterns}
        mapping = {j: j if j < i else i if j == keep else j-4
                   for j in range(n) if j < i or j == keep or j > i+4}
        rows, blocked = [], []
        for index, text in enumerate(rules):
            left, right = "".join(text.split()).split("=")
            key = left+"="+(right if right.startswith("E") else "")
            if key in remaining and (right.startswith("E") or catalog.length_mm(right) >= 1):
                remaining.remove(key)
            elif any(int(m[1])-1 not in mapping for m in TOKEN.finditer(text)):
                blocked.append(index)
            else:
                rows.append(rewrite(text, mapping))
        if remaining or blocked:
            raise sk.ConstraintError("dependent", "Check the surviving side and dependent rows.",
                                     "请核对继承段及关联行。", blocked, range(i, i+5))
        new = pts[:i+1]+pts[i+5:]
    if "ports" in result:
        equations = result["ports"]["rules"]
        for index, text in enumerate(equations):
            if any(int(m[1])-1 not in mapping for m in TOKEN.finditer(text)):
                raise sk.ConstraintError("dependent", "Port refers to a disappearing edge.",
                                         "双圆引用了将删除的边。", [index], range(i, i+5))
        result["ports"]["rules"] = [rewrite(r, mapping) for r in equations]
    solved = sk.solve(new, rows)
    # Reject movement of even one pre-existing corner, including closed-loop endpoints.
    preserved = solved[:i+1]+solved[i+5:] if split else solved
    expected = pts if split else new
    if preserved != expected:
        refuse("Other corners moved. Cancelled.", "其他顶点发生移动，已取消。")
    for role in ("stop", "guide"):
        if role not in result:
            continue
        link = result[role]
        j = outline.stop_index(pts, link, result["features"][0]["id"])
        if j not in mapping:
            refuse(f"{role} would disappear. Reselect the survivor or undo.",
                   f"{role} 会消失，请重选保留段或撤销。")
        k = mapping[j]
        if j == (i if split else keep):
            link["id"] = "stop:"+uuid4().hex
        link.update(start=solved[k][:], end=solved[k+1][:])
    if result["format"] in (features.V13, features.V14, features.V15):
        datum = result["routing"]["channel"]["datum"]
        j = outline.stop_index(pts, datum, result["features"][0]["id"])
        if j not in mapping:
            refuse("Channel edge would disappear. Reselect first.", "槽基准边将消失，请先重选。")
        k = mapping[j]
        datum.update(start=solved[k][:], end=solved[k+1][:])
    result["features"][0].update(points=solved, source="manual")
    result["sketch"].update(directions=sk.directions(solved), rules=rows)
    return features.compile_design(result)["design"]
