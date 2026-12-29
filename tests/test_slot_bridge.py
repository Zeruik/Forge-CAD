"""Candidate-only tests. Never create or overwrite production projects."""
from copy import deepcopy
from dataclasses import replace
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools.slot_bridge import A, B, Bridge, Edit, assign, build, features, fixture, history
from tools.wall_readback import check_cuts, inclined_wall, measure


def read_pair(stl, left, right):
    """Fixture oracle using the two separated half-planes, without any design metadata."""
    volume = 200*150*24-184*56*20-24*(34*12+225*math.pi)-12*(500+25*math.pi)
    with TemporaryDirectory() as temp:
        with ZipFile(Path(temp)/"pair.zip", "x") as stream:
            stream.writestr("model.stl", stl)
        edges = measure(Path(temp), "pair", (200, 150, 24), [(70, 104, 12, 24), (130, 104, 9, 24)], volume, 15)
    check_cuts(edges, [(8, 8, 4, 184, 56), (83, 71, 0, 34, 12)], 24)
    for cx, angle in ((left, 35.5), (right, -35.5)):
        half = {(a, b) for a, b in edges if (a[0] < 100) == (b[0] < 100) == (cx < 100)}
        x, y, u, v, radius, depth, length = inclined_wall(half)
        actual = (x, y, math.degrees(math.atan2(v, u)), radius, depth, length)
        print("STL x y angle R depth length", actual)
        if math.dist(actual, (cx, 108, angle, 5, 6, 60)) > .0001:
            raise ValueError("Wrong position or shape")
    return volume


class Migration(unittest.TestCase):
    def test_bound_source_and_redo(self):
        source = fixture()
        root = Bridge.open(source)
        before = root.pack()
        legacy = history.History.unpack(source)
        self.assertEqual(root.plan()[0], features.compile_design(legacy.current)["plan"])
        with self.assertRaises(ValueError):
            Bridge.open(legacy.move(-1).pack())
        linked = root.preview(Edit("31", "mirror"))
        detached = linked.preview(Edit("31", "34"))
        pending = detached.move(-1)
        loaded = Bridge.open(source, pending.pack())
        self.assertEqual(loaded.move(1), detached)
        self.assertEqual(loaded.move(-1).plan(), root.plan())
        self.assertEqual(loaded.move(-1).move(1), loaded)
        self.assertEqual(loaded.preview(Edit("32", "mirror")).rows[-1], Edit("32", "mirror"))
        self.assertEqual(len(loaded.preview(Edit("32", "mirror")).rows), 3)
        with self.assertRaises(ValueError):
            history.History.unpack(pending.pack())
        with self.assertRaises(ValueError):
            Bridge.open(history.History.first(legacy.current).pack(), pending.pack())
        with self.assertRaises(ValueError):
            Bridge.open(source, pending.pack().replace(b'"34"', b'"35"'))
        corrupt = replace(pending, rows=pending.rows[:-1]+(Edit("31", "50"),))
        with self.assertRaisesRegex(ValueError, "companion.*port_left"):
            Bridge.open(source, corrupt.pack())
        for row, reason in ((Edit("50", "mirror"), "port_right"), (Edit("30", "170"), "midline"),
                            (Edit("30", "50"), "port_left"), (Edit("mirror", "mirror"), "offset")):
            with self.assertRaisesRegex(ValueError, reason):
                root.preview(row)
        self.assertEqual(root.pack(), before)
        self.assertEqual(legacy.pack(), source)

    def test_assignment(self):
        linked = Bridge.open(fixture()).preview(Edit("31", "mirror"))
        plan, _ = linked.plan()
        plan["ops"][-2:] = reversed(plan["ops"][-2:])
        _, stl, volume, faces = build(plan)
        self.assertAlmostEqual(volume, read_pair(stl, 31, 169), places=6)
        with self.assertRaisesRegex(ValueError, "position"):
            read_pair(stl, 34, 168)
        ops = plan["ops"][-2:]
        caps = [f for f in faces if f["type"] == "slot_end"]
        pairs = assign(ops[::-1], caps[::-1], native=False)
        self.assertEqual(set(pairs), {A, B})
        self.assertTrue(all(c["center"][0] > 100 for c in pairs[A]))
        duplicate = deepcopy(caps[0])
        duplicate["center"][0] += 1e-7
        for bad in (caps[:-1], caps+[duplicate], caps[:-1]+[duplicate]):
            with self.assertRaises(ValueError):
                assign(ops, bad, native=False)
        with self.assertRaises(ValueError):
            assign([ops[0], ops[0]], caps, native=False)
        with self.assertRaises(ValueError):
            assign(ops, [dict(face, op=A) for face in caps], native=True)
        with self.assertRaises(ValueError):
            assign([ops[0], dict(ops[0], id=ops[1]["id"])], caps, native=False)

    def test_panel(self):
        with TemporaryDirectory() as tmp:
            source, out = Path(tmp)/"old.json", Path(tmp)/"bench"
            original = fixture()
            source.write_bytes(original)
            probe = [sys.executable, "-B", "-m", "tools.slot_probe", source, out]
            subprocess.run(probe, check=True, timeout=60)
            subprocess.run(probe+["--resume"], check=True, timeout=60)
            subprocess.run([sys.executable, "-B", "-m", "tools.slot_bridge", source,
                            "--edits", out/"final.json", "--export", out/"result"], check=True, timeout=60)
            self.assertEqual(source.read_bytes(), original)
            read_pair((out/"result/tray.stl").read_bytes(), 34, 168)
