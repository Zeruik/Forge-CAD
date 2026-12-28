"""Closed, data-only part catalogue. Coordinates use millimetres with Z up.

Each recipe emits sequential CSG operations and a separately derived volume.
No user-supplied expressions or operation lists reach the modelling kernel.
"""

from __future__ import annotations

from fractions import Fraction
import math
import re


class DesignError(ValueError):
    """A user-correctable, localized error with no raw prompt or file data."""

    def __init__(self, en: str, zh: str, field: str | None = None):
        super().__init__(en)
        self.en = en
        self.zh = zh
        self.field = field


def _name(en, zh):
    return {"en": en, "zh": zh}


def _field(en, zh, default, low, high):
    return {"name": _name(en, zh), "default": default, "min": low, "max": high}


PARTS = {
    "bracket": {
        "name": _name("L bracket", "L 形支架"),
        "fields": {
            "length": _field("Length", "长度", 96, 24, 500),
            "width": _field("Width", "宽度", 56, 12, 300),
            "height": _field("Height", "高度", 64, 12, 300),
            "thickness": _field("Plate thickness", "板厚", 6, 1, 40),
            "hole": _field("Hole diameter", "孔径", 8, 1, 50),
            "spacing": _field("Hole pitch", "孔距", 64, 3, 440),
        },
    },
    "enclosure": {
        "name": _name("Open enclosure", "开口外壳"),
        "fields": {
            "length": _field("Length", "长度", 120, 25, 600),
            "width": _field("Width", "宽度", 80, 25, 400),
            "height": _field("Height", "高度", 40, 8, 300),
            "thickness": _field("Wall thickness", "壁厚", 3, 0.8, 25),
            "hole": _field("Hole diameter", "孔径", 4, 1, 26),
            "offset": _field("Corner inset", "孔中心边距", 14, 2, 115),
            "boss": _field("Boss diameter", "柱外径", 12, 3, 60),
            "boss_height": _field("Boss height", "柱高", 10, 1, 120),
        },
    },
    "fixture": {
        "name": _name("Locating fixture", "定位夹具"),
        "fields": {
            "length": _field("Length", "长度", 140, 40, 600),
            "width": _field("Width", "宽度", 76, 16, 300),
            "height": _field("Height", "高度", 42, 12, 240),
            "thickness": _field("Base thickness", "底厚", 10, 2, 60),
            "hole": _field("Hole diameter", "孔径", 9, 1.5, 40),
            "gap": _field("Jaw opening", "开口", 56, 4, 400),
            "jaw": _field("Jaw thickness", "钳口厚度", 16, 2, 100),
        },
    },
}

# Sharing the lexer keeps property edits and text proposals consistent.
_UNITS = {
    1.0: ("mm", "㎜", "millimeter", "millimeters", "millimetre", "millimetres", "毫米"),
    10.0: ("cm", "㎝", "centimeter", "centimeters", "centimetre", "centimetres", "厘米", "公分"),
    1000.0: ("m", "meter", "meters", "metre", "metres", "米"),
    0.001: ("um", "μm", "µm", "㎛", "micron", "microns", "微米"),
    25.4: ("in", "inch", "inches", "英寸", '"', "″"),
}
_FACTORS = {symbol: Fraction(str(factor)) for factor, symbols in _UNITS.items() for symbol in symbols}
NUMBER = r"(?:[0-9]{1,12}/[0-9]{1,12}|[0-9]{1,12}(?:\.[0-9]{1,12})?|\.[0-9]{1,12})(?![0-9./])"
UNIT = "(?:" + "|".join(sorted(_FACTORS, key=len, reverse=True)) + ")(?![a-z])"
FULLWIDTH = str.maketrans("０１２３４５６７８９．＝＋－ｘ", "0123456789.=+-x")
_MEASURE = re.compile(rf"({NUMBER})\s*({UNIT})?")


def length_mm(value, field: str | None = None) -> float:
    """Convert one scalar or length to mm. No evaluation, implicit rounding or clamping."""
    if type(value) in (float, int) and abs(value) <= 1e12:
        return float(value)
    if type(value) is str and len(value) <= 64:
        match = _MEASURE.fullmatch(value.strip().lower().translate(FULLWIDTH))
        if match:
            # Convert exactly before rounding to a binary float once. Equivalent
            # inputs such as 0.14 cm and 1.4 mm then share a canonical value.
            if int(match[1].partition("/")[2] or "1"):
                return float(Fraction(match[1]) * _FACTORS.get(match[2], 1))
    raise DesignError(
        "Enter a finite length in mm, cm, m, µm or inches, e.g. 6.5 mm.",
        "请输入有效长度，如 6.5 毫米。支持 mm、cm、m、µm 和英寸。",
        field,
    )


def _params(kind, supplied, *, complete=False):
    if type(kind) is not str or kind not in PARTS:
        raise DesignError("Choose a bracket, enclosure or fixture.", "请选择支架、外壳或夹具。")
    fields = PARTS[kind]["fields"]
    if type(supplied) is not dict or supplied.keys() - fields.keys():
        raise DesignError(
            "Unknown parameter. Check the selected part's fields.",
            "包含不支持的参数，请核对所选零件的字段。",
        )
    if complete and (
        supplied.keys() != fields.keys()
        or any(type(value) not in (int, float) for value in supplied.values())
    ):
        raise DesignError(
            "A saved design needs every parameter as a number in mm.",
            "工程文件必须包含全部参数，数值单位须为毫米。",
        )

    params = {}
    for key, field in fields.items():
        mm = length_mm(supplied.get(key, field["default"]), key)
        if not field["min"] <= mm <= field["max"]:
            name = field["name"]
            limits = f'{field["min"]}–{field["max"]} mm'
            raise DesignError(
                f'{name["en"]} must be within {limits}.',
                f'{name["zh"]}须在 {limits} 范围内。',
                key,
            )
        params[key] = mm
    return params


def _box(tag, en, zh, origin, size, action="add"):
    return {
        "id": tag, "name": _name(en, zh), "action": action, "shape": "box",
        "origin": list(origin), "size": list(size),
    }


def _round(tag, en, zh, origin, diameter, length, axis=(0, 0, 1), action="cut"):
    return {
        "id": tag, "name": _name(en, zh), "action": action, "shape": "cylinder",
        "origin": list(origin), "axis": list(axis), "radius": diameter / 2, "length": length,
    }


# Geometric guard bands protect topology. These are not structural safety margins.
_WEB = 1.0
_EXTENSION = 1.0  # Through cutters enter and leave the solid by this much.


def _clearance(value, field, en, zh, minimum=_WEB):
    if value < minimum - 1e-9:
        raise DesignError(
            f"{en} must be at least {minimum:g} mm. Current value {value:.12g} mm.",
            f"{zh}至少需要 {minimum:g} mm，当前为 {value:.12g} mm。",
            field,
        )
    return _name(f"{en} · {value:.6g} mm", f"{zh} · {value:.6g} mm")


def _bracket(length, width, height, thickness, hole, spacing):
    t, ext = thickness, _EXTENSION
    checks = [
        _clearance((length - spacing - hole) / 2, "spacing",
                   "Hole to side edge", "孔边至侧边余量"),
        _clearance(spacing - hole, "spacing", "Web between holes", "两孔之间余量"),
        _clearance((width - t - hole) / 2, "width", "Foot hole clearance", "底板孔边余量"),
        _clearance((height - t - hole) / 2, "height",
                   "Upright hole clearance", "立板孔边余量"),
    ]
    # Overlap the plates and measure the shared corner just once.
    ops = [
        _box("foot", "Foot", "底板", (0, 0, 0), (length, width, t)),
        _box("upright", "Upright", "立板", (0, width - t, 0), (length, t, height)),
    ]
    for i, x in enumerate(((length - spacing) / 2, (length + spacing) / 2), 1):
        ops.append(_round(
            f"foot_bore_{i}", f"Foot bore {i}", f"底板通孔 {i}",
            (x, (width - t) / 2, -ext), hole, t + 2 * ext,
        ))
        ops.append(_round(
            f"back_bore_{i}", f"Upright bore {i}", f"立板通孔 {i}",
            (x, width - t - ext, (height + t) / 2), hole, t + 2 * ext, (0, 1, 0),
        ))
    volume = t * (length * (width + height - t) - math.pi * hole**2)
    return ops, volume, checks


def _corners(length, width, dx, dy):
    """Walk the perimeter with stable IDs, starting at front left."""
    return enumerate(((dx, dy), (length - dx, dy), (length - dx, width - dy),
                      (dx, width - dy)), 1)


def _enclosure(length, width, height, thickness, hole, offset, boss, boss_height):
    t, ext = thickness, _EXTENSION
    checks = [
        _clearance((boss - hole) / 2, "boss", "Boss radial wall", "安装柱径向壁厚"),
        _clearance(offset - t - boss / 2, "offset", "Boss to wall", "安装柱与内壁间隙"),
        _clearance(length - 2 * offset - boss, "length", "Boss gap along X", "X 向柱间距"),
        _clearance(width - 2 * offset - boss, "width", "Boss gap along Y", "Y 向柱间距"),
        _clearance(height - t - boss_height, "boss_height",
                   "Boss to rim plane", "柱顶至口沿平面净距"),
    ]
    inner_x, inner_y = length - 2 * t, width - 2 * t
    ops = [
        _box("stock", "Outer body", "外形坯料", (0, 0, 0), (length, width, height)),
        _box("pocket", "Open cavity", "开口内腔", (t, t, t),
             (inner_x, inner_y, height - t + ext), "cut"),
    ]
    for i, (x, y) in _corners(length, width, offset, offset):
        # Start inside the floor, leaving no tangent-only connection.
        ops.append(_round(
            f"boss_{i}", f"Boss {i}", f"安装柱 {i}",
            (x, y, t / 2), boss, t / 2 + boss_height, action="add",
        ))
        ops.append(_round(
            f"boss_bore_{i}", f"Mounting bore {i}", f"安装孔 {i}",
            (x, y, -ext), hole, t + boss_height + 2 * ext,
        ))
    shell = length * width * height - inner_x * inner_y * (height - t)
    volume = shell + math.pi * (boss**2 * boss_height - hole**2 * (t + boss_height))
    return ops, volume, checks


def _fixture(length, width, height, thickness, hole, gap, jaw):
    t, ext = thickness, _EXTENSION
    flange = (length - gap) / 2 - jaw
    depth = width * 0.75
    checks = [
        _clearance((flange - hole) / 2, "gap", "Mount to jaw or end", "安装孔至钳口或端面余量"),
        _clearance(width / 4 - hole / 2, "width", "Mount to side edge", "安装孔至侧边余量"),
        _clearance((height - t - hole) / 2, "height", "Jaw bore vertical web", "钳口孔上下余量"),
        _clearance((depth - hole) / 2, "hole", "Jaw bore side web", "钳口孔两侧余量"),
    ]
    ops = [_box("base", "Base plate", "底座", (0, 0, 0), (length, width, t))]
    for i, x in enumerate((flange, flange + jaw + gap), 1):
        ops.append(_box(
            f"jaw_{i}", f"Fixed jaw {i}", f"固定钳口 {i}",
            (x, (width - depth) / 2, t / 2), (jaw, depth, height - t / 2),
        ))
    for i, (x, y) in _corners(length, width, flange / 2, width / 4):
        ops.append(_round(
            f"mount_{i}", f"Mounting bore {i}", f"安装孔 {i}",
            (x, y, -ext), hole, t + 2 * ext,
        ))
    ops.append(_round(
        "pin_bore", "Coaxial bores", "同轴定位孔",
        (flange - ext, width / 2, (height + t) / 2), hole,
        2 * jaw + gap + 2 * ext, (1, 0, 0),
    ))
    drilled_length = 4 * t + 2 * jaw
    volume = length * width * t + 2 * jaw * depth * (height - t)
    return ops, volume - math.pi * (hole / 2) ** 2 * drilled_length, checks


_RECIPES = {"bracket": _bracket, "enclosure": _enclosure, "fixture": _fixture}


def design(kind: str, params: dict | None = None) -> dict:
    """Create a complete, validated version 1 design from optional user edits."""
    values = _params(kind, {} if params is None else params)
    _RECIPES[kind](**values)
    return {"schema": 1, "kind": kind, "unit": "mm", "params": values}


def plan(design: dict) -> dict:
    """Strictly revalidate a complete document before producing executable geometry."""
    if (
        type(design) is not dict
        or design.keys() != {"schema", "kind", "unit", "params"}
        or type(design["schema"]) is not int
        or design["schema"] != 1
        or design["unit"] != "mm"
    ):
        raise DesignError(
            "Expected a version 1 Forge design in mm.",
            "需要以毫米为单位的 Forge 第 1 版工程。",
        )
    kind = design["kind"]
    p = _params(kind, design["params"], complete=True)
    ops, volume, checks = _RECIPES[kind](**p)
    return {
        "ops": ops,
        "volume": volume,
        "bounds": [0, 0, 0, p["length"], p["width"], p["height"]],
        "checks": checks,
    }
