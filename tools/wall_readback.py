"""Independent binary STL checks for wall, organizer and plate fixtures. No Forge or CAD imports."""
from collections import Counter
import math
from pathlib import Path
import struct
import sys
import zipfile


def measure(folder, name, bounds, circles, expected, tolerance):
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
    assert [fn(axis) for fn in (min, max) for axis in zip(*points)] == [0, 0, 0, *bounds]
    for x, y, radius, depth in circles:
        for z in (0, depth):
            angles = sorted(math.atan2(b-y, a-x) for a, b, c in points
                            if c == z and abs(math.hypot(a-x, b-y)-radius) < 0.0001)
            assert len(angles) > 20, (name, x, y, z)
            assert max(b-a for a, b in zip(angles, angles[1:]+[angles[0]+math.tau])) < 0.31
    measured = math.fsum(terms)/6
    assert abs(measured - expected) < tolerance, (name, measured, expected)
    print(name, "volume mm3" if not circles else len(circles), round(measured, 6))
    return edges


def transfer(folder):
    for name, left, y, xs in (("transfer-start", 36, 86, (104, 128, 152)),
                              ("transfer-final", 96, 84, (14, 36, 58, 80))):
        path = [(0, 0), (180, 0), (180, 108), (left+48, 108),
                (left+48, 72), (left, 72), (left, 108), (0, 108)]
        holes = [(x, y, 4, 10) for x in xs]
        volume = 10*(180*108 - 48*36 - 16*len(xs)*math.pi)
        edges = measure(folder, name, (180, 108, 10), holes, volume, 3)
        for a, b in zip(path, path[1:]+path[:1]):
            assert ((*a, 0), (*a, 10)) in edges, ("corner", a)
            for z in (0, 10):
                assert ((*a, z), (*b, z)) in edges, ("span", a, b, z)


def check_cuts(edges, cuts, top=8):
    for x, y, z, a, b in cuts:
        corners = [(x, y), (x+a, y), (x+a, y+b), (x, y+b)]
        for u, v in zip(corners, corners[1:]+corners[:1]):
            assert ((*u, z), (*u, top)) in edges, ("wall", u, z)
            for h in (z, top):
                assert ((*u, h), (*v, h)) in edges, ("rim", u, v, h)


def slot_walls(edges, left, right, y, radius, floor, top):
    """Check both complete half-rims, their tangent lines and axial generators."""
    for sign, center in ((-1, left), (1, right)):
        for z in (floor, top):
            points = {a for a, b in edges if a[2] == z and sign*(a[0]-center) >= -1e-5
                      and abs(math.dist(a[:2], (center, y))-radius) < .0001}
            arc = sorted(points, key=lambda a: math.atan2(a[1]-y, sign*(a[0]-center)))
            assert len(arc) >= 12, ("arc", center, y, radius, z)
            assert arc[0] == (center, y-radius, z) and arc[-1] == (center, y+radius, z)
            for a, b in zip(arc, arc[1:]):
                assert (a, b) in edges and math.dist(a, b) < .31*radius, ("gap", a, b)
            for a in arc:
                assert ((*a[:2], floor), (*a[:2], top)) in edges, ("height", a)
    for z in (floor, top):
        for v in (y-radius, y+radius):
            assert ((left, v, z), (right, v, z)) in edges, ("tangent", v, z)


def inclined_wall(edges, top=24, minimum=4):
    """Recover the two tangents from the floor boundary, independent of Forge."""
    # This fixture has only one blind cut with a floor above the storage pocket.
    z = max(a[2] for a, b in edges if minimum < a[2] < top)
    rim = {(a, b) for a, b in edges if a[2] == b[2] == z and (a, (*a[:2], top)) in edges
           and (b, (*b[:2], top)) in edges and ((*a[:2], top), (*b[:2], top)) in edges}
    tangents = [(a, b) for a, b in rim if a[0] < b[0] and math.dist(a, b) > 10]
    assert len(tangents) == 2, "missing straight walls"
    def midpoint(a, b):
        return tuple((v+w)/2 for v, w in zip(a, b))
    left, right = [midpoint(a, b) for a, b in zip(*tangents)]
    r = math.dist(tangents[0][0], left)
    span = math.dist(left, right)
    u, v = ((b-a)/span for a, b in zip(left[:2], right[:2]))
    points = {a for a, b in rim}
    arcs = set()
    for sign, centre in ((-1, left), (1, right)):
        samples = []
        for p in points:
            x, y = p[0]-centre[0], p[1]-centre[1]
            forward = sign*(x*u+y*v)
            if forward >= -.0001:
                assert abs(math.hypot(x, y)-r) < .0001
                samples.append((math.atan2(y*u-x*v, forward), p))
                arcs.add(p)
        samples.sort()
        assert len(samples) > 12
        assert abs(samples[0][0]+math.pi/2) < .0001 and abs(samples[-1][0]-math.pi/2) < .0001
        for (a, p), (b, q) in zip(samples, samples[1:]):
            assert b-a < .31 and (p, q) in rim
    assert points == arcs and len(rim) == 2*len(points)
    return (*midpoint(left, right)[:2], u, v, r, top-z, span+2*r)


def inclined_slots(folder):
    volume = 200*150*24-184*56*20-(34*12+225*math.pi)*24-(500+25*math.pi)*6
    first = (170, 108, .6, .8, 5, 6, 60)
    for name, cx, vy in (("rise", 170, .8), ("fall", 170, -.8), ("translate", 167, .8), ("replay", 170, -.8)):
        edges = measure(folder, name, (200, 150, 24), [(70, 104, 12, 24), (130, 104, 9, 24)], volume, 15)
        check_cuts(edges, [(8, 8, 4, 184, 56), (83, 71, 0, 34, 12)], 24)
        actual = inclined_wall(edges)
        print(name, "centre / unit vector / radius / depth / length", actual)
        assert math.dist(actual, (cx, 108, .6, vy, 5, 6, 60)) < .0001
        if name in ("fall", "translate"):
            assert math.dist(actual, first) > 1
            print("Rejected inclined substitute", name)


    for name, degrees in (("degrees", 35.5), ("mirror", -35.5), ("steep", 80), ("angle-replay", -35.5)):
        edges = measure(folder, name, (200, 150, 24), [(70, 104, 12, 24), (130, 104, 9, 24)], volume, 15)
        check_cuts(edges, [(8, 8, 4, 184, 56), (83, 71, 0, 34, 12)], 24)
        x, y, u, v, radius, depth, length = inclined_wall(edges)
        angle = math.degrees(math.atan2(v, u))
        print(name, "centre, degrees, R, depth, length", x, y, angle, radius, depth, length)
        assert math.dist((x, y, angle, radius, depth, length), (170, 108, degrees, 5, 6, 60)) < .0001
        if name == "mirror":
            assert abs(angle-35.5) > 70


def inherited_slots(folder):
    volume = (216*150-5*10-34*12-225*math.pi)*24 - 184*56*20 - (54*10+25*math.pi)*6
    path = [(0, 0), (216, 0), (216, 24), (211, 24), (211, 34), (216, 34), (216, 150), (0, 150)]
    for name, x in (("notched", 194), ("left", 22)):
        edges = measure(folder, name, (216, 150, 24), [(78, 104, 12, 24), (138, 104, 9, 24)], volume, 15)
        check_cuts(edges, [(8, 8, 4, 184, 56), (91, 71, 0, 34, 12)], 24)
        for a, b in zip(path, path[1:]+path[:1]):
            assert ((*a, 0), (*a, 24)) in edges
            for z in (0, 24):
                assert ((*a, z), (*b, z)) in edges
        rotated = {((b, a, c), (e, d, f)) for (a, b, c), (d, e, f) in edges}
        slot_walls(rotated, 81, 135, x, 5, 18, 24)
        try:
            slot_walls(rotated, 81, 135, 216-x, 5, 18, 24)
        except AssertionError as exc:
            assert exc.args == (("arc", 81, 216-x, 5, 18),)
        else:
            raise AssertionError("Accepted opposite datum")
    print("Rejected opposite datum")


def vertical_slots(folder):
    # Independent drawing. Transpose only for the rim walk, never for signed volume.
    for name, span, x, low, high, radius, floor in (
            ("side", 200, 180, 80, 132, 4, 19),
            ("vertical", 216, 194, 81, 135, 5, 18),
            ("displaced", 216, 197, 81, 135, 5, 18)):
        volume = span*150*24 - 184*56*20 - 34*12*24 - 225*math.pi*24
        volume -= ((high-low)*2*radius + math.pi*radius**2)*(24-floor)
        edges = measure(folder, name, (span, 150, 24),
                        [(span/2-30, 104, 12, 24), (span/2+30, 104, 9, 24)], volume, 15)
        check_cuts(edges, [(8, 8, 4, 184, 56), (span/2-17, 71, 0, 34, 12)], 24)
        swapped = {((b, a, c), (e, d, f)) for (a, b, c), (d, e, f) in edges}
        slot_walls(swapped, low, high, x, radius, floor, 24)
        if name == "displaced":
            try:
                slot_walls(swapped, low, high, 194, radius, floor, 24)
            except AssertionError as err:
                assert err.args == (("arc", 81, 194, 5, 18),)
                print("Rejected shifted vertical slot")
            else:
                raise AssertionError("Accepted displaced vertical slot")


def slots(folder):
    # Drawing in millimetres. No receipt, feature graph, mesh ordering or CAD bindings.
    for name, pitch, left, right, y, r, floor in (
            ("round-first", 60, 63, 137, 127, 3, 21),
            ("round-final", 76, 53, 147, 128, 5, 18),
            ("round-shift", 76, 53, 147, 131, 5, 18)):
        volume = 200*150*24 - 184*56*20 - 34*12*24 - 225*math.pi*24
        volume -= ((right-left)*2*r + math.pi*r*r)*(24-floor)
        edges = measure(folder, name, (200, 150, 24),
                        [(100-pitch/2, 104, 12, 24), (100+pitch/2, 104, 9, 24)], volume, 15)
        check_cuts(edges, [(8, 8, 4, 184, 56), (83, 71, 0, 34, 12)], 24)
        slot_walls(edges, left, right, y, r, floor, 24)
        if name == "round-final":
            for wrong in ((128, 4, 18), (128, 5, 19)):
                try:
                    slot_walls(edges, left, right, *wrong, 24)
                except AssertionError as err:
                    assert err.args[0][0] == "arc"
                else:
                    raise AssertionError("Accepted wrong radius or floor")
        if name == "round-shift":
            try:
                slot_walls(edges, left, right, 128, r, floor, 24)
            except AssertionError as err:
                assert err.args == (("arc", 53, 128, 5, 18),)
                print("Rejected shifted round channel")
            else:
                raise AssertionError("Accepted displaced round channel")


def cable_box(folder):
    pocket = (8, 8, 4, 184, 56)
    window = (77, 73, 0, 46, 12)
    channel = (48, 124, 18, 104, 6)
    for name, cuts in (("box-off", [pocket]), ("box-channel", [pocket, channel]),
                       ("box-tuned", [pocket, window, channel]),
                       ("box-restored", [pocket, window, channel]),
                       ("box-shift", [pocket, window, channel])):
        expected = 200*150*24 - 24*math.pi*(12**2+9**2)
        expected -= sum(a*b*(24-z) for x, y, z, a, b in cuts)
        edges = measure(folder, name, (200, 150, 24), [(62, 104, 12, 24), (138, 104, 9, 24)], expected, 15)
        if name == "box-shift":
            try:
                check_cuts(edges, cuts, 24)
            except AssertionError as exc:
                if exc.args != (("wall", (8, 8), 4),):
                    raise
                cuts[0] = (11, 8, 4, 184, 56)
                print("Rejected shifted storage pocket")
            else:
                raise AssertionError("Missed shifted storage pocket")
        check_cuts(edges, cuts, 24)
        # Count all straight vertical walls outside the two measured circular rims.
        vertical = {(x, y, z) for (x, y, z), (u, v, h) in edges
                    if x == u and y == v and z < h == 24
                    and all(abs(math.dist((x, y), (cx, 104))-r) > .0001 for cx, r in ((62, 12), (138, 9)))}
        assert vertical == {(x+i, y+j, z) for x, y, z, a, b in [(0, 0, 0, 200, 150), *cuts]
                            for i in (0, a) for j in (0, b)}, name


def ports(folder, shifted=False, routing=False):
    # Drawing dimensions only. Do not read the document or receipt.
    cases = (("pair", 180, 86, 66, 114, 48, 12, 8),
             ("desk-wide", 210, 80, 81, 129, 42, 12, 8),
             ("desk-final", 210, 80, 74, 136, 46, 13, 9))
    if routing:
        cases = (("route", *cases[0][1:]), ("route-final", *cases[-1][1:]),
                 ("route-shift", *cases[-1][1:]))
    for name, w, floor, left, right, y, rl, rr in cases:
        if shifted and name != "desk-final":
            continue
        outline = [(0, 0), (w, 0), (w, 100), (w/2+54, 100), (w/2+54, floor),
                   (w/2-54, floor), (w/2-54, 100), (0, 100)]
        volume = 8*(100*w - 108*(100-floor) - math.pi*(18+rl**2+rr**2))
        cuts = []
        if routing:
            cuts = ([(73, 15, 0, 34, 12), (56, 68, 5, 68, 6)] if name == "route" else
                    [(85, 13, 0, 40, 14), (62, 66, 4, 86, 8)])
            volume -= sum(a*b*(8-z) for _, _, z, a, b in cuts)
        edges = measure(folder, name, (w, 100, 8), [], volume, 6)
        if name == "route-shift":
            try:
                check_cuts(edges, cuts)
            except AssertionError as exc:
                if exc.args != (("wall", (85, 13), 0),):
                    raise
                cuts[0] = (85, 16, 0, 40, 14)
                print("Rejected shifted window at (85,13)")
            else:
                raise AssertionError("Missed shifted window")
        check_cuts(edges, cuts)
        for a, b in zip(outline, outline[1:]+outline[:1]):
            for z in (0, 8):
                assert ((*a, z), (*b, z)) in edges
        # Extract vertical generators without assuming a particular facet order.
        rims = {(x, v) for (x, v, z), (X, V, Z) in edges
                if (x, v, z, Z) == (X, V, 0, 8)}
        assert set(outline) <= rims
        rims -= set(outline)
        for x, v, z, a, b in cuts:
            if z == 0:
                rims -= {(x, v), (x+a, v), (x+a, v+b), (x, v+b)}
        if shifted:
            assert not any(abs(math.dist(p, (74, 46))-13) < 0.0001 for p in rims)
            y += 3
        expected = [(12, 12, 3), (168, 12, 3), (left, y, rl), (right, y, rr)]
        for x, v, radius in expected:
            ring = {p for p in rims if abs(math.dist(p, (x, v))-radius) < 0.0001}
            assert len(ring) >= 20, (name, x, v, radius)
            angles = sorted(math.atan2(b-v, a-x) for a, b in ring)
            assert max(b-a for a, b in zip(angles, angles[1:]+[angles[0]+math.tau])) < .31
            for z in (0, 8):
                assert sum(a[:2] in ring and b[:2] in ring and a[2] == b[2] == z
                           for a, b in edges) == 2*len(ring)
            rims -= ring
        assert not rims
        if shifted:
            print("Rejected shifted left port and verified both at Y=49")
        print("Ports verified", name, expected, "depth 8")


def splice(folder):
    # Coordinates from the fixture drawing. Width changes leave the three bores fixed.
    for name, width, a, b, c, d, u, v in (
            ("notched", 220, 186, 150, 70, 34, 126, 102),
            ("wider", 240, 196, 160, 80, 44, 136, 112),
            ("flush", 240, 196, 160, 80, 44, None, None)):
        slot = [(u, 100), (u, 84), (v, 84), (v, 100)] if u else []
        path = ([(0, 0), (width, 0), (width, 100), (a, 100), (a, 74), (b, 74), (b, 100)]
                + slot + [(c, 100), (c, 74), (d, 74), (d, 100), (0, 100)])
        holes = [(x, 20, 4, 10) for x in (30, 100, 170)]
        volume = 10*(width*100 - 2*36*26 - (384 if slot else 0) - 48*math.pi)
        edges = measure(folder, name, (width, 100, 10), holes, volume, 3)
        for p, q in zip(path, path[1:]+path[:1]):
            assert ((*p, 0), (*p, 10)) in edges, ("corner", p)
            for z in (0, 10):
                assert ((*p, z), (*q, z)) in edges, ("span", p, q, z)


def dimensions(folder):
    # Plate and cut coordinates from the fixture drawing, independent of the solver.
    for name, width, a, b, c, d, y in (("bound", 200, 168, 136, 64, 32, 70),
                                       ("solved", 220, 186, 150, 70, 34, 74)):
        path = [(0, 0), (width, 0), (width, 100), (a, 100), (a, y), (b, y),
                (b, 100), (c, 100), (c, y), (d, y), (d, 100), (0, 100)]
        holes = [(x, 20, 4, 10) for x in (30, 100, 170)]
        volume = 10*(width*100 - 2*(a-b)*(100-y) - 48*math.pi)
        edges = measure(folder, name, (width, 100, 10), holes, volume, 3)
        for u, v in zip(path, path[1:]+path[:1]):
            assert ((*u, 0), (*u, 10)) in edges, ("corner", u)
            for z in (0, 10):
                assert ((*u, z), (*v, z)) in edges, ("span", u, v, z)


def jaws(folder, name, left, split=False):
    right = left+48
    notch = [(right, 96), (right+12, 96), (right+12, 84), (right, 84)] if split else []
    path = ([(0, 0), (180, 0), (180, 108), (right, 108)] + notch +
            [(right, 72), (left, 72), (left, 108), (0, 108)])
    holes = [(x, 22, 4, 10) for x in (24, 60, 96, 132)]
    volume = 10*(180*108 - 48*36 - 144*split - 64*math.pi)
    edges = measure(folder, name, (180, 108, 10), holes, volume, 3)
    for a, b in zip(path, path[1:]+path[:1]):
        assert ((*a, 0), (*a, 10)) in edges, ("corner", a)
        for z in (0, 10):
            assert ((*a, z), (*b, z)) in edges, ("span", a, b, z)


def bench(folder, name, count=3, right=False, floor=82, split=False):
    """180 × 108 bench stop. All dimensions independent of the archive receipt."""
    side = [(180, 36), (168, 36), (168, 72), (180, 72)] if right else []
    inner = [(100, floor), (100, floor-12), (80, floor-12), (80, floor)] if split else []
    path = ([(0, 0), (180, 0)] + side + [(180, 108), (120, 108), (120, floor)] +
            inner + [(60, floor), (60, 108), (0, 108)])
    area = 180*108 - 60*(108-floor) - 12*36*right - 12*20*split
    holes = [(24+36*i, 22, 3, 10) for i in range(count)]
    edges = measure(folder, name, (180, 108, 10), holes, 10*(area-9*math.pi*count), 2)
    for a, b in zip(path, path[1:]+path[:1]):
        assert ((*a, 0), (*a, 10)) in edges, ("corner", a)
        for z in (0, 10):
            assert ((*a, z), (*b, z)) in edges, ("span", a, b, z)


def orthogonal(folder):
    holes = [(25, 25, 3, 7), (25, 61, 3, 7), (72, 48, 4, 12), (124, 70, 4, 12)]
    for name, right in (("top", 144), ("side", 110), ("access", 118)):
        notch = [] if right == 144 else [(144, 30), (right, 30), (right, 60), (144, 60)]
        boundary = [(0, 0), (144, 0)] + notch + [(144, 90), (96, 90), (96, 54), (48, 54), (48, 90), (0, 90)]
        expected = 12*(144*90 - 48*36 - 30*(144-right)) - 30*66*5 - math.pi*510
        edges = measure(folder, name, (144, 90, 12), holes, expected, 2)
        for poly, floor in ((boundary, 0), ([(10, 12), (40, 12), (40, 78), (10, 78)], 7)):
            for a, b in zip(poly, poly[1:] + poly[:1]):
                assert ((*a, floor), (*a, 12)) in edges
                for z in (floor, 12):
                    assert ((*a, z), (*b, z)) in edges


def saddle(folder):
    # Independent fixture dimensions. Confirm both boundary wires and vertical
    # edges so a different polygon with the same volume cannot pass.
    for name, length, width, a, b, c, d in (
            ("first", 140, 84, 32, 24, 20, 30),
            ("trimmed", 140, 84, 38, 26, 26, 26),
            ("grown", 156, 92, 38, 26, 26, 26)):
        outline = [(0, 0), (length-a, 0), (length, b), (length, width-d), (length-c, width), (0, width)]
        pocket = [(12, 12), (62, 12), (62, 72), (12, 72)]
        twice_area = sum(x*v-y*u for (x, y), (u, v) in zip(outline, outline[1:] + outline[:1]))
        expected = 5*twice_area - 50*60*4 - 428*math.pi
        holes = [(30, 24, 3, 6), (30, 60, 3, 6), (length-20, 20, 4, 10), (length-20, width-20, 4, 10)]
        edges = measure(folder, name, (length, width, 10), holes, expected, 2)
        for poly, floor in ((outline, 0), (pocket, 6)):
            for start, end in zip(poly, poly[1:] + poly[:1]):
                assert ((*start, floor), (*start, 10)) in edges
                for z in (floor, 10):
                    assert ((*start, z), (*end, z)) in edges


def check(folder, name, length, width, xs, ys, datum):
    circles = [(x, y, 2, 10) for x in xs for y in ys] + [(*datum, 3, 10)]
    expected = 160*98*16 - length*width*6 - 10*math.pi*sum(r*r for _, _, r, _ in circles)
    measure(folder, name, (160, 98, 16), circles, expected, 1.1)


def organizer(folder):
    for name, right in (("matched", 4), ("split", 2.5)):
        circles = [(x, y, 4, 6) for x in (22, 60) for y in (26, 64)]
        circles.extend((x, 30, right, 8) for x in (90, 100, 110))
        circles.append((130, 55, 3, 8))
        expected = 150*90*20 - 62*70*14 - 60*70*12 - math.pi*(384 + 24*right**2 + 72)
        # Allow for inscribed triangulated cylinders. Check both rings independently.
        measure(folder, name, (150, 90, 20), circles, expected, 3.0)


def paired_cases():
    """Analytical drawings in mm. Never read design or receipt data for expected geometry."""
    def tray(wide, split=False, shifted=False):
        width = 232 if wide else 226
        a = (198 if wide else 190, 117, -42, 5, 7, 64)
        b = ((44 if shifted else 42), 114, 47, 4, 9, 56) if wide else (36, 117, 42, 5, 7, 64)
        ports = [(width/2-35, 109, 10, 22), (width/2+35, 109, 8, 22)]
        return (width, 162, 22), ports, [(10, 10, 6, 206, 54), (width/2-19, 75, 0, 38, 12)], (b, a), split

    def mount(changed):
        holes = [(x, y, 2.5, 12) for x in (12, 156) for y in (12, 98)]
        holes.extend([(58, 34, 5, 12), (110, 34, 7, 12)])
        b = (32, 70 if changed else 62, 27.5, 4, 7 if changed else 6, 44)
        return (168, 110, 12), holes, [], (b, (136, 66, -58, 5, 4.5, 42)), False

    def bins(x):
        holes = [(76, 95, 6, 18), (118, 95, 6, 18), (50, 31, 3, 5)]
        slots = ((x, 93, -62.5, 4.5, 11, 52), (194-x, 93, 62.5, 4.5, 11, 52))
        return (194, 132, 18), holes, [(x, 8, 5, 84, 46) for x in (8, 102)], slots, False

    return {"linked": tray(False), "detached": tray(False), "wide": tray(True),
            "split": tray(True, True), "reopened": tray(True, True), "wrong": tray(True, shifted=True),
            "mount-pair": mount(False), "mount-edited": mount(True),
            "bin-pair": bins(29), "bins-edited": bins(32)}


def pair_volume(bounds, holes, cuts, slots, split):
    total = math.prod(bounds) - (4*10*bounds[2] if split else 0)
    total -= sum(math.pi*r*r*d for x, y, r, d in holes)
    total -= sum(a*b*(bounds[2]-z) for x, y, z, a, b in cuts)
    total -= sum((math.pi*r*r+2*r*(length-2*r))*depth for x, y, angle, r, depth, length in slots)
    return total


def paired(folder, names=None):
    cases = paired_cases()
    found = {}
    for name in names or cases:
        bounds, holes, cuts, slots, split = cases[name]
        volume = pair_volume(*cases[name])
        edges = measure(folder, name, bounds, holes, volume, volume*.00008)
        w, h, top = bounds
        check_cuts(edges, cuts, top)
        if split:
            for a, b in (((w, 24), (w-4, 24)), ((w-4, 24), (w-4, 34)), ((w-4, 34), (w, 34))):
                for z in (0, top):
                    assert ((*a, z), (*b, z)) in edges
        # Count handles independently of the design and the CAD worker.
        euler = len({p for p, q in edges}) - len(edges)//2 + len(edges)//3
        assert euler == 2-2*(len(holes)+sum(z == 0 for _, _, z, _, _ in cuts))
        found[name] = []
        for side, expected in enumerate(slots):
            half = {(p, q) for p, q in edges if (p[0] > w/2) == (q[0] > w/2) == bool(side)}
            x, y, u, v, r, d, length = inclined_wall(half, top, 0)
            actual = x, y, math.degrees(math.atan2(v, u)), r, d, length
            assert math.dist(actual, expected) < .0001, (name, actual, expected)
            found[name].append(actual)
        print("Paired STL", name, "Euler", euler, "expected mm3", round(volume, 6),
              "B/A", [[round(x, 4) for x in row] for row in found[name]])
    if "wrong" in found and "wide" in found:
        assert pair_volume(*cases["wrong"]) == pair_volume(*cases["wide"])
        assert math.dist(found["wide"][1], found["wrong"][1]) < .0001
        assert abs(found["wrong"][0][0]-found["wide"][0][0]-2) < .0001
        print("Rejected equal-volume 2 mm B displacement")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if sys.argv[2:] == ["--paired"]:
        paired(root)
        sys.exit(0)
    if sys.argv[2:] == ["--inclined"]:
        inclined_slots(root)
        sys.exit(0)
    if sys.argv[2:] == ["--vertical"]:
        vertical_slots(root)
        inherited_slots(root)
        sys.exit(0)
    if sys.argv[2:] == ["--round"]:
        slots(root)
        sys.exit(0)
    if sys.argv[2:] == ["--cable"]:
        cable_box(root)
        sys.exit(0)
    if sys.argv[2:] == ["--routing"]:
        ports(root, routing=True)
        sys.exit(0)
    if sys.argv[2:] in (["--ports"], ["--shifted-ports"]):
        ports(root, sys.argv[2] == "--shifted-ports")
        sys.exit(0)
    if sys.argv[2:] == ["--shifted-notch"]:
        try:
            splice(root)
        except AssertionError as exc:
            if exc.args != (("span", (150, 100), (126, 100), 0),):
                raise
            print("Rejected shifted top span")
            sys.exit(0)
        raise AssertionError("Missed shifted notch")
    if "--splice" in sys.argv[2:]:
        splice(root)
        if sys.argv[2:] == ["--splice"]:
            sys.exit(0)
    if "--dimensions" in sys.argv[2:]:
        dimensions(root)
        if sys.argv[2:] == ["--dimensions"]:
            sys.exit(0)
    if "--transfer" in sys.argv[2:]:
        transfer(root)
        if sys.argv[2:] == ["--transfer"]:
            sys.exit(0)
    if "--jaws" in sys.argv[2:]:
        jaws(root, "jaw-base", 36)
        jaws(root, "jaw-moved", 96)
        jaws(root, "jaw-split", 96, True)
    if "--bench" in sys.argv[2:]:
        bench(root, "renumbered", 4, True)
        bench(root, "located", 4, True, 74)
        bench(root, "reselected", 4, True, 74, True)
    if "--outline" in sys.argv[2:]:
        orthogonal(root)
    if "--taper" in sys.argv[2:]:
        saddle(root)
    if "--organizer" in sys.argv[2:]:
        organizer(root)
        for name, length in (("joined", 128), ("longer", 144)):
            bores = [(x, y, 4, 12) for x in (32, 42) for y in (18, 54)]
            bores.append((length-18, 36, 2, 12))
            measure(root, name, (length, 72, 12), bores, length*72*12 - 816*math.pi, 3.0)
    check(root, "wall-linked", 96, 64, [76, 100], [45, 65], (26, 22))
    check(root, "expanded", 108, 66, [76, 96, 116], [51, 71], (30, 26))
    for revision in ("resumed", "rebuilt"):
        check(root, revision, 104, 66, [72, 92, 112], [51, 71], (30, 26))
