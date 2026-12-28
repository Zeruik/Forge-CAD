"""Feature planning and conflicts."""
from copy import deepcopy
import math
import unittest

from forge import features as ft, graph
from forge import catalog
from forge.jobs import Product
from forge.projects import encode, sha


def sizes(doc, **values):
    doc["fields"].update({key: {"mm": value, "source": "manual"} for key, value in values.items()})


def add(doc, tag, kind, **args):
    doc["features"].append({"type": kind, "id": tag, "source": "rules", **args})


def support():
    part = catalog.design("bracket")
    p = part["params"]
    doc = ft.plate(p["length"], p["width"], p["thickness"])
    sizes(doc, x=16, y=25, pitch=p["spacing"], bore=p["hole"])
    add(doc, "mount", "array", target="base", x="x", y="y", diameter="bore",
        columns=2, rows=1, pitch_x="pitch")
    return doc


def recessed():
    doc = ft.plate()
    sizes(doc, u=24, v=16, lx=72, ly=48, depth=5)
    add(doc, "inside", "rectangle", x="u", y="v", length="lx", width="ly")
    add(doc, "well", "pocket", profile="inside", depth="depth")
    return doc


def fixture():
    doc = recessed()
    sizes(doc, x=10, y=8, step_x=100, step_y=64, bore=6, cx=60, cy=40, pilot=4)
    add(doc, "mount", "array", target="base", x="x", y="y", diameter="bore",
        rows=2, columns=2, pitch_x="step_x", pitch_y="step_y")
    add(doc, "drain", "hole", target="well", x="cx", y="cy", diameter="pilot")
    return doc


def shell():
    driver = graph.upgrade(catalog.design("enclosure"), source="default")
    driver = graph.edit(driver, {"offset": "=thickness * 2 + 8 mm", "height": "=thickness * 10 + 10 mm"})
    doc = ft.plate()
    doc["driver"] = driver
    doc["fields"] = {k: {"driver": k} for k in ("length", "width", "height", "thickness", "offset", "hole")}
    sizes(doc, pitch_x=92, pitch_y=52)
    add(doc, "inside", "rectangle", inset="thickness")
    add(doc, "well", "pocket", profile="inside", floor="thickness")
    add(doc, "mount", "array", target="well", x="offset", y="offset", diameter="hole",
        rows=2, columns=2, pitch_x="pitch_x", pitch_y="pitch_y")
    return doc


def changed_shell():
    doc = shell()
    doc["driver"] = graph.edit(doc["driver"], {"thickness": "4 mm"})
    return doc


def grid_plate():
    doc = ft.plate()
    sizes(doc, x=12, y=10, dx=32, dy=20, d=6)
    add(doc, "grid", "array", target="base", x="x", y="y", diameter="d",
        rows=4, columns=4, pitch_x="dx", pitch_y="dy")
    return doc


def two_pockets():
    doc = recessed()
    sizes(doc, xx=5, ww=18)
    add(doc, "left", "rectangle", x="xx", y="v", length="ww", width="ly")
    add(doc, "cut", "pocket", profile="left", floor="depth")
    return doc


class PlanningTests(unittest.TestCase):
    def rejected(self, doc, code):
        before = deepcopy(doc)
        with self.assertRaises(ft.Conflict) as failure:
            ft.compile_design(doc)
        self.assertEqual(failure.exception.code, code)
        self.assertEqual(doc, before)
        return failure.exception

    def test_pitch_limits_use_pocket_origin_and_whole_array(self):
        doc = shell()
        grid = doc["features"][-1]
        grid["columns"] = 3
        error = self.rejected(doc, "edge")
        self.assertEqual(error.pitch, ("X", 92, 5, 50))
        self.assertIn("5–50 mm", error.zh)
        sizes(doc, pitch_x=3)
        self.assertEqual(self.rejected(doc, "pitch").pitch, ("X", 3, 5, 50))
        sizes(doc, pitch_x=50)
        ft.compile_design(doc)
        grid["rows"] = 3
        self.assertEqual(self.rejected(doc, "edge").pitch, ("Y", 52, 5, 30))
        sizes(doc, pitch_y=30)
        ft.compile_design(doc)
        sizes(doc, start_x=110)
        grid["x"] = "start_x"
        self.assertIn("cannot fit", self.rejected(doc, "edge").en)
        sizes(doc, start_x=1)
        self.assertIsNone(self.rejected(doc, "edge").pitch)

    def test_plain_plate_and_exact_shape_of_plan(self):
        doc = ft.plate()
        work = ft.compile_design(doc)
        plan = work["plan"]
        self.assertEqual(set(plan), {"ops", "volume", "bounds", "checks"})
        self.assertEqual(plan["bounds"], [0, 0, 0, 120, 80, 8])
        self.assertEqual(plan["volume"], 76800)
        self.assertEqual(work["reference"]["area"], 22400)
        self.assertEqual(work["reference"]["centroid"], [60, 40, 4])
        self.assertEqual(ft.loads(ft.dumps(doc)), doc)
        self.assertEqual(sha(ft.dumps(doc)), work["fingerprint"])

    def test_mixed_top_and_floor_bores(self):
        work = ft.compile_design(fixture())
        expected = 120*80*8 - 72*48*5 - math.pi * (4*9*8 + 4*3)
        self.assertAlmostEqual(work["plan"]["volume"], expected)
        ref = work["reference"]
        self.assertEqual(ref["bores"]["mount__r2c2"]["center"], [110, 72, 4])
        self.assertEqual(ref["bores"]["drain"]["center"], [60, 40, 1.5])
        self.assertEqual(ref["owners"]["mount__r2c2"], "mount")
        self.assertAlmostEqual(ref["centroid"][0], 60)
        self.assertAlmostEqual(ref["centroid"][1], 40)

    def test_catalog_v1_driver_migrates_without_mutation(self):
        doc = shell()
        doc["driver"] = catalog.design("enclosure")
        spec = ft.compile_design(doc)
        self.assertEqual(doc["driver"]["schema"], 1)
        self.assertEqual(spec["design"]["driver"]["schema"], 2)
        self.assertEqual(spec["solved"]["thickness"]["source"], "import")
        self.assertEqual(spec["plan"], ft.compile_design(shell())["plan"])

    def test_driver_rebuild_and_reversal(self):
        a, b = shell(), changed_shell()
        before, after = ft.compile_design(a), ft.compile_design(b)
        self.assertEqual(before["solved"]["offset"]["source"], "derived")
        self.assertEqual(after["plan"]["bounds"][5], 50)
        self.assertEqual(after["plan"]["ops"][1]["size"], [112, 72, 47])
        self.assertEqual(after["reference"]["bores"]["mount__r1c1"]["center"], [16, 16, 2])
        self.assertEqual(list(before["reference"]["bores"]), list(after["reference"]["bores"]))
        self.assertNotEqual(before["fingerprint"], after["fingerprint"])
        transaction = graph.make_patch(a["driver"], b["driver"])
        b["driver"] = graph.apply_patch(b["driver"], transaction, reverse=True)
        self.assertEqual(ft.dumps(b), ft.dumps(a))
        stale = shell()
        stale["driver"]["params"]["offset"] += 1
        with self.assertRaises(catalog.DesignError):
            ft.compile_design(stale)

    def test_source_only_change_and_stale_receipt(self):
        doc = support()
        first = ft.compile_design(doc)
        doc["features"][0]["source"] = "import"
        second = ft.compile_design(doc)
        self.assertNotEqual(first["fingerprint"], second["fingerprint"])
        self.assertEqual(first["plan"], second["plan"])
        with self.assertRaises(ft.Conflict) as stale:
            ft.receipt(doc, Product(first["fingerprint"], {}, {}, b"", b"", {}))
        self.assertEqual(stale.exception.code, "stale")

    def test_array_identity_stable_on_growth(self):
        doc = support()
        doc["fields"]["pitch"]["mm"] = 16
        baseline = ft.compile_design(doc)
        doc["features"][-1]["columns"] = 4
        more = ft.compile_design(doc)
        for key, old in baseline["reference"]["bores"].items():
            self.assertEqual(old, more["reference"]["bores"][key])
        self.assertEqual(len(more["reference"]["bores"]), 4)

    def test_reject_extra_commands_paths_and_expressions(self):
        for value in ("path/to/file", "length + 1", "unknown", {"run": "script"}, 1, False):
            doc = support()
            doc["features"][0]["length"] = value
            self.rejected(doc, "ref")
        for value in (False, "8 mm", "1+2", math.inf, -1):
            doc = ft.plate()
            doc["fields"]["height"]["mm"] = value
            self.rejected(doc, "length")
        doc = ft.plate()
        doc["features"][1]["command"] = "unexpected"
        self.rejected(doc, "unsupported")
        with self.assertRaises(catalog.DesignError):
            ft.loads(b'{"format":"forge.features/1","format":"forge.features/1"}')
        with self.assertRaises(catalog.DesignError):
            ft.loads(b" " * 9000)

    def test_limits_and_version(self):
        for k, v in (("format", "forge.features/2"), ("unit", "inch"), ("code", "ignored")):
            self.rejected(ft.plate() | {k: v}, "schema")
        for n in (0, True, 1, 7, 1.5, 2**50):
            doc = support()
            doc["features"][-1]["columns"] = n
            self.rejected(doc, "count")
        doc = fixture()
        doc["features"][-2].update(rows=4, columns=5)
        self.rejected(doc, "count")
        doc = support()
        doc["fields"]["pitch"]["mm"] = 8.999
        self.rejected(doc, "pitch")
        doc["fields"]["pitch"]["mm"] = 9
        ft.compile_design(doc)

    def test_order_and_source_collisions(self):
        doc = support()
        doc["features"][0]["id"] = "mount__r1c1"
        self.rejected(doc, "id")
        doc["features"][0]["id"] = "base"
        self.rejected(doc, "id")
        doc = fixture()
        doc["features"][3]["profile"] = "outline"
        self.rejected(doc, "order")
        doc = support()
        doc["features"][1]["source"] = "derived"
        self.rejected(doc, "source")
        doc = support()
        doc["features"].reverse()
        self.rejected(doc, "order")
        doc = fixture()
        doc["features"][3].update(floor="x")
        self.rejected(doc, "unsupported")

    def test_localized_collision_paths(self):
        doc = fixture()
        doc["fields"]["x"]["mm"] = 24
        doc["fields"]["y"]["mm"] = 20
        error = self.rejected(doc, "cross")
        self.assertEqual(error.field, "features[4]")
        self.assertEqual(error.conflicts, ("mount__r1c1", "well"))
        self.assertIn("腔壁", error.zh)
        doc = fixture()
        doc["features"][-1]["x"] = "x"
        self.rejected(doc, "edge")
        doc = fixture()
        add(doc, "again", "hole", target="well", x="cx", y="cy", diameter="pilot")
        self.assertEqual(self.rejected(doc, "collision").conflicts, ("again", "drain"))

    def test_multiple_pockets_and_wall_boundary(self):
        doc = recessed()
        add(doc, "left", "rectangle", x="u", y="v", length="lx", width="ly")
        add(doc, "cut", "pocket", profile="left", floor="depth")
        self.rejected(doc, "pocket")
        doc = recessed()
        doc["fields"]["depth"]["mm"] = 7.1
        self.rejected(doc, "wall")
        doc["fields"]["depth"]["mm"] = 7
        ft.compile_design(doc)
        doc["fields"]["u"]["mm"] = 1
        ft.compile_design(doc)
        doc["fields"]["u"]["mm"] = 0.9999
        self.rejected(doc, "wall")
        self.assertEqual(len(ft.compile_design(two_pockets())["plan"]["ops"]), 3)

    def test_reject_orphans_and_missing_bindings(self):
        doc = shell()
        doc["fields"]["hole"]["driver"] = "unavailable"
        self.rejected(doc, "source")
        doc = ft.plate()
        sizes(doc, unused=5)
        self.rejected(doc, "unused")
        doc = recessed()
        doc["features"].pop()
        self.rejected(doc, "order")

    def test_count_ceiling_and_stable_operation_ids(self):
        doc = grid_plate()
        spec = ft.compile_design(doc)
        self.assertEqual(len(spec["plan"]["ops"]), 17)
        self.assertAlmostEqual(spec["plan"]["volume"], 8 * (120*80 - math.pi * 16*9))
        self.assertEqual(spec["reference"]["bores"]["grid__r4c4"]["center"], [108, 70, 4])
        add(doc, "extra", "hole", target="base", x="x", y="y", diameter="d")
        self.rejected(doc, "count")

    def test_diagonal_wall_clearance_and_topology(self):
        doc = recessed()
        sizes(doc, cx=21, cy=13, d=6)
        add(doc, "cut", "hole", target="base", x="cx", y="cy", diameter="d")
        ft.compile_design(doc)  # sqrt(3² + 3²) - 3 > 1
        doc["fields"]["cx"]["mm"] = 22
        self.rejected(doc, "cross")  # sqrt(2² + 3²) - 3 < 1
        doc = support()
        add(doc, "late", "rectangle", x="x", y="y", length="pitch", width="y")
        self.rejected(doc, "order")
        doc = support()
        add(doc, "unknown", "fillet", radius="bore")
        self.rejected(doc, "unsupported")

    def test_detached_inputs_and_duplicate_keys(self):
        doc = shell()
        a = ft.compile_design(doc)
        before = ft.dumps(doc)
        a["solved"]["pitch_x"]["mm"] = 77
        self.assertEqual(ft.dumps(a["design"]), before)
        a["design"]["features"][0]["source"] = "manual"
        a["design"]["driver"]["params"]["offset"] += 1
        self.assertEqual(ft.dumps(doc), before)
        duplicate = before.replace(b'"mm":92.0', b'"mm":92.0,"mm":92.0', 1)
        self.assertNotEqual(duplicate, before)
        with self.assertRaises(catalog.DesignError):
            ft.loads(duplicate)

    def test_disjoint_feature_order_keeps_geometry_but_changes_revision(self):
        doc = fixture()
        before = ft.compile_design(doc)
        doc["features"][-1], doc["features"][-2] = doc["features"][-2], doc["features"][-1]
        after = ft.compile_design(doc)
        self.assertNotEqual(before["fingerprint"], after["fingerprint"])
        self.assertEqual(before["reference"]["bores"], after["reference"]["bores"])
        self.assertEqual(before["plan"]["volume"], after["plan"]["volume"])
        self.assertEqual(before["reference"]["centroid"], after["reference"]["centroid"])
