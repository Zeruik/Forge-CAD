"""Cross-version history and downstream edits through the rules planner."""
import unittest

from forge import catalog, graph, intent
from forge.projects import Timeline, decode, encode, sha


class GraphHistory(unittest.TestCase):
    def setUp(self):
        self.base = Timeline.first(catalog.design("bracket"))
        self.linked = self.base.change(graph.edit(self.base.document, {"spacing": "=length-4*hole"}))

    def test_equal_solid_different_revision(self):
        self.assertEqual(self.base.fingerprint, self.linked.fingerprint)
        self.assertNotEqual(self.base, self.linked)
        self.assertEqual(self.base.document, self.linked.move(0).document)
        self.assertEqual(self.linked, Timeline.unpack(self.linked.pack()))

    def test_reject_disguised_v2(self):
        raw = decode(self.linked.pack())
        raw.pop("sha256")
        raw["format"] = "forge.project/1"
        with self.assertRaises(catalog.DesignError):
            Timeline.unpack(encode({**raw, "sha256": sha(encode(raw))}))

    def test_rules_edit_before_geometric_validation(self):
        # Old pitch would leave no edge clearance on a 64 mm plate.
        proposal = intent.parse("Set length to 64 mm", self.linked.current, linked=self.linked.document)
        self.assertEqual(proposal["params"]["spacing"], 32)
        self.assertEqual(proposal["sources"]["length"], "rules")
        with self.assertRaises(catalog.DesignError):
            intent.parse("Set hole pitch to 50 mm", self.linked.current, linked=self.linked.document)
        self.assertEqual(self.linked.current["params"]["spacing"], 64)
