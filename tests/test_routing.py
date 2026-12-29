import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, features as f, feature_history as h, outline, ports, routing
from forge.splice import splice

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def request(doc, **kwargs):
    return dict(revision=f.compile_design(doc)["fingerprint"], **kwargs)


class CablePlate(unittest.TestCase):
    def setUp(self):
        base = f.loads((EXAMPLES / "desk.features.json").read_bytes())
        self.pair = ports.apply(base, json.loads((EXAMPLES / "desk.ports.json").read_bytes()))
        self.recipe = json.loads((EXAMPLES / "desk.routing.json").read_bytes())
        self.plate = routing.apply(self.pair, self.recipe)

    def test_subset_and_explicit_removal(self):
        for role, name in (("window", "cable_window"), ("channel", "tie_channel")):
            single = routing.apply(self.plate, request(self.plate, **{role: self.recipe[role]}))
            self.assertEqual(set(f.compile_design(single)["routing"]["xyz_lwd_mm"]), {name})
            self.assertEqual(routing.apply(single, request(single, remove=True)), self.pair)
        with self.assertRaisesRegex(catalog.DesignError, "Remove"):
            ports.apply(self.plate, request(self.plate, remove=True))

    def test_invalid_edits_do_not_mutate(self):
        before = f.dumps(self.plate)
        for key, name, bad in (("channel", "depth", "8"), ("channel", "rise", "36"),
                               ("window", "drop", "8"), ("window", "width", False),
                               ("channel", "length", "60"), ("window", "length", "nan"),
                               ("window", "drop", "0"), ("window", "width", "2 km")):
            change = copy.deepcopy(self.recipe)
            change[key][name] = bad
            with self.assertRaises(catalog.DesignError):
                routing.apply(self.pair, change)
        with self.assertRaises(catalog.DesignError):
            routing.apply(self.plate, self.recipe)
        with self.assertRaisesRegex(catalog.DesignError, "tie_channel"):
            ports.apply(self.plate, request(self.plate, rules=["L = 66", "R = 114", "Y = 65",
                                                               "DL = 24", "DR = 16"]))
        self.assertEqual(f.dumps(self.plate), before)

    def test_ledge_reselection_keeps_roles(self):
        spec = f.compile_design(self.plate)
        ref = outline.edge_table(spec)[4]["ref"]
        split = splice(self.plate, dict(mode="split", ref=ref, keep="last",
                                        offset="12", width="10", depth="6"))
        self.assertEqual(split["ports"]["rules"][2], "Y - E9 = -38")
        self.assertEqual(f.compile_design(split)["routing"], spec["routing"])
        self.assertEqual(split["format"], f.V11)

    def test_floor_boundary_and_recovery(self):
        exact = routing.apply(self.plate, request(self.plate, channel=dict(self.recipe["channel"], depth="7 mm")))
        self.assertEqual(f.compile_design(exact)["routing"]["xyz_lwd_mm"]["tie_channel"][2], 1)
        old = h.History.first(self.pair)
        seq = old.change(self.plate).change(exact)
        undone = seq.move(-2)
        self.assertEqual(json.loads(undone.pack())["format"], h.V11)
        with TemporaryDirectory() as directory:
            store = h.Checkpoints(Path(directory))
            prior = store.latest.with_name(store.latest.name.replace("features.v11.", "features.v10."))
            prior.write_bytes(old.pack())
            self.assertEqual(store.read(), (None, False))
            store.update(undone)
            store.update(seq)
            store.latest.write_bytes(b"{")
            recovered, damaged = store.read()
            self.assertTrue(damaged)
            self.assertEqual(recovered.move(2), seq)
            store.clear()
            self.assertEqual(prior.read_bytes(), old.pack())
