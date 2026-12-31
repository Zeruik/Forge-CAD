"""Synthetic cable tray. Native kernel and independent drawing checks."""
import copy
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, feature_history as h, features as f, kernel, ports, routing, sketch_linear
from forge.splice import splice
from forge.outline import edge_table


def edit(doc, **changes):
    channel = dict(routing.DEFAULT["channel"], ends="round")
    channel.update(changes)
    return routing.apply(doc, dict(revision=f.compile_design(doc)["fingerprint"],
                                   window=routing.DEFAULT["window"], channel=channel))


class RoundChannel(unittest.TestCase):
    def setUp(self):
        self.box = routing.cable_box()
        self.curved = edit(self.box)

    def test_schema_history_and_reversal(self):
        self.assertEqual(edit(self.curved, ends="square"), self.box)
        self.assertEqual(self.curved["format"], f.V12)
        with self.assertRaises(catalog.DesignError):
            routing.apply(self.curved, dict(revision=f.compile_design(self.curved)["fingerprint"],
                                            **routing.DEFAULT))
        for bad in (dict(self.curved, format=f.V11), dict(self.box, format=f.V12)):
            with self.assertRaises(catalog.DesignError):
                f.compile_design(bad)
        a = h.History.first(self.box)
        b = a.change(self.curved).move(-1)
        self.assertEqual(json.loads(b.pack())["format"], h.V12)
        self.assertEqual(h.History.unpack(b.pack()).move(1).current, self.curved)
        with TemporaryDirectory() as root:
            store = h.Checkpoints(Path(root))
            prior = store.latest.with_name(store.latest.name.replace("features.v16.", "features.v11."))
            prior.write_bytes(a.pack())
            self.assertEqual(store.read(), (None, False))
            store.update(b)
            store.update(b.move(1))
            store.latest.write_bytes(b"{")
            self.assertEqual(store.read(), (b, True))
            store.clear()
            self.assertEqual(prior.read_bytes(), a.pack())

    def test_port_identity_on_resize_and_splice(self):
        rules = self.curved["sketch"]["rules"][:]
        rules[1] = "E2 = 22 cm"
        wide = sketch_linear.apply(self.curved, rules)
        spec = f.compile_design(wide)
        self.assertEqual(spec["routing"]["xyz_lwd_mm"]["tie_channel"], [70, 124, 21, 80, 6, 3])
        ref = edge_table(spec)[2]["ref"]
        split = splice(wide, dict(mode="split", ref=ref, keep="last", offset="24", width="10", depth="8"))
        self.assertEqual(split["ports"]["rules"][2], "Y - E7 = -46")
        self.assertEqual(f.compile_design(split)["routing"], spec["routing"])
        self.assertEqual(splice(split, dict(mode="merge", ref=edge_table(f.compile_design(split))[2]["ref"],
                                            keep="last")), wide)

    def test_capsule_clearance_and_atomicity(self):
        before = f.dumps(self.curved)
        for bad in (dict(ends="oval"), dict(width="0"), dict(depth="23.01"), dict(radius="3"),
                    dict(rise="42.01"), dict(rise="15.99"), dict(extension=None)):
            with self.assertRaises(catalog.DesignError, msg=str(bad)):
                edit(self.curved, **bad)
        edit(self.curved, rise="42", depth="23")
        edit(self.curved, rise="16")
        # A corner tangent to the old bounding box clears the actual arc by sqrt(18)-3.
        pocket = dict(x="57", y="120", length="3", width="4", depth="4")
        h.append(self.curved, "pocket", None, pocket)
        with self.assertRaisesRegex(catalog.DesignError, "tie_channel"):
            h.append(self.box, "pocket", None, pocket)
        with self.assertRaisesRegex(catalog.DesignError, "tie_channel"):
            h.append(self.curved, "pocket", None, dict(pocket, x="57.5"))
        self.assertEqual(before, f.dumps(self.curved))

    def test_shortest_span_and_real_end_surfaces(self):
        req = dict(revision=f.compile_design(self.curved)["fingerprint"],
                   rules=["L = 97", "R = 103", "Y = 104", "DL = 2", "DR = 2"])
        tight = ports.apply(self.curved, req)
        with self.assertRaisesRegex(catalog.DesignError, "straight span"):
            edit(tight, extension="1", width="7.01")
        doc = edit(tight, extension="1", width="7")
        spec = f.compile_design(doc)
        expected = 200*150*24 - 184*56*20 - 24*(34*12+2*math.pi) - 3*(7+12.25*math.pi)
        with TemporaryDirectory() as root:
            result = kernel.build(spec["plan"], Path(root))
            self.assertAlmostEqual(result["metrics"]["step_volume"], expected, places=6)
            routing.verify_channel_stl(spec, Path(root, "model.stl").read_bytes())
            faces = result["mesh"]["faces"]
            self.assertEqual(len([v for v in faces if v["type"] == "cylinder"]), 2)
            self.assertEqual(len([v for v in faces if v["type"] == "slot_end"]), 2)
            solid, _ = kernel._construct(spec["plan"]["ops"])
            for bad in (dict(op="port_left"), dict(inward=False), dict(radius=2), dict(tip=[0, 0, 0])):
                fake = copy.deepcopy(faces)
                end = min((v for v in fake if v["type"] == "slot_end"), key=lambda v: v["center"][0])
                end.update(bad)
                with self.assertRaisesRegex(kernel.KernelError, "channel end"):
                    kernel._check_channel(fake, spec["plan"], solid, native=True)
            with self.assertRaisesRegex(kernel.KernelError, "half-cylinder"):
                kernel._check_channel(faces, f.compile_design(self.box)["plan"], solid, native=True)
