"""Reproduce a local live form comparison. No CAD worker, disk edits or frame-rate claims."""
import argparse
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CASES = (("tray", "channel.offset", "56"), ("mount", "companion.offset", "32"),
         ("bin", "channel.offset", "89"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True)
    for key in ("APPDATA", "LOCALAPPDATA", "HOME", "USERPROFILE", "TMPDIR", "TMP", "TEMP",
                "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        os.environ[key] = str(out)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(ROOT))
    from PySide6.QtCore import Qt, QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget
    from forge import feature_history, features, routing
    from forge.routing_editor import RoutingDialog
    from forge.theme import prepare_fonts

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(out))
    app = QApplication(["Forge"])
    app.setStyle("Fusion")
    prepare_fonts(app)
    parent = QWidget()
    parent.t = lambda en, zh: zh
    evaluate = routing.preview

    def repeated(spec, request):
        # Reference policy on the same code, rebuild source and revalidate output.
        result = evaluate(features.compile_design(spec["design"]), request)
        return features.compile_design(result["design"])

    records = {}
    for name, key, digits in CASES:
        source = ROOT/"examples"/(name+"-pair.features.json")
        raw = source.read_bytes()
        parent.timeline = feature_history.History.unpack(raw)
        history = parent.timeline.pack()  # Standalone examples become a one-revision history.
        doc = parent.timeline.current
        before = features.dumps(doc)
        box = RoutingDialog(parent, doc)
        box.show()
        box.tabs.setCurrentIndex(int(name == "mount"))
        app.processEvents()
        field = box.fields[key]
        assert field.text()[-1] == digits[1] and field.isEnabled() and field.isVisible()
        field.setFocus()
        samples = {"R": [], "P": []}
        results = {}
        try:
            for i, policy in enumerate("RPPRPRRP" * 6):
                routing.preview = evaluate if policy == "P" else repeated
                QTest.keyClick(field, Qt.Key_End)
                QTest.keyClick(field, Qt.Key_Left, Qt.ShiftModifier)
                app.processEvents()
                start = time.perf_counter_ns()
                digit = digits[i % 2]
                QTest.keyClicks(field, digit)
                app.processEvents()
                elapsed = (time.perf_counter_ns()-start)/1e6
                assert box.candidate, box.notice.text()
                row = box.candidate["design"]["routing"][key.split(".")[0]]
                assert row["offset"] == field.text() and field.text().endswith(digit)
                assert box.candidate == results.setdefault(digit, box.candidate)
                if i >= 8:
                    samples[policy].append(elapsed)
        finally:
            routing.preview = evaluate
            box.reject()
        assert len(results) == 2 and all(len(v) == 20 for v in samples.values())
        assert features.dumps(doc) == before == features.dumps(box.candidate["design"])
        assert parent.timeline.pack() == history and source.read_bytes() == raw
        records[name] = samples
        for policy, values in samples.items():
            print(name, policy, "median ms", round(statistics.median(values), 3),
                  "p95 ms", round(sorted(values)[math.ceil(.95*len(values))-1], 3))
    (out/"samples.json").write_text(json.dumps(records), encoding="utf8")


if __name__ == "__main__":
    main()
