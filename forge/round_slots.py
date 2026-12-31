"""Role-independent checks for semicircular end walls. No native kernel imports."""
import math

from .inclined import rotate

SHAPES = ("round_channel", "vertical_channel", "inclined_channel")


def local_box(op):
    x, y, z = op["origin"]
    length, width, height = op["size"]
    if op["shape"] == "vertical_channel":
        x, y, length, width = y, x, width, length
    return x, y, z, length, width, height-1


def world(op, x, y, z):
    if op["shape"] == "inclined_channel":
        return rotate(op, x, y, z)
    return (y, x, z) if op["shape"] == "vertical_channel" else (x, y, z)


def assign(tools, faces, *, native):
    """Every design end must match exactly one face, with no reuse or extras.

    A STEP face has no local operation ID. Do not use enumeration order, nearest
    neighbours or a tie-breaker. The native result must also have the right owner.
    """
    caps = [face for face in faces if face["type"] == "slot_end"]
    if len(caps) != len(tools)*2:
        raise ValueError("Unexpected or missing channel end half-cylinder.")
    pairs, used = {}, set()
    for tool in tools:
        key = tool["id"]
        # Public plans restrict role names in kernel._validate. The geometry
        # matcher also serves isolated, named single-cut checks such as "pen".
        if not isinstance(key, str) or not key or key in pairs:
            raise ValueError("Missing or repeated channel role.")
        x, y, z, length, width, depth = local_box(tool)
        r, mid = width/2, z+depth/2
        pair = []
        for sign in (-1, 1):
            tip = x if sign < 0 else x+length
            center = world(tool, tip-sign*r, y+r, mid)
            end = world(tool, tip, y+r, mid)
            matches = [face for face in caps
                       if face["inward"] and abs(face["axis"][2]) >= 1-1e-9
                       and abs(face["radius"]-r) < 1e-5 and abs(face["depth"]-depth) < 1e-5
                       and math.dist(face["center"], center) < 1e-5
                       and math.dist(face["tip"], end) < 1e-5]
            if len(matches) != 1 or id(matches[0]) in used or (native and matches[0].get("op") != key):
                raise ValueError(key+" · missing, ambiguous or misattributed channel end.")
            used.add(id(matches[0]))
            pair.append(matches[0])
        pairs[key] = pair
    return pairs


def verify_sections(spec, binary, rims):
    """Account for every horizontal loop of this orthogonal, straight-cut family."""
    from .stl import measure

    mesh = measure(binary)
    ops = spec["plan"]["ops"]
    top = spec["plan"]["bounds"][5]
    bores = spec["reference"]["bores"]
    through = len(bores) + int("window" in spec["routing"])
    if mesh.topology["genus"] != through or mesh.topology["closed_components"] != 1:
        raise ValueError("Unexpected openings in paired layout.")
    links = {}
    for ((axis, sign, z), p, q), count in mesh.boundaries.items():
        if axis != 2:
            continue
        if count != 1 or p in links or (z == 0) != (sign < 0):
            raise ValueError("Ambiguous horizontal boundary.")
        links[p] = q
    loops = []
    while links:
        if len(loops) >= 2*len(ops):
            raise ValueError("Unexpected extra rim.")
        first = next(iter(links))
        ring, p = [], first
        while p in links:
            ring.append(p)
            p = links.pop(p)
        if p != first or len(ring) < 3:
            raise ValueError("Broken horizontal rim.")
        loops.append(ring)

    tol = .0001

    def take(z, accepts):
        found = [i for i, ring in enumerate(loops) if abs(ring[0][2]-z) < tol and accepts(ring)]
        if len(found) != 1:
            raise ValueError("Missing or ambiguous opening.")
        return loops.pop(found[0])

    def polygon(z, points):
        def matches(ring):
            if len(ring) != len(points):
                return False
            start = next((i for i, p in enumerate(ring) if math.dist(p[:2], points[0]) < tol), None)
            return start is not None and any(
                all(math.dist(ring[(start+j*step) % len(ring)][:2], q) < tol
                    for j, q in enumerate(points)) for step in (-1, 1))
        take(z, matches)

    for z in (0, top):
        polygon(z, ops[0]["points"][:-1])
    for op in ops[1:]:
        x, y, floor = op["origin"]
        if op["shape"] == "box":
            a, b = op["size"][:2]
            for z in (max(floor, 0), top):
                polygon(z, [(x, y), (x+a, y), (x+a, y+b), (x, y+b)])
        elif op["shape"] == "cylinder":
            r = op["radius"]
            rings = []
            for z in (0, bores[op["id"]]["depth"]):
                ring = take(z, lambda row: all(abs(math.hypot(u-x, v-y)-r) < tol for u, v, _ in row))
                if any(math.dist(p, q) > .31*r for p, q in zip(ring, ring[1:]+ring[:1])):
                    raise ValueError("Incomplete through bore.")
                rings.append({p[:2] for p in ring})
            if rings[0] != rings[1]:
                raise ValueError("Misaligned through bore.")
        else:
            vertices = rims[op["id"]]
            for z in (floor, top):
                expected = {p for p in vertices if abs(p[2]-z) < tol}
                take(z, lambda ring: set(ring) == expected)
    if loops:
        raise ValueError("Unclaimed horizontal loops.")
    return mesh.volume
