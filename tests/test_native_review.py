"""Native history review uses raw identity, complete editable data and ordered operations separately."""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from forge import catalog, feature_history as h, features, graph, native_review as review, routing
from forge.projects import decode, encode, sha

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def history(rows, cursor=0, outer=None):
    obj = dict(format=outer or h.history_format(rows), cursor=cursor, revisions=rows)
    return encode(dict(obj, sha256=sha(encode(obj))))


def vertical(side):
    request = json.loads((EXAMPLES / "cable-box.vertical.json").read_bytes())
    if side == "left":
        request["channel"].update(edge=request["revision"]+":E4", offset="180")
    return routing.apply(routing.cable_box(), request)


def paired():
    a = h.History.unpack((EXAMPLES / "tray-pair.features.json").read_bytes()).current
    b = deepcopy(a)
    zone = b["routing"]
    zone["companion"].pop("mirror")
    zone["companion"].update(**routing.mirrored_values(zone["channel"]))
    return a, b


class NativeReview(TestCase):
    def setUp(self):
        self.case = h.derived_case()
        self.alt = h.edit(self.case, {"offset": "=thickness+11mm"})

    def test_same_ops_with_same_id_still_distinguishes_directed_edges(self):
        raw = history([vertical("right"), vertical("left")])
        time, data = review.inspect(raw)
        self.assertEqual(time.pack(), raw)
        a, b = data["revisions"]
        self.assertTrue(b["same_operations"])
        left, right = [x["bindings"]["datums"]["channel"] for x in (b, a)]
        self.assertEqual(left["id"], right["id"])
        self.assertEqual((left["edge"], right["edge"]), ("E4", "E2"))
        self.assertNotEqual(left["start"], right["start"])
        self.assertIn("routing.channel.offset", [c["path"] for c in b["changes"]])

    def test_equal_value_and_equal_mesh_inputs_have_distinct_formulas_and_sources(self):
        frozen = h.edit(self.case, {"offset": None})
        _, report = review.inspect(history([self.case, self.alt, frozen], 1))
        a, b, c = report["revisions"]
        self.assertTrue(b["same_operations"] and c["same_operations"])
        self.assertEqual([r["role"] for r in (a, b, c)], ["undo", "active", "redo"])
        self.assertEqual({r["bindings"]["formulas"]["offset"]["mm"] for r in (a, b)}, {14.})
        self.assertEqual([k["path"] for k in b["changes"]], ["driver.relations.offset"])
        self.assertIn("driver.sources.offset", [k["path"] for k in c["changes"]])
        self.assertNotIn("offset", c["bindings"]["formulas"])

    def test_mirror_is_not_a_set_of_literals(self):
        a, b = paired()
        result, report = review.inspect(history([a, b]))
        self.assertEqual(result.move(1).move(-1), result)
        x, y = report["revisions"]
        self.assertTrue(y["same_operations"])
        self.assertEqual(x["bindings"]["datums"]["companion"]["mode"], "mirror")
        self.assertEqual(y["bindings"]["datums"]["companion"]["mode"], "independent")
        self.assertIn("routing.companion.mirror", [k["path"] for k in y["changes"]])

    def test_explicit_prototype_driver_and_exact_numeric_upgrade_only(self):
        doc = h.edit(self.case, {"pitch_x": "=symmetric"})
        doc["format"] = features.FORMAT
        doc["driver"] = graph.flatten(doc["driver"])
        doc["fields"]["pitch_y"]["mm"] = 52
        current, result = review.inspect(history([self.case, doc]))
        self.assertEqual(current.cursor, 0)
        self.assertEqual(result["native"], h.V2)
        self.assertEqual({p["path"] for p in result["revisions"][1]["migration"]},
                         {"format", "driver.schema", "driver.sources", "driver.relations", "fields.pitch_y.mm"})
        self.assertTrue(current._normalized)
        with self.assertRaisesRegex(catalog.DesignError, "normalized"):
            current.rc12_copy()
        clean, after = review.inspect(current.checked())
        self.assertEqual(clean, current)
        self.assertFalse(any(row["migration"] for row in after["revisions"]))
        with self.assertRaisesRegex(catalog.DesignError, "driver.relations.offset"):
            review._migration(self.case, self.alt, 1)

    def test_undo_active_redo_and_digest_first(self):
        for cursor, role in enumerate(("redo", "active", "undo")):
            future = dict(self.case, format="forge.features/17")
            data = history([self.case, future, self.alt], cursor, h.FORMAT)
            with self.assertRaisesRegex(catalog.DesignError, f"2/3 .*{role}.*v17") as exc:
                review.inspect(data)
            self.assertIn("2/3", exc.exception.zh)
        bad = dict(decode(data), sha256="0"*64)
        with self.assertRaisesRegex(catalog.DesignError, "checksum") as exc:
            review.inspect(encode(bad))
        self.assertNotIn("v17", exc.exception.en)
        with self.assertRaisesRegex(catalog.DesignError, "Unsupported history version v17"):
            review.inspect(history([future], 0, "forge.feature-history/17"))

    def test_no_overwrite_of_either_slot_with_nested_future_schema(self):
        candidates = []
        for name in ("routing", "sketch", "ports"):
            row, _ = paired()
            row[name]["format"] = row[name]["format"].split("/")[0]+"/77"
            candidates.append((name, row))
        candidates.append(("driver", dict(self.case, driver=dict(self.case["driver"], schema=77))))
        good = h.History.first(self.case)
        for name, future in candidates:
            for saved in ("latest", "previous"):
                with self.subTest(field=name, slot=saved), TemporaryDirectory() as temp:
                    slots = h.Checkpoints(Path(temp))
                    bad = history([self.case, future])
                    slots.latest.write_bytes(good.pack())
                    slots.previous.write_bytes(good.pack())
                    getattr(slots, saved).write_bytes(bad)
                    self.assertEqual(slots.read(), (good, saved == "latest"))
                    if saved == "latest":
                        self.assertIn("2/2 (redo)", slots.read_reason[0])
                        self.assertIn("v77", slots.read_reason[1])
                    else:
                        self.assertIsNone(slots.read_reason)
                    with self.assertRaisesRegex(catalog.DesignError, name+" v77"):
                        slots.check_formats()
                    before = {p: p.read_bytes() for p in Path(temp).iterdir()}
                    with self.assertRaisesRegex(catalog.DesignError, name+" v77"):
                        slots.update(good.change(self.alt))
                    self.assertEqual(before, {p: p.read_bytes() for p in Path(temp).iterdir()})
                    self.assertEqual(h.Checkpoints(Path(temp)).read()[0], good)

    def test_read_diagnostic_follows_only_the_current_attempt(self):
        with TemporaryDirectory() as d:
            slots = h.Checkpoints(Path(d))
            slots.latest.write_bytes(b"{")
            self.assertEqual(slots.read(), (None, True))
            self.assertIn("Invalid Forge data", slots.read_reason[0])
            source = h.History.first(self.case)
            slots.latest.write_bytes(source.pack())
            self.assertEqual(slots.read(), (source, False))
            self.assertIsNone(slots.read_reason)

    def test_same_active_comparison_includes_cursor_redo_and_missing_rows(self):
        with TemporaryDirectory() as temp:
            a, b = (Path(temp)/name for name in ("a.json", "b.json"))
            raw = history([self.case, self.alt])
            a.write_bytes(raw)
            for data, reason in [(history([self.case], 0), "missing"),
                                 (history([self.case, self.case]), "changes"),
                                 (history([self.case, self.alt], 1), "cursor")]:
                b.write_bytes(data)
                check = review.run(a, against=b)["comparison"]
                self.assertFalse(check["matches"])
                if reason == "cursor":
                    self.assertEqual(check["cursor"], [0, 1])
                    self.assertFalse(check["differences"])
                else:
                    self.assertIn(reason, check["differences"][0])
            b.write_bytes(encode(decode(raw), pretty=True))
            check = review.run(a, against=b)["comparison"]
            self.assertTrue(check["matches"])
            self.assertFalse(check["identical_input"])

    def test_copy_requires_review_of_exact_bytes_and_a_new_name(self):
        raw = history([self.case, self.alt])
        with TemporaryDirectory() as temp:
            path, out = (Path(temp)/p for p in ("prior.json", "copy.json"))
            path.write_bytes(raw)
            digest = review.run(path)["source_sha256"]
            for kwargs in (dict(out=out), dict(reviewed=digest), dict(out=out, reviewed="0"*64),
                           dict(out=out, reviewed=digest, against=path),
                           dict(out=out.with_name("features.current.json"), reviewed=digest),
                           dict(out=out.with_name("features.v16.next.previous.json"), reviewed=digest)):
                with self.assertRaises(catalog.DesignError):
                    review.run(path, **kwargs)
            with patch.object(review, "read_limited", side_effect=[raw, raw+b" "]):
                with self.assertRaisesRegex(catalog.DesignError, "match the review"):
                    review.run(path, out=out, reviewed=digest)
            self.assertEqual(set(Path(temp).iterdir()), {path})
            report = review.run(path, out=out, reviewed=digest)
            self.assertTrue(report["saved"])
            self.assertEqual(out.read_bytes(), raw)
            with self.assertRaises(FileExistsError):
                review.run(path, out=path, reviewed=digest)
            self.assertEqual(path.read_bytes(), raw)
            new = out.with_name("unconfirmed.json")
            with patch("forge.projects.Recovery._require_bytes", side_effect=OSError):
                with self.assertRaisesRegex(catalog.DesignError, "unconfirmed"):
                    review.run(path, out=new, reviewed=digest)
            self.assertEqual(new.read_bytes(), raw)
