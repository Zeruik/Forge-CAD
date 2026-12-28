"""Transactions for the feature editor. History contains data, never meshes."""
from dataclasses import dataclass
from . import catalog, features, graph
from .projects import atomic_write, decode, encode, read_limited, sha

LIMIT = 320 * 1024
COUNT = 32
FORMAT = "forge.feature-history/1"
V2 = "forge.feature-history/2"
V3 = "forge.feature-history/3"
VERSIONS = (FORMAT, V2, V3)
DIMENSIONS = ("length", "width", "height", "inset", "floor", "depth", "x", "y",
              "diameter", "pitch_x", "pitch_y")


def reject(en, zh):
    raise catalog.DesignError(en, zh)


def history_format(rows):
    versions = [row.get("format") for row in rows if isinstance(row, dict)]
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


def edit(doc, values, *, resize=None):
    result = features.compile_design(doc)["design"]
    changes = {}
    for key, value in values.items():
        if key not in result["fields"]:
            reject("Unknown dimension.", "未知尺寸。")
        field = result["fields"][key]
        if "driver" in field:
            name = field["driver"]
            if name in changes and changes[name] != value:
                reject("Conflicting edits to a shared dimension.", "共用尺寸的修改互相矛盾。")
            changes[name] = value
        elif value in ("=center", "=symmetric"):
            if value == "=center":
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
    spec = features.compile_design(doc)
    items = spec["design"]["features"]
    pocket = next((f for f in items if f["type"] == "pocket" and f["id"] == target), None)
    if not pocket:
        reject("Select a pocket by ID.", "请指定凹腔标识。")
    profile = next(f for f in items if f["id"] == pocket["profile"])
    if "x" not in profile or not coordinates or coordinates.keys() - {"x", "y"}:
        reject("Move only X or Y on an explicit pocket sketch.", "仅可平移有明确 X、Y 的凹腔草图。")
    children = [f for f in items if f.get("target") == target]
    updates = {}
    for axis, value in coordinates.items():
        key = profile[axis]
        destination = catalog.length_mm(value, key)
        delta = destination - spec["solved"][key]["mm"]
        if not delta:
            continue
        for item in [profile, *children]:
            name = item[axis]
            if spec["solved"][name].get("layout") == "center":
                continue  # Solved from the translated pocket. Never replace with a number.
            uses = sum(f.get(k) == name for f in items for k in DIMENSIONS)
            if uses != 1 or "driver" in spec["solved"][name]:
                location = f"{target} / {item['id']}.{axis} ({name})"
                reject(location + " · Move requires an independent local dimension.",
                       location + " · 平移需要独立的局部尺寸。")
            updates[name] = (destination if item is profile else
                             spec["solved"][name]["mm"] + delta)
    # Do not validate an intermediate pose with the holes still at their old positions.
    return edit(spec["design"], updates)


def suggested_cut(doc, target, array):
    """Start inside the selected region in absolute sketch coordinates."""
    for op in features.compile_design(doc)["plan"]["ops"]:
        if op["id"] == target and op["shape"] == "box":
            x, y, _ = op["origin"]
            w, h, _ = op["size"]
            if array:
                return dict(x=x+w/4, y=y+h/4, diameter=6, pitch_x=w/2, pitch_y=h/2)
            return dict(x=x+w/2, y=y+h/2, diameter=4)
    reject("Choose a base or pocket.", "请选择基体或凹腔。")


def append(doc, kind, target, values, columns=2, rows=2):
    result = features.compile_design(doc)["design"]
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
    if any(f.get("target") == item["id"] for f in items):
        reject("Remove dependent holes first.", "请先移除依赖此凹腔的孔。")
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
        self.latest = root / "features.v3.current.json"
        self.previous = root / "features.v3.previous.json"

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
