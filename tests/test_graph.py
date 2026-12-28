"""Pure IR tests. The solver never starts a CAD runtime or opens a window."""

from copy import deepcopy
import hashlib
import json
import math
import unittest

from forge import catalog
from forge import graph


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.v1 = catalog.design("bracket")
        self.base = graph.upgrade(self.v1, source="default")
        self.links = {
            "spacing": "=length-4*hole",
            "height": "=width+2mm",
            "width": "=((length/02.000)+.50厘米)",
        }
        self.bound = graph.edit(self.base, self.links)

    def assert_rejected(self, operation, *args, contains=None, **kwargs):
        with self.assertRaises(catalog.DesignError) as failure:
            operation(*args, **kwargs)
        self.assertTrue(failure.exception.en and failure.exception.zh)
        if contains:
            self.assertIn(contains, failure.exception.en)
        return failure.exception

    def test_v1_round_trip_all_parts(self):
        for kind in catalog.PARTS:
            with self.subTest(kind=kind):
                old = catalog.design(kind)
                original = deepcopy(old)
                new = graph.upgrade(old)
                self.assertEqual(new["schema"], 2)
                self.assertEqual(new["relations"], {})
                self.assertEqual(new["sources"], dict.fromkeys(old["params"], "import"))
                self.assertEqual(new, graph.validate(old))
                self.assertEqual(graph.upgrade(new, "manual"), new)
                self.assertEqual(graph.flatten(new), old)
                self.assertEqual(catalog.plan(graph.flatten(new)), catalog.plan(old))
                self.assertEqual(graph.loads(json.dumps(old)), new)
                new["params"]["width"] += 1
                self.assertEqual(old, original)

    def test_v2_canonical_reload_preserves_metadata(self):
        bindings = self.bound["relations"]
        self.assertEqual(bindings["width"], "length / 2 + 0.5 cm")
        self.assertEqual(bindings["height"], "width + 2 mm")
        self.assertEqual(graph.dependencies(self.bound)["spacing"], ["length", "hole"])
        self.assertEqual(graph.dependencies(self.bound)["height"], ["width"])
        saved = graph.dumps(self.bound)
        self.assertTrue(saved.endswith("\n"))
        self.assertEqual(saved, graph.dumps(graph.loads(saved.encode("utf-8"))))
        self.assertEqual(graph.loads(saved), self.bound)
        self.assertEqual(graph.fingerprint(self.bound), hashlib.sha256(saved.encode()).hexdigest())
        snapshot = graph.flatten(self.bound)
        self.assertNotIn("relations", snapshot)
        self.assertEqual(graph.upgrade(snapshot)["relations"], {})
        snapshot["params"]["width"] = 88
        self.assertEqual(self.bound["params"]["width"], 53)

    def test_dependency_order_is_independent_of_edit_order(self):
        reversed_changes = dict(reversed(list(self.links.items())))
        self.assertEqual(self.bound, graph.edit(self.base, reversed_changes))
        changes = {"length": "11 cm"}
        edited = graph.edit(self.bound, changes, source="rules")
        self.assertEqual(edited["params"], {
            "length": 110, "width": 60, "height": 62, "hole": 8,
            "thickness": 6, "spacing": 78,
        })
        self.assertEqual(edited["sources"], {
            "length": "rules", "width": "derived", "height": "derived", "hole": "default",
            "thickness": "default", "spacing": "derived",
        })
        self.assertEqual([r["field"] for r in graph.diff(self.bound, edited)],
                         ["length", "width", "height", "spacing"])
        self.assertEqual(changes, {"length": "11 cm"})
        self.assertEqual(self.bound["params"]["length"], 96)

    def test_other_recipes_recompute_and_validate_the_flattened_plan(self):
        shell = graph.edit(catalog.design("enclosure"), {
            "offset": "=boss / 2 + thickness + 5 mm", "boss": "=3 * hole",
            "boss_height": "=height / 4",
        })
        shell = graph.edit(shell, {"height": 44, "hole": 5})
        self.assertEqual([shell["params"][k] for k in ("boss", "offset", "boss_height")],
                         [15, 15.5, 11])
        jig = graph.edit(catalog.design("fixture"), {
            "gap": "=length / 2 - 14 mm", "jaw": "=2 * hole - 2 mm",
            "height": "=thickness + 4 * hole",
        })
        jig = graph.edit(jig, {"hole": 10, "thickness": 12, "length": 160})
        self.assertEqual([jig["params"][k] for k in ("gap", "jaw", "height")], [66, 18, 52])
        for model in (shell, jig):
            self.assertGreater(catalog.plan(graph.flatten(model))["volume"], 0)
            self.assertEqual(graph.loads(graph.dumps(model)), model)

    def test_direct_and_formula_values_use_distinct_dimension_rules(self):
        inch = graph.edit(self.base, {"hole": "1/4 in"})
        by_formula = graph.edit(self.base, {"hole": "=1 in / 4"})
        self.assertEqual(graph.flatten(inch), graph.flatten(by_formula))
        self.assertEqual(inch["sources"]["hole"], "manual")
        self.assertEqual(by_formula["sources"]["hole"], "derived")
        self.assertEqual(graph.edit(self.base, {"width": "50"})["params"]["width"], 50)
        self.assert_rejected(graph.edit, self.base, {"width": "=50"})
        self.assert_rejected(graph.edit, self.base, {"width": "=length + 2"})

    def test_unbind_freezes_the_old_value_before_parallel_changes(self):
        old = deepcopy(self.bound)
        self.assert_rejected(graph.edit, self.bound, {"width": 53}, contains="Unbind")
        self.assert_rejected(graph.edit, self.bound, {"hole": None})
        new = graph.edit(self.bound, {"length": 110, "width": None})
        self.assertEqual(new["params"]["width"], 53)
        self.assertEqual(new["params"]["height"], 55)
        self.assertEqual(new["params"]["spacing"], 78)
        self.assertEqual(new["sources"]["width"], "manual")
        self.assertNotIn("width", new["relations"])
        self.assertEqual(graph.edit(new, {"width": "2 in"})["params"]["height"], 52.8)
        self.assertEqual(old, self.bound)

    def test_field_boundaries_survive_unbinding_fractional_results(self):
        chain = graph.edit(self.base, {
            "length": 100, "width": "=length / 3", "height": "=width * 3",
        })
        self.assertEqual(chain["params"], graph.edit(chain, {"width": None})["params"])
        self.assertEqual(chain, graph.loads(graph.dumps(chain)))

    def test_only_final_geometry_must_be_feasible(self):
        self.assert_rejected(graph.edit, self.base, {"length": 60})
        new = graph.edit(self.base, {"length": 60, "spacing": 40})
        self.assertEqual(new["params"]["length"], 60)
        original = deepcopy(new)
        self.assert_rejected(graph.edit, new, {"height": 70, "spacing": "=length - 3 mm"})
        self.assertEqual(new, original)

    def test_unit_algebra_and_precedence(self):
        cases = {
            "=(length / 1cm) * 5mm + 1in": 73.4,
            "=2 * cm + 4 * hole": 52,
            "=thickness * length / hole": 72,
            "=length / (hole / thickness)": 72,
            "=length - (height - hole)": 40,
            "=length - height - hole": 24,
            "=-(-length) / +2": 48,
            "=1 inch + 25400 µm": 50.8,
            "=hole * (1 + 2 + 3)": 48,
            "=length * 3 / 7 * 7 / 3": 96,
            "=hole + (hole + (hole + hole))": 32,
        }
        for formula, result in cases.items():
            with self.subTest(formula=formula):
                item = graph.edit(self.base, {"width": formula})
                self.assertEqual(item["params"]["width"], result)
                self.assertEqual(item, graph.loads(graph.dumps(item)))

    def test_cycle_error_contains_the_closed_path(self):
        for changes, path in (
            ({"length": "=height"}, "length -> height -> width -> length"),
            ({"length": "=length - 1 mm"}, "length -> length"),
            ({"height": "=spacing", "spacing": "=height"}, "height -> spacing -> height"),
        ):
            with self.subTest(path=path):
                exc = self.assert_rejected(graph.edit, self.bound, changes, contains=path)
                self.assertIn(path, exc.zh)

    def test_unknown_unsafe_and_dimensionally_invalid_inputs(self):
        old = deepcopy(self.base)
        for formula in (
            "=", "=()", "=2", "=length + 2", "=length * height", "=length / height",
            "=2 mm / 0", "=length / (hole - hole)", "=length / (height - 1)",
            "=hole * 3 mm + 5 mm", "=gap", "=missing", "=1 kg", "=0x30",
            "=1e2 mm", "=1.1.1 mm", "=1 / 4 in", "=2 length", "=(height)(length)",
            "=height ** 2", "=height // 2", "=3 % 2", "=+()", "=length /",
            "=__import__('math')", "=min(length, height)", "=length.__class__",
            "=height[0]", "=height; length", "=height\n+ 2 mm", "=height #abc",
            "=2 mm + '3 mm'", "=length \0", "=１２ mm",
        ):
            with self.subTest(formula=formula):
                exc = self.assert_rejected(graph.edit, self.base, {"width": formula})
                self.assertEqual(exc.field, "width")
                self.assertEqual(old, self.base)

    def test_unknown_fields_do_not_echo_input_outside_the_catalogue(self):
        self.assert_rejected(graph.edit, self.base, {"width": "=gap"}, contains="width -> gap")
        exc = self.assert_rejected(graph.edit, self.base, {"width": "=unrelated_name"})
        self.assertNotIn("unrelated_name", exc.en + exc.zh)

    def test_arithmetic_text_and_depth_budgets(self):
        balanced = "1mm"
        for _ in range(5):
            balanced = f"({balanced}+{balanced})"
        for text, reason in (
            ("(" * 16 + "length" + ")" * 16, "nesting"),
            ("+".join(["1 mm"] * 17), "nesting"),
            (balanced, "too many"),
            ("999999999999 * length", "arithmetic"),
            (" * ".join(["1 mm"] * 9), "arithmetic"),
            ("1 mm" + " / 999999999989" * 7, "arithmetic"),
            ("0" * 13 + " mm", "invalid token"),
        ):
            with self.subTest(text=text[:30]):
                self.assert_rejected(graph.edit, self.base, {"width": "=" + text}, contains=reason)
        self.assert_rejected(graph.edit, self.base, {"width": "=" + " " * 257}, contains="256")
        allowed = "=" + "(" * 15 + "length" + ")" * 15
        self.assertEqual(graph.edit(self.base, {"width": allowed})["relations"]["width"], "length")

    def test_incomplete_and_untrusted_documents(self):
        for version in (self.v1, self.bound):
            for bad in (
                None, [], {}, {**version, "kind": "other"}, {**version, "kind": []},
                {**version, "schema": True}, {**version, "schema": 1.0},
                {**version, "unit": "cm"}, {**version, "ops": []},
                {**version, "params": None}, {**version, "params": {}},
                {**version, "params": {**version["params"], "other": 1}},
            ):
                self.assert_rejected(graph.validate, bad)
            for bad in (None, True, False, "56 mm", math.nan, math.inf, -math.inf, 10**300, []):
                doc = deepcopy(version)
                doc["params"]["width"] = bad
                self.assert_rejected(graph.validate, doc)
        for bad in (None, [], "", "derived", "plugin"):
            self.assert_rejected(graph.upgrade, self.v1, bad)
            self.assert_rejected(graph.edit, self.base, {"height": 66}, bad)
        for bad in (None, [], {"unknown": 2}, {"width": True}, {"hole": "4 N"}):
            self.assert_rejected(graph.edit, self.bound, bad)

    def test_stale_cache_and_forged_provenance(self):
        for section, key, value in (
            ("params", "width", math.nextafter(53.0, math.inf)),
            ("params", "length", 98),
            ("relations", "gap", "length"),
            ("relations", "width", "length/2 + 0.5 cm"),
            ("relations", "width", "=length / 2 + 0.5 cm"),
            ("relations", "width", "length / 2 + 0.6 cm"),
            ("relations", "width", None),
            ("sources", "width", "manual"),
            ("sources", "hole", "derived"),
            ("sources", "length", "guess"),
            ("sources", "hole", []),
        ):
            with self.subTest(section=section, key=key, value=value):
                bad = deepcopy(self.bound)
                bad[section][key] = value
                self.assert_rejected(graph.validate, bad)
                self.assert_rejected(graph.flatten, bad)
                self.assert_rejected(graph.edit, bad, {"width": None})
        missing = deepcopy(self.bound)
        del missing["sources"]["width"]
        self.assert_rejected(graph.validate, missing)
        self.assert_rejected(graph.edit, self.base, {"width": 65}, "default")
        # A non-default source cannot mask a stale descendant.
        stale = deepcopy(self.bound)
        stale["sources"]["length"] = "manual"
        stale["params"]["length"] = 110
        self.assert_rejected(graph.validate, stale, contains="stale")

    def test_json_loader_rejects_malformed_duplicate_and_oversized_data(self):
        good = graph.dumps(self.bound)
        for bad in (
            b"\xff", None, b"[" * 2000, " " * 33000, "\ud800", "{" + good,
            good.replace('"schema":2', '"schema":1,"schema":2'),
            good.replace('"width":53.0', '"width":52.0,"width":53.0'),
            good.replace('"width":53.0', '"width":NaN'),
            good.replace('"width":53.0', '"width":Infinity'),
        ):
            self.assert_rejected(graph.loads, bad)

    def test_metadata_only_diffs_and_rebinding(self):
        marked = graph.edit(self.base, {"width": 56})
        self.assertEqual(graph.flatten(self.base), graph.flatten(marked))
        self.assertNotEqual(graph.fingerprint(self.base), graph.fingerprint(marked))
        self.assertEqual(graph.diff(self.base, marked), [{
            "field": "width", "before": 56, "after": 56, "before_source": "default",
            "source": "manual", "before_relation": None, "relation": None,
        }])
        formula = graph.edit(marked, {"width": "=length - 40 mm"})
        rebound = graph.edit(formula, {"width": "=7 * hole"})
        self.assertEqual(graph.diff(formula, rebound)[0]["before_relation"], "length - 40 mm")
        self.assertEqual(graph.diff(formula, rebound)[0]["relation"], "7 * hole")
        self.assert_rejected(graph.diff, self.v1, catalog.design("enclosure"))

    def test_reversible_patches_do_not_touch_inputs(self):
        first = self.bound
        second = graph.edit(first, {"length": "11 cm", "width": None, "height": "=width * 2"})
        third = graph.edit(second, {"width": "6 cm", "hole": 7.5}, source="rules")
        for before, after in ((first, second), (second, third), (first, third), (first, first)):
            original = deepcopy(before)
            patch = json.loads(json.dumps(graph.make_patch(before, after)))
            snapshot = deepcopy(patch)
            next_doc = graph.apply_patch(before, patch)
            self.assertEqual(next_doc, after)
            self.assertEqual(graph.apply_patch(next_doc, patch, reverse=True), before)
            self.assertEqual(graph.apply_patch(after, graph.make_patch(after, before)), before)
            self.assertEqual(original, before)
            self.assertEqual(snapshot, patch)
            next_doc["relations"].clear()
            next_doc["sources"].clear()
            self.assertEqual(original, before)
            self.assertEqual(snapshot, patch)

    def test_stale_tampered_and_incomplete_transactions(self):
        target = graph.edit(self.bound, {"length": 110})
        patch = graph.make_patch(self.bound, target)
        old = deepcopy(self.bound)
        same_geometry = graph.edit(self.bound, {"length": 96}, "manual")
        self.assert_rejected(graph.apply_patch, same_geometry, patch, contains="Stale")
        self.assert_rejected(graph.apply_patch, target, patch)
        self.assert_rejected(graph.apply_patch, self.bound, patch, reverse=True)
        self.assert_rejected(graph.apply_patch, self.bound, patch, reverse=1)
        rows = patch["changes"]
        for wrong in (
            None, {}, {**patch, "schema": True}, {**patch, "unknown": None},
            {**patch, "target": "0" * 64}, {**patch, "base": None},
            {**patch, "kind": "fixture"}, {**patch, "changes": {}},
            {**patch, "changes": rows[:-1]}, {**patch, "changes": rows + rows[:1]},
            {**patch, "changes": list(reversed(rows))},
        ):
            self.assert_rejected(graph.apply_patch, self.bound, wrong)
        for field, value in (("before", 95), ("after", 111), ("source", "import"),
                             ("relation", "height"), ("field", "extra"), ("other", 1)):
            wrong = deepcopy(patch)
            wrong["changes"][0][field] = value
            self.assert_rejected(graph.apply_patch, self.bound, wrong)
        one = graph.edit(self.base, {"thickness": 1})
        wrong = graph.make_patch(one, self.base)
        wrong["changes"][0]["before"] = True
        self.assert_rejected(graph.apply_patch, one, wrong)
        self.assertEqual(old, self.bound)


if __name__ == "__main__":
    unittest.main()
