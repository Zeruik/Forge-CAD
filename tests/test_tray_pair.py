"""Prototype-only tests. No changes to the desktop project codec."""
from dataclasses import replace
import math
import unittest

from tools.tray_pair import Mirror, Tray, cases, separation, build
from tools.tray_measure import EXPECTED, analytic, measure, verify
from forge.inclined import Spine


class TrayPair(unittest.TestCase):
    def test_references(self):
        doc = Tray()
        detached = doc.detach()
        self.assertEqual(doc.solve(), detached.solve())
        for original, expected in ((doc, 52), (detached, 48)):
            wide = replace(original, width=216, pen=replace(doc.pen, inset=52))
            pair, _ = wide.solve()
            self.assertEqual((pair["pen"][1].x, pair["pencil"][1].x), (164, expected))
        for bad in (Mirror("pencil"), Mirror(datum="other"), None,
                    replace(detached.pencil, side="gone"), replace(detached.pencil, depth=24),
                    replace(detached.pencil, y=math.nan), replace(detached.pencil, length=12)):
            with self.assertRaises(ValueError):
                replace(doc, pencil=bad).solve()
        with self.assertRaisesRegex(ValueError, "independent"):
            replace(doc, pen=Mirror()).solve()
        self.assertEqual(doc, Tray())

    def test_gap(self):
        # An endpoint-only check misses the central intersection.
        a = Spine(50, 50, 50, "3:4")
        for b, gap in ((Spine(50, 50, 50, "3:-4"), 0), (a, 0),
                       (Spine(86, 98, 50, "3:4"), 10), (Spine(42, 56, 50, "3:4"), 10)):
            self.assertAlmostEqual(separation(a, b), gap)
            self.assertAlmostEqual(separation(b, a), gap)
        doc = Tray()
        # For reflected segments the tips nearest the midline share a Y.
        inset = 100-32*math.cos(math.radians(35.5))-6.5
        valid = replace(doc, pen=replace(doc.pen, inset=inset))
        self.assertAlmostEqual(valid.solve()[1], 1)
        for value in (inset+.001, 100):
            with self.assertRaisesRegex(ValueError, "clearance"):
                replace(doc, pen=replace(doc.pen, inset=value)).solve()

    def test_pair_readback(self):
        for name, tray in cases():
            with self.subTest(name=name):
                stl, step, report = build(tray)
                self.assertIn(b"MANIFOLD_SOLID_BREP", step)
                self.assertAlmostEqual(report["volume"], analytic(EXPECTED[name]), places=6)
                observed = measure(stl)
                verify(observed, EXPECTED[name])
                if name in ("shifted", "reversed"):
                    with self.assertRaisesRegex(ValueError, "unmatched slot"):
                        verify(observed, EXPECTED["linked"])

    def test_bench(self):
        from pathlib import Path
        import subprocess
        import sys
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as temp:
            out = Path(temp)/"tray"
            probe = [sys.executable, "-B", "-m", "tools.tray_probe", str(out)]
            subprocess.run(probe, check=True, timeout=45)
            subprocess.run(probe+["--resume"], check=True, timeout=45)
            subprocess.run([sys.executable, "-B", "-m", "tools.tray_bench", str(out/"export"),
                            "--open", str(out/"restored.json"), "--export"], check=True, timeout=60)
            result = measure((out/"export"/"tray.stl").read_bytes())
            verify(result, (216, (45, 60, -35.5, 6, 7, 76), (164, 60, 35.5, 6, 7, 76)))
            with self.assertRaisesRegex(ValueError, "unmatched slot"):
                verify(result, EXPECTED["wider"])
