"""Read synthetic tray STL by floor-loop connectivity. No Forge, kernel or receipt imports."""
from collections import Counter, defaultdict
import math
from pathlib import Path
import struct
import sys

from tools.wall_readback import inclined_wall

# Width and unordered (X, Y, signed degrees, R, depth, overall length) in mm.
LEFT = (48, 60, -35.5, 6, 7, 76)
RIGHT = (152, 60, 35.5, 6, 7, 76)
EXPECTED = {
    "linked": (200, LEFT, RIGHT),
    "wider": (216, (52, 60, -35.5, 6, 7, 76), (164, 60, 35.5, 6, 7, 76)),
    "independent": (200, (45, 68, -55, 4, 5, 64), RIGHT),
    "shifted": (200, (51, 60, -35.5, 6, 7, 76), (149, 60, 35.5, 6, 7, 76)),
    "reversed": (200, (48, 60, 35.5, 6, 7, 76), RIGHT),
}


def analytic(expected):
    width, *slots = expected
    return width*120*24-sum((math.pi*r*r+2*r*(length-2*r))*d for _, _, _, r, d, length in slots)


def measure(data):
    if not __debug__:
        raise RuntimeError("Run without -O to enable all geometry checks")
    count, = struct.unpack_from("<I", data, 80)
    assert 0 < count < 80000 and len(data) == 84+50*count
    edges, terms = Counter(), []
    for facet in struct.iter_unpack("<12fH", memoryview(data)[84:]):
        a, b, c = facet[3:6], facet[6:9], facet[9:12]
        edges.update(((a, b), (b, c), (c, a)))
        x, y, z = a
        u, v, w = b
        i, j, k = c
        terms.append(x*(v*k-w*j)+y*(w*i-u*k)+z*(u*j-v*i))
    assert all(n == edges[b, a] == 1 for (a, b), n in edges.items())
    vertices = {a for a, b in edges}
    bounds = tuple(fn(axis) for fn in (min, max) for axis in zip(*vertices))
    # Only boundary vertices have a vertical edge to the top. Floor diagonals
    # lack a corresponding top edge. Do not partition by expected X or depth.
    adj = defaultdict(set)
    for a, b in edges:
        if 0 < a[2] == b[2] < 24:
            p, q = (*a[:2], 24), (*b[:2], 24)
            if (a, p) in edges and (b, q) in edges and (p, q) in edges:
                adj[a].add(b)
    assert all(len(v) == 2 for v in adj.values())
    unseen, slots = set(adj), []
    while unseen:
        stack = [unseen.pop()]
        ring = set()
        while stack:
            p = stack.pop()
            ring.add(p)
            for q in adj[p] & unseen:
                stack.append(q)
                unseen.remove(q)
        wall = ring | {(*p[:2], 24) for p in ring}
        x, y, u, v, r, d, length = inclined_wall({(a, b) for a, b in edges if a in wall and b in wall})
        slots.append((x, y, math.degrees(math.atan2(v, u)), r, d, length))
    assert len(slots) == 2
    return bounds, math.fsum(terms)/6, sorted(slots)


def verify(actual, expected):
    bounds, volume, slots = actual
    width, *wanted = expected
    if bounds != (0, 0, 0, width, 120, 24) or abs(volume-analytic(expected)) > 2:
        raise ValueError("bounds or volume")
    for slot in slots:
        matches = [item for item in wanted if math.dist(item, slot) < .0001]
        if len(matches) != 1:
            raise ValueError("unmatched slot")
        wanted.remove(matches[0])
    if wanted:
        raise ValueError("missing slot")


if __name__ == "__main__":
    for name, expected in EXPECTED.items():
        actual = measure((Path(sys.argv[1]) / (name+".stl")).read_bytes())
        verify(actual, expected)
        print(name, *actual)
        if name in ("shifted", "reversed"):
            try:
                verify(actual, EXPECTED["linked"])
            except ValueError as problem:
                assert str(problem) == "unmatched slot"
                print("Rejected", name)
            else:
                raise AssertionError(name)
