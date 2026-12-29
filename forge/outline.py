"""A single simple counterclockwise orthogonal loop, all coordinates in mm."""
import math

from .catalog import DesignError


class OutlineError(DesignError):
    def __init__(self, en, zh, *edges):
        self.edges = edges
        where = " / ".join(f"E{i+1}" for i in edges) or "XY"
        super().__init__(where+" · "+en, where+" · "+zh, where)


def _bounds(a, b):
    return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])


def _gap(first, second):
    # Exact for axis-aligned segments, points and closed rectangles.
    x, y, X, Y = first
    u, v, U, V = second
    return math.hypot(max(u-X, x-U, 0), max(v-Y, y-V, 0))


def analyze(points):
    if type(points) is not list or not 5 <= len(points) <= 21:
        raise OutlineError("Use 4–20 edges.", "请使用 4 至 20 条边。")
    for i, point in enumerate(points):
        if (type(point) is not list or len(point) != 2 or
                any(type(n) not in (int, float) or not 0 <= n <= 600 for n in point)):
            raise OutlineError("Use XY pairs in 0–600 mm.", "坐标须为 0 至 600 mm 的数值对。", min(i, len(points)-2))
    if points[0] != points[-1]:
        raise OutlineError("Close the loop by repeating the first point.", "末点必须与首点相同。", len(points)-2, 0)
    sides = list(zip(points, points[1:]))
    boxes = []
    for i, (a, b) in enumerate(sides):
        if a[0] != b[0] and a[1] != b[1]:
            raise OutlineError("Use a horizontal or vertical edge.", "仅支持水平或垂直边。", i)
        if math.dist(a, b) < 1:
            raise OutlineError("Edge shorter than 1 mm.", "边长不足 1 mm。", i)
        boxes.append(_bounds(a, b))
    for i, (a, b) in enumerate(sides):
        if (a[0] == b[0]) == (a[0] == sides[i-1][0][0]):
            raise OutlineError("Remove collinear or reversed edges.", "请移除共线或折返边。", (i-1) % len(sides), i)
        for j in range(i-1):
            if j == 0 and i == len(sides)-1:
                continue
            gap = _gap(boxes[j], boxes[i])
            if gap == 0:
                raise OutlineError("Edges cross, touch or overlap.", "边自交、相切或重叠。", j, i)
            if gap < 1:
                raise OutlineError("Keep nonadjacent edges 1 mm apart.", "非相邻边间距须至少 1 mm。", j, i)
    xs, ys = zip(*points)
    if min(xs) != 0 or min(ys) != 0 or min(max(xs), max(ys)) < 8:
        raise OutlineError("Touch both zero axes. Span at least 8 mm each.", "外框须从两轴零点起算，长宽至少 8 mm。")
    crosses = [x*v-y*u for (x, y), (u, v) in sides]
    area = math.fsum(crosses)/2
    if area <= 0:
        raise OutlineError("Trace the boundary counterclockwise.", "请逆时针排列轮廓。")
    center = [math.fsum((a[k]+b[k])*w for (a, b), w in zip(sides, crosses))/(6*area) for k in (0, 1)]
    return max(xs), max(ys), area, center, math.fsum(math.dist(*s) for s in sides)


def clearance(points, x, y, length=0, width=0):
    # A connected rectangle whose boundary distance is positive cannot straddle
    # a simple loop. Parity of one corner then decides which side it lies on.
    box = (x, y, x+length, y+width)
    sides = list(zip(points, points[1:]))
    gap, edge = min((_gap(box, _bounds(a, b)), i) for i, (a, b) in enumerate(sides))
    inside = sum((a[1] > y) != (b[1] > y) and a[0] > x for a, b in sides) % 2
    return (gap if inside else -gap), edge


def direction(a, b):
    return ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))


def stop_index(loop, stop, owner):
    """Match the complete directed segment. Never fall back to proximity or ordinal."""
    import re
    if (type(stop) is dict and set(stop) == {"id", "profile", "start", "end"}
            and stop["profile"] == owner and isinstance(stop["id"], str)
            and re.fullmatch(r"stop:[0-9a-f]{32}", stop["id"])
            and all(type(p) is list and len(p) == 2 and all(type(v) in (int, float) for v in p)
                    for p in (stop["start"], stop["end"]))):
        matches = [i for i, (a, b) in enumerate(zip(loop, loop[1:]))
                   if a == stop["start"] and b == stop["end"]]
        if len(matches) == 1:
            return matches[0]
    raise OutlineError("Missing or changed stop. Reopen the last valid history and select the edge again.",
                       "定位边缺失或已改变。请打开上次有效历史并重新选边。")


def edge_table(spec):
    """References name one directed segment of one canonical design only."""
    loop = spec["plan"]["ops"][0]["points"]
    rows = []
    for i, (a, b) in enumerate(zip(loop, loop[1:])):
        axis = int(a[1] == b[1])
        rows.append({"ref": f"{spec['fingerprint']}:E{i+1}", "axis": "XY"[axis],
                     "mm": a[axis], "start": a[:], "end": b[:]})
    if "stop" in spec["design"]:
        stop = spec["design"]["stop"]
        rows[stop_index(loop, stop, spec["design"]["features"][0]["id"])]["stop_ref"] = stop["id"]
    if "guide" in spec["design"]:
        guide = spec["design"]["guide"]
        rows[stop_index(loop, guide, spec["design"]["features"][0]["id"])]["guide_ref"] = guide["id"]
    return rows


def require_room(points, key, x, y, radius=0, length=0, width=0):
    dist, edge = clearance(points, x, y, length, width)
    if dist-radius < 1-1e-9:
        raise OutlineError(f"{key} · outside or below 1 mm clearance. Move the edge or feature.",
                           f"{key} · 超出轮廓或余量不足 1 mm。请移动边或特征。", edge)
    return dist
