"""Read-only provenance over a solved cable layout."""
import unittest

from forge import features, impact, ports, routing


class Impact(unittest.TestCase):
    def setUp(self):
        self.doc = routing.cable_box()

    def change(self, *rules):
        return ports.apply(self.doc, dict(revision=features.compile_design(self.doc)["fingerprint"],
                                          rules=list(rules)))

    def test_pitch_does_not_drive_window(self):
        original = features.dumps(self.doc)
        more = self.change("L + R = E2 + E4", "R - L = 68", "Y - E3 = -46", "DL = 24", "DR = 18")
        report = impact.compare(self.doc, more)
        rows = {r["id"]: r for r in report["rows"]}
        self.assertEqual(rows["cable_window"]["state"], "same")
        self.assertEqual(rows["port_left"]["after"]["edges"]["cx"], {"E2": "1/2", "E4": "1/2"})
        self.assertEqual(rows["tie_channel"]["after"]["mm"]["length"], 88)
        self.assertNotIn("R - L = 68", rows["cable_window"]["after"]["rules"])
        self.assertEqual(features.dumps(self.doc), original)

    def test_same_position_different_drivers(self):
        fixed = self.change("L = 70", "R = 130", "Y = 104", "DL = 24", "DR = 18")
        rows = {r["id"]: r for r in impact.compare(self.doc, fixed)["rows"]}
        self.assertEqual(rows["tie_channel"]["state"], "reference")
        self.assertEqual(rows["cable_window"]["after"]["edges"], {"cx": {}, "cy": {}})
        self.assertEqual(rows["pocket.cut1"]["state"], "same")

    def test_coupled_diameters_and_pitch_contribution(self):
        linked = self.change("L = 70", "L + R = E2 + E4", "Y = 104", "DL = 24", "DR = DL")
        rows = impact.snapshot(linked)
        self.assertEqual(rows["port_left"]["edges"]["cx"], {})
        self.assertEqual(rows["tie_channel"]["edges"]["length"], {"E2": "1", "E4": "1"})
        self.assertIn("DL = 24", rows["port_right"]["rules"])
        self.assertNotIn("DL = 24", rows["tie_channel"]["rules"])
        self.assertNotIn("DR = DL", rows["port_left"]["rules"])
