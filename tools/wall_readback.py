"""Independent binary STL checks for the wall fixture only. No Forge or CAD imports."""
from collections import Counter
import math
from pathlib import Path
import struct
import sys
import zipfile


def check(folder, name, length, width, xs, ys, datum):
    with zipfile.ZipFile(folder / (name + ".zip")) as z:
        assert z.getinfo("model.stl").file_size <= 4_000_000
        data = z.read("model.stl")
    count, = struct.unpack_from("<I", data, 80)
    assert len(data) == 84 + count*50
    points, terms, edges = set(), [], Counter()
    for record in struct.iter_unpack("<12fH", data[84:]):
        a, b, c = record[3:6], record[6:9], record[9:12]
        points.update((a, b, c))
        edges.update(((a, b), (b, c), (c, a)))
        x, y, z = a
        u, v, w = b
        i, j, k = c
        terms.append(x*(v*k-w*j) + y*(w*i-u*k) + z*(u*j-v*i))
    assert all(n == 1 and edges[b, a] == 1 for (a, b), n in edges.items())
    assert [fn(axis) for fn in (min, max) for axis in zip(*points)] == [0, 0, 0, 160, 98, 16]
    circles = [(x, y, 2) for x in xs for y in ys] + [(*datum, 3)]
    for x, y, radius in circles:
        for z in (0, 10):
            angles = sorted(math.atan2(b-y, a-x) for a, b, c in points
                            if c == z and abs(math.hypot(a-x, b-y)-radius) < 0.0001)
            assert len(angles) > 20, (name, x, y, z)
            assert max(b-a for a, b in zip(angles, angles[1:]+[angles[0]+math.tau])) < 0.31
    expected = 160*98*16 - length*width*6 - 10*math.pi*sum(r*r for _, _, r in circles)
    measured = math.fsum(terms)/6
    assert abs(measured - expected) < 1.1, (name, measured, expected)
    print(name, len(circles), round(measured, 6))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    check(root, "wall-linked", 96, 64, [76, 100], [45, 65], (26, 22))
    check(root, "expanded", 108, 66, [76, 96, 116], [51, 71], (30, 26))
    for revision in ("resumed", "rebuilt"):
        check(root, revision, 104, 66, [72, 92, 112], [51, 71], (30, 26))
