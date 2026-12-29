"""Compare two Forge ZIP exports, offline, without importing CAD or UI libraries.

    python -I -B -S tools/compare_exports.py left.zip right.zip [--strict]

Exit 0 requires matching active designs, identical STEP bytes and the stated
mesh checks. --strict also requires identical STL bytes. Exit 1 means a
difference, 2 means invalid input. History and receipt differences are reported
separately. The JSON contains no local paths. STEP geometry is not parsed here.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import struct
import sys
import zipfile
import zlib

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from forge.delivery import read_bundle
from forge.plugins import compile_design
from forge.projects import read_limited

from forge.stl import (
    Invalid, Mesh, _FACET, _HEADER, _oriented, _require, check_zip_directory, geometry_checks,
    measure as _mesh,
)

_MAX_ZIP = 32 << 20
_SCOPE = ("Forge binary STL at stored coordinates, exact directed plane edges, "
          "signed volume and mesh topology. STEP bytes only. No check for "
          "self-intersections, arbitrary surface equivalence or physical safety.")


def _near(value, expected, *, rel=1e-8, absolute=1e-6):
    return type(value) in (int, float) and math.isclose(value, expected, rel_tol=rel, abs_tol=absolute)


def _bounds(value, expected, tolerance):
    return (type(value) is list and len(value) == len(expected)
            and all(_near(a, b, rel=0, absolute=tolerance) for a, b in zip(value, expected)))


def _check_metrics(info, spec, mesh):
    m = info["metrics"]
    plan = spec["plan"]
    _require(info["unit"] == "mm" and info["recipe"] == spec["recipe"]
             and info["kernel"] == spec["kernel"]
             and info["operations"] == [op["id"] for op in plan["ops"]]
             and _near(info["reference_volume"], plan["volume"]), "receipt_design")
    _require(type(m["solids"]) is int and m["solids"] == 1
             and all(m[key] is True for key in ("valid", "closed", "probes_valid", "step_valid", "stl_valid"))
             and all(_near(m[prefix + "volume"], plan["volume"])
                     and _bounds(m[prefix + "bounds"], plan["bounds"], 1e-5)
                     for prefix in ("", "step_")), "receipt_solid")
    _require(type(m["stl_facets"]) is int and m["stl_facets"] == mesh.topology["facets"]
             and _near(m["stl_volume"], mesh.volume, rel=1e-12, absolute=1e-8)
             and _bounds(m["stl_bounds"], mesh.bounds, 0)
             and _bounds(mesh.bounds, plan["bounds"], 0.0101)
             and abs(mesh.volume / m["volume"] - 1) <= 0.0005, "receipt_mesh")


@dataclass
class Export:
    info: dict
    project: bytes
    step: bytes
    stl: bytes
    mesh: Mesh

    def summary(self):
        metrics = self.info["metrics"]
        return {"design_sha256": self.info["design_sha256"], "sha256": self.info["sha256"],
                "topology": self.mesh.topology, "bounds_mm": self.mesh.bounds,
                "non_axis_triangles": self.mesh.non_axis.total(),
                "axis_planes": len({plane for plane, _, _ in self.mesh.boundaries}),
                "axis_boundary_edges": self.mesh.boundaries.total(),
                "volume_mm3": {"reference": self.info["reference_volume"],
                               "solid_receipt": metrics["volume"],
                               "step_receipt": metrics["step_volume"], "stl": self.mesh.volume}}


def _load(path: Path) -> Export:
    data = read_limited(path, _MAX_ZIP)
    check_zip_directory(data)
    timeline, info, project, step, stl = read_bundle(data)
    _require(step.startswith(b"ISO-10303-21;") and step.rstrip().endswith(b"END-ISO-10303-21;")
             and b"MANIFOLD_SOLID_BREP(" in step and b"SI_UNIT(.MILLI.,.METRE.)" in step,
             "step_envelope")
    mesh = _mesh(stl)
    _check_metrics(info, compile_design(timeline.current), mesh)
    return Export(info, project, step, stl, mesh)


def _difference(a, b):
    def count(items):
        return items.total() if isinstance(items, Counter) else len(items)
    return {"left_only": count(a - b), "right_only": count(b - a)}


def _records(stl):
    return Counter(stl[i:i + _FACET.size] for i in range(84, len(stl), _FACET.size))


def compare(left: Path, right: Path, *, strict=False) -> dict:
    a, b = _load(left), _load(right)
    x, y = a.mesh, b.mesh
    surface = geometry_checks(x, y)
    same = {
        "active_design": a.info["design_sha256"] == b.info["design_sha256"],
        "project_bytes": a.project == b.project,
        "receipt_metrics": a.info["metrics"] == b.info["metrics"],
        "step_bytes": a.step == b.step, "stl_bytes": a.stl == b.stl,
        "stl_record_multiset": _records(a.stl) == _records(b.stl),
        **surface,
    }
    differences = {"stl_volume_right_minus_left_mm3": y.volume - x.volume}
    for label, first, second in (
        ("vertices", x.vertices, y.vertices),
        ("oriented_triangles", x.triangles, y.triangles),
        ("non_axis_triangles", x.non_axis, y.non_axis),
        ("axis_boundaries", x.boundaries, y.boundaries),
    ):
        if label not in same:
            same[label] = first == second
        differences[label] = _difference(first, second)
    mesh_match = all(surface.values())
    if same["stl_bytes"]:
        result = "identical_bytes"
    elif same["stl_record_multiset"]:
        result = "record_order_only"
    elif same["oriented_triangles"]:
        result = "same_oriented_multiset"
    elif mesh_match:
        result = "axis_planes_same_boundary"
    else:
        result = "different"
    return {
        "format": "forge.export-comparison/1", "strict": strict, "scope": _SCOPE,
        "matches": (same["active_design"] and same["step_bytes"] and mesh_match
                    and (not strict or same["stl_bytes"])),
        "stl_comparison": result, "same": same, "differences": differences,
        "left": a.summary(), "right": b.summary(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare two Forge ZIP exports without extracting them.",
                                     epilog="Exit 0 for matching checks, 1 for differences, 2 for invalid input.")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--strict", action="store_true", help="also require identical STL bytes")
    args = parser.parse_args(argv)
    try:
        report = compare(args.left, args.right, strict=args.strict)
    except (OSError, ValueError, TypeError, ArithmeticError, LookupError, RecursionError,
            struct.error, zipfile.BadZipFile, zlib.error) as exc:
        code = str(exc) if isinstance(exc, Invalid) else "invalid_or_unreadable_bundle"
        print(json.dumps({"error": code}), file=sys.stderr)
        return 2
    print(json.dumps(report, allow_nan=False, indent=2, sort_keys=True))
    return 0 if report["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
