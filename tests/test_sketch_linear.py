import json
import tempfile
import unittest
from pathlib import Path

from forge import catalog, feature_history as h, features, outline, sketch_linear as sk

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class LinearDimensions(unittest.TestCase):
    def setUp(self):
        self.raw = (EXAMPLES / "symmetric-seat.features.json").read_bytes()
        self.doc = features.loads(self.raw)
        self.points = self.doc["features"][0]["points"]
        self.rules = json.loads((EXAMPLES / "symmetric-seat.rules.json").read_bytes())["rules"]

    def diagnostic(self, rules, code):
        with self.assertRaises(sk.ConstraintError) as ctx:
            sk.solve(self.points, rules)
        self.assertEqual(ctx.exception.code, code)
        return ctx.exception

    def test_permute_and_units(self):
        self.assertEqual(sk.solve(self.points, sk.fixed(self.points)), self.points)
        self.rules[1] = "E2 = 0.2 m"
        self.rules[11] = "E4 - E6 = 3.2 cm"
        self.assertEqual(sk.solve(self.points, self.rules[::-1]), self.points)
        self.assertEqual(sk.solve(self.points, self.rules[6:]+self.rules[:6]), self.points)

    def test_rank_and_witness(self):
        self.assertEqual(self.diagnostic(self.rules[:-1], "free").edges, (9,))
        self.assertEqual(len(self.diagnostic([], "free").edges), 12)
        shared = (1, 3, 8, 9, 10, 11, 12)
        self.assertEqual(self.diagnostic(self.rules+["E10 = 32"], "redundant").rows, shared)
        self.assertEqual(self.diagnostic(self.rules+["E10 = 35"], "conflict").rows, shared)
        self.assertEqual(self.diagnostic(["E2 = 10", "E2 = 10", "E2 = 9"], "conflict").rows, (0, 2))

    def test_grammar(self):
        for line in ("E1 = 2+3", "E2 = 1/0", "E3 = 9999", "E3 = NaN", None, "E3 = 4\n"):
            self.diagnostic([line], "syntax")
        self.diagnostic(["E1 = E2"], "axis")
        self.diagnostic(["E3 = E3"], "reference")
        self.diagnostic(["E30 = 0"], "reference")
        self.diagnostic(["E2 = 1"]*41, "limit")

    def test_geometry_after_rank_and_transaction(self):
        before = features.dumps(self.doc)
        for index, rule in [(11, "E4 - E6 = 0"), (6, "E3 - E5 = 80"), (1, "E2 = 160")]:
            rules = self.rules[:]
            rules[index] = rule
            with self.assertRaises(catalog.DesignError):
                sk.apply(self.doc, rules)
            self.assertEqual(features.dumps(self.doc), before)

    def test_recompute_and_lock(self):
        doc = sk.apply(self.doc, self.rules)
        self.assertEqual(features.loads((EXAMPLES / "symmetric-seat.solved.json").read_bytes()), doc)
        with self.assertRaises(catalog.DesignError):
            h.set_outline(doc, self.points)
        for key, value in (("directions", "L"), ("format", "forge.linear/2"),
                           ("rules", ["E1 = 1"] + self.rules[1:])):
            with self.assertRaises(catalog.DesignError):
                features.compile_design(dict(doc, sketch=dict(doc["sketch"], **{key: value})))
        del doc["sketch"]
        with self.assertRaises(catalog.DesignError):
            features.compile_design(doc)

    def test_locators_survive_and_replay(self):
        def ref(doc, i):
            return outline.edge_table(features.compile_design(doc))[i]["ref"]
        first = h.mark_stop(self.doc, ref(self.doc, 3))
        old = h.mark_guide(first, ref(first, 5))
        self.rules[1] = "E2 = 22 cm"
        new = sk.apply(old, self.rules)
        for key, x in (("stop", 178), ("guide", 146)):
            self.assertEqual(new[key]["id"], old[key]["id"])
            self.assertEqual(new[key]["start"][0], x)
        legacy = h.History.first(old)
        undo = legacy.change(new).move(-1)
        self.assertEqual(json.loads(undo.pack())["format"], h.V9)
        self.assertEqual(h.History.unpack(undo.pack()).move(1).current, new)
        with tempfile.TemporaryDirectory() as folder:
            store = h.Checkpoints(Path(folder))
            old_slot = store.latest.with_name(store.latest.name.replace("features.v16.", "features.v8."))
            old_slot.write_bytes(legacy.pack())
            store.update(undo)
            store.update(undo.move(1))
            store.latest.write_bytes(b"{")
            self.assertEqual(store.read(), (undo, True))
            self.assertEqual(old_slot.read_bytes(), legacy.pack())
