"""Vertical pencil recess in a synthetic desktop cable tray."""
import copy
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, feature_history as h, features as f, kernel, routing, sketch_linear
from forge.splice import splice
from forge.outline import edge_table


def edge(doc, i):
    return edge_table(f.compile_design(doc))[i]["ref"]


def edit(doc, i=1, **changes):
    channel = dict(routing.SIDE, axis="vertical", ends="round", edge=edge(doc, i))
    channel.update(changes)
    return routing.apply(doc, dict(revision=f.compile_design(doc)["fingerprint"],
                                   window=routing.DEFAULT["window"], channel=channel))


class VerticalChannel(unittest.TestCase):
    def setUp(self):
        self.box = routing.cable_box()
        self.side = edit(self.box)

    def test_reference(self):
        original = f.dumps(self.side)
        rules = self.side["sketch"]["rules"][:]
        rules[1] = "E2 = 216"
        wide = sketch_linear.apply(self.side, rules)
        self.assertEqual(f.compile_design(wide)["routing"]["xyz_lwd_mm"]["tie_channel"],
                         [192, 76, 19, 8, 60, 5])
        req = dict(mode="split", ref=edge(wide, 1), keep="last", offset="24", width="10", depth="6")
        split = splice(wide, req)
        self.assertEqual(split["routing"]["channel"]["datum"]["start"], [216, 34])
        with self.assertRaises(catalog.DesignError):
            splice(wide, dict(req, keep="first"))
        self.assertEqual(splice(split, dict(mode="merge", ref=edge(split, 1), keep="last")), wide)
        self.assertEqual(f.dumps(self.side), original)
        self.assertEqual(f.compile_design(edit(wide, 3))["routing"]["xyz_lwd_mm"]["tie_channel"][0], 16)

    def test_invalid(self):
        before = f.dumps(self.side)
        for change in (dict(i=0), dict(edge=edge(self.box, 1)), dict(center_y="90"),
                       dict(offset="70"), dict(offset="4.99"), dict(length="8.99"),
                       dict(center_y="120"), dict(axis="diagonal"), dict(depth="24"),
                       dict(ends="square"), dict(datum={})):
            with self.assertRaises(catalog.DesignError, msg=str(change)):
                edit(self.side, **change)
        edit(self.side, offset="5", length="9")
        fake = copy.deepcopy(self.side)
        fake["routing"]["channel"]["datum"]["start"][1] = 1
        with self.assertRaises(catalog.DesignError):
            f.compile_design(fake)
        self.assertEqual(f.dumps(self.side), before)

    def test_recovery_and_geometry(self):
        old = routing.apply(self.box, dict(revision=f.compile_design(self.box)["fingerprint"],
                                          channel=dict(routing.DEFAULT["channel"], ends="round")))
        a = h.History.first(old)
        b = a.change(self.side).move(-1)
        self.assertEqual(json.loads(b.pack())["format"], h.V13)
        self.assertEqual(h.History.unpack(b.pack()).move(1).current, self.side)
        with TemporaryDirectory() as root:
            store = h.Checkpoints(Path(root))
            prior = store.latest.with_name(store.latest.name.replace("features.v15.", "features.v12."))
            prior.write_bytes(a.pack())
            store.update(b)
            store.update(b.move(1))
            store.latest.write_bytes(b"{")
            self.assertEqual(store.read(), (b, True))
            store.clear()
            self.assertEqual(prior.read_bytes(), a.pack())
        with TemporaryDirectory() as root:
            spec = f.compile_design(self.side)
            result = kernel.build(spec["plan"], Path(root))
            volume = 200*150*24 - 184*56*20 - 24*(34*12+225*math.pi) - 5*(52*8+16*math.pi)
            self.assertAlmostEqual(result["metrics"]["step_volume"], volume, places=6)
            mesh = Path(root, "model.stl").read_bytes()
            routing.verify_channel_stl(spec, mesh)
            with self.assertRaises(catalog.DesignError):
                routing.verify_channel_stl(f.compile_design(edit(self.side, offset="23")), mesh)
