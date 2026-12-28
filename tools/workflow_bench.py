"""Compare matched three-field edits in the actual Forge desktop workbench.

    python -B tools/workflow_bench.py --out .work/workflow/run-01 --repeats 4

Use a fresh output directory. Contains synthetic projects, exported bundles,
isolated application settings and workflow.json. Run one copy at a time.
Qt sends real widget events offscreen, without human reading or typing delays.
The measurements describe this automation on this host. No human study or
comparison with another CAD product is implied.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import ctypes as ct
import io
import json
import math
import os
from pathlib import Path
from statistics import median
import sys
import time
import zipfile


TASKS = {
    "bracket": ({"length": 110, "width": 62, "spacing": 72},
                "Set length to 110 mm, width to 62 mm and hole pitch to 72 mm"),
    "enclosure": ({"length": 132, "thickness": 4, "boss_height": 12},
                  "Set length to 132 mm, wall thickness to 4 mm and boss height to 12 mm"),
    "fixture": ({"length": 156, "gap": 64, "jaw": 18},
                "Set length to 156 mm, jaw opening to 64 mm and jaw thickness to 18 mm"),
}
ROUTES = ("manual", "rules")
MIB = 1 << 20
# A failed check carries a stable label, never exception text or host details.
class Check(Exception):
    pass


def require(ok, code):
    if not ok:
        raise Check(code)


def available():
    if sys.platform == "win32":
        class Memory(ct.Structure):
            _fields_ = [("size", ct.c_uint32), ("load", ct.c_uint32),
                        ("total", ct.c_uint64), ("free", ct.c_uint64), ("rest", ct.c_uint64 * 5)]

        memory = Memory()
        memory.size = ct.sizeof(memory)
        require(ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(memory)), "memory-query")
        return memory.free
    if sys.platform == "linux":
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    return None


def preflight():
    free = available()
    require(free is None or free > 1024 * MIB, "available-memory-under-1-GiB")
    return None if free is None else round(free / MIB, 2)


class Counters(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("faults", ct.c_uint32), ("peak", ct.c_size_t),
                ("rest", ct.c_size_t * 7)]


def usage(child=None):
    """Cumulative CPU milliseconds and lifetime high-water resident MiB."""
    if sys.platform == "win32":
        # Use only handles already held by this workbench and its own CAD worker.
        handle = ct.c_void_p(-1 if child is None else int(child._handle))
        mem = Counters()
        mem.size = ct.sizeof(mem)
        peak = cpu = None
        if ct.windll.psapi.GetProcessMemoryInfo(handle, ct.byref(mem), mem.size):
            peak = round(mem.peak / MIB, 2)
        times = [ct.c_uint64() for _ in range(4)]
        if ct.windll.kernel32.GetProcessTimes(handle, *(ct.byref(t) for t in times)):
            cpu = (times[2].value + times[3].value) / 10000
        return cpu, peak
    if sys.platform == "linux":
        proc = Path("/proc") / ("self" if child is None else str(child.pid))
        try:
            fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
            cpu = (int(fields[11]) + int(fields[12])) * 1000 / os.sysconf("SC_CLK_TCK")
            peak = next(x for x in (proc / "status").read_text().splitlines() if x.startswith("VmHWM:"))
            return cpu, round(int(peak.split()[1]) / 1024, 2)
        except (OSError, ValueError, StopIteration, IndexError):
            pass
    return (time.process_time_ns() / 1e6 if child is None else None), None


def sample(window=None):
    child = window.runner._child if window else None
    ui_cpu, ui_peak = usage()
    worker_cpu, worker_peak = usage(child) if child else (None, None)
    return time.perf_counter_ns(), child, ui_cpu, worker_cpu, ui_peak, worker_peak


def interval(a, b):
    def delta(i):
        return None if a[i] is None or b[i] is None else round(b[i] - a[i], 3)

    state = "warm" if a[1] is b[1] else ("first" if a[1] is None else "restarted")
    return {
        "wall_ms": round((b[0] - a[0]) / 1e6, 3),
        "ui_cpu_ms": delta(2),
        "worker_cpu_ms": delta(3) if state == "warm" else (b[3] if state == "first" else None),
        "ui_peak_mib": b[4], "worker_peak_mib": b[5], "worker": state,
    }


def combine(*counts):
    return {key: sum(c[key] for c in counts) for key in counts[0]}


def distribution(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return {"n": len(values), "min": min(values), "median": round(median(values), 3), "max": max(values)}


def summarize(report):
    rows = report["trials"]
    result = {
        "planned": len(TASKS) * len(ROUTES) * report["repeats"],
        "attempted": len(rows), "passed": sum(t["passed"] for t in rows),
        "invalid_rejected": sum(t.get("invalid_rejected", False) for t in rows),
        "corrected": sum(t.get("corrected", False) for t in rows),
        "reopened": sum(t.get("reopened", False) for t in rows),
        "undone": sum(t.get("undone", False) for t in rows),
        "pairs": len(report["pairs"]), "identical_pairs": sum(p["equal"] for p in report["pairs"]),
    }
    for kind in (*TASKS, "all"):
        by_route = result[kind] = {}
        for route in ROUTES:
            cohort = [t for t in rows if t["passed"] and t["route"] == route
                      and kind in ("all", t["kind"])]
            if not cohort:
                continue
            by_route[route] = {
                name + "_ms": distribution(t[name]["wall_ms"] for t in cohort)
                for name in ("input", "build", "export", "total", "reopen", "undo")
            }
            for key in ("ui_cpu_ms", "worker_cpu_ms"):
                by_route[route][key] = distribution(t["total"][key] for t in cohort)
    return result


def checkpoint():
    report["summary"] = summarize(report)
    tmp = out / ".workflow.tmp"
    tmp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(out / "workflow.json")


def wait_for(condition, seconds=15):
    until = time.monotonic() + seconds
    while not condition():
        require(time.monotonic() < until, "event-timeout")
        QTest.qWait(5)
    app.processEvents()


def members(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


class Driver:
    def __init__(self, window):
        self.w = window
        self.trial = None
        self.stage = "startup"

    @contextmanager
    def phase(self, name):
        self.stage = name
        counts = self.counts = {"clicks": 0, "shortcuts": 0, "text_entries": 0, "characters": 0}
        start = sample(self.w)
        try:
            yield
        finally:
            self.trial[name] = {**interval(start, sample(self.w)), "events": counts}

    def click(self, widget, point=None):
        require(widget is not None and widget.isVisible() and widget.isEnabled(), "unavailable-control")
        point = point or widget.rect().center()
        require(widget.visibleRegion().contains(point), "clipped-control")
        self.counts["clicks"] += 1
        QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, point)

    def replace(self, field, text):
        self.click(field)
        QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
        self.counts["shortcuts"] += 1
        if text:
            QTest.keyClicks(field, text)
            self.counts["text_entries"] += 1
            self.counts["characters"] += len(text)
        else:
            QTest.keyClick(field, Qt.Key_Backspace)
            self.counts["shortcuts"] += 1
        require(field.text() == text, "text-entry")

    def choose_file(self, control, filename, *, opening=False):
        """Drive the real Qt modal loop. No native file chooser or fake export target."""
        timer = QTimer()
        deadline = time.monotonic() + 25
        dialog_error = []
        typed = confirmed = False

        def respond():
            nonlocal typed, confirmed
            modal = app.activeModalWidget()
            try:
                require(time.monotonic() < deadline, "file-dialog-timeout")
                if modal is None or not modal.isVisible():
                    return
                if isinstance(modal, QMessageBox):
                    require(opening and not typed, "unexpected-confirmation")
                    self.click(modal.button(QMessageBox.Discard))
                    return
                require(isinstance(modal, QFileDialog), "unexpected-dialog")
                require(Path(modal.directory().absolutePath()).resolve() == out, "dialog-directory")
                if not typed:
                    self.replace(modal.findChild(QLineEdit, "fileNameEdit"), filename)
                    typed = True
                elif not confirmed:
                    box = modal.findChild(QDialogButtonBox)
                    button = box.button(QDialogButtonBox.Open if opening else QDialogButtonBox.Save)
                    if button and button.isEnabled():
                        confirmed = True
                        self.click(button)
            except Exception as exc:
                dialog_error.append(exc)
                timer.stop()
                if modal:
                    modal.reject()
                else:
                    app.exit(2)

        timer.timeout.connect(respond)
        timer.start(10)
        try:
            self.click(*control)
        finally:
            timer.stop()
        if dialog_error:
            raise dialog_error[0]
        require(confirmed and (out / filename).is_file(), "file-not-confirmed")

    def done(self, expected, previous=None):
        w = self.w
        wait_for(lambda: not w.runner.busy, 180)
        require(w.product and w.product is not previous and not w.notice.isVisible(), "build-failed")
        require(w.timeline.current == expected and w.product.fingerprint == w.timeline.fingerprint,
                "wrong-design")
        metrics = w.product.metrics
        require(metrics["solids"] == 1 and all(metrics[k] is True for k in
                ("closed", "valid", "step_valid", "stl_valid", "probes_valid")), "unverified-product")
        require(metrics["bore_count"] == metrics["step_bore_count"], "bore-count")
        # Include a synchronous paint of the newly committed model.
        w.view.repaint()
        require(w.view.dimension_regions, "missing-dimensions")

    def invalid_request(self, route):
        w = self.w
        before, product, ledger = w.timeline, w.product, list(w.runner.ledger.events)
        if route == "manual":
            self.replace(w.inspector.fields["length"], "100 kg")
            self.click(w.inspector.action)
            require(w.inspector.failure.isVisible(), "invalid-field-accepted")
            self.click(w.inspector.reset)
        else:
            self.replace(w.prompt, "Set length to 100 kg")
            self.click(w.send)
            require(w.notice.isVisible() and not app.activeModalWidget(), "invalid-prompt-accepted")
            self.click(w.dismiss)
            self.replace(w.prompt, "")
        app.processEvents()
        require(not w.runner.busy and w.timeline == before and w.product is product
                and not w.inspector.dirty and ledger == list(w.runner.ledger.events), "invalid-mutated-state")
        self.trial["invalid_rejected"] = True

    def run_one(self, kind, route, attempt):
        w = self.w
        updates, prompt = TASKS[kind]
        initial = catalog.design(kind)
        target = catalog.design(kind, updates)
        reference = catalog.plan(target)
        prefix = f"{kind[:3]}-{attempt:02d}-{route[0]}"
        row = self.trial = {"kind": kind, "route": route, "pair": attempt, "passed": False}
        report["trials"].append(row)
        self.stage = "preflight"
        row["free_mib"] = preflight()
        checkpoint()

        with self.phase("setup"):
            previous = w.product
            self.choose_file((w.open_button,), kind + ".json", opening=True)
            self.done(initial, previous)
            require(len(w.timeline.revisions) == 1, "unexpected-history")
        base = w.timeline
        original = (w.product.step, w.product.stl)
        with self.phase("negative"):
            self.invalid_request(route)
        # Exclude setup and the invalid input probe from the matched timing.
        first = sample(w)
        with self.phase("input"):
            if route == "manual":
                for field, value in updates.items():
                    self.replace(w.inspector.fields[field], str(value))
                require(w.inspector.dirty, "unchanged-editor")
                approve = w.inspector.action
            else:
                self.replace(w.prompt, prompt)
                self.click(w.send)
                wait_for(lambda: app.activeModalWidget() is not None)
                review = app.activeModalWidget()
                require(review.objectName() == "proposal", "proposal-missing")
                labels = {label.text() for label in review.findChildren(QLabel)}
                require(all(f"{initial['params'][k]:g}   →   {v:g}" in labels for k, v in updates.items()),
                        "proposal-diff")
                approve = review.findChild(QPushButton, "approve")
            require(w.timeline == base and not w.runner.busy, "unapproved-edit")

        with self.phase("build"):
            previous = w.product
            self.click(approve)
            self.done(target, previous)
            require(w.timeline == base.change(target), "wrong-history")
        row["corrected"] = True
        row["worker_timings"] = w.product.timings.copy()
        with self.phase("export"):
            self.click(w.export_button)
            wait_for(lambda: isinstance(app.activePopupWidget(), QMenu))
            menu = app.activePopupWidget()
            action = next(a for a in menu.actions() if "ZIP" in a.text())
            self.choose_file((menu, menu.actionGeometry(action).center()), prefix + ".zip")
            data = (out / (prefix + ".zip")).read_bytes()
            loaded, receipt = check_bundle(data)
            require(loaded == w.timeline and receipt["metrics"] == w.product.metrics, "bundle-mismatch")
            files = members(data)
            require(files["model.step"] == w.product.step and files["model.stl"] == w.product.stl
                    and files["design.forge"] == w.timeline.pack(), "archive-bytes")
        row["total"] = interval(first, sample(w))
        row["total"]["events"] = combine(*(row[name]["events"] for name in ("input", "build", "export")))
        row["edit_events"] = combine(row["input"]["events"], row["build"]["events"])
        metrics = w.product.metrics
        errors = {
            "solid_mm3": abs(metrics["volume"] - reference["volume"]),
            "step_mm3": abs(metrics["step_volume"] - reference["volume"]),
            "stl_relative": metrics["stl_relative_error"],
            "stl_max_mm": metrics["stl_max_error_mm"],
            "step_bounds_mm": max(abs(a - b) for a, b in zip(metrics["step_bounds"], reference["bounds"])),
        }
        row["geometry"] = {
            "design_sha256": w.timeline.fingerprint, "metrics_sha256": sha(encode(metrics)),
            "mesh_sha256": sha(encode(w.product.mesh)), "bounds_mm": metrics["bounds"],
            "analytic_mm3": reference["volume"], "solid_mm3": metrics["volume"],
            "step_mm3": metrics["step_volume"], "stl_mm3": metrics["stl_volume"],
            "bores": metrics["bore_count"], "facets": metrics["stl_facets"], "errors": errors,
        }
        row["artifacts"] = {name: {"bytes": len(blob), "sha256": sha(blob)}
                            for name, blob in {**files, "bundle.zip": data}.items()}

        with self.phase("save"):
            self.choose_file((w.save_button,), prefix + ".forge")
            require((out / (prefix + ".forge")).read_bytes() == files["design.forge"], "saved-bytes")
        with self.phase("reopen"):
            previous = w.product
            self.choose_file((w.open_button,), prefix + ".forge", opening=True)
            self.done(target, previous)
            require(w.timeline == loaded and w.product.metrics == metrics
                    and w.product.step == files["model.step"] and w.product.stl == files["model.stl"],
                    "reopen-mismatch")
            row["reopened"] = True
        with self.phase("undo"):
            previous = w.product
            self.click(w.undo)
            self.done(initial, previous)
            require(w.timeline.cursor == 0 and w.timeline.fingerprint == base.fingerprint
                    and (w.product.step, w.product.stl) == original, "undo-mismatch")
            row["undone"] = True
        row["passed"] = True
        checkpoint()
        print(kind, route, attempt, "ms", row["total"]["wall_ms"], flush=True)
        return row, data

    def run(self):
        w = self.w
        self.done(catalog.design("bracket"))
        report["startup"] = interval(startup, sample(w))
        report["startup"]["worker_timings"] = w.product.timings.copy()
        report["logical_size"] = [w.width(), w.height()]
        report["device_pixel_ratio"] = w.devicePixelRatioF()
        require(app.platformName() == "offscreen" and not w.recovery, "unexpected-environment")
        for kind in TASKS:
            (out / (kind + ".json")).write_bytes(encode(catalog.design(kind)))
        parts = list(TASKS)
        for i in range(args.repeats):
            offset = i % len(parts)
            for kind in parts[offset:] + parts[:offset]:
                routes = ROUTES if (i + parts.index(kind)) % 2 == 0 else ROUTES[::-1]
                (a, left), (b, right) = [self.run_one(kind, route, i + 1) for route in routes]
                self.stage = "compare"
                first, second = members(left), members(right)
                matches = {name: first[name] == second[name] for name in first}
                matches["bundle.zip"] = left == right
                geometry = a["geometry"] == b["geometry"]
                pair = {"kind": kind, "pair": i + 1, "first": routes[0], "geometry_equal": geometry,
                        "identical_bytes": matches, "equal": geometry and all(matches.values())}
                report["pairs"].append(pair)
                if not pair["equal"]:
                    report["failures"].append({"stage": self.stage, "kind": kind, "pair": i + 1,
                                               "code": "pair-mismatch"})
                checkpoint()


def failure(exc):
    # Never serialize exception messages, widget contents, user names or paths.
    item = {"code": exc.args[0] if isinstance(exc, Check) else type(exc).__name__,
            "stage": driver.stage if driver else "startup"}
    if driver:
        if driver.trial:
            item.update({k: driver.trial[k] for k in ("kind", "pair", "route")})
        events = driver.w.runner.ledger.events
        if events:
            item["last_worker_state"] = events[-1]["state"]
    report["failures"].append(item)
    report["status"] = "failed"
    print("FAILED", json.dumps(item), flush=True)


def drive():
    global driver
    try:
        window = next(w for w in app.topLevelWidgets() if isinstance(w, Workbench))
        driver = Driver(window)
        driver.run()
        report["status"] = "failed" if report["failures"] else "passed"
    except Exception as exc:
        failure(exc)
    finally:
        if driver:
            driver.w.runner.close()
        app.exit(0 if report["status"] == "passed" else 1)


def run():
    global app, driver, report, out, startup, args
    global Qt, QTimer, QTest, QApplication, QDialogButtonBox, QFileDialog, QLabel
    global QLineEdit, QMenu, QMessageBox, QPushButton, Workbench, catalog, encode, sha, check_bundle
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New directory for local evidence")
    parser.add_argument("--repeats", type=int, choices=range(1, 6), default=4)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    state = out / "state"
    state.mkdir()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.chdir(out)
    for key in ("HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "XDG_DATA_HOME",
                "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "TEMP", "TMP", "TMPDIR"):
        os.environ[key] = str(state)
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1")
    driver = None
    report = {
        "format": "forge.workflow/1", "status": "running", "repeats": args.repeats,
        "platform": sys.platform, "python": sys.version.split()[0], "backend": "Qt offscreen",
        "tasks": {kind: {"edit_mm": target, "rules_input": prompt} for kind, (target, prompt) in TASKS.items()},
        "method": {
            "comparison": "Three direct field replacements vs one offline request and proposal approval.",
            "order": "Rotate part order and alternate the first route by part and repeat.",
            "startup": "Before importing Qt and Forge through default bracket verification and repaint. OS cache uncontrolled.",
            "setup": "Open a fresh catalogue JSON via the workbench. One serial worker is reused.",
            "negative": "Reject 100 kg as length, verify no job or state change, reset. The next valid edit tests recovery.",
            "input": "First focus click through staged fields or visible, checked proposal.",
            "build": "Rebuild or approve click through verified B-rep, STEP/STL readback and viewport repaint.",
            "export": "Export menu click through Qt ZIP save, disk reread, bundle validation and member byte checks.",
            "total": "First valid focus click through checked ZIP. Excludes setup, negative, save, reopen and undo.",
            "follow_up": "Separately save and reopen the project, rebuild and compare. Undo to original geometry.",
            "events": "Click counts one pointer click. Shortcut counts Ctrl+A or Backspace. A text entry is one string. Characters count text only.",
            "cpu": "Process CPU ms. UI includes driver. Worker sampled on owned handle. Clock resolution may yield zero.",
            "peaks": "Separate lifetime process high-water resident MiB at phase end. Never sum as a simultaneous peak.",
            "statistics": "Min, median and max of completed trials. Each pair compares geometry, members and whole ZIP.",
            "limits": "Automated machine latency only. No human productivity, external CAD or hardware comparison.",
        },
        "trials": [], "pairs": [], "failures": [],
    }
    try:
        report["free_mib"] = preflight()
        checkpoint()
        startup = sample()
        from PySide6.QtCore import Qt, QSettings, QTimer, qVersion
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import (
            QApplication, QDialogButtonBox, QFileDialog, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
        )
        from forge import __version__, catalog
        from forge.__main__ import main
        from forge.app import Workbench
        from forge.delivery import check_bundle
        from forge.projects import encode, sha

        report.update(forge=__version__, qt=qVersion())
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(state))
        QApplication.setAttribute(Qt.AA_DontUseNativeDialogs)
        app = QApplication(["Forge"])
        def fatal(kind, exc, traceback):
            failure(exc)
            app.exit(2)
        sys.excepthook = fatal
        QTimer.singleShot(0, drive)
        code = main(["gui", "--private", "--language", "en"])
        require(code == 0 or report["failures"], "unexpected-exit")
    except Exception as exc:
        failure(exc)
    finally:
        checkpoint()
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(run())
