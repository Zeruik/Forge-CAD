"""Measure CPU viewport work on the synthetic catalogue, one part at a time.

Run from a checkout, in separate processes for each device pixel ratio:

    python tools/viewport_bench.py --generate --dpr 1
    python tools/viewport_bench.py --generate --dpr 1.5

--mesh-dir DIR reuses trusted local <part>.json kernel snapshots containing
mesh and metrics, bypassing the native worker. Output is JSON on stdout.
Qt's offscreen paint latency excludes display refresh and compositor time.
Startup starts before imports of Qt and Forge. Window size is in logical pixels.
Warm stationary samples, then orbit and pan drags, each use one forced repaint
per sample. Process CPU time is summed per case. Short cases can round to zero
at the host clock resolution. Signatures cover raw native pixel storage, face
IDs at 1,680 screen points, and live dimension hit regions. Compare pixel
hashes only on the same host, Qt build, font set and scale.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys
from time import perf_counter_ns, process_time_ns


PARTS = ("bracket", "enclosure", "fixture")


def peak_mib():
    """High-water working set of this process only, including Qt."""
    if sys.platform == "win32":
        import ctypes as ct

        class Counters(ct.Structure):
            _fields_ = [
                ("size", ct.c_uint32), ("faults", ct.c_uint32),
                ("peak", ct.c_size_t), ("remaining", ct.c_size_t * 7),
            ]

        value = Counters()
        value.size = ct.sizeof(value)
        if ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1), ct.byref(value), value.size):
            return round(value.peak / (1 << 20), 2)
    elif sys.platform in ("linux", "darwin"):
        import resource
        divisor = 1024 if sys.platform == "linux" else 1 << 20
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / divisor, 2)
    return None


def elapsed(start):
    return round((perf_counter_ns() - start) / 1e6, 3)


def summary(wall, cpu):
    return {
        "p50_ms": round(statistics.median(wall), 3),
        "p95_ms": sorted(wall)[math.ceil(0.95 * len(wall)) - 1],
        "process_cpu_ms": round(sum(cpu), 3),
        "wall_ms": wall,
    }


def measure(view, app, mesh, count):
    """Drive Qt mouse events and exactly one synchronous QWidget repaint per sample."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    def mouse(kind, pos, changed, held):
        event = QMouseEvent(kind, pos, view.mapToGlobal(pos), changed, held, Qt.NoModifier)
        app.sendEvent(view, event)

    def sample(button=None):
        start = QPointF(360, 340)
        if button:
            mouse(QEvent.MouseButtonPress, start, button, button)
        wall, cpu = [], []
        for n in range(1, count + 1):
            point = start + QPointF(6*n, 2*n)
            before = view.paints
            t0 = perf_counter_ns()
            c0 = process_time_ns()
            if button:
                mouse(QEvent.MouseMove, point, Qt.NoButton, button)
            view.repaint()
            cpu.append((process_time_ns() - c0) / 1e6)
            wall.append(elapsed(t0))
            if view.paints != before + 1:
                raise RuntimeError("Unmeasured or duplicate paint event")
        if button:
            if not view._dragging:
                raise RuntimeError("Drag input was ignored")
            mouse(QEvent.MouseButtonRelease, point, button, Qt.NoButton)
            app.processEvents()
        return summary(wall, cpu)

    def signature():
        image = view.grab().toImage()
        frame = view._camera()
        ids = [frame.pick(QPointF(x, y)) for y in range(5, 680, 17)
               for x in range(7, 720, 17)]
        return {
            "pixels_sha256": hashlib.sha256(image.constBits()).hexdigest(),
            "picks_sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
            "dimensions": {k: list(r.getRect()) for k, r in view.dimension_regions.items()},
        }

    view.set_dimensions(True)
    t0 = perf_counter_ns()
    view.set_mesh(mesh)
    prepare = elapsed(t0)
    t1 = perf_counter_ns()
    before = view.paints
    view.repaint()
    first = elapsed(t1)
    if view.paints != before + 1 or not view.dimension_regions:
        raise RuntimeError("Incomplete initial viewport")
    app.processEvents()
    initial = signature()
    static = sample()
    orbit = sample(Qt.LeftButton)
    rotated = signature()
    pan = sample(Qt.RightButton)
    moved = signature()
    return {
        "triangles": len(mesh["triangles"]), "vertices": len(mesh["vertices"]),
        "prepare_ms": prepare, "first_paint_ms": first,
        "static": static, "orbit": orbit, "pan": pan,
        "signatures": [initial, rotated, moved], "process_peak_mib": peak_mib(),
    }


def load_part(kind, directory, runner):
    from forge.catalog import design
    from forge.projects import decode, read_limited
    if directory is None:
        return runner.build(design(kind)).mesh
    limit = 2 << 20
    data = decode(read_limited(directory / (kind + ".json"), limit), limit)
    checks = ("valid", "closed", "step_valid", "stl_valid")
    if any(data["metrics"].get(key) is not True for key in checks):
        raise ValueError("Expected a checked Forge kernel snapshot")
    mesh = data["mesh"]
    if not 0 < len(mesh["triangles"]) <= 10000:
        raise ValueError("Outside the catalogue benchmark size")
    return mesh


def main():
    from contextlib import nullcontext

    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--generate", action="store_true", help="Build samples in a serial CAD worker")
    source.add_argument("--mesh-dir", type=Path, help="Trusted synthetic kernel snapshot directory")
    parser.add_argument("--part", choices=PARTS, help="Run one part instead of all three")
    parser.add_argument("--dpr", type=float, choices=(1, 1.5), default=1)
    parser.add_argument("--frames", type=int, default=20)
    args = parser.parse_args()
    if not 5 <= args.frames <= 40:
        parser.error("--frames must be 5 to 40")
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=str(args.dpr))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    t0 = perf_counter_ns()
    from PySide6.QtCore import qVersion
    from PySide6.QtWidgets import QApplication
    from forge import __version__
    from forge.jobs import Runner
    from forge.projects import encode
    from forge.theme import prepare_fonts
    from forge.viewport import Viewport

    class CountedViewport(Viewport):
        paints = 0

        def paintEvent(self, event):
            super().paintEvent(event)
            self.paints += 1

    app = QApplication(["Forge viewport benchmark"])
    prepare_fonts(app)
    view = CountedViewport()
    view.resize(720, 680)
    view.show()
    app.processEvents()
    boot = elapsed(t0)
    if view.devicePixelRatioF() != args.dpr or app.platformName() != "offscreen":
        raise RuntimeError("Unexpected Qt platform or pixel ratio")
    report = {
        "forge": __version__, "qt": qVersion(), "python": sys.version.split()[0],
        "platform": sys.platform, "backend": app.platformName(), "dpr": args.dpr,
        "logical_size": [view.width(), view.height()], "samples_per_case": args.frames,
        "percentile": "nearest rank P95", "qt_import_to_blank_ms": boot,
        "input": "worker" if args.generate else "snapshot", "parts": {},
    }
    with Runner() if args.generate else nullcontext() as runner:
        for kind in ((args.part,) if args.part else PARTS):
            t1 = perf_counter_ns()
            mesh = load_part(kind, args.mesh_dir, runner)
            read_ms = elapsed(t1)
            digest = hashlib.sha256(encode(mesh)).hexdigest()
            stats = measure(view, app, mesh, args.frames)
            if hashlib.sha256(encode(mesh)).hexdigest() != digest:
                raise RuntimeError("Drawing modified the mesh")
            report["parts"][kind] = dict(stats, source_ms=read_ms, mesh_sha256=digest)
            view.set_mesh(None)
            del mesh
    view.close()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
