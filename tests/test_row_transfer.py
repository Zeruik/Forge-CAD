"""No valid intermediate geometry. Preserve the row and both locating identities."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, features as f, feature_history as h, outline


def ref(doc, i):
    return outline.edge_table(f.compile_design(doc))[i]["ref"]


class Transfer(unittest.TestCase):
    def setUp(self):
        self.base = f.loads((Path(__file__).resolve().parents[1] / "examples/transfer.features.json").read_bytes())
        self.one = h.mark_stop(self.base, ref(self.base, 3))
        self.two = h.mark_guide(self.one, ref(self.one, 5))
        self.a = self.two["stop"]["id"]
        self.b = self.two["guide"]["id"]

        self.move = [self.a, "144", self.b, "96"]
        self.row = ["cut1", "14", "84", "22", "4"]

    def test_only_joint_edit_is_valid(self):
        before = f.dumps(self.two)
        with self.assertRaises(outline.OutlineError):
            h.move_pair(self.two, self.move)
        with self.assertRaises(outline.OutlineError):
            h.edit(self.two, {"cut1_x": 14, "cut1_y": 84, "cut1_pitch_x": 22}, resize=(2, 4, 1, {}))
        result = h.fit_row(self.two, self.move+self.row)
        reverse = h.fit_row(self.two, [self.b, "96", self.a, "144", "cut1", "1.4 cm", "84", "22", "4"])
        self.assertEqual(result, reverse)
        self.assertEqual([result[k]["id"] for k in ("stop", "guide")], [self.a, self.b])
        self.assertEqual(result["features"][2]["columns"], 4)
        self.assertEqual(f.dumps(self.two), before)

    def test_invalid_input_has_no_effect(self):
        before = f.dumps(self.two)
        for i, value in enumerate(("retired", "96", self.a, "bad", "cut2", "95", "108", "7", "7")):
            request = self.move+self.row
            request[i] = value
            with self.subTest(i=i), self.assertRaises(catalog.DesignError):
                h.fit_row(self.two, request)
            self.assertEqual(f.dumps(self.two), before)

    def test_no_shared_or_driven_input_detached(self):
        self.assertEqual(len(h.independent_rows(self.two)), 1)
        self.two["fields"]["cut1_x"] = {"driver": "datum"}
        self.assertFalse(h.independent_rows(self.two))
        self.two["features"][2]["x"] = "cut1_y"
        self.assertFalse(h.independent_rows(self.two))

    def test_recovery_isolated_even_with_redo(self):
        history = h.History.first(self.base).change(self.two)
        result = history.change(h.fit_row(self.two, self.move+self.row))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = {root / f"features.{slot}.current.json": h.History.first(self.base).pack()
                   for slot in ("v6.0.2.0rc8", "v4.0.2.0rc7", "v8.other")}
            for path, data in old.items():
                path.write_bytes(data)
            store = h.Checkpoints(root)
            self.assertEqual(store.read(), (None, False))
            store.update(result.move(-1))
            store.update(result)
            store.latest.write_bytes(b"{")
            restored, damaged = store.read()
            self.assertTrue(damaged)
            self.assertEqual(restored.move(1), result)
            store.clear()
            self.assertEqual({path: path.read_bytes() for path in old}, old)
