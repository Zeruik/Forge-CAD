"""Reference dimensions, topology probes and strict input tests with no CAD runtime."""

import copy
import json
import math
from pathlib import Path
import unittest

from forge.catalog import PARTS, DesignError, design, length_mm, plan


def _inside(recipe, point):
    """Sample the operation list independently, at points away from its surfaces."""
    occupied = False
    for op in recipe["ops"]:
        q = [a - b for a, b in zip(point, op["origin"])]
        if op["shape"] == "box":
            hits = all(0 <= v <= size for v, size in zip(q, op["size"]))
        else:
            axial = q.pop(op["axis"].index(1))
            hits = 0 <= axial <= op["length"] and math.hypot(*q) <= op["radius"]
        if hits:
            occupied = op["action"] == "add"
    return occupied


class CatalogueTests(unittest.TestCase):
    def test_default_examples_are_complete_and_replayable(self):
        for kind in PARTS:
            with self.subTest(kind=kind):
                path = Path(__file__).resolve().parents[1] / "examples" / f"{kind}.json"
                doc = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(doc, design(kind))
                recipe = plan(doc)
                self.assertEqual(recipe, json.loads(json.dumps(recipe, allow_nan=False)))
                self.assertEqual(recipe, plan(design(kind, doc["params"])))
                ops = recipe["ops"]
                self.assertEqual(len({op["id"] for op in ops}), len(ops))
                self.assertEqual(ops[0]["action"], "add")
                for op in ops:
                    self.assertRegex(op["id"], r"^[a-z0-9_]+$")
                    self.assertEqual(op["name"].keys(), {"en", "zh"})
                    self.assertIn(op["action"], ("add", "cut"))
                    self.assertIn(op["shape"], ("box", "cylinder"))
                    self.assertEqual(len(op["origin"]), 3)
                    if op["shape"] == "box":
                        self.assertTrue(all(n > 0 for n in op["size"]))
                    else:
                        self.assertGreater(op["radius"], 0)
                        self.assertGreater(op["length"], 0)
                        self.assertEqual(math.hypot(*op["axis"]), 1)
                self.assertGreaterEqual(len(recipe["checks"]), 4)
                for check in recipe["checks"]:
                    self.assertIn("mm", check["zh"])
                    self.assertIn("mm", check["en"])

    def test_right_angle_bracket(self):
        body = plan(design("bracket"))
        self.assertEqual(body["bounds"], [0, 0, 0, 96, 56, 64])
        net = 96 * 56 * 6 + 96 * 58 * 6 - 4 * math.pi * 4**2 * 6
        self.assertAlmostEqual(body["volume"], net)
        for x in (16, 80):
            self.assertFalse(_inside(body, (x, 25, 3)))  # foot through hole
            self.assertFalse(_inside(body, (x, 53, 35)))  # upright through hole
            self.assertTrue(_inside(body, (x, 53, 3)))  # solid shared corner
            self.assertTrue(_inside(body, (x + 5, 53, 35)))
            self.assertTrue(_inside(body, (x + 5, 25, 3)))
        self.assertFalse(_inside(body, (48, 25, 35)))

    def test_open_enclosure(self):
        body = plan(design("enclosure"))
        self.assertEqual(body["bounds"], [0, 0, 0, 120, 80, 40])
        shell = 120 * 80 * 3 + (120 * 80 - 114 * 74) * 37
        net = shell + 4 * math.pi * ((6**2 - 2**2) * 10 - 2**2 * 3)
        self.assertAlmostEqual(body["volume"], net)
        for x in (14, 106):
            for y in (14, 66):
                self.assertFalse(_inside(body, (x, y, 1)))  # through floor
                self.assertFalse(_inside(body, (x, y, 12)))  # through post
                self.assertTrue(_inside(body, (x + 4, y, 12)))
                self.assertFalse(_inside(body, (x + 4, y, 14)))
        self.assertTrue(_inside(body, (2, 40, 39)))
        self.assertTrue(_inside(body, (60, 40, 2)))
        self.assertFalse(_inside(body, (60, 40, 39)))

    def test_fixed_jaws_with_common_axis(self):
        body = plan(design("fixture"))
        self.assertEqual(body["bounds"], [0, 0, 0, 140, 76, 42])
        end_area = math.pi * 4.5**2
        net = (140 * 76 - 4 * end_area) * 10 + 2 * (57 * 32 - end_area) * 16
        self.assertAlmostEqual(body["volume"], net)
        for x in (13, 127):
            for y in (19, 57):
                self.assertFalse(_inside(body, (x, y, 5)))
                self.assertTrue(_inside(body, (x + 6, y, 5)))
        for x in (34, 106):
            self.assertFalse(_inside(body, (x, 38, 26)))
            self.assertTrue(_inside(body, (x, 38, 34)))
        self.assertFalse(_inside(body, (70, 40, 11)))  # jaw gap

    def test_uniform_scale(self):
        for kind in PARTS:
            with self.subTest(kind=kind):
                doc = design(kind)
                scaled = design(kind, {k: v * 1.25 for k, v in doc["params"].items()})
                self.assertAlmostEqual(plan(scaled)["volume"], 1.25**3 * plan(doc)["volume"])

    def test_measurements_and_units(self):
        for text, mm in (("0.5", 0.5), (3, 3), ("1/4 in", 6.35), ('2"', 50.8),
                         ("0.096 m", 96), ("9.6CM", 96), ("96 millimetres", 96),
                         ("800 um", 0.8), ("800 µm", 0.8), ("800 μm", 0.8),
                         (".5英寸", 12.7), ("8 毫米", 8), ("1公分", 10)):
            self.assertAlmostEqual(length_mm(text), mm)
        self.assertEqual(design("bracket", {"length": "9.6 厘米"}), design("bracket"))
        self.assertEqual(length_mm("0.14 cm"), length_mm("1.4 mm"))
        self.assertEqual(length_mm("１．４㎜"), 1.4)
        self.assertEqual(length_mm("1/20 in"), length_mm("1270 ㎛"))

    def test_unsupported_or_unbounded_values(self):
        for bad in (None, True, False, [], {}, 10**300, float("nan"), float("inf"),
                    float("-inf"), "NaN", "1/0 in", "!", "2E3", "8 MPa", "8 mm²",
                    "6±0.1", "1.2.3", "1+2", "6 mm; print(0)", "8" * 10000):
            with self.subTest(value_type=type(bad)):
                with self.assertRaises(DesignError) as failure:
                    design("bracket", {"hole": bad})
                self.assertTrue(failure.exception.en and failure.exception.zh)
                self.assertEqual(failure.exception.field, "hole")

    def test_ranges_and_clearance(self):
        invalid = [
            ("bracket", {"spacing": 87}), ("bracket", {"spacing": 8}),
            ("bracket", {"thickness": 8, "width": 17.99}),
            ("bracket", {"height": 12}), ("bracket", {"hole": 0}),
            ("enclosure", {"boss": 5}), ("enclosure", {"offset": 9}),
            ("enclosure", {"width": 40}), ("enclosure", {"length": 40}),
            ("enclosure", {"boss_height": 37}),
            ("fixture", {"gap": 88}), ("fixture", {"width": 20}),
            ("fixture", {"height": 20}), ("fixture", {"jaw": -5}),
        ]
        for kind, params in invalid:
            with self.subTest(kind=kind, params=params):
                with self.assertRaises(DesignError) as failure:
                    design(kind, params)
                self.assertIn(failure.exception.field, PARTS[kind]["fields"])
        # Exactly 1 mm of material or separation is permitted.
        for kind, params in (("bracket", {"spacing": 86, "width": 16, "height": 16}),
                             ("enclosure", {"offset": 10, "height": 14, "width": 33}),
                             ("fixture", {"gap": 86, "width": 22, "height": 21})):
            self.assertGreater(plan(design(kind, params))["volume"], 0)

    def test_document_requires_an_exact_schema(self):
        doc = design("bracket")
        bad = [
            None, [], {}, {**doc, "schema": True}, {**doc, "schema": 2},
            {**doc, "unit": "cm"}, {**doc, "kind": []}, {**doc, "kind": "unknown"},
            {**doc, "ops": []}, {**doc, "params": None}, {**doc, "params": {}},
            {**doc, "params": {**doc["params"], "hole": "8 mm"}},
            {**doc, "params": {**doc["params"], "gap": 2}},
            {**doc, "params": {**doc["params"], "width": 1}},
        ]
        for index, invalid in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(DesignError):
                plan(invalid)

    def test_repeated_calls_do_not_share_output(self):
        original = design("bracket")
        snapshot = copy.deepcopy(original)
        changed = plan(original)
        changed["ops"][0]["size"][0] = 0
        changed["ops"][0]["name"].clear()
        self.assertEqual(snapshot, original)
        self.assertNotEqual(plan(original), changed)
        self.assertEqual(design("bracket"), snapshot)
