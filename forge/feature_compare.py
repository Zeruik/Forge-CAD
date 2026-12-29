"""Compare an exchange archive with a separately confirmed feature revision.

No external STEP file is passed to a native reader. Only trusted design input
is rebuilt. Face numbers and triangle record order are never feature IDs.
"""

import math
from pathlib import Path

from . import features, stl
from .delivery import read_bundle
from .projects import read_limited, sha


def _missing_rims(bores, expected, actual):
    """Locate changed end rings using the trusted specimen's horizontal edges."""
    missing = {p for (plane, p, q) in expected.boundaries
               if plane[0] == 2 and (plane, p, q) not in actual.boundaries}
    result = {}
    for tag, bore in bores.items():
        x, y, _ = bore["center"]
        r, depth = bore["radius"], bore["depth"]
        # Only assign a difference to a bore here. Mesh comparison itself is exact.
        # XYZ float32 at the 600 mm design limit introduces < 0.0001 mm error.
        if any(min(abs(z), abs(z - depth)) < 0.0001 and abs(math.hypot(u-x, v-y) - r) < 0.0001
               for u, v, z in missing):
            result[tag] = {"xy_mm": [x, y], "diameter_mm": 2*r, "depth_mm": depth}
    return result


def compare(path: Path, design, product):
    """Check against the active product without changing the revision or its files."""
    spec = features.compile_design(design)
    features.receipt(design, product)
    data = read_limited(path, 32 << 20)
    stl.check_zip_directory(data)
    try:
        parts = read_bundle(data, features_only=True)
    except (TypeError, LookupError, ArithmeticError, RecursionError) as exc:
        raise ValueError("Invalid feature archive") from exc
    checks = {
        "active_design": parts.design == spec["design"],
        "step_bytes": parts.step == product.step,
    }
    expected = stl.measure(product.stl)
    actual = expected if parts.stl == product.stl else stl.measure(parts.stl)
    surface = stl.geometry_checks(expected, actual)
    checks.update(surface)
    m = parts.info["metrics"]
    checks["stl_receipt"] = (math.isclose(actual.volume, m["stl_volume"], rel_tol=1e-12, abs_tol=1e-8)
                             and actual.bounds == m["stl_bounds"])
    bores = spec["reference"]["bores"]
    changed = _missing_rims(bores, expected, actual) if not checks["axis_boundaries"] else {}
    return {
        "format": "forge.feature-comparison/1", "matches": all(checks.values()),
        "reference_sha256": product.fingerprint, "archive_sha256": sha(data),
        "same_stl_surface": all(surface.values()),
        "checks": checks, "expected_bores": len(bores), "changed_stl_rims": changed,
        "scope": "Active feature design, exact rebuilt STEP bytes and stored STL geometry. "
                 "No external STEP parsing, file authentication or physical safety assessment.",
    }
