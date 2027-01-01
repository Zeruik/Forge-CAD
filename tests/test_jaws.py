"""Two directed references, shared endpoints, history negotiation and failure atomicity."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, features as f, feature_history as h, outline


def ref(doc, i):
    return outline.edge_table(f.compile_design(doc))[i]["ref"]


class Jaws(unittest.TestCase):
    def setUp(self):
        self.base = f.loads((Path(__file__).resolve().parents[1] / "examples/jaws.features.json").read_bytes())
        self.one = h.mark_stop(self.base, ref(self.base, 3))
        self.two = h.mark_guide(self.one, ref(self.one, 5))
        self.a = self.two["stop"]["id"]
        self.b = self.two["guide"]["id"]

    def test_dependency_order(self):
        def resize(doc):
            return h.edit(doc, {"height": "1 cm", "cut1_pitch_x": 36, "cut1_diameter": 8},
                          resize=(2, 4, 1, {}))

        with self.assertRaises(outline.OutlineError):
            h.move_edge(self.two, (self.b, 96))
        left = h.move_pair(resize(self.two), [self.b, 96, self.a, 144])
        right = resize(h.move_pair(self.two, [self.a, 144, self.b, 96]))
        self.assertEqual(f.dumps(left), f.dumps(right))
        self.assertEqual(left["stop"]["end"], [144, 72])
        self.assertEqual(left["guide"]["start"], [96, 72])
        self.assertEqual(len(f.compile_design(left)["reference"]["bores"]), 4)

    def test_adjacent_references_share_one_vertex(self):
        corner = h.mark_guide(self.two, ref(self.two, 4))
        b = corner["guide"]["id"]
        left = h.move_pair(corner, [b, 56, self.a, 110])
        right = h.move_pair(corner, [self.a, 110, b, 56])
        self.assertEqual(left, right)
        self.assertEqual(left["stop"]["end"], [110, 56])
        self.assertEqual(left["guide"]["start"], [110, 56])
        self.assertEqual(h.move_edge(h.move_edge(corner, (self.a, 110)), (b, 56)), left)
        self.assertEqual(h.move_edge(h.move_edge(corner, (b, 56)), (self.a, 110)), left)
        with self.assertRaises(catalog.DesignError):
            h.move_pair(corner, [self.a, 110, self.b, 56])

    def test_no_partial_change_or_duplicate_identity(self):
        before = f.dumps(self.two)
        for request in ([self.a, 144, self.b, 144], [self.a, 144, self.b, "bad"],
                        [self.a, 144, self.a, 96], [self.a], [self.a, 144, None, 96]):
            with self.assertRaises(catalog.DesignError):
                h.move_pair(self.two, request)
            self.assertEqual(f.dumps(self.two), before)
        with self.assertRaises(catalog.DesignError):
            h.mark_guide(self.one, ref(self.one, 3))
        with self.assertRaises(catalog.DesignError):
            h.mark_guide(self.base, ref(self.base, 5))
        for patch in (dict(id=self.a), dict(profile="missing"), dict(end=[0, 108])):
            with self.assertRaises(catalog.DesignError):
                f.compile_design(dict(self.two, guide={**self.two["guide"], **patch}))

    def test_v7_undo_with_v8_redo_and_recovery(self):
        old = h.History.first(self.base).change(self.one)
        new = old.change(self.two)
        data = new.move(-1).pack()
        self.assertEqual(f.decode(data, h.LIMIT)["format"], h.V8)
        self.assertEqual(h.History.unpack(data).move(1), new)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            legacy = folder / "features.v7.0.2.0rc8.current.json"  # Historical layout at 35335ff.
            legacy.write_bytes(old.pack())
            store = h.Checkpoints(folder)
            self.assertEqual(store.read(), (None, False))
            store.update(new.move(-1))
            store.update(new)
            store.latest.write_bytes(b"{")
            restored, damaged = store.read()
            self.assertTrue(damaged)
            self.assertEqual(restored.move(1), new)
            store.clear()
            self.assertEqual(legacy.read_bytes(), old.pack())
