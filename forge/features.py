"""F14 prototype: compile a bounded, data-only feature sequence for the existing kernel.

No code, paths, raw tool calls, files or expression evaluation in the feature language.
A trusted host separately loads the F12 graph adapter and executes the approved result.
"""

from __future__ import annotations

import math
import re
from typing import NamedTuple

from forge import catalog, __version__
from forge.projects import DESIGN_LIMIT, decode, encode, sha


FORMAT = "forge.features/1"
V2 = "forge.features/2"
V3 = "forge.features/3"
V4 = "forge.features/4"
V5 = "forge.features/5"
V6 = "forge.features/6"
V7 = "forge.features/7"
V8 = "forge.features/8"
V9 = "forge.features/9"
V10 = "forge.features/10"
V11 = "forge.features/11"
V12 = "forge.features/12"
V13 = "forge.features/13"
V14 = "forge.features/14"
V15 = "forge.features/15"
V16 = "forge.features/16"
VERSIONS = (FORMAT, V2, V3, V4, V5, V6, V7, V8, V9, V10, V11, V12, V13, V14, V15, V16)
TRIMS = ("lower_x", "lower_y", "upper_x", "upper_y")
WEB = 1.0  # Geometric clearance, not a load or manufacturing rating.
_EPS = 1e-9
_LOCAL = ("manual", "rules", "import")
SIDES = ("left", "right", "bottom", "top")
_FAULTS = {
    "trim_ref": ("Use a separate local dimension for each setback.",
                 "各退距必须使用独立的局部尺寸字段。"),
    "trim": ("Keep each setback and each remaining straight edge at least 1 mm.",
             "每个退距及剩余直边都必须至少为 1 mm。"),
    "slope": ("Too close to the sloping edge. Reduce the setbacks or move the feature inward.",
              "斜边余量不足。请减小退距或将特征向内移动。"),
    "datum": ("Check wall, host ID and hole group. Use one dedicated X or Y field.",
              "请核对边、宿主和孔组标识。每个轴必须使用独立坐标。"),
    "edge_pitch": ("A last-hole offset needs an independent pitch. Freeze equal margins first.",
                   "末孔边距需要独立孔距，请先冻结等边距。"),
    "schema": ("Expected a feature document in mm (v1–5).", "需要完整的毫米特征文档（版本 1 至 5）。"),
    "version": ("Unsupported feature version. Open with the originating version and export a compatible copy.",
                "不支持该特征版本。请用原版本打开并导出兼容副本。"),
    "limit": ("Feature document or count exceeds its limit.", "文档大小或特征数量超限。"),
    "id": ("Use unique short identifiers without double underscores.", "使用唯一短标识，不能含连续下划线。"),
    "source": ("Invalid source or driver binding.", "来源或驱动字段绑定无效。"),
    "length": ("Use finite, solved numeric lengths in mm.", "只接受已求解的有限毫米数值。"),
    "ref": ("Unknown or missing static field reference.", "固定字段引用不存在或缺失。"),
    "unused": ("Unused length or driver.", "存在未使用的尺寸或驱动图。"),
    "unsupported": ("Unsupported feature or feature arguments.", "特征类型或参数不受支持。"),
    "order": ("Check sketch consumption, feature order and target.", "检查草图消耗、特征顺序和宿主引用。"),
    "bounds": ("Rectangle or depth is outside the allowed range.", "矩形或深度超出允许范围。"),
    "wall": ("Leave at least 1 mm of floor and perimeter wall.", "底厚和外围壁厚至少 1 mm。"),
    "pocket": ("Separate rectangular pockets by at least 1 mm.", "凹腔间至少留 1 mm。"),
    "count": ("Use 1–6 rows and columns, 2–16 holes per array, 16 holes in total.", "每轴 1 至 6 个，阵列 2 至 16 孔，整件最多 16 孔。"),
    "layout": ("Equal margins require a dedicated pitch and a first hole before the midpoint.",
               "等边距约束需要独立孔距，且首孔中心须在该轴中点之前。"),
    "center": ("Centering requires a dedicated X or Y coordinate on a single hole in v3.",
               "居中约束需要版本 3 单孔的独立 X 或 Y 坐标。"),
    "pitch": ("Pitch must exceed diameter by at least 1 mm.", "孔距须比孔径至少大 1 mm。"),
    "edge": ("Keep the bore at least 1 mm inside its target.", "孔边距宿主边界至少 1 mm。"),
    "cross": ("The bore crosses or approaches a cavity wall.", "孔越过或过于靠近腔壁。"),
    "collision": ("Leave at least 1 mm between bore edges.", "孔边之间至少留 1 mm。"),
    "stale": ("Rebuild the current feature revision.", "请重建当前特征版本。"),
    "mismatch": ("Geometry or file checks disagree with the plan.", "几何或文件检查与特征计划不符。"),
}


class Conflict(catalog.DesignError):
    def __init__(self, code, field, *ids, pitch=None):
        self.pitch = pitch
        self.code, self.conflicts = code, ids
        en, zh = _FAULTS[code]
        if pitch:
            axis, value, low, high = pitch
            if high + _EPS < low:
                en = f"{axis} pitch cannot fit. Reduce count or diameter, or adjust the row position."
                zh = f"{axis} 方向无可用孔距。请减少孔数、减小孔径或调整阵列位置。"
            else:
                limits = f"{low:.12g}–{high:.12g} mm"
                en = f"{axis} pitch {value:.12g} mm · spacing and edge limits {limits}."
                zh = f"{axis} 孔距 {value:.12g} mm · 按孔间距和边界限制为 {limits}。"
        location = field + (" [" + ", ".join(ids) + "]" if ids else "")
        super().__init__(f"{location} · {en}", f"{location} · {zh}", field)


def _check(ok, code, field, *ids):
    if not ok:
        raise Conflict(code, field, *ids)


def _identifier(key):
    return type(key) is str and re.fullmatch("[a-z][a-z0-9_]{0,23}", key) and "__" not in key


def _fields(doc):
    raw = doc["fields"]
    _check(type(raw) is dict and 1 <= len(raw) <= 48, "limit", "fields")
    driver = None
    if "driver" in doc:
        from . import graph
        driver = graph.validate(doc["driver"])
    local, solved = {}, {}
    has_binding = False
    for field, value in raw.items():
        _check(_identifier(field), "id", "fields")
        path = "fields." + field
        _check(type(value) is dict, "length", path)
        if value in ({"layout": "symmetric"}, {"layout": "center"}):
            if value["layout"] == "center":
                _check(doc["format"] in (V3, V4, V5, V6, V7, V8), "center", path)
            local[field] = value.copy()
            solved[field] = {**value, "source": "constraint"}
        elif value.keys() == {"layout", "offset", "owner", "target"}:
            n = value["offset"]
            _check(doc["format"] in (V4, V5, V6, V7, V8) and value["layout"] in SIDES
                   and _identifier(value["owner"]) and _identifier(value["target"])
                   and type(n) in (int, float) and 0 < n <= 600, "datum", path)
            local[field] = {**value, "offset": float(n)}
            solved[field] = {**local[field], "source": "constraint"}
        elif value.keys() == {"driver"}:
            key = value["driver"]
            _check(driver and _identifier(key) and key in driver["params"], "source", path)
            solved[field] = {"mm": driver["params"][key], "source": driver["sources"][key],
                             "driver": key}
            local[field] = {"driver": key}
            has_binding = True
        else:
            _check(value.keys() == {"mm", "source"} and value["source"] in _LOCAL, "source", path)
            n = value["mm"]
            _check(type(n) in (int, float) and 0 <= n <= 600, "length", path)
            local[field] = {"mm": float(n), "source": value["source"]}
            solved[field] = local[field].copy()
    _check(driver is None or has_binding, "unused", "driver")
    return local, solved, driver


class Region(NamedTuple):
    x: float
    y: float
    length: float
    width: float
    height: float  # Z level where a through-hole enters the material.

    def margin(self, x, y):
        return min(x - self.x, y - self.y, self.x + self.length - x, self.y + self.width - y)

    def fits_bore(self, x, y, radius):
        return self.margin(x, y) - radius >= WEB - _EPS

    def distance(self, x, y, length=0.0, width=0.0):
        dx = max(self.x - x - length, x - self.x - self.length, 0)
        dy = max(self.y - y - width, y - self.y - self.width, 0)
        return math.hypot(dx, dy)


def slope_margins(length, width, trims, x, y):
    """Signed perpendicular distances to the two half planes, positive inside."""
    a, b, c, d = trims
    return (("lower", ((length-x)*b + y*a - a*b) / math.hypot(a, b)),
            ("upper", ((length-x)*d + (width-y)*c - c*d) / math.hypot(c, d)))


def _plan(features, solved):
    from . import outline
    loop = None
    trims = None
    dedicated = set()

    def check_slopes(x, y, radius, path, tag):
        if trims is None:
            return
        for side, distance in slope_margins(stock.length, stock.width, trims, x, y):
            if distance - radius < WEB - _EPS:
                gap = f"{distance-radius:.8g} mm < {WEB:g} mm"
                raise Conflict("slope", path, tag, side + "_x", side + "_y", gap)

    ids, used = set(), set()
    operations, checks, terms = [], [], []
    pockets, bores, owners = {}, {}, {}
    body = stock = sketch = None
    area = 0.0

    for index, f in enumerate(features):
        path = f"features[{index}]"
        _check(type(f) is dict and len(f) <= 11, "schema", path)
        key, op = f.get("id"), f.get("type")
        _check(_identifier(key) and key not in ids, "id", path + ".id")
        ids.add(key)
        _check(f.get("source") in _LOCAL, "source", path + ".source", key)
        fields = f.keys() - {"id", "type", "source"}

        def read(prop, axis=None, *, midpoint=None):
            ref = f.get(prop)
            _check(_identifier(ref) and ref in solved, "ref", path + "." + prop, key)
            value = solved[ref]
            _check(ref not in dedicated, "trim_ref", path + "." + prop, key)
            if prop in TRIMS:
                _check(ref not in used and "driver" not in value and "layout" not in value,
                       "trim_ref", path + "." + prop, key)
                dedicated.add(ref)
            if value.get("layout") == "center":
                _check(ref not in used and midpoint is not None, "center", path + "." + prop, key)
                value.update(mm=midpoint, target=f["target"], axis=prop)
            elif value.get("layout") in SIDES:
                side = value["layout"]
                horizontal = side in ("left", "right")
                _check(op in ("hole", "array") and prop == ("x" if horizontal else "y")
                       and ref not in used and value["owner"] == key and value["target"] == target,
                       "datum", path + "." + prop, key, side)
                start, span, count = ((host.x, host.length, cols) if horizontal
                                      else (host.y, host.width, rows))
                position = start + value["offset"]
                if side in ("right", "top"):
                    position = start + span - value["offset"]
                    if count > 1:
                        pitch = f["pitch_" + prop]
                        _check(_identifier(pitch) and pitch in solved, "ref", path, key)
                        _check("layout" not in solved[pitch], "edge_pitch", path, key, side)
                        position -= (count - 1) * solved[pitch]["mm"]
                value.update(mm=position, axis=prop)
            elif "layout" in value:
                _check(ref not in used and axis is not None, "layout", path, key)
                start, span, first, count = axis
                distance = span - 2 * (first - start)
                _check(distance > 0, "layout", path + "." + prop, key)
                value["mm"] = distance / (count - 1)
            used.add(ref)
            return value["mm"]

        def exact(*props):
            _check(fields == set(props), "unsupported", path, key)

        def emit(operation):
            operations.append(operation)
            owners[operation["id"]] = key

        if op == "outline":
            _check(index == 0, "order", path, key)
            exact("points")
            length, width, face_area, xy, perimeter = outline.analyze(f["points"])
            loop = [list(map(float, p)) for p in f["points"]]
            sketch = (key, 0.0, 0.0, length, width)
        elif op == "taper":
            _check(index == 0, "order", path, key)
            exact("length", "width", *TRIMS)
            length, width = read("length"), read("width")
            trims = [read(k) for k in TRIMS]
            a, b, c, d = trims
            for prop, value in zip(TRIMS, trims):
                _check(value >= WEB, "trim", path + "." + prop, key)
            _check(length - max(a, c) >= WEB, "trim", path + ".length", key, "lower_x", "upper_x")
            _check(width - b - d >= WEB, "trim", path + ".width", key, "lower_y", "upper_y")
            sketch = (key, 0.0, 0.0, length, width)
        elif op == "rectangle":
            _check(not sketch and not bores, "order", path, key)
            if not stock:
                exact("length", "width")
                sketch = (key, 0.0, 0.0, read("length"), read("width"))
            elif fields == {"inset"}:
                t = read("inset")
                sketch = (key, t, t, stock.length - 2*t, stock.width - 2*t)
            else:
                exact("x", "y", "length", "width")
                sketch = (key, read("x"), read("y"), read("length"), read("width"))
            _check(min(sketch[3:]) >= WEB, "bounds", path, key)

        elif op in ("extrude", "pocket"):
            _check(sketch and f.get("profile") == sketch[0] and (op == "extrude") == (not stock),
                   "order", path + ".profile", key)
            _, x, y, length, width = sketch
            sketch = None
            if op == "extrude":
                exact("profile", "height")
                height = read("height")
                _check(min(length, width) >= 8 and 1 <= height <= 120, "bounds", path, key)
                body = key
                stock = Region(x, y, length, width, height)
                terms.append((length * width * height, (length/2, width/2, height/2)))
                area = 2 * (length * width + (length + width) * height)
                base = catalog._box(key, "Extrusion", "拉伸", (0, 0, 0), (length, width, height))
                if loop:
                    base.update(shape="outline", points=loop)
                    terms[-1] = (face_area*height, (*xy, height/2))
                    area = 2*face_area + perimeter*height
                    checks.append({"en": "Simple orthogonal extrusion", "zh": "正交闭合轮廓拉伸"})
                elif trims:
                    base.update(shape="taper", setbacks=trims)
                    a, b, c, d = trims
                    for dx, dy, cy in ((a, b, b/3), (c, d, width-d/3)):
                        terms.append((-dx*dy*height/2, (length-dx/3, cy, height/2)))
                        area += height*(math.hypot(dx, dy)-dx-dy) - dx*dy
                    checks.append({"en": "Six-sided extrusion", "zh": "双斜边六边形拉伸"})
                else:
                    checks.append({"en": "One rectangular extrusion", "zh": "单一矩形拉伸"})
                emit(base)
                continue
            _check(len(pockets) < 3, "limit", path, key)
            dim = "depth" if "depth" in fields else "floor"
            exact("profile", dim)
            floor = stock.height - read(dim) if dim == "depth" else read(dim)
            depth = stock.height - floor
            wall = min(stock.margin(x, y), stock.margin(x + length, y + width))
            _check(min(wall, floor, depth) >= WEB - _EPS, "wall", path, key, body)
            if loop:
                wall = min(wall, outline.require_room(loop, key, x, y, length=length, width=width))
            check_slopes(x+length, y, 0, path, key)
            check_slopes(x+length, y+width, 0, path, key)
            for other, region in pockets.items():
                _check(region.distance(x, y, length, width) >= WEB - _EPS, "pocket", path, key, other)
            pockets[key] = Region(x, y, length, width, floor)
            terms.append((-length * width * depth, (x + length/2, y + width/2, floor + depth/2)))
            area += 2 * (length + width) * depth
            emit(catalog._box(key, "Top pocket", "顶面凹腔", (x, y, floor),
                              (length, width, depth + 1), "cut"))
            checks.append({"en": f"{key} · wall {wall:g}, floor {floor:g} mm",
                           "zh": f"{key} · 壁厚 {wall:g}，底厚 {floor:g} mm"})

        elif op in ("hole", "array"):
            target = f.get("target")
            _check(stock and not sketch and _identifier(target)
                   and (target == body or target in pockets), "order", path + ".target", key)
            host = stock if target == body else pockets[target]
            args = ["target", "x", "y", "diameter"]
            rows = cols = 1
            if op == "array":
                rows, cols = f.get("rows"), f.get("columns")
                _check(all(type(n) is int and 1 <= n <= 6 for n in (rows, cols))
                       and rows * cols >= 2, "count", path, key)
                args.extend(["rows", "columns"])
                if cols > 1:
                    args.append("pitch_x")
                if rows > 1:
                    args.append("pitch_y")
            exact(*args)
            _check(len(bores) + rows * cols <= 16, "count", path, key)
            # Resolve from the validated host region, never from a transient face index.
            x0 = read("x", midpoint=host.x + host.length / 2 if op == "hole" else None)
            y0 = read("y", midpoint=host.y + host.width / 2 if op == "hole" else None)
            d = read("diameter")
            _check(1 <= d <= 40, "bounds", path + ".diameter", key)
            dx = read("pitch_x", (host.x, host.length, x0, cols)) if cols > 1 else 0
            dy = read("pitch_y", (host.y, host.width, y0, rows)) if rows > 1 else 0
            # A right/top constraint anchors the LAST bore, not the first.
            # These pitch bounds hold that anchor, host, diameter and counts fixed.
            # Other cuts and any coupled field changes still need a full check.
            sx, sy = solved[f["x"]], solved[f["y"]]
            right, top = sx.get("layout") == "right", sy.get("layout") == "top"
            ax = host.x + host.length - sx["offset"] if right else x0
            ay = host.y + host.width - sy["offset"] if top else y0
            limits = {}
            for axis, count, pitch, room in (
                    ("x", cols, dx, ax - host.x if right else host.x + host.length - ax),
                    ("y", rows, dy, ay - host.y if top else host.y + host.width - ay)):
                if count == 1:
                    continue
                maximum = (room - d/2 - WEB) / (count - 1)
                if host.fits_bore(ax, ay, d/2):
                    limits[axis] = (axis.upper(), pitch, d + WEB, maximum)
                if pitch - d < WEB - _EPS:
                    raise Conflict("pitch", path + ".pitch_" + axis, key, pitch=limits.get(axis))
            for row in range(rows):
                for col in range(cols):
                    tag = key if op == "hole" else f"{key}__r{row+1}c{col+1}"
                    x, y, radius = x0 + col*dx, y0 + row*dy, d/2
                    if not host.fits_bore(x, y, radius):
                        x_margin = min(x - host.x, host.x + host.length - x)
                        axis = "x" if x_margin - radius < WEB - _EPS else "y"
                        raise Conflict("edge", path, tag, target, pitch=limits.get(axis))
                    if target == body:
                        if loop:
                            outline.require_room(loop, tag, x, y, radius)
                        check_slopes(x, y, radius, path, tag)
                        for other, region in pockets.items():
                            _check(region.distance(x, y) - radius >= WEB - _EPS,
                                   "cross", path, tag, other)
                    for other, bore in bores.items():
                        gap = math.dist((x, y), bore["center"][:2]) - radius - bore["radius"]
                        _check(gap >= WEB - _EPS, "collision", path, tag, other)
                    h = host.height
                    center = [x, y, h/2]
                    bores[tag] = {"center": center, "radius": radius, "depth": h, "target": target}
                    terms.append((-math.pi * radius**2 * h, center))
                    area += math.tau * radius * (h - radius)
                    emit(catalog._round(tag, f"Through bore · {tag}", f"通孔 · {tag}",
                                        (x, y, -1), d, h + 2))
            checks.append({"en": f"{key} · {rows*cols} bore(s), web ≥ 1 mm",
                           "zh": f"{key} · {rows*cols} 孔，最小余量 ≥ 1 mm"})
        else:
            raise Conflict("unsupported", path + ".type", key)

    _check(stock and not sketch, "order", "features")
    _check(used == solved.keys(), "unused", "fields")
    volume = math.fsum(v for v, _ in terms)
    _check(volume > 0, "bounds", "features")
    centroid = [math.fsum(v * c[i] for v, c in terms) / volume for i in range(3)]
    plan = {"ops": operations, "checks": checks, "volume": volume,
            "bounds": [0, 0, 0, stock.length, stock.width, stock.height]}
    reference = {"area": area, "centroid": centroid, "bores": bores, "owners": owners}
    return plan, reference


def compile_design(doc):
    """Rebuild a detached plan, including optional v2 driver validation on every call."""
    if isinstance(doc, dict) and isinstance(doc.get("format"), str) and doc["format"].startswith("forge.features/"):
        _check(doc["format"] in VERSIONS, "version", "format")
    if type(doc) is dict and doc.get("format") in (V11, V12, V13, V14, V15, V16):
        from .routing import compile_layout
        return compile_layout(doc)
    if type(doc) is dict and doc.get("format") == V10:
        from .ports import compile_pair
        return compile_pair(doc)
    if type(doc) is dict and doc.get("format") == V9:
        from .sketch_linear import validate
        source = doc.copy()
        graph = source.pop("sketch", None)
        source["format"] = V8 if "guide" in doc else V7 if "stop" in doc else V6
        spec = compile_design(source)
        design = spec["design"]
        design.update(format=V9, sketch=validate(design["features"][0]["points"], graph))
        data = encode(design)
        _check(len(data) <= DESIGN_LIMIT - 256, "limit", "document")
        spec["fingerprint"] = sha(data)
        return spec
    _check(type(doc) is dict and doc.keys() - {"driver", "stop", "guide"} == {"format", "unit", "fields", "features"}
           and doc["format"] in VERSIONS and ("stop" in doc) == (doc["format"] in (V7, V8))
           and ("guide" in doc) == (doc["format"] == V8)
           and doc["unit"] == "mm", "schema", "document")
    features = doc["features"]
    _check(type(features) is list and 2 <= len(features) <= 24, "limit", "features")
    _check(isinstance(features[0], dict) and (features[0].get("type") == "taper") == (doc["format"] == V5)
           and (features[0].get("type") == "outline") == (doc["format"] in (V6, V7, V8)),
           "version", "features[0].type")
    fields, solved, driver = _fields(doc)
    plan, reference = _plan(features, solved)
    # The pre-release prototype wrote symmetric fields under v1. Upgrade in memory.
    version = doc["format"]
    if version == FORMAT and any("layout" in value for value in fields.values()):
        version = V2
    design = {"format": version, "unit": "mm", "fields": fields, "features": [f.copy() for f in features]}
    if version in (V6, V7, V8):
        design["features"][0]["points"] = [p[:] for p in plan["ops"][0]["points"]]
    if version in (V7, V8):
        from .outline import stop_index, OutlineError
        item = design["features"][0]
        taken = set()
        for role in ("stop", "guide") if version == V8 else ("stop",):
            i = stop_index(item["points"], doc[role], item["id"])
            identity = doc[role]["id"]
            if i in taken or identity in taken:
                raise OutlineError("A and B need distinct edges and identities.",
                                   "A 与 B 必须使用不同的边和标识。", i)
            taken.update((i, identity))
            design[role] = dict(id=identity, profile=item["id"],
                                start=item["points"][i][:], end=item["points"][i+1][:])
    if driver:
        design["driver"] = driver
    data = encode(design)
    _check(len(data) <= DESIGN_LIMIT - 256, "limit", "document")
    return {"design": design, "fingerprint": sha(data), "recipe": "forge.features.plate/1",
            "kernel": "forge.solid.occt", "plan": plan, "solved": solved, "reference": reference}


def dumps(doc):
    return encode(compile_design(doc)["design"])


def loads(raw):
    return compile_design(decode(raw, DESIGN_LIMIT))["design"]


def plate(length=120, width=80, height=8):
    """A starting document for edits. Coordinates are absolute from the lower left."""
    return compile_design({
        "format": FORMAT, "unit": "mm",
        "fields": {name: {"mm": value, "source": "manual"}
                   for name, value in (("length", length), ("width", width), ("height", height))},
        "features": [
            {"id": "outline", "type": "rectangle", "source": "rules",
             "length": "length", "width": "width"},
            {"id": "base", "type": "extrude", "source": "rules",
             "profile": "outline", "height": "height"},
        ],
    })["design"]


def _check_measurements(spec, m):
    """Compare claimed measurements with the analytic solid. No CAD imports here."""
    ref, plan = spec["reference"], spec["plan"]

    def number(n):
        return type(n) in (int, float) and math.isfinite(n)

    def vector(name, expected, tolerance):
        values = m[name]
        _check(type(values) is list and len(values) == len(expected) and all(map(number, values))
               and math.dist(values, expected) <= tolerance, "mismatch", name)

    def count(name, expected):
        _check(type(m[name]) is int and m[name] == expected, "mismatch", name)

    count("solids", 1)
    _check(all(m[k] is True for k in ("closed", "valid", "step_valid", "stl_valid", "probes_valid")),
           "mismatch", "metrics")
    for prefix in ("", "step_"):
        for name, expected in (("area", ref["area"]), ("volume", plan["volume"])):
            value = m[prefix + name]
            _check(number(value) and value > 0 and math.isclose(value, expected, rel_tol=1e-8, abs_tol=1e-6),
                   "mismatch", prefix + name)
        vector(prefix + "centroid", ref["centroid"], 1e-5)
        vector(prefix + "bounds", plan["bounds"], 1e-5)
        count(prefix + "bore_count", len(ref["bores"]))
        # A through bore has three axial probes plus eight radial samples.
        count(prefix + "probe_count", 11 * len(ref["bores"]))
    bounds = m["stl_bounds"]
    _check(type(bounds) is list and len(bounds) == 6 and all(map(number, bounds))
           and all(number(m[k]) for k in ("stl_volume", "stl_relative_error", "stl_max_error_mm")),
           "mismatch", "stl")
    error = max(abs(a - b) for a, b in zip(bounds, m["bounds"]))
    relative = abs(m["stl_volume"] - m["volume"]) / m["volume"]
    _check(error <= 0.0101 and relative <= 5e-4
           and max(abs(a - b) for a, b in zip(bounds, plan["bounds"])) <= 0.0101
           and abs(m["stl_volume"] / plan["volume"] - 1) <= 5e-4
           and math.isclose(m["stl_relative_error"], relative, abs_tol=1e-14)
           and math.isclose(m["stl_max_error_mm"], error, abs_tol=1e-14)
           and type(m["mesh_quality"]) is int and 1 <= m["mesh_quality"] <= 4
           and type(m["stl_facets"]) is int and 0 < m["stl_facets"] <= 60_000,
           "mismatch", "stl")


def shared_diameters(spec):
    """Derive the receipt from named references, never from numeric coincidence."""
    from .diameters import groups
    by_field = {}
    for key, field in groups(spec["design"]).items():
        by_field.setdefault(field, []).append(key)
    return {field: {"members": sorted(keys), "mm": spec["solved"][field]["mm"]}
            for field, keys in by_field.items() if len(keys) > 1}


def check_claims(spec, info, stl):
    """Check the declared feature plan and binary facet count, without loading STEP."""
    plan = spec["plan"]
    try:
        legacy = {f"Forge 0.2.0rc{i} · F14 prototype" for i in range(1, 7)}
        legacy_writer = info.get("application") in legacy
        _check(not legacy_writer or spec["design"]["format"] in (FORMAT, V2, V3, V4),
               "mismatch", "application")
        if spec["design"]["format"] == V16:
            writer = info.get("application")
            _check(type(writer) is str and writer.startswith("Forge ")
                   and writer.partition(" · ")[0] not in {f"Forge 0.2.0rc{i}" for i in range(1, 13)},
                   "mismatch", "application")
        if "shared_diameters" in info or not legacy_writer:
            _check(encode(info["shared_diameters"]) == encode(shared_diameters(spec)),
                   "mismatch", "shared_diameters")
        _check(info["unit"] == "mm" and info["kernel"] == spec["kernel"]
               and info["constraints"] == plan["checks"]
               and info["operations"] == [op["id"] for op in plan["ops"]]
               and type(info["reference_volume"]) in (int, float)
               and math.isclose(info["reference_volume"], plan["volume"], rel_tol=1e-12),
               "mismatch", "receipt")
        _check_measurements(spec, info["metrics"])
        facets = info["metrics"]["stl_facets"]
        _check(len(stl) == 84 + 50 * facets and int.from_bytes(stl[80:84], "little") == facets,
               "mismatch", "stl_facets")
        if spec["design"]["format"] == V16:
            _check(encode(info["routing"]) == encode(spec["routing"]), "mismatch", "routing")
        if spec["design"]["format"] in (V12, V13, V14, V15, V16):
            from .routing import verify_channel_stl
            measured = verify_channel_stl(spec, stl)
            if measured is not None:
                _check(math.isclose(measured, info["metrics"]["stl_volume"], rel_tol=1e-10),
                       "mismatch", "stl_volume")
    except Conflict:
        raise
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError):
        raise Conflict("mismatch", "receipt") from None


def _verify(spec, product):
    ref = spec["reference"]
    m, mesh = product.metrics, product.mesh
    _check_measurements(spec, m)
    _check(len(mesh["triangles"]) == m["stl_facets"], "mismatch", "metrics")
    from .round_slots import SHAPES, assign
    tools = [op for op in spec["plan"]["ops"] if op["shape"] in SHAPES]
    assign(tools, mesh["faces"], native=True)
    if spec["design"]["format"] == V16:
        from .routing import verify_channel_stl
        volume = verify_channel_stl(spec, product.stl)
        _check(math.isclose(volume, m["stl_volume"], rel_tol=1e-10), "mismatch", "stl_volume")
    faces = [f for f in mesh["faces"] if f["type"] == "cylinder"]
    _check(len(faces) == len(ref["bores"]) and {f["op"] for f in faces} == ref["bores"].keys(),
           "mismatch", "bores")
    for face in faces:
        target = ref["bores"][face["op"]]
        _check(face["inward"] and face["through"] and abs(face["axis"][2]) >= 1 - 1e-9
               and math.dist(face["center"], target["center"]) <= 1e-5
               and abs(face["depth"] - target["depth"]) <= 1e-5
               and abs(face["radius"] - target["radius"]) <= 1e-5,
               "mismatch", "bores", face["op"])


def center_bindings(spec):
    """Receipt data derived only from the validated feature tree."""
    if spec["design"]["format"] not in (V3, V4, V5, V6, V7, V8, V9, V10, V11, V12, V13, V14, V15, V16):
        return {}
    solved = spec["solved"]
    result = {"centered": {k: v for k, v in solved.items() if v.get("layout") == "center"}}
    if spec["design"]["format"] in (V4, V5, V6, V7, V8, V9, V10, V11, V12, V13, V14, V15, V16):
        if spec["design"]["format"] in (V6, V7, V8, V9, V10, V11, V12, V13, V14, V15, V16):
            if "stop" in spec["design"]:
                result["locating_stop"] = spec["design"]["stop"]
            if "guide" in spec["design"]:
                result["locating_guide"] = spec["design"]["guide"]
            if "sketch" in spec["design"]:
                result["sketch"] = spec["design"]["sketch"]
            if "ports" in spec:
                result["ports"] = spec["ports"]
            if "routing" in spec:
                result["routing"] = spec["routing"]
            result["outline_mm"] = spec["plan"]["ops"][0]["points"]
        if spec["design"]["format"] == V5:
            result["setbacks_mm"] = dict(zip(TRIMS, spec["plan"]["ops"][0]["setbacks"]))
        result["wall_offsets"] = {k: v for k, v in solved.items() if v.get("layout") in SIDES}
    return result


def receipt(doc, product):
    """Accept only the trusted worker's Product for this revision, never a stored run report."""
    spec = compile_design(doc)
    _check(product.fingerprint == spec["fingerprint"], "stale", "fingerprint")
    _check(product.step and product.stl, "mismatch", "files")
    try:
        _verify(spec, product)
    except Conflict:
        raise
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError):
        raise Conflict("mismatch", "metrics") from None
    plan = spec["plan"]
    return {
        "format": "forge.receipt/1",
        "application": f"Forge {__version__} · Feature editor",
        "unit": "mm", "design_sha256": spec["fingerprint"], "recipe": spec["recipe"],
        "kernel": spec["kernel"], "operations": [op["id"] for op in plan["ops"]],
        "reference_volume": plan["volume"], "constraints": plan["checks"],
        **center_bindings(spec),
        "shared_diameters": shared_diameters(spec),
        "metrics": decode(encode(product.metrics)),
        "sha256": {"design.forge": sha(encode(spec["design"])),
                   "model.step": sha(product.step), "model.stl": sha(product.stl)},
        "scope": "Prototype geometry and export readback. No load, manufacturing or hardware tests.",
    }


def execute(action, path, out, *, move=None, center=None, release=None, adopt=None, fit=None):
    """Use the regular isolated worker, then verify feature-specific invariants."""
    from .delivery import archive_data, check_bundle
    from .feature_history import History, LIMIT
    from .jobs import Runner
    from .projects import atomic_write, read_limited

    edits = sum(v is not None for v in (move, center, release, adopt, fit))
    if edits > 1 or (edits and action not in ("plan", "build")):
        raise catalog.DesignError("Use geometry edits with plan or build.", "几何修改仅适用于 plan 或 build。")
    if action == "rc12-copy":
        from .feature_history import write_rc12
        timeline = History.unpack(read_limited(path, LIMIT))
        data = timeline.rc12_copy()
        write_rc12(out, data)
        return {"target": "RC12", "format": decode(data, LIMIT)["format"], "sha256": sha(data),
                "revisions": len(timeline.revisions), "cursor": timeline.cursor,
                "undo": timeline.cursor, "redo": len(timeline.revisions)-timeline.cursor-1,
                "scope": "All supplied revisions. A single design has no prior history."}
    if action in ("rc2-copy", "rc3-copy"):
        if out is None or out.suffix.lower() != ".json":
            raise catalog.DesignError("Choose a new JSON path.", "请选择新 JSON 路径。")
        timeline = History.unpack(read_limited(path, LIMIT))
        snapshot = timeline.rc2_copy() if action == "rc2-copy" else timeline.rc3_copy()
        atomic_write(out, snapshot)
        loss = "Centering and equal margins frozen." if action == "rc2-copy" else "Centering frozen."
        if timeline.current["format"] == V4:
            loss += " Wall offsets frozen."
        return {"sha256": sha(snapshot), "scope": f"Current revision only. {loss} No history."}
    if action != "build" and out is not None:
        raise ValueError("Output is only valid for build")
    if action == "check":
        _, info = check_bundle(read_limited(path, 32 << 20), features_only=True)
        return {"digests_match": True, "design_sha256": info["design_sha256"],
                "scope": "Archive integrity only. No new rebuild."}
    doc = History.unpack(read_limited(path, LIMIT)).current
    if center is not None:
        from .feature_history import center_hole
        doc = center_hole(doc, center)
    if move:
        from .feature_history import move_pocket
        doc = move_pocket(doc, move[0], {"x": move[1], "y": move[2]})
    if fit is not None:
        from .feature_history import fit_pocket
        doc = fit_pocket(doc, fit[0], dict(zip(("x", "y", "length", "width"), fit[1:], strict=True)))
    if release is not None:
        from .feature_history import release_pocket
        doc = release_pocket(doc, release)
    if adopt is not None:
        from .feature_history import append
        values = dict(zip(("x", "y", "length", "width", "depth"), adopt, strict=True))
        doc, _ = append(doc, "pocket", None, values, adopt=True)
    if action == "plan":
        spec = compile_design(doc)
        extra = {"revision": spec["fingerprint"]} if "sketch" in spec["design"] else {}
        if "ports" in spec:
            extra["ports"] = spec["ports"]
        if "routing" in spec:
            extra["routing"] = spec["routing"]
        if spec["design"]["format"] in (V6, V7, V8, V9, V10, V11, V12, V13, V14, V15, V16):
            from .outline import edge_table
            extra["revision_edges"] = edge_table(spec)
            if "sketch" in spec["design"]:
                extra["sketch"] = spec["design"]["sketch"]
                extra["linear_dof"] = 0
        return {"stage": "analytical_only", "fields": spec["solved"], **extra,
                "reference": spec["reference"], "operations": spec["plan"]["ops"]}
    if action != "build" or out is None or out.suffix.lower() != ".zip":
        raise catalog.DesignError("Choose a new ZIP file.", "请选择新的 ZIP 文件。")
    if out.exists() or out.is_symlink():
        raise FileExistsError()
    with Runner() as runner:
        product = runner.build(doc)
    info = receipt(doc, product)
    data = archive_data(dumps(doc), product, info)
    check_bundle(data, features_only=True)
    atomic_write(out, data)
    return {"sha256": sha(data), "receipt": info}
