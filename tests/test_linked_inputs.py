from pathlib import Path
from unittest import TestCase

from forge import catalog, feature_history as h


class LinkedInputs(TestCase):
    def test_across_features(self):
        source = Path(__file__).resolve().parents[1] / "examples/pencil-tray.history.json"
        initial = h.History.unpack(source.read_bytes())
        doc = initial.current
        port = doc["features"][-1]
        self.assertEqual(h.linked_inputs(doc, port), {"length": "plate_l"})
        self.assertEqual(h.indirect_inputs(doc, port), ["height"])
        self.assertFalse(h.linked_inputs(doc, doc["features"][0]))
        edits = {"plate_l": "18 cm", "driver.height": "78 mm"}
        for k, v in edits.items():
            with self.assertRaises(catalog.DesignError):
                h.edit(doc, {k: v})
        updated = h.edit(doc, edits)
        self.assertEqual(updated, h.edit(doc, dict(reversed(list(edits.items())))))
        self.assertEqual(updated["driver"]["params"]["spacing"], 136)
        self.assertEqual(updated["driver"]["relations"], doc["driver"]["relations"])
        self.assertEqual(initial.pack(), source.read_bytes())

    def test_array_and_transitive_driver(self):
        doc = h.derived_case()
        array = doc["features"][-1]
        self.assertEqual(h.linked_inputs(doc, array), {"thickness": "thickness"})
        via = h.edit(doc, {"offset": "=height / 5 + 6 mm"})
        self.assertEqual(h.linked_inputs(via, array), {"thickness": "thickness"})
        fixed = h.edit(via, {"offset": None})
        self.assertFalse(h.linked_inputs(fixed, array))
