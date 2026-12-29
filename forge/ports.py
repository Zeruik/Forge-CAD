"""One pair of sketch circles driven by resolved outer edges."""
from fractions import Fraction
import re

from . import catalog, sketch_linear as linear
from .sketch_linear import ConstraintError

FORMAT = "forge.ports/1"
NAMES = ("L", "R", "Y", "DL", "DR")
DEFAULT = ["L + R = ", "R - L = ", "Y = ", "DL = ", "DR = "]


def equation(text, i, points):
    def invalid():
        raise ConstraintError("syntax", "Check the port equation.", "请核对双圆方程。", [i])

    if type(text) is not str or not text.isprintable() or len(text) > 96 or text.count("=") != 1:
        invalid()
    lhs, rhs = (part.strip() for part in text.split("="))
    row = [Fraction(0)]*5
    refs = []

    def edge(token, axis):
        j = int(token)-1
        if j >= len(points)-1 or j in refs:
            raise ConstraintError("reference", "Use distinct current edges.", "请使用不同的当前边。", [i])
        if int(points[j][1] == points[j+1][1]) != axis:
            raise ConstraintError("axis", "Wrong reference axis.", "引用边轴向错误。", [i], [j])
        refs.append(j)
        return Fraction(str(points[j][axis]))

    def length(signed=False):
        try:
            negative = signed and rhs.startswith("-")
            value = -catalog.length_mm(rhs[1:]) if negative else catalog.length_mm(rhs)
        except catalog.DesignError:
            invalid()
        if abs(value) > 600:
            invalid()
        return Fraction(str(value))

    if re.fullmatch(r"L\s*\+\s*R", lhs):
        pair = linear.PAIR.fullmatch(rhs)
        if not pair:
            invalid()
        row[0] = row[1] = Fraction(1)
        value = edge(pair[1], 0)+edge(pair[2], 0)
    elif re.fullmatch(r"R\s*-\s*L", lhs):
        row[0], row[1] = Fraction(-1), Fraction(1)
        value = length()
    elif gap := re.fullmatch(r"Y\s*-\s*" + linear.EDGE, lhs):
        row[2] = Fraction(1)
        value = edge(gap[1], 1)+length(signed=True)
    elif lhs in NAMES:
        row[NAMES.index(lhs)] = Fraction(1)
        if lhs == "DR" and rhs == "DL":
            row[3] = Fraction(-1)
            value = Fraction(0)
        else:
            value = length()
    else:
        invalid()
    return row+[value], refs


def resolve(points, rules):
    if type(rules) is not list or len(rules) > 12:
        raise ConstraintError("limit", "Use up to 12 port equations.", "双圆最多 12 条方程。")
    values = linear.eliminate(NAMES, (equation(s, i, points) for i, s in enumerate(rules)))
    left, right, y, dl, dr = map(float, values)
    if not left < right:
        raise ConstraintError("order", "L must be left of R.", "L 必须在 R 左侧。")
    if not (1 <= dl <= 40 and 1 <= dr <= 40):
        raise ConstraintError("diameter", "Use diameters of 1–40 mm.", "直径范围为 1–40 mm。")
    return {"port_left": [left, y, dl], "port_right": [right, y, dr]}


def compile_pair(doc):
    from . import features as f
    source = doc.copy()
    graph = source.pop("ports", None)
    if type(graph) is not dict or set(graph) != {"format", "rules"} or graph["format"] != FORMAT:
        raise ConstraintError("schema", "Invalid port graph.", "双圆约束图无效。")
    source["format"] = f.V9
    spec = f.compile_design(source)
    design = spec["design"]
    values = resolve(design["features"][0]["points"], graph["rules"])
    items = design["features"][:]
    fields = {k: v.copy() for k, v in spec["solved"].items()}
    for name, coords in values.items():
        hole = dict(type="hole", id=name, target=items[1]["id"], source="rules")
        for prop, mm in zip(("x", "y", "diameter"), coords):
            key = name+"_"+prop
            if key in fields:
                raise ConstraintError("id", "Reserved port identifier.", "双圆标识已占用。")
            fields[key] = {"mm": mm, "source": "rules"}
            hole[prop] = key
        items.append(hole)
    plan, reference = f._plan(items, fields)
    for name in values:
        reference["owners"][name] = items[0]["id"]
    design.update(format=f.V10, ports={"format": FORMAT, "rules": graph["rules"][:]})
    data = f.encode(design)
    f._check(len(data) <= f.DESIGN_LIMIT - 256, "limit", "document")
    spec.update(plan=plan, reference=reference, fingerprint=f.sha(data),
                ports={**design["ports"], "x_y_d_mm": values, "free": 0})
    return spec


def apply(doc, request):
    from . import features as f
    spec = f.compile_design(doc)
    if ("sketch" not in doc or type(request) is not dict
            or request.get("revision") != spec["fingerprint"]):
        raise ConstraintError("revision", "Reopen the dimensioned sketch and check its revision.",
                              "请重新打开已标注尺寸的草图，核对修订。")
    result = spec["design"]
    if set(request) == {"revision", "remove"} and request["remove"] is True and "ports" in result:
        if "routing" in result:
            raise ConstraintError("dependency", "Remove the window and channel first.", "请先移除矩形窗与盲槽。")
        result.pop("ports")
        result["format"] = f.V9
        return f.compile_design(result)["design"]
    if set(request) != {"revision", "rules"}:
        raise ConstraintError("schema", "Expected revision and rules.", "需要修订与完整方程。")
    result.update(format=result["format"] if "routing" in result else f.V10, ports={"format": FORMAT, "rules": request["rules"]})
    return f.compile_design(result)["design"]
