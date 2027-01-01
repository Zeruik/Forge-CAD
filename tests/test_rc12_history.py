"""RC12 handoff tests. Native reader comparisons live outside the product."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from forge import catalog, feature_history as h, features as f, routing, sketch_linear
from forge.projects import encode, sha

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def request(name):
    return json.loads((EXAMPLES / f"cable-box.{name}.json").read_bytes())


def edge_case(length):
    # The directed segment ends before the top of this stepped organizer.
    doc = routing.apply(routing.cable_box(), request("vertical"))
    doc["features"][0]["points"] = [[0, 0], [200, 0], [200, 120], [208, 120], [208, 150], [0, 150], [0, 0]]
    doc["sketch"].update(directions="RURULD", rules=[f"E{i} = {v} mm" for i, v in
                                                  enumerate([0, 200, 120, 208, 150, 0], 1)])
    doc["ports"]["rules"][:3] = ["L + R = E2 + E6", "R - L = 60", "Y - E5 = -46"]
    doc["routing"]["channel"].update(center_y="114.436", length=length)
    doc["routing"]["channel"]["datum"]["end"] = [200, 120]
    return f.compile_design(doc)["design"]


class RC12(TestCase):
    def setUp(self):
        self.base = routing.cable_box()
        self.vert = routing.apply(self.base, request("vertical"))
        self.start = h.History.first(self.base).change(self.vert)

    def test_preserves_identical_geometry_with_distinct_drivers(self):
        switch = request("vertical")
        switch["channel"].update(edge=switch["revision"] + ":E4", offset="180")
        left = routing.apply(self.base, switch)
        self.assertEqual(f.compile_design(left)["plan"], f.compile_design(self.vert)["plan"])
        source = self.start.change(left).move(-1)
        copy = h.History.unpack(source.rc12_copy())
        self.assertEqual(copy.pack(), source.pack())
        for row, x in ((copy.current, 192), (copy.move(1).current, 176)):
            rules = row["sketch"]["rules"][:]
            rules[1] = "E2 = 216 mm"
            spec = f.compile_design(sketch_linear.apply(row, rules))
            self.assertEqual(spec["routing"]["xyz_lwd_mm"]["tie_channel"][0], x)

    def test_keeps_formula_and_future_edits(self):
        case = h.derived_case()
        seq = h.History.first(case).change(h.edit(case, {"thickness": "3.5"})).move(-1)
        result = h.History.unpack(seq.rc12_copy())
        self.assertEqual(result, seq)
        doc = h.edit(result.move(1).current, {"thickness": "4"})
        self.assertEqual(doc["driver"]["relations"], case["driver"]["relations"])
        self.assertEqual(doc["driver"]["params"]["offset"], 16)
        self.assertEqual(doc["driver"]["params"]["height"], 50)

    def test_forbidden_schemas_anywhere_in_timeline(self):
        angled = routing.apply(self.base, request("inclined"))
        pair = h.History.unpack((EXAMPLES / "tray-pair.features.json").read_bytes())
        slope = pair.move(-1).current
        mirror = pair.current
        independent = pair.current
        b = independent["routing"]["companion"]
        b.pop("mirror")
        b.update(axis="inclined", ends="round", slope="42.0deg", length="64",
                 width="10", depth="7", offset="36", center_y="117")
        for doc, label in ((angled, "fixed slope"), (slope, "angle constraint"),
                           (mirror, "mirrored"), (independent, "independent")):
            for track, pos in ((h.History.first(doc), "1/1 (active)"),
                               (h.History.first(doc).change(self.vert), "1/2 (undo)"),
                               (self.start.change(doc).move(-1), "3/3 (redo)")):
                with self.subTest(label=label, pos=pos):
                    before = track.pack()
                    with self.assertRaises(catalog.DesignError) as error:
                        track.rc12_copy()
                    self.assertIn(pos, error.exception.en)
                    self.assertIn(label, error.exception.en)
                    self.assertIn("保留完整 JSON", error.exception.zh)
                    self.assertEqual(before, track.pack())

    def test_v13_slot_limit_uses_the_actual_old_order_even_in_redo(self):
        fine = h.History.first(edge_case("9.128"))
        self.assertEqual(fine.rc12_copy(), fine.pack())
        track = fine.change(edge_case("9.128000002")).move(-1)
        self.assertEqual(track.current, fine.current)
        self.assertEqual(h.History.unpack(track.pack()), track)
        with self.assertRaisesRegex(catalog.DesignError, "redo.*v13 slot tip"):
            track.rc12_copy()
        with self.assertRaises(catalog.DesignError):
            edge_case("9.128000003")

    def test_no_implicit_schema_migration_or_forged_payload(self):
        doc = json.loads((EXAMPLES / "symmetric.features.json").read_bytes())
        doc["format"] = f.FORMAT
        source = h.History.unpack(encode(doc))
        self.assertEqual(source.current["format"], f.V2)
        for seq in (source, source.change(self.vert).move(-1)):
            with self.assertRaisesRegex(catalog.DesignError, "normalized"):
                seq.rc12_copy()
        reviewed = h.History.unpack(source.pack())
        self.assertEqual(reviewed.rc12_copy(), reviewed.pack())
        bad = json.loads(self.start.pack())
        bad.pop("sha256")
        bad["format"] = h.V16
        with self.assertRaises(catalog.DesignError):
            h.History.unpack(encode(dict(bad, sha256=sha(encode(bad)))))
        with self.assertRaises(catalog.DesignError):
            h.History.unpack(encode(dict(bad, sha256="0"*64)))

    def test_no_clobber_and_post_publish_failure(self):
        with TemporaryDirectory() as d:
            src = Path(d) / "source.json"
            out = Path(d) / "checked.json"
            src.write_bytes(self.start.pack())
            copy = self.start.rc12_copy()
            for path in (src, Path(d) / "features.v13.old.current.json", Path(d) / "snapshot.zip"):
                with self.assertRaises((FileExistsError, catalog.DesignError)):
                    h.write_rc12(path, copy)
            with patch("forge.projects._sync_directory", side_effect=OSError):
                with self.assertRaisesRegex(catalog.DesignError, "unconfirmed"):
                    h.write_rc12(out, copy)
            self.assertEqual(out.read_bytes(), src.read_bytes())
            self.assertEqual(set(Path(d).iterdir()), {src, out})
            with self.assertRaises(FileExistsError):
                h.write_rc12(out, copy)
