"""Signed direction, edge inheritance and finite capsule clearances."""
import copy
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, feature_history as h, features as f, kernel, routing, sketch_linear
from forge.inclined import Spine
from forge.outline import edge_table
from forge.splice import splice


def edit(doc, **changes):
    spec = f.compile_design(doc)
    values = dict(ends="round", axis="inclined", edge=edge_table(spec)[1]["ref"],
                  offset="30", center_y="108", length="60", width="10", depth="6", slope="3:4")
    values.update(changes)
    return routing.apply(doc, dict(revision=spec["fingerprint"], channel=values, window=routing.DEFAULT["window"]))


class Inclined(unittest.TestCase):
    def setUp(self):
        self.base = routing.cable_box()
        self.doc = edit(self.base)

    def test_gap(self):
        line = Spine(170, 108, 50, "3:4")
        self.assertEqual(line.point(-25), (155, 88))
        self.assertEqual(line.distance(170, 70, 0, 60), 0)
        self.assertEqual(line.distance(169, 107, 2, 2), 0)
        self.assertEqual(line.distance(8, 8, 184, 56), 24)
        self.assertAlmostEqual(line.distance(162, 114), 10)
        self.assertAlmostEqual(line.distance(152, 84), 5)
        # Free corner of the rectangular envelope. Opposite slope hits it.
        pocket = dict(x="152", y="125", length="5", width="6", depth="2")
        h.append(self.doc, "pocket", None, pocket)
        with self.assertRaisesRegex(catalog.DesignError, "tie_channel"):
            h.append(edit(self.doc, slope="3:-4"), "pocket", None, pocket)

    def test_limits(self):
        before = f.dumps(self.doc)
        edit(self.doc, offset="21", depth="23", center_y="124")
        stale = edge_table(f.compile_design(self.base))[1]["ref"]
        for change in (dict(slope=None), dict(slope="3:0"), dict(angle="53"), dict(edge=stale),
                       dict(offset="20.999"), dict(center_y="124.001"), dict(center_y="80"),
                       dict(offset="70"), dict(depth="23.001"), dict(length="10.999"),
                       dict(ends="square"), dict(axis="vertical")):
            with self.assertRaises(catalog.DesignError, msg=str(change)):
                edit(self.doc, **change)
        for key in ("slope", "datum", "offset", "axis"):
            bad = copy.deepcopy(self.doc)
            del bad["routing"]["channel"][key]
            with self.assertRaises(catalog.DesignError):
                f.compile_design(bad)
        self.assertEqual(f.dumps(self.doc), before)

    def test_datum_and_history(self):
        rules = self.doc["sketch"]["rules"][:]
        rules[1] = "E2 = 216"
        wide = sketch_linear.apply(self.doc, rules)
        spec = f.compile_design(wide)
        self.assertEqual(spec["routing"]["xyz_lwd_mm"]["tie_channel"], [166, 83, 18, 40, 50, 6])
        req = dict(mode="split", ref=edge_table(spec)[1]["ref"], keep="last", offset="24", width="10", depth="5")
        with self.assertRaises(catalog.DesignError):
            splice(wide, dict(req, keep="first"))
        cut = splice(wide, req)
        self.assertEqual(cut["routing"]["channel"]["datum"]["start"], [216, 34])
        self.assertEqual(splice(cut, dict(mode="merge", ref=edge_table(f.compile_design(cut))[1]["ref"],
                                         keep="last")), wide)
        a = h.History.first(self.base)
        b = a.change(self.doc).move(-1)
        self.assertEqual(json.loads(b.pack())["format"], h.V14)
        self.assertEqual(h.History.unpack(b.pack()).move(1).current, self.doc)
        with TemporaryDirectory() as root:
            store = h.Checkpoints(Path(root))
            prior = store.latest.with_name(store.latest.name.replace("features.v14.", "features.v13."))
            prior.write_bytes(a.pack())
            store.update(b)
            store.update(b.move(1))
            store.latest.write_bytes(b"{")
            self.assertEqual(store.read(), (b, True))
            store.clear()
            self.assertEqual(prior.read_bytes(), a.pack())

    def test_exact_short_span(self):
        doc = edit(self.doc, length="11", slope="3:-4", depth="23")
        spec = f.compile_design(doc)
        with TemporaryDirectory() as root:
            result = kernel.build(spec["plan"], Path(root))
            volume = 200*150*24-184*56*20-24*(34*12+225*math.pi)-23*(10+25*math.pi)
            self.assertAlmostEqual(result["metrics"]["step_volume"], volume, places=6)
            mesh = Path(root, "model.stl").read_bytes()
            routing.verify_channel_stl(spec, mesh)
            with self.assertRaises(catalog.DesignError):
                routing.verify_channel_stl(f.compile_design(edit(doc, length="11", depth="23")), mesh)
