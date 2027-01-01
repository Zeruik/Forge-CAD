"""Independent dimension edits must preserve the graph, the full cursor and both inputs."""
import json
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from forge import catalog, edit_response as er, feature_history as h, features as f
from forge.__main__ import main
from forge.projects import decode, encode, sha


def menu(*cases):
    return encode(dict(format="forge.edit-probes/1", cases=[
        {"id": "p" + str(i), "set": c} for i, c in enumerate(cases)]))


def paired():
    origin, _ = h.append(f.plate(), "array", "base",
                         dict(x=50, y=30, diameter=6, pitch_x=30, pitch_y=22), 3, 2)
    near = h.edit(origin, {"cut1_x": "=left 50", "cut1_y": "=bottom 30"})
    far = h.edit(origin, {"cut1_x": "=right 10", "cut1_y": "=top 28"})
    return f.dumps(near), f.dumps(far)


class FiniteComparison(TestCase):
    def test_counterexample_after_joint_edit_and_no_carry(self):
        a, b = paired()
        edits = menu({"length": "14 cm", "cut1_pitch_x": 40}, {"length": 140}, {"cut1_pitch_y": 23})
        result = er.compare(a, b, edits)
        self.assertEqual((result["verdict"], result["exit"]), ("different", 1))
        self.assertTrue(result["baseline"]["same_operations"])
        self.assertFalse(result["baseline"]["same_definition"])
        self.assertEqual(result["menu_sha256"], sha(edits))
        self.assertEqual(result["first_difference"], {"case": "p1", "outcome": "different_operations"})
        joint, alone, vertical = result["cases"]
        self.assertEqual(joint["outcome"], "matching_operations")
        self.assertEqual(joint["a"]["dimensions_mm"]["cut1_x"], 50)
        self.assertEqual(alone["b"]["dimensions_mm"]["cut1_x"], 70)
        self.assertEqual(alone["a"]["changed_dimensions"], ["length"])
        self.assertEqual(alone["b"]["changed_dimensions"], ["cut1_x", "length"])
        self.assertEqual(alone["first_operation"]["index"], 1)
        self.assertEqual(vertical["b"]["dimensions_mm"]["length"], 120)
        self.assertEqual(vertical["b"]["dimensions_mm"]["cut1_y"], 29)
        self.assertEqual(er.compare(b, a, edits)["cases"][1]["a"], alone["b"])
        self.assertEqual(paired(), (a, b))

    def test_formula_preserved_and_linked_input_rejected(self):
        first = h.derived_case()
        second = h.edit(first, {"offset": "=thickness+11mm"})
        a, b = f.dumps(first), f.dumps(second)
        report = er.compare(a, b, menu({"thickness": 4}))
        self.assertEqual(report["inputs"]["a"]["direct_dependencies"]["offset"], ["thickness"])
        self.assertEqual([report["cases"][0][k]["driver_mm"]["offset"] for k in "ab"], [16, 15])
        for field in ("offset", "height"):
            with self.assertRaisesRegex(catalog.DesignError, "linked"):
                er.compare(a, b, menu({field: 14}))
        for side in paired():
            with self.assertRaisesRegex(catalog.DesignError, "linked"):
                er.compare(side, side, menu({"cut1_x": 50}))

    def test_alias_rejected_even_when_both_values_agree(self):
        doc = h.derived_case()
        doc["fields"]["same_offset"] = {"driver": "offset"}
        doc["features"][-1]["y"] = "same_offset"
        blob = f.dumps(h.edit(doc, {"offset": None}))
        with self.assertRaisesRegex(catalog.DesignError, "repeats driver"):
            er.compare(blob, blob, menu({"offset": 10, "same_offset": 10}))

    def test_baseline_history_and_byte_identity_are_separate(self):
        plain = f.plate()
        a = h.History.first(plain)
        b = a.change(f.plate(130)).move(-1)
        edit = menu({"length": 132})
        result = er.compare(a.pack(), b.pack(), edit)
        self.assertEqual(result["exit"], 0)
        self.assertEqual(result["inputs"]["b"]["redo"], 1)
        self.assertFalse(result["baseline"]["same_timeline"])
        self.assertTrue(result["baseline"]["same_definition"])
        same = er.compare(a.pack(), b" " + a.pack(), edit)["baseline"]
        self.assertTrue(same["same_timeline"])
        self.assertFalse(same["same_input"])
        unequal = er.compare(a.pack(), b.move(1).pack(), edit)
        self.assertEqual(unequal["first_difference"], {"baseline": True})
        self.assertEqual(unequal["exit"], 1)
        bad = decode(b.pack())
        bad["revisions"][1]["format"] = "forge.features/999"
        with self.assertRaises(catalog.DesignError):
            er.compare(a.pack(), encode(bad), edit)
        del bad["sha256"]
        with self.assertRaisesRegex(catalog.DesignError, "redo"):
            er.compare(a.pack(), encode(dict(bad, sha256=sha(encode(bad)))), edit)

    def test_outcomes_include_no_effect_common_refusal_and_domain_gap(self):
        a, b = paired()
        for case in ({"length": 120}, {"length": 4}, {"cut1_pitch_x": "6.9mm"}):
            report = er.compare(a, b, menu(case))
            self.assertEqual((report["verdict"], report["exit"]), ("inconclusive", 3))
        partial = er.compare(a, b, menu({"height": "0.9cm"}, {"length": 2}))
        self.assertEqual((partial["verdict"], partial["exit"]), ("match_with_rejections", 3))
        self.assertEqual(partial["both_rejected"], 1)
        change = er.compare(a, b, menu({"cut1_pitch_x": 40}))
        self.assertEqual(change["cases"][0]["outcome"], "different_domain")
        self.assertEqual(change["cases"][0]["a"]["issue"]["pitch_mm"]["maximum"], 33)
        self.assertTrue(change["cases"][0]["b"]["accepted"])

    def test_reject_menu_instead_of_ignoring_extra_edits(self):
        a, b = paired()
        cases = [{"id": "z", "set": {"length": 129}}]
        bad = [b"[]", b'{"cases":[],"cases":[]}', b" " * (er.MENU_LIMIT+1), menu(), menu({}),
               menu({"length": "5/0"}), menu({"length": "=width"}), menu({"unknown": "2mm"}),
               menu({"length": True}), menu({"length": None}), menu({"length": []}),
               menu(*([{"length": 130}]*25)), menu({str(i): 9 for i in range(9)})]
        bad.extend(encode(dict(format="forge.edit-probes/1", cases=rows)) for rows in
                   (cases*2, [dict(cases[0], id="..")], [dict(cases[0], save=True)], [False]))
        for raw in bad:
            with self.subTest(length=len(raw)), self.assertRaises(catalog.DesignError):
                er.compare(a, b, raw)

    def test_cli_read_only_and_strict_about_flags(self):
        with TemporaryDirectory() as path:
            path = Path(path)
            files = dict(zip(("a", "b", "m"), (*paired(), menu({"length": 140})), strict=True))
            for name, raw in files.items():
                (path/name).write_bytes(raw)
            args = ["features", "probe", str(path/"a"), "--against", str(path/"b"), "--edits", str(path/"m")]
            capture = TextIOWrapper(BytesIO(), encoding="utf-8")
            with redirect_stdout(capture):
                self.assertEqual(main(args), 1)
            self.assertEqual(json.loads(capture.buffer.getvalue())["verdict"], "different")
            for argv in (args[:-2], args + ["-o", str(path/"missing")], ["features", "plan", *args[2:]]):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as e:
                    main(argv)
                self.assertEqual(e.exception.code, 2)
            self.assertEqual({p.name: p.read_bytes() for p in path.iterdir()}, files)


class AnchoredPitch(TestCase):
    def test_range_uses_last_center_and_both_edges(self):
        for cols, rows in ((3, 2), (2, 3), (4, 4)):
            initial, _ = h.append(f.plate(150, 95), "pocket", None,
                                  dict(x=12, y=8, length=120, width=72, depth=4))
            doc, _ = h.append(initial, "array", "cut1",
                              dict(x=40, y=20, diameter=6, pitch_x=24, pitch_y=14), cols, rows)
            doc = h.edit(doc, {"cut2_x": "=right 20", "cut2_y": "=top 18"})
            for axis, maximum in (("x", 96/(cols-1)), ("y", 50/(rows-1))):
                field = "cut2_pitch_" + axis
                for valid in (7, maximum):
                    h.edit(doc, {field: valid})
                for invalid in (6.99, maximum+0.01):
                    with self.assertRaises(f.Conflict) as exc:
                        h.edit(doc, {field: invalid})
                    self.assertEqual(exc.exception.pitch, (axis.upper(), invalid, 7, maximum))

    def test_bad_anchor_has_no_suggested_interval(self):
        _, b = paired()
        with self.assertRaises(f.Conflict) as exc:
            h.edit(f.loads(b), {"cut1_x": "=right 1"})
        self.assertIsNone(exc.exception.pitch)
        self.assertEqual(exc.exception.code, "edge")


class DriverContext(TestCase):
    def setUp(self):
        from forge import graph
        d, _ = h.append(f.plate(168, 96, 9), "hole", "base", dict(x=36, y=30, diameter=8))
        driver = graph.upgrade(catalog.design("bracket", {
            "length": 168, "width": 96, "thickness": 9, "height": 36, "hole": 8, "spacing": 36,
        }))
        d["driver"] = graph.edit(driver, {"height": "=(length-width)/2", "spacing": "=height"})
        d["fields"].update(length={"driver": "length"}, width={"driver": "width"},
                           cut1_x={"driver": "spacing"})
        self.blob = f.dumps(d)

    def test_unbound_intermediate_names_its_actual_users(self):
        doc = f.loads(self.blob)
        accepted = h.edit(doc, {"length": 144, "width": 106})
        self.assertEqual(accepted["driver"]["params"]["spacing"], 19)
        with self.assertRaises(h.DriverLimit) as exc:
            h.edit(doc, {"length": 144, "width": 106.02})
        self.assertEqual(f.dumps(doc), self.blob)
        problem = exc.exception
        self.assertEqual(problem.field, "height")
        self.assertEqual(problem.context, dict(kind="bracket", parameter="height",
                         direct_inputs=["length", "width"], bound_fields={"cut1_x": "spacing"}))
        for msg in (problem.en, problem.zh):
            for word in ("bracket.height", "length", "width", "cut1_x", "0.995"):
                self.assertIn(word, msg)
        report = er.compare(self.blob, self.blob, menu({"length": 144, "width": 106.02}))
        self.assertEqual(report["cases"][0]["a"]["issue"]["driver"], problem.context)

    def test_invalid_new_relation_cannot_cite_old_graph(self):
        doc = f.loads(self.blob)
        for change in ({"driver.height": "=17mm"}, {"cut1_x": "=4mm"}, {"cut1_x": 12}):
            with self.assertRaises(catalog.DesignError) as exc:
                h.edit(doc, change)
            self.assertNotIsInstance(exc.exception, h.DriverLimit)
            self.assertEqual(f.dumps(doc), self.blob)
