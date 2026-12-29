"""Small linear systems over edge coordinates of a fixed orthogonal loop."""
from fractions import Fraction
import re

from . import catalog, outline

FORMAT = "forge.linear/1"
EDGE = r"E([1-9][0-9]?)"
PAIR = re.compile(EDGE + r"\s*\+\s*" + EDGE)


class ConstraintError(catalog.DesignError):
    def __init__(self, code, en, zh, rows=(), edges=()):
        self.code = code
        self.rows = tuple(sorted(rows))
        self.edges = tuple(sorted(edges))
        refs = ", ".join(f"#{i+1}" for i in self.rows)
        prefix = refs + " · " if refs else ""
        super().__init__(prefix+en, prefix+zh)


def directions(points):
    names = {(1, 0): "R", (-1, 0): "L", (0, 1): "U", (0, -1): "D"}
    return "".join(names[outline.direction(a, b)] for a, b in zip(points, points[1:]))


def fixed(points):
    return [f"E{i+1} = {a[int(a[1] == b[1])]} mm"
            for i, (a, b) in enumerate(zip(points, points[1:]))]


def equation(text, index, axes):
    def invalid():
        raise ConstraintError("syntax", "Use a position, gap, alignment or midpoint.",
                              "请填写位置、间距、对齐或共用中线。", [index])

    if type(text) is not str or len(text) > 96 or not text.isprintable() or text.count("=") != 1:
        invalid()
    left, right = (v.strip() for v in text.split("="))
    pair, other = PAIR.fullmatch(left), PAIR.fullmatch(right)
    single, target = re.fullmatch(EDGE, left), re.fullmatch(EDGE, right)
    gap = re.fullmatch(EDGE + r"\s*-\s*" + EDGE, left)
    value = 0
    if pair and other:
        ids, signs = pair.groups()+other.groups(), (1, 1, -1, -1)
    elif single and target:
        ids, signs = (single[1], target[1]), (1, -1)
    elif single or gap:
        ids, signs = (single or gap).groups(), (1,) if single else (1, -1)
        try:
            value = catalog.length_mm(right)
        except catalog.DesignError:
            invalid()
        if not -600 <= value <= 600:
            invalid()
    else:
        invalid()
    edges = [int(i)-1 for i in ids]
    if any(i >= len(axes) for i in edges) or len(set(edges)) != len(edges):
        raise ConstraintError("reference", "Use distinct existing edges.", "请引用不同的现有边。", [index])
    if len({axes[i] for i in edges}) != 1:
        raise ConstraintError("axis", "Use only parallel edges.", "同一式只能使用平行边。", [index], edges)
    coeff = [Fraction(0)]*len(axes)
    for i, sign in zip(edges, signs):
        coeff[i] = Fraction(sign)
    return coeff+[Fraction(str(value))], edges


def eliminate(labels, equations, *, highlight=False):
    basis, refs = {}, []
    redundant = None
    for i, (row, ids) in enumerate(equations):
        refs.append(ids)
        # Apply identical elimination to the source weights to identify conflicting rows.
        origins = {i: Fraction(1)}
        for pivot in sorted(basis):
            factor = row[pivot]
            if factor:
                prev, sources = basis[pivot]
                row = [a-factor*b for a, b in zip(row, prev)]
                for k, v in sources.items():
                    origins[k] = origins.get(k, 0)-factor*v
        pivot = next((j for j, a in enumerate(row[:-1]) if a), None)
        if pivot is None:
            related = {k for k, v in origins.items() if v}
            edges = {j for k in related for j in refs[k]}
            if row[-1]:
                raise ConstraintError("conflict", "Conflicting dimensions.", "尺寸矛盾。", related, edges)
            redundant = redundant or (related, edges)
        else:
            divisor = row[pivot]
            basis[pivot] = ([a/divisor for a in row], {k: v/divisor for k, v in origins.items()})
    free = sorted(set(range(len(labels)))-basis.keys())
    if redundant:
        raise ConstraintError("redundant", f"Redundant constraints · {len(free)} free.",
                              f"约束冗余 · 仍有 {len(free)} 个自由度。", *redundant)
    if free:
        names = ", ".join(labels[i] for i in free)
        raise ConstraintError("free", f"Underconstrained · {len(free)} free · {names}",
                              f"欠约束 · {len(free)} 个自由度 · {names}", edges=free if highlight else ())
    values = [Fraction(0)]*len(labels)
    for i in reversed(range(len(labels))):
        row = basis[i][0]
        values[i] = row[-1]-sum(a*b for a, b in zip(row[:-1], values))
    return values


def solve(points, rules):
    outline.analyze(points)
    axes = [int(a[1] == b[1]) for a, b in zip(points, points[1:])]
    if type(rules) is not list or len(rules) > 40:
        raise ConstraintError("limit", "Use up to 40 equations.", "最多 40 条方程。")
    labels = [f"E{i+1}" for i in range(len(axes))]
    values = eliminate(labels, (equation(s, i, axes) for i, s in enumerate(rules)), highlight=True)
    result = []
    for i, axis in enumerate(axes):
        xy = [0., 0.]
        xy[axis], xy[1-axis] = float(values[i]), float(values[i-1])
        result.append(xy)
    result.append(result[0][:])
    outline.analyze(result)
    for i, (a, b) in enumerate(zip(directions(points), directions(result))):
        if a != b:
            raise outline.OutlineError("Edge reversed. Revise dimensions.", "边方向反转，请调整尺寸。", i)
    return result


def validate(points, graph):
    if (type(graph) is not dict or set(graph) != {"format", "directions", "rules"}
            or graph["format"] != FORMAT or graph["directions"] != directions(points)
            or solve(points, graph["rules"]) != points):
        raise ConstraintError("witness", "Sketch and dimensions disagree.", "草图与尺寸图不一致。")
    return dict(graph, rules=graph["rules"][:])


def apply(doc, rules):
    from . import features
    result = features.compile_design(doc)["design"]
    profile = result["features"][0]
    if profile["type"] != "outline":
        raise ConstraintError("type", "Open an orthogonal sketch.", "请先打开正交草图。")
    points = profile["points"]
    new = solve(points, rules)
    for name in ("stop", "guide"):
        if name in result:
            stop = result[name]
            i = outline.stop_index(points, stop, profile["id"])
            stop.update(start=new[i][:], end=new[i+1][:])
    if result["format"] in (features.V13, features.V14, features.V15):
        datum = result["routing"]["channel"]["datum"]
        i = outline.stop_index(points, datum, profile["id"])
        datum.update(start=new[i][:], end=new[i+1][:])
    profile.update(points=new, source="manual")
    result.update(format=result["format"] if "routing" in result else features.V10 if "ports" in result else features.V9,
                  sketch=dict(format=FORMAT, directions=directions(points), rules=rules))
    return features.compile_design(result)["design"]
