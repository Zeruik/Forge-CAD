"""Transactions for the feature editor. History contains data, never meshes."""
from dataclasses import dataclass
from . import catalog, features, graph, __version__
from .projects import atomic_write, decode, encode, read_limited, sha

LIMIT = 320 * 1024
COUNT = 32
FORMAT = "forge.feature-history/1"
V2 = "forge.feature-history/2"
V3 = "forge.feature-history/3"
V4 = "forge.feature-history/4"
V5 = "forge.feature-history/5"
V6 = "forge.feature-history/6"
V7 = "forge.feature-history/7"
V8 = "forge.feature-history/8"
V9 = "forge.feature-history/9"
V10 = "forge.feature-history/10"
V11 = "forge.feature-history/11"
V12 = "forge.feature-history/12"
V13 = "forge.feature-history/13"
V14 = "forge.feature-history/14"
V15 = "forge.feature-history/15"
VERSIONS = (FORMAT, V2, V3, V4, V5, V6, V7, V8, V9, V10, V11, V12, V13, V14, V15)
DIMENSIONS = ("length", "width", "height", "inset", "floor", "depth", "x", "y",
              "diameter", "pitch_x", "pitch_y", *features.TRIMS)


def reject(en, zh):
    raise catalog.DesignError(en, zh)


def history_format(rows):
    versions = [row.get("format") for row in rows if isinstance(row, dict)]
    if features.V15 in versions:
        return V15
    if features.V14 in versions:
        return V14
    if features.V13 in versions:
        return V13
    if features.V12 in versions:
        return V12
    if features.V11 in versions:
        return V11
    if features.V10 in versions:
        return V10
    if features.V9 in versions:
        return V9
    if features.V8 in versions:
        return V8
    if features.V7 in versions:
        return V7
    if features.V6 in versions:
        return V6
    if features.V5 in versions:
        return V5
    if features.V4 in versions:
        return V4
    return V3 if features.V3 in versions else V2 if features.V2 in versions else FORMAT


def derived_case():
    driver = graph.upgrade(catalog.design("enclosure"), source="default")
    driver = graph.edit(driver, {"offset": "=thickness*2+8mm", "height": "=thickness*10+10mm"})
    doc = features.plate()
    doc["driver"] = driver
    doc["fields"] = {k: {"driver": k} for k in ("length", "width", "height", "thickness", "offset", "hole")}
    for key, value in (("pitch_x", 92), ("pitch_y", 52)):
        doc["fields"][key] = {"mm": value, "source": "manual"}
    doc["features"].extend([
        dict(id="inside", type="rectangle", source="rules", inset="thickness"),
        dict(id="well", type="pocket", source="rules", profile="inside", floor="thickness"),
        dict(id="mount", type="array", source="rules", target="well", diameter="hole",
             x="offset", y="offset", rows=2, columns=2, pitch_x="pitch_x", pitch_y="pitch_y"),
    ])
    return features.compile_design(doc)["design"]


def indirect_inputs(doc, item=None):
    """Find live formula ancestors with no direct dimension left in the tree."""
    if "driver" not in doc:
        return []
    bound = {k: v["driver"] for k, v in doc["fields"].items() if "driver" in v}
    pending = (list(bound.values()) if item is None else
               [bound[item[k]] for k in DIMENSIONS if item.get(k) in bound])
    if not pending:
        return []
    dependencies = graph.dependencies(doc["driver"])
    seen = set()
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(dependencies[name])
    return sorted(seen.difference(bound.values()))


def edit(doc, values, *, resize=None):
    result = features.compile_design(doc)["design"]
    changes = {}
    for key, value in values.items():
        # The dot cannot occur in a persisted field ID. These are edit keys only.
        if isinstance(key, str) and key.startswith("driver."):
            name = key.removeprefix("driver.")
            if name not in indirect_inputs(result):
                reject("Unknown indirect input.", "未知间接驱动参数。")
            changes[name] = value
            continue
        if key not in result["fields"]:
            reject("Unknown dimension.", "未知尺寸。")
        field = result["fields"][key]
        if "driver" in field:
            name = field["driver"]
            if name in changes and changes[name] != value:
                reject("Conflicting edits to a shared dimension.", "共用尺寸的修改互相矛盾。")
            changes[name] = value
        elif isinstance(value, str) and value.partition(" ")[0] in ("=left", "=right", "=bottom", "=top"):
            side, _, distance = value[1:].partition(" ")
            axis = "x" if side in ("left", "right") else "y"
            owners = [f for f in result["features"] if f.get(axis) == key and "target" in f]
            if len(owners) != 1:
                raise features.Conflict("datum", key, side)
            owner = owners[0]
            if result["format"] not in (features.V5, features.V6, features.V7, features.V8, features.V9, features.V10, features.V11, features.V12, features.V13, features.V14, features.V15):
                result["format"] = features.V4
            result["fields"][key] = dict(layout=side, target=owner["target"], owner=owner["id"],
                                         offset=catalog.length_mm(distance, key))
        elif value in ("=center", "=symmetric"):
            if value == "=center" and result["format"] not in (features.V4, features.V5, features.V6, features.V7, features.V8, features.V9, features.V10, features.V11, features.V12, features.V13, features.V14, features.V15):
                result["format"] = features.V3
            result["fields"][key] = {"layout": value[1:]}
        else:
            result["fields"][key] = {"mm": catalog.length_mm(value, key), "source": "manual"}
    if changes:
        result["driver"] = graph.edit(result["driver"], changes)
    if resize is not None:
        index, columns, rows, pitches = resize
        items = result["features"]
        if (type(index) is not int or not 0 <= index < len(items) or items[index]["type"] != "array"
                or not all(type(n) is int and 1 <= n <= 6 for n in (columns, rows))
                or not 2 <= columns * rows <= 16):
            raise features.Conflict("count", "array")
        item = items[index]
        item.update(columns=columns, rows=rows, source="manual")
        fields = result["fields"]
        for count, prop in ((columns, "pitch_x"), (rows, "pitch_y")):
            if count == 1:
                item.pop(prop, None)
            elif prop not in item:
                # Reactivating a singleton axis creates a fresh local dimension.
                n = 1
                while f"{prop}_{n}" in fields:
                    n += 1
                name = f"{prop}_{n}"
                fields[name] = {"mm": catalog.length_mm(pitches.get(prop), prop), "source": "manual"}
                item[prop] = name
        prune(result)
    return features.compile_design(result)["design"]


def taper(doc, values):
    """Change the base sketch only. Existing cuts, datums and IDs stay attached."""
    result = features.compile_design(doc)["design"]
    item = result["features"][0]
    if item["type"] == "outline":
        reject("Keep the orthogonal sketch.", "请保留正交轮廓。")
    if len(values) != 4:
        reject("Enter four setbacks.", "请填写四个退距。")
    if item["type"] == "taper":
        return edit(result, {item[k]: v for k, v in zip(features.TRIMS, values)})
    result["format"] = features.V5
    item.update(type="taper", source="manual")
    for prop, value in zip(features.TRIMS, values):
        name = prop
        for suffix in range(len(result["fields"]) + 1):
            if name not in result["fields"]:
                break
            name = f"{prop}_{suffix}"
        item[prop] = name
        result["fields"][name] = dict(mm=catalog.length_mm(value, name), source="manual")
    return features.compile_design(result)["design"]


def set_outline(doc, points):
    if "stop" in doc:
        reject("A replacement loop cannot carry the stop. Edit individual edges instead.",
               "替换整圈无法继承定位边。请单独编辑边。")
    return sketch_revision(doc, points, None)


def independent_rows(doc):
    """Expose only literal, unshared dimensions on an existing base row."""
    from collections import Counter
    items = doc["features"]
    uses = Counter(f[k] for f in items for k in DIMENSIONS if k in f)
    return [item for item in items if item["type"] == "array" and item["rows"] == 1
            and item["target"] == items[1]["id"] and item["columns"] >= 2
            and all(uses[item[k]] == 1 and "mm" in doc["fields"][item[k]]
                    for k in ("x", "y", "pitch_x"))]


def _patch_row(result, row):
    key, x, y, pitch, count = row
    item = next((f for f in independent_rows(result) if f["id"] == key), None)
    if item is None:
        reject("Choose an independent single row on the base.", "请选择底板上的独立单排孔阵列。")
    if type(count) is not int or not 2 <= count <= 6:
        reject("Use 2–6 columns.", "请输入 2 至 6 列。")
    if item["columns"] != count:
        item.update(columns=count, source="manual")
    for prop, raw in (("x", x), ("y", y), ("pitch_x", pitch)):
        field = result["fields"][item[prop]]
        value = catalog.length_mm(raw, item[prop])
        if value != field["mm"]:
            field.update(mm=value, source="manual")


def sketch_revision(doc, points, binding, guide=None, row=None):
    """The sketch editor tracks the stop through explicit splice operations."""
    from .outline import analyze, direction, OutlineError
    if "sketch" in doc:
        reject("Edit the dimensions or undo to the original sketch.", "请编辑尺寸或撤销到原始草图。")
    result = features.compile_design(doc)["design"]
    item = result["features"][0]
    if item["type"] == "rectangle":
        dims = {item["length"], item["width"]}
        if (len(dims) < 2 or any("driver" in result["fields"][k] for k in dims)
                or any(f.get(k) in dims for f in result["features"][1:] for k in DIMENSIONS)):
            reject("Keep shared or driven dimensions. Start with independent sides.",
                   "长宽有共享或驱动关系，请使用独立尺寸。")
    elif item["type"] != "outline":
        reject("Start from a rectangle or orthogonal loop.", "请从矩形或正交轮廓开始。")
    if guide and not binding:
        reject("Assign A first.", "请先指定 A。")
    if binding:
        analyze(points)
    for role, label, link in (("stop", "A", binding), ("guide", "B", guide)):
        if link is None:
            if role in result:
                reject(f"{label} was lost. Select another edge or cancel.",
                       f"{label} 已失效。请重新选边或取消。")
            continue
        i, identity, original_direction = link
        if not 0 <= i < len(points)-1 or direction(*points[i:i+2]) != original_direction:
            raise OutlineError(f"{label} reversed or missing. Reassign or cancel.",
                               f"{label} 方向反转或缺失，请重新指定或取消。", i)
        result[role] = dict(id=identity, profile=item["id"], start=points[i][:], end=points[i+1][:])
    if row is not None:
        _patch_row(result, row)
    result["format"] = features.V8 if guide else features.V7 if binding else features.V6
    result["features"][0] = dict(id=item["id"], type="outline", source="manual", points=points)
    prune(result)
    return features.compile_design(result)["design"]


def current_stop(doc, role="stop"):
    from .outline import stop_index, direction
    if role in doc:
        item, stop = doc["features"][0], doc[role]
        return (stop_index(item["points"], stop, item["id"]), stop["id"],
                direction(stop["start"], stop["end"]))


def fresh_stop(points, i):
    from uuid import uuid4
    from .outline import direction
    return i, "stop:"+uuid4().hex, direction(points[i], points[(i+1) % len(points)])


def mark_guide(doc, ref):
    return mark_stop(doc, ref, "guide")


def mark_stop(doc, ref, role="stop"):
    from .outline import edge_table
    spec = features.compile_design(doc)
    if spec["design"]["format"] in (features.V6, features.V7, features.V8):
        for i, edge in enumerate(edge_table(spec)):
            if edge["ref"] == ref:
                pts = spec["design"]["features"][0]["points"]
                links = {key: current_stop(doc, key) for key in ("stop", "guide")}
                links[role] = fresh_stop(pts[:-1], i)
                return sketch_revision(doc, pts, links["stop"], links["guide"])
    reject("Select a current orthogonal edge ref.", "请重新选择当前正交草图的边引用。")


def fit_row(doc, request):
    if len(request) != 9 or request[-1] not in ("2", "3", "4", "5", "6"):
        reject("Use 2–6 columns.", "请输入 2 至 6 列。")
    return move_pair(doc, request[:4], row=(*request[4:-1], int(request[-1])))


def move_pair(doc, request, *, row=None):
    if (not isinstance(request, (tuple, list)) or len(request) != 4
            or not all(isinstance(request[i], str) for i in (0, 2))
            or "guide" not in doc or {request[0], request[2]} != {doc["stop"]["id"], doc["guide"]["id"]}):
        reject("Use both current A and B identities once each.", "请各使用一次当前 A、B 的标识。")
    return _move_edges(doc, (request[:2], request[2:]), row)


def move_edge(doc, request):
    return _move_edges(doc, (request,))


def _move_edges(doc, requests, row=None):
    """Resolve all refs against one unmodified revision before editing either endpoint."""
    from .outline import edge_table
    spec = features.compile_design(doc)
    if spec["design"]["format"] not in (features.V6, features.V7, features.V8):
        reject("Select an orthogonal sketch first.", "仅正交草图支持按边修改。")
    table = edge_table(spec)
    pts = spec["design"]["features"][0]["points"][:-1]
    for ref, value in requests:
        for i, edge in enumerate(table):
            if ref in (edge[k] for k in ("ref", "stop_ref", "guide_ref") if k in edge):
                axis = "XY".index(edge["axis"])
                pts[i][axis] = pts[(i+1) % len(pts)][axis] = catalog.length_mm(value)
                break
        else:
            reject("Stale or unknown edge. Run features plan again and select the current ref.",
                   "边引用失效或未知。请重新运行 features plan 并选择当前引用。")
    return sketch_revision(doc, pts+pts[:1], current_stop(doc), current_stop(doc, "guide"), row)


def save_sketch(source, out, values, transform=taper):
    from .jobs import Runner
    if out.suffix.lower() != ".json" or out.exists() or out.is_symlink():
        reject("Use a new JSON filename.", "请使用新的 JSON 文件名。")
    previous = History.unpack(read_limited(source, LIMIT))
    current = previous.change(transform(previous.current, values))
    data = current.pack()
    if History.unpack(data) != current:
        reject("Invalid history.", "历史校验失败。")
    with Runner() as runner:
        proof = features.receipt(current.current, runner.build(current.current))
    atomic_write(out, data)
    return {"revision": current.cursor + 1, "receipt": proof}


def center_hole(doc, target):
    design = features.compile_design(doc)["design"]
    hole = next((f for f in design["features"] if f["type"] == "hole" and f["id"] == target), None)
    if hole is None:
        reject("Select a single hole by ID.", "请指定单孔标识。")
    if any("driver" in design["fields"][hole[axis]] for axis in ("x", "y")):
        reject("Keep driver bindings. Center only independent coordinates.",
               "请保留驱动关系，仅独立坐标可居中。")
    return edit(design, {hole[axis]: "=center" for axis in ("x", "y")})


def move_pocket(doc, target, coordinates):
    """Translate one explicit rectangular profile and its dependent bore origins together."""
    if not coordinates or coordinates.keys() - {"x", "y"}:
        reject("Specify X or Y for translation.", "平移时请指定 X 或 Y。")
    return fit_pocket(doc, target, coordinates)


def edge_choices(items, solved, target):
    """Axes free to follow either side for this edit. Derived axes keep their solver."""
    for item in items:
        if item.get("target") != target:
            continue
        for axis in ("x", "y"):
            pitch = item.get("pitch_" + axis)
            if "layout" in solved[item[axis]]:
                continue
            if pitch and solved[pitch].get("layout") == "symmetric":
                continue
            yield item["id"], axis


def fit_pocket(doc, target, dimensions, *, far_edges=frozenset()):
    """Apply a new rectangle and its dependent coordinates in one solved revision."""
    spec = features.compile_design(doc)
    items = spec["design"]["features"]
    pocket = next((f for f in items if f["type"] == "pocket" and f["id"] == target), None)
    if not pocket:
        reject("Select a pocket by ID.", "请指定凹腔标识。")
    profile = next(f for f in items if f["id"] == pocket["profile"])
    if "x" not in profile or not dimensions or dimensions.keys() - {"x", "y", "length", "width"}:
        reject("Specify the position or size of an explicit pocket sketch.",
               "请指定带 X、Y 的凹腔草图位置或长宽。")
    children = [f for f in items if f.get("target") == target]
    updates = {}

    def change(item, prop, value):
        name = item[prop]
        uses = sum(f.get(k) == name for f in items for k in DIMENSIONS)
        if uses != 1 or "driver" in spec["solved"][name]:
            location = f"{target} / {item['id']}.{prop} ({name})"
            reject(location + " · Use an independent local dimension.",
                   location + " · 联动修改需要独立的局部尺寸。")
        updates[name] = value

    if not isinstance(far_edges, (set, frozenset)) or far_edges.difference(
            edge_choices(items, spec["solved"], target)):
        reject("Choose free axes on this pocket only.", "仅可选择此凹腔上的自由轴。")
    deltas = {}
    for prop, value in dimensions.items():
        key = profile[prop]
        destination = catalog.length_mm(value, key)
        deltas[prop] = destination - spec["solved"][key]["mm"]
        if deltas[prop]:
            change(profile, prop, destination)
    # Compute each origin once. Opposing changes of position and span can
    # leave the far edge fixed, even when the near edge moves.
    for item in children:
        for axis, span in (("x", "length"), ("y", "width")):
            field = spec["solved"][item[axis]]
            delta = deltas.get(axis, 0)
            if (item["id"], axis) in far_edges:
                delta += deltas.get(span, 0)
            if delta and "layout" not in field:
                change(item, axis, field["mm"] + delta)
    # Resolve center and pitch bindings against the final rectangle only.
    return edit(spec["design"], updates)


def suggested_cut(doc, target, array):
    """Start inside the selected region in absolute sketch coordinates."""
    for op in features.compile_design(doc)["plan"]["ops"]:
        if op["id"] == target and op["shape"] in ("box", "taper", "outline"):
            x, y, _ = op["origin"]
            w, h, _ = op["size"]
            if array:
                return dict(x=x+w/4, y=y+h/4, diameter=6, pitch_x=w/2, pitch_y=h/2)
            return dict(x=x+w/2, y=y+h/2, diameter=4)
    reject("Choose a base or pocket.", "请选择基体或凹腔。")


def _transfer(before, result, source, destination, region=None):
    """Transfer complete bore groups. Freeze only bindings relative to the old host."""
    ref = before["reference"]
    groups = {}
    for tag, bore in ref["bores"].items():
        if bore["target"] == source:
            groups.setdefault(ref["owners"][tag], []).append(bore)
    moved = set()
    for item in result["features"]:
        key = item["id"]
        if item["type"] not in ("hole", "array") or key not in groups:
            continue
        if region is not None:
            bores = groups[key]
            inside = sum(region.fits_bore(*b["center"][:2], b["radius"]) for b in bores)
            if not inside:
                continue  # The compiler still checks for boundary and wall intersections.
            if inside != len(bores):
                reject(f"{key} · Only {inside}/{len(bores)} bores fit. Keep the entire array together.",
                       f"{key} · 仅 {inside}/{len(bores)} 个孔满足边距。请完整包含或避开整个阵列。")
        item.update(target=destination, source="manual")
        moved.add(key)
        for prop in ("x", "y", "pitch_x", "pitch_y"):
            if prop in item:
                field = item[prop]
                if "layout" in result["fields"][field]:
                    result["fields"][field] = {"mm": before["solved"][field]["mm"], "source": "manual"}

    prune(result)
    after = features.compile_design(result)
    if not moved:
        reject("No complete hole group to transfer.", "没有可转移的完整孔组。")
    # Preserve bore identity, axis and radius. Only the material depth may change.
    bores = after["reference"]["bores"]
    if bores.keys() != ref["bores"].keys():
        reject("Bore identity changed.", "孔标识发生变化。")
    for tag, old in ref["bores"].items():
        new = bores[tag]
        owner = ref["owners"][tag]
        changed = owner in moved
        if (after["reference"]["owners"][tag] != owner or new["radius"] != old["radius"]
                or new["center"][:2] != old["center"][:2]
                or new["target"] != (destination if changed else old["target"])
                or (not changed and new != old)):
            reject(f"{tag} · Could not preserve the hole.", f"{tag} · 无法保留原孔位。")
    return after["design"]


def release_pocket(doc, target):
    """Remove a pocket and its sketch but retain its holes through the plate."""
    before = features.compile_design(doc)
    result = before["design"]
    items = result["features"]
    pocket = next((f for f in items if f["id"] == target and f["type"] == "pocket"), None)
    if pocket is None:
        reject("Select a pocket by ID.", "请指定凹腔标识。")
    base = next(f["id"] for f in items if f["type"] == "extrude")
    result["features"] = [f for f in items if f["id"] not in (target, pocket["profile"])]
    return _transfer(before, result, target, base)


def append(doc, kind, target, values, columns=2, rows=2, *, adopt=False):
    before = features.compile_design(doc)
    result = before["design"]
    if adopt and kind != "pocket":
        reject("Only a pocket can receive holes.", "仅凹腔可接收孔组。")
    items, fields = result["features"], result["fields"]
    if kind not in ("pocket", "hole", "array"):
        reject("Unsupported feature.", "暂不支持此特征。")
    ids = {item["id"] for item in items}
    n = 1
    while any(name in ids for name in (f"cut{n}", f"sketch{n}")) or any(
            key.startswith(f"cut{n}_") for key in fields):
        n += 1
    tag = f"cut{n}"

    def dimension(prop):
        if prop not in values:
            reject("Missing dimension.", "缺少尺寸。")
        name = tag + "_" + prop
        fields[name] = {"mm": catalog.length_mm(values[prop], prop), "source": "manual"}
        return name

    op = dict(id=tag, type=kind, source="manual")
    if kind == "pocket":
        index = next((i for i, f in enumerate(items) if f["type"] in ("hole", "array")), len(items))
        sketch = dict(id=f"sketch{n}", type="rectangle", source="manual",
                      **{key: dimension(key) for key in ("x", "y", "length", "width")})
        op.update(profile=sketch["id"], depth=dimension("depth"))
        items[index:index] = [sketch, op]
        if adopt:
            # Validate the new cavity without first testing the old through depths.
            body = {**result, "features": items[:index+2]}
            prune(body)
            operations = features.compile_design(body)["plan"]["ops"]
            # Derived ports and routing cuts follow the pocket in the native plan.
            base = operations[0]
            cut = next(op for op in operations if op["id"] == tag and op["shape"] == "box")
            x, y, floor = cut["origin"]
            region = features.Region(x, y, *cut["size"][:2], floor)
            return _transfer(before, result, base["id"], tag, region), tag
    else:
        op.update(target=target, x=dimension("x"), y=dimension("y"), diameter=dimension("diameter"))
        if kind == "array":
            op.update(columns=columns, rows=rows)
            if columns > 1:
                op["pitch_x"] = dimension("pitch_x")
            if rows > 1:
                op["pitch_y"] = dimension("pitch_y")
        items.append(op)
    return features.compile_design(result)["design"], tag


def remove(doc, index):
    result = features.compile_design(doc)["design"]
    items = result["features"]
    item = items[index]
    if item["type"] not in ("pocket", "hole", "array"):
        reject("Keep the base and its profiles. Remove the cut instead.", "请保留基体和草图，可移除对应切除特征。")
    children = [f["id"] for f in items if f.get("target") == item["id"]]
    if children:
        names = ", ".join(children)
        reject(f"Dependent cuts · {names}. Remove them first or keep holes on the plate.",
               f"依赖特征 · {names}。请先移除它们，或选择保留孔位。")
    del items[index]
    if item["type"] == "pocket":
        del items[index - 1]
    prune(result)
    return features.compile_design(result)["design"]


def prune(result):
    used = {f[k] for f in result["features"] for k in DIMENSIONS if k in f}
    result["fields"] = {k: v for k, v in result["fields"].items() if k in used}
    if not any("driver" in v for v in result["fields"].values()):
        result.pop("driver", None)


@dataclass(frozen=True)
class History:
    revisions: tuple[bytes, ...]
    cursor: int

    @classmethod
    def first(cls, doc):
        return cls((features.dumps(doc),), 0)

    @property
    def current(self):
        return features.loads(self.revisions[self.cursor])

    def move(self, offset):
        index = self.cursor + offset
        if not 0 <= index < len(self.revisions):
            raise IndexError(index)
        return History(self.revisions, index)

    def change(self, doc):
        data = features.dumps(doc)
        if data == self.revisions[self.cursor]:
            return self
        revisions = (self.revisions[:self.cursor+1] + (data,))[-COUNT:]
        return History(revisions, len(revisions)-1)

    def rc2_copy(self):
        return self._snapshot(keep_pitch=False)

    def rc3_copy(self):
        return self._snapshot(keep_pitch=True)

    def _snapshot(self, *, keep_pitch):
        """Freeze unsupported bindings only. Check the complete plan and topology."""
        spec = features.compile_design(self.current)
        if self.current["format"] in (features.V5, features.V6, features.V7, features.V8, features.V9, features.V10, features.V11, features.V12, features.V13, features.V14, features.V15):
            reject("Older formats cannot represent this outline. Keep JSON and export STEP or STL.",
                   "旧格式无法表达此轮廓。请保留完整 JSON 并导出 STEP 或 STL。")
        snapshot = self.current
        snapshot["format"] = features.FORMAT
        for key, field in snapshot["fields"].items():
            if keep_pitch and field.get("layout") == "symmetric":
                snapshot["format"] = features.V2
            elif "layout" in field:
                snapshot["fields"][key] = {"mm": spec["solved"][key]["mm"], "source": "manual"}
        data = features.dumps(snapshot)
        frozen = features.compile_design(features.loads(data))
        if (frozen["design"]["format"] != snapshot["format"] or frozen["plan"] != spec["plan"]
                or frozen["reference"] != spec["reference"]):
            reject("Cannot preserve the geometry.", "无法保留几何，已取消导出。")
        return data

    def pack(self):
        rows = [decode(raw) for raw in self.revisions]
        version = history_format(rows)
        data = {"format": version, "cursor": self.cursor, "revisions": rows}
        return encode({**data, "sha256": sha(encode(data))})

    @classmethod
    def unpack(cls, data):
        obj = decode(data, LIMIT)
        if isinstance(obj.get("format"), str) and obj["format"].startswith("forge.features/"):
            return cls.first(features.loads(data))
        if obj.get("format") not in VERSIONS:
            reject("Unsupported history version. Export a copy from its original editor.",
                   "不支持该历史版本，请使用原编辑器导出兼容副本。")
        digest = obj.pop("sha256", None)
        rows, index = obj.get("revisions"), obj.get("cursor")
        if (obj.keys() != {"format", "cursor", "revisions"}
                or type(rows) is not list or not 1 <= len(rows) <= COUNT
                or type(index) is not int or not 0 <= index < len(rows)
                or sha(encode(obj)) != digest):
            reject("Invalid feature history or checksum.", "特征历史或校验值无效。")
        if obj["format"] != history_format(rows):
            reject("History and revision versions disagree.", "历史与修订版本不符。")
        return cls(tuple(features.dumps(row) for row in rows), index)


class Checkpoints:
    """Only called with the workbench session lock. Never persist a preview."""

    def __init__(self, root):
        prefix = f"features.v15.{__version__}"
        self.latest = root / f"{prefix}.current.json"
        self.previous = root / f"{prefix}.previous.json"

    def read(self):
        damaged = False
        for path in (self.latest, self.previous):
            try:
                if path.is_symlink():
                    raise ValueError()
                if not path.exists():
                    continue
                return History.unpack(read_limited(path, LIMIT)), damaged
            except (OSError, ValueError):
                damaged = True
        return None, damaged

    def update(self, current):
        # A newer installation may own either slot. Never rotate over it.
        for path in (self.latest, self.previous):
            if path.is_symlink():
                raise ValueError("Unsafe checkpoint")
            if path.exists():
                raw = read_limited(path, LIMIT)
                try:
                    obj = decode(raw, LIMIT)
                except ValueError:
                    continue  # Existing damaged-slot fallback policy.
                if obj.get("format") not in VERSIONS:
                    reject("Unrecognized checkpoint. Save to a new file.",
                           "无法识别恢复版本，请另存新文件。")
                rows = obj.get("revisions")
                if isinstance(rows, list) and any(isinstance(row, dict)
                        and row.get("format") not in features.VERSIONS for row in rows):
                    reject("Unsupported checkpoint revision. Save to a new file.",
                           "不支持该恢复修订版本，请另存新文件。")
        data = current.pack()
        if History.unpack(data) != current:
            reject("History validation failed.", "历史校验失败。")
        previous, damaged = self.read()
        if not damaged and previous is not None:
            if previous == current:
                return
            atomic_write(self.previous, previous.pack(), replace=True)
        atomic_write(self.latest, data, replace=True)

    def clear(self):
        for path in (self.latest, self.previous):
            path.unlink(missing_ok=True)
