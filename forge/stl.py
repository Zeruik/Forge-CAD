"""Offline comparison of Forge binary STL surfaces, shared by the CLI and editor."""

from collections import Counter
from dataclasses import dataclass
import math
import struct

_FACET = struct.Struct("<12fH")
_HEADER = b"Forge | TechABJ | Coordinates in millimetres".ljust(80)
_MAX_FACETS = 60_000


class Invalid(ValueError):
    """Only fixed diagnostic codes are printed, never paths or archive content."""


def _require(condition, code):
    if not condition:
        raise Invalid(code)


def _oriented(a, b, c):
    """A cyclic shift keeps the ordering of vertices around the face."""
    return min((a, b, c), (b, c, a), (c, a, b))


def _topology(links, faces):
    # links[a][b] = c for oriented triangles (a,b,c). Every vertex must
    # have a single closed fan. This also pairs each edge with its reverse.
    seen = set()
    pending = [next(iter(links))]
    while pending:
        vertex = pending.pop()
        if vertex in seen:
            continue
        seen.add(vertex)
        around = links[vertex]
        start = current = next(iter(around))
        for i in range(len(around)):
            current = around.get(current)
            _require(current is not None, "open_edge")
            _require((current == start) == (i + 1 == len(around)), "invalid_vertex_fan")
        pending.extend(around)
    _require(len(seen) == len(links), "disconnected_mesh")
    edges = 3 * faces // 2
    chi = len(links) - edges + faces
    _require(faces % 2 == 0 and chi <= 2 and chi % 2 == 0, "invalid_euler")
    return {"vertices": len(links), "edges": edges, "facets": faces,
            "euler": chi, "genus": 1 - chi // 2, "closed_components": 1}


@dataclass
class Mesh:
    vertices: set
    triangles: Counter
    non_axis: Counter
    boundaries: Counter
    topology: dict
    volume: float
    bounds: list


def measure(data: bytes) -> Mesh:
    _require(len(data) >= 84 and data[:80] == _HEADER, "stl_header")
    count, = struct.unpack_from("<I", data, 80)
    _require(0 < count <= _MAX_FACETS and len(data) == 84 + count * _FACET.size, "stl_size")
    triangles, non_axis, boundaries = Counter(), Counter(), Counter()
    points, links, terms = {}, {}, []
    for record in _FACET.iter_unpack(memoryview(data)[84:]):
        _require(record[-1] == 0 and all(abs(x) <= 10_000 for x in record[:12]), "stl_record")
        # Intern the stored binary32 points. No snapping or tolerance-based merging.
        a, b, c = (points.setdefault(p, p) for p in (record[3:6], record[6:9], record[9:12]))
        u, v, w = (b[i] - a[i] for i in range(3))
        x, y, z = (c[i] - a[i] for i in range(3))
        normal = (v*z - w*y, w*x - u*z, u*y - v*x)
        size = math.hypot(*normal)
        _require(size and all(abs(record[i] - normal[i] / size) < 1e-5 for i in range(3)),
                 "degenerate_or_bad_normal")
        terms.append(math.sumprod(a, normal))
        face = _oriented(a, b, c)
        triangles[face] += 1
        # Plane membership uses equal coordinates, not an approximate STL normal.
        axis = next((i for i in range(3) if a[i] == b[i] == c[i]), None)
        if axis is None:
            non_axis[face] += 1
        else:
            plane = (axis, 1 if normal[axis] > 0 else -1, a[axis])
        for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
            fan = links.setdefault(p, {})
            _require(q not in fan, "repeated_directed_edge")
            fan[q] = r
            if axis is not None:
                # Cancel only opposite internal edges on the same oriented plane.
                if (plane, q, p) in boundaries:
                    del boundaries[plane, q, p]
                else:
                    boundaries[plane, p, q] += 1
    topology = _topology(links, count)
    volume = math.fsum(terms) / 6
    _require(volume > 0, "inverted_or_empty")
    bounds = [fn(p[i] for p in points) for fn in (min, max) for i in range(3)]
    return Mesh(set(points), triangles, non_axis, boundaries, topology, volume, bounds)


def check_zip_directory(data):
    # Bound central-directory work before ZipFile allocates its per-entry objects.
    # Forge writes four files in a conventional single-disk ZIP without a comment.
    _require(len(data) >= 42, "zip_size")
    magic, disk, start, here, total, size, offset, comment = struct.unpack_from("<4s4H2IH", data, -22)
    _require(magic == b"PK\x05\x06" and disk == start == comment == 0 and here == total == 4
             and size <= 4096 and offset + size == len(data) - 22
             and data[-42:-38] != b"PK\x06\x07", "zip_directory")


def geometry_checks(x, y):
    """Compare surfaces while allowing different diagonals on axis-aligned planes."""
    return {
        "vertices": x.vertices == y.vertices,
        "non_axis_triangles": x.non_axis == y.non_axis,
        "axis_boundaries": x.boundaries == y.boundaries,
        "topology": x.topology == y.topology,
        "stl_volume": math.isclose(x.volume, y.volume, rel_tol=1e-12, abs_tol=1e-8),
    }
