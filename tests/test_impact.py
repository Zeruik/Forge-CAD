"""Read-only provenance over a solved cable layout."""
import unittest

from forge import catalog, feature_history as history, features, graph, impact, ports, routing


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


class PocketImpact(unittest.TestCase):
    def test_indirect_formula_only_changes_reachable_pocket(self):
        doc = routing.cable_box()
        doc["driver"] = graph.edit(catalog.design("enclosure"),
                                   {"length": "=width*2+24 mm", "width": "=height*2"})
        doc["fields"]["cut1_length"] = {"driver": "length"}
        original = features.dumps(doc)
        changed = history.edit(doc, {"driver.width": "=height+40 mm"})
        rows = {row["id"]: row for row in impact.compare(doc, changed)["rows"]}
        pocket = rows.pop("pocket.cut1")
        self.assertEqual(pocket["state"], "reference")
        self.assertTrue(pocket["drivers_changed"])
        self.assertEqual(pocket["before"]["mm"], pocket["after"]["mm"])
        for side, source in (("before", "=height * 2"), ("after", "=height + 40 mm")):
            drivers = pocket[side]["drivers"]
            self.assertEqual(drivers["length"], "cut1_length")
            self.assertEqual(drivers["field.cut1_length"], "enclosure.length")
            self.assertEqual(drivers["enclosure.width"], source)
            self.assertNotIn("field.cut1_width", drivers)
        self.assertTrue(all(r["state"] == "same" and not r["drivers_changed"] for r in rows.values()))
        self.assertEqual(features.dumps(doc), original)

    def test_legacy_height_and_direct_source_tags(self):
        doc = routing.cable_box()
        doc["driver"] = catalog.design("enclosure", dict(catalog.design("enclosure")["params"], height=24))
        doc["fields"]["height"] = {"driver": "height"}
        old = impact.snapshot(doc)["pocket.cut1"]["drivers"]
        self.assertEqual(old["field.height"], "enclosure.height")
        self.assertEqual(old["enclosure.height"], "import")
        self.assertEqual(doc["driver"]["schema"], 1)
        for tag in ("manual", "rules"):
            with self.subTest(tag=tag):
                changed = dict(doc, driver=graph.upgrade(doc["driver"], source=tag))
                row = next(r for r in impact.compare(doc, changed)["rows"] if r["id"] == "pocket.cut1")
                self.assertEqual(row["state"], "reference")
                self.assertEqual(row["after"]["drivers"]["enclosure.height"], tag)

    def test_inset_follows_stock_but_not_array_inputs(self):
        doc = history.derived_case()
        stock = history.edit(doc, {"length": "=width + 40 mm"})
        row, = impact.compare(doc, stock)["rows"]
        self.assertEqual(row["state"], "reference")
        self.assertEqual(row["after"]["drivers"]["enclosure.length"], "=width + 40 mm")
        self.assertEqual(row["after"]["drivers"]["enclosure.width"], "default")
        other = history.edit(doc, {"hole": "5 mm"})
        self.assertEqual(impact.snapshot(doc), impact.snapshot(other))

    def test_unbound_pocket_and_stale_driver(self):
        doc = features.plate()
        doc, _ = history.append(doc, "pocket", None,
                                dict(x="6", y="6", length="42", width="21", depth="3"))
        driven = dict(doc, driver=graph.edit(catalog.design("enclosure"), {"length": "=width+40 mm"}),
                      fields=dict(doc["fields"], length={"driver": "length"}))
        self.assertEqual(impact.snapshot(doc), impact.snapshot(driven))
        driven["driver"]["params"]["length"] += 1
        with self.assertRaises(catalog.DesignError):
            impact.snapshot(driven)
