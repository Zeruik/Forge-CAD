"""Whole-prompt parsing, consent boundaries and dimension edits."""

import copy
import unittest

from forge.catalog import DesignError, design, plan
from forge.intent import parse


class IntentTests(unittest.TestCase):
    def test_new_parts_in_both_languages(self):
        for kind, params, prompts in (
            ("bracket", {"length": 110, "spacing": 72, "hole": 8}, (
                "做一个 L 形支架，长 110 mm，孔距 72 mm，孔径 8 mm",
                "Design an L-shaped bracket, length 11 cm, hole pitch 72 mm and Ø8 holes.",
                "请做一个长110毫米孔距72毫米孔径8毫米的直角支架。",
            )),
            ("enclosure", {}, (
                "开口外壳 120×80×40 mm，壁厚 3 mm，孔径 4 mm",
                "Create a 12 x 8 x 4 cm enclosure with 4 mounting holes",
                "做一个带 4 个安装孔的外壳，柱外径 12 mm，柱高 10 mm",
                "生成一个带安装孔的外壳，长120宽80高40壁厚3孔径4",
            )),
            ("fixture", {"gap": 60, "jaw": 16}, (
                "定位夹具，开口 60 mm，钳口厚度 16 mm",
                "Please make a locating fixture with a 60 mm jaw opening and 16 mm jaw thickness.",
                "夹具，钳口间距 6 厘米，钳口厚 16 毫米",
            )),
        ):
            for text in prompts:
                with self.subTest(text=text):
                    doc = parse(text)
                    self.assertEqual(doc, design(kind, params))
                    self.assertGreater(plan(doc)["volume"], 0)

    def test_triplet_order_units_and_reversed_labels(self):
        expected = design("bracket", {"length": 110, "width": 60, "height": 70, "hole": 8})
        for text in (
            "Make a 110 x 60 x 70 mm bracket with 8 mm holes",
            "bracket size 110mmx6cmx0.07m, hole=8",
            "bracket 110 by 60 by 70 mm, diameter 8",
            "支架 长宽高为11×6×7厘米，孔径8毫米",
            "110mm long, 60mm wide, 70mm tall L bracket with 8 mm mounting holes",
            "L型支架110*60*70，安装孔直径8",
            "支架 １１０×６０×７０ mm，孔径 ８ mm",
        ):
            with self.subTest(text=text):
                self.assertEqual(parse(text), expected)

    def test_count_and_diameter_are_distinct(self):
        for text in (
            "支架：孔径4 孔中心距60", "支架带4个直径4毫米的孔，孔距60",
            "做一个带四个孔径为4毫米的安装孔的支架，孔距 60 毫米",
            "bracket: hole pitch 6㎝ with four 4 mm mounting holes",
            "bracket, 4 mm diameter holes, spacing 60",
            "bracket with 4 holes of 4 mm diameter and 60 mm hole spacing",
        ):
            with self.subTest(text=text):
                self.assertEqual(parse(text), design("bracket", {"hole": 4, "spacing": 60}))

    def test_fractional_inch_bores(self):
        for text in ('bracket hole 1/4"', "make a bracket with 1/4 in holes", "支架 孔径 1/4 英寸"):
            self.assertEqual(parse(text)["params"]["hole"], 6.35)

    def test_all_public_labels_round_trip(self):
        from forge.catalog import PARTS

        for kind, part in PARTS.items():
            for language in ("zh", "en"):
                prompt = part["name"][language]
                for field in part["fields"].values():
                    prompt += f', {field["name"][language]} {field["default"]} mm'
                with self.subTest(text=prompt):
                    self.assertEqual(parse(prompt), design(kind))

    def test_edit_preserves_unmentioned_fields(self):
        original = design("bracket", {"length": 120, "hole": 6.5})
        snapshot = copy.deepcopy(original)
        for text, edits in (
            ("Increase width by 5 mm", {"width": 61}),
            ("把孔径改为 6 毫米", {"hole": 6}),
            ("长度增加 10 mm", {"length": 130}),
            ("make it 2 cm wider", {"width": 76}),
            ("把支架的宽度加 0.5 厘米", {"width": 61}),
            ("加长 2 mm，减薄 1 mm", {"length": 122, "thickness": 5}),
            ("decrease the hole diameter by 500 μm", {"hole": 6}),
            ("width += 4, height -= 1 mm", {"width": 60, "height": 63}),
            ("Set the length to 125 mm and the thickness to 5 mm", {"length": 125, "thickness": 5}),
            ("把高度增加到 70 mm", {"height": 70}),
            ("把这个支架的孔距从64改为72毫米", {"spacing": 72}),
            ("将当前支架的宽度从 5.6 cm 改为 62 mm", {"width": 62}),
            ("increase the bracket width from 56 to 65 mm", {"width": 65}),
            ("Change the length from 12 to 14 cm", {"length": 140}),
            ("reduce width to 50 mm", {"width": 50}),
        ):
            with self.subTest(text=text):
                doc = parse(text, original)
                self.assertEqual(doc["params"], {**original["params"], **edits})
                self.assertIsNot(doc["params"], original["params"])
                self.assertEqual(original, snapshot)

    def test_stale_or_contradictory_edits_are_rejected(self):
        original = design("bracket")
        for text in ("把宽度从57改为60", "change length from 95 mm to 100 mm",
                     "decrease width from 56 to 60", "change hole from 8 mm to 9"):
            with self.subTest(text=text), self.assertRaises(DesignError):
                parse(text, original)
        self.assertEqual(original, design("bracket"))

    def test_restart_from_named_defaults(self):
        current = design("bracket", {"length": 80})
        self.assertEqual(parse("bracket", current), design("bracket"))
        self.assertEqual(parse("make an enclosure", current), design("enclosure"))
        self.assertEqual(parse("new bracket, width 66", current), design("bracket", {"width": 66}))

    def test_edits_require_a_current_design(self):
        for text in ("孔径 5", "width 40", "make it 2 mm thicker", "bracket, increase length by 2"):
            with self.subTest(text=text), self.assertRaises(DesignError):
                parse(text)

    def test_reject_ambiguous_requests_without_mutation(self):
        original = design("bracket")
        snapshot = copy.deepcopy(original)
        for text in (
            "bracket enclosure", "bracket or fixture", "做支架和外壳",
            "height=40, height=50", "支架，长90，长度120", "90x60x50 bracket length 110",
            "bracket width 60 or 65", "bracket 100x60", "bracket 100 x 60 mm x 70 mm",
            "bracket 8 holes", "bracket 6 mounting holes", "fixture with four holes",
            "bracket with 4 holes and 4 holes", "bracket with a", "fixture, thickness",
            "bracket, hole 5, boss 12", "edit enclosure length 120", "increase width to 40",
            "create a bracket, increase width by 1", "bracket, width + 3", "width -5 mm",
            "width 50.6.2", "width 20.2.3 m long", "width 000000000060120 long",
            "width 60mm120 long", "支架宽204个直径6mm的孔", "孔径改成9和", "bracket Ø8, hole 5", "width 55 and",
            "bracket with no holes", "支架，不要安装孔", "bracket with slots",
            "bracket 8 mm holes and 1 mm fillets", "外壳，壁厚3毫米，材质为铝合金",
        ):
            with self.subTest(text=text):
                with self.assertRaises(DesignError):
                    parse(text, original)
                self.assertEqual(snapshot, original)

    def test_unknown_units_and_geometry_fail_closed(self):
        for text in (
            "支架 100×60×70 米", "width 3kg", "bracket length 100 m/s",
            "height 3 mm²", "height NaN", "长度30秒", "bracket spacing 100",
            "width 1/0 in", "width 1e2", "hole 5 ± 0.1 mm", "height 10%",
            "decrease thickness by 6 mm", "enclosure boss height 8cm",
        ):
            with self.subTest(text=text), self.assertRaises(DesignError):
                parse(text, design("bracket"))

    def test_unsupported_domains_cannot_interpret_a_supported_substring(self):
        for text in (
            None, [], "", " ", "!", "x" * 513,
            "bracket and export STEP", "fixture; run command", "支架并上传",
            "bracket length 100; print(42)", "bracket with a secret payload",
            "weapon mounting bracket", "枪械支架", "高压容器外壳",
            "do not make an enclosure", "create a bracket or ignore this",
        ):
            with self.subTest(text=str(text)[:40]):
                with self.assertRaises(DesignError) as failure:
                    parse(text)
                self.assertTrue(failure.exception.zh and failure.exception.en)
                self.assertNotIn("secret payload", failure.exception.en)

    def test_invalid_baselines_cannot_be_patched(self):
        invalid = {**design("enclosure"), "unit": "cm"}
        with self.assertRaises(DesignError):
            parse("width 100 mm", invalid)
