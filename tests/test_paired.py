"""Editor-native dual channel graph. Synthetic examples only."""
from copy import deepcopy
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from forge import (catalog, diameters, feature_history as h, features as f, impact, outline,
                   plugins, ports, routing, sketch_linear)
from forge.projects import encode, sha
from forge.splice import splice

SAMPLES = Path(__file__).resolve().parents[1]/"examples"


def read(name):
    return h.History.unpack((SAMPLES/(name+".json")).read_bytes())


def revision(doc):
    return f.compile_design(doc)["fingerprint"]


def update(doc, b=None):
    spec = f.compile_design(doc)
    edges = outline.edge_table(spec)
    graph = spec["design"]["routing"]
    req = {"revision": spec["fingerprint"]}
    if "window" in graph:
        req["window"] = graph["window"]
    for role, datum in routing.datums(spec["design"]):
        row = graph[role].copy()
        row.pop("datum")
        edge, = [e for e in edges if all(e[k] == datum[k] for k in ("start", "end"))]
        req[role] = dict(row, edge=edge["ref"])
    if b is not None:
        req["companion"] = dict(b, edge=req["companion"]["edge"])
    return req


def center(doc, role):
    op, = [x for x in f.compile_design(doc)["plan"]["ops"] if x["id"] == role]
    return tuple(x+s/2 for x, s in zip(op["origin"][:2], op["size"][:2]))


class Paired(unittest.TestCase):
    def setUp(self):
        self.old = read("tray-start")
        self.history = read("tray-pair.features")
        self.doc = self.history.current
        self.free = dict(ends="round", axis="inclined", offset="36", center_y="117",
                         length="64", width="10", slope="42.0deg", depth="7")

    def test_same_solid_distinct_sources_and_response(self):
        req = json.loads((SAMPLES/"tray-pair.json").read_bytes())
        self.assertEqual(self.old.change(routing.apply(self.old.current, req)), self.history)
        left = routing.apply(self.doc, update(self.doc, self.free))
        req = update(self.doc, dict(self.free, offset="190"))
        req["companion"]["edge"] = req["channel"]["edge"]
        right = routing.apply(self.doc, req)
        docs = self.doc, left, right
        self.assertEqual(len(set(map(revision, docs))), 3)
        for item in docs:
            self.assertEqual(plugins.compile_design(item)["plan"], f.compile_design(self.doc)["plan"])
            graph = item["routing"]
            self.assertNotEqual(graph["channel"]["datum"]["id"], graph["companion"]["datum"]["id"])
        for a, b in zip(docs, docs[1:]):
            changes = [e for e in impact.compare(a, b)["rows"] if e["state"] != "same"]
            self.assertEqual([(e["id"], e["state"], e["drivers_changed"]) for e in changes],
                             [("companion", "reference", True)])
        for item, expected in zip(docs, (34, 36, 42)):
            rules = item["sketch"]["rules"][:]
            rules[1] = "E2 = 232"
            wide = sketch_linear.apply(item, rules)
            change = update(wide)
            change["channel"].update(offset="34", slope="-46.0deg", depth="8")
            final = routing.apply(wide, change)
            self.assertEqual(center(final, "companion"), (expected, 117))
            self.assertEqual(center(final, "tie_channel"), (198, 117))
            row = impact.snapshot(final)["companion"]
            self.assertEqual(row["mm"]["depth"], 8 if item is self.doc else 7)
            self.assertAlmostEqual(row["mm"]["dy"], 54*math.sin(math.radians(46 if item is self.doc else 42)))

    def test_atomicity_missing_link_stale_edges_and_optional_deletion(self):
        d = self.doc
        start = f.dumps(d)
        req = update(d)
        wrong = update(d)
        wrong["companion"]["edge"] = wrong["channel"]["edge"]
        for bad in (wrong, dict(req, revision=revision(self.old.current)),
                    {k:v for k,v in req.items() if k != "companion"},
                    {k:v for k,v in req.items() if k != "window"},
                    dict(revision=revision(d), remove=True), dict(req, companion=False),
                    dict(revision=revision(d), window=req["window"], companion=None),
                    dict(req, companion=dict(req["companion"], depth="7")),
                    dict(req, companion=dict(req["companion"], mirror="companion")),
                    dict(req, companion=dict(req["companion"], edge=revision(self.old.current)+":E4")),
                    update(d, dict(self.free, offset="78")), update(d, dict(self.free, depth="22")),
                    update(d, dict(self.free, slope="3:4")), update(d, dict(self.free, slope="80.1deg"))):
            with self.assertRaises(catalog.DesignError, msg=str(bad)):
                routing.apply(d, bad)
        self.assertEqual(start, f.dumps(d))
        single = routing.apply(d, dict(req, companion=None))
        self.assertEqual(single, self.old.current)
        self.assertNotIn("routing", routing.apply(d, dict(revision=revision(d), remove=True, companion=None)))
        self.assertNotIn("window", routing.apply(d, dict(req, window=None))["routing"])
        just_window = routing.apply(d, dict(req, channel=None, companion=None))
        self.assertEqual(just_window["routing"], {"format": routing.FORMAT, "window": req["window"]})
        with self.assertRaises(catalog.DesignError):
            ports.apply(d, dict(revision=revision(d), remove=True))
        for field in ("id", "start", "end"):
            broken = deepcopy(d)
            broken["routing"]["companion"]["datum"][field] = d["routing"]["channel"]["datum"][field]
            with self.assertRaises(catalog.DesignError):
                f.compile_design(broken)

    def test_repeated_preview_does_not_modify_its_base(self):
        snapshot = f.compile_design(self.doc)
        request = update(self.doc)
        original = deepcopy((snapshot, request))
        trial = routing.preview(snapshot, request)
        trial["design"]["routing"]["channel"]["depth"] = "1"
        with self.assertRaises(catalog.DesignError):
            routing.preview(snapshot, dict(request, revision="stale"))
        with self.assertRaises(catalog.DesignError):
            routing.preview(snapshot, update(self.doc, dict(self.free, offset="78")))
        edit = update(self.doc, dict(self.free, depth="9"))
        self.assertEqual(routing.preview(snapshot, edit), f.compile_design(routing.apply(self.doc, edit)))
        self.assertEqual((snapshot, request), original)
        self.assertEqual(routing.preview(snapshot, request), snapshot)

    def test_finite_crossing_and_one_mm_web(self):
        req = update(self.doc, dict(self.free, length="32", width="8", offset="103", slope="60.0deg"))
        req["channel"].update(length="30", width="6", offset="103", slope="-60.0deg")
        spec = f.compile_design(routing.apply(self.doc, req))
        self.assertAlmostEqual(spec["routing"]["web_mm"], 1)
        for offset in ("103.001", "113"):
            req["channel"]["offset"] = req["companion"]["offset"] = offset
            with self.assertRaisesRegex(catalog.DesignError, "web"):
                routing.apply(self.doc, req)
        from forge.inclined import Spine
        self.assertEqual(Spine(0, 0, 30, "60.0deg").separation(Spine(0, 0, 30, "-60.0deg")), 0)

    def test_collision_identifies_attempt_obstacle_and_driver(self):
        d = self.doc
        specs = f.compile_design(d)
        for req, obstacle, driver, cx in (
                (update(d, dict(self.free, offset="78")), "port_left", "companion.offset", 78),
                (update(d, dict(self.free, offset="190")), "tie_channel", "companion.offset", 190)):
            with self.assertRaises(routing.ChannelConflict) as error:
                routing.preview(specs, req)
            note = error.exception
            self.assertEqual((note.obstacle, note.field), (obstacle, driver))
            p, q, radius = note.attempt
            self.assertEqual(radius, 5)
            self.assertEqual(((p[0]+q[0])/2, (p[1]+q[1])/2), (cx, 117))
            self.assertNotIn("companion", note.diagram[1])
        self.assertEqual(specs, f.compile_design(d))

    def test_explicit_segment_inheritance(self):
        d = self.doc
        req = dict(ref=revision(d)+":E4", mode="split", offset="90", width="8", depth="4")
        with self.assertRaisesRegex(catalog.DesignError, "companion"):
            splice(d, dict(req, keep="last"))
        cut = splice(d, dict(req, keep="first"))
        for name in ("tie_channel", "companion"):
            self.assertEqual(center(d, name), center(cut, name))
        self.assertEqual(cut["routing"]["channel"], d["routing"]["channel"])
        link = cut["routing"]["companion"]["datum"]
        self.assertEqual(link["end"], [0, 72])
        self.assertEqual(link["id"], d["routing"]["companion"]["datum"]["id"])
        merge = dict(mode="merge", ref=revision(cut)+":E4", keep="first")
        self.assertEqual(splice(cut, merge), d)
        with self.assertRaises(catalog.DesignError):
            splice(cut, dict(merge, keep="last"))
        with self.assertRaises(catalog.DesignError):
            splice(cut, dict(req, keep="first"))

    def test_history_guards_and_recovery(self):
        undone = self.history.move(-1)
        self.assertEqual(undone.current, self.old.current)
        self.assertEqual(h.History.unpack(undone.pack()).move(1), self.history)
        raw = json.loads(undone.pack())
        self.assertEqual(raw["format"], h.V16)
        for corrupt in ("version", "redo"):
            obj = deepcopy(raw)
            obj.pop("sha256")
            if corrupt == "version":
                obj["format"] = h.V15
            else:
                obj["revisions"][1]["routing"]["companion"]["mirror"] = "missing"
            with self.assertRaises(ValueError):
                h.History.unpack(encode(dict(obj, sha256=sha(encode(obj)))))
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store = h.Checkpoints(root)
            self.assertTrue(store.latest.name.startswith("features.v16."))
            prior = [root/("features.v15.0.2.0rc12."+name+".json") for name in ("current", "previous")]
            for p in prior:
                p.write_bytes(self.old.pack())
            self.assertEqual(store.read(), (None, False))
            store.update(undone)
            with patch("forge.feature_history.atomic_write", side_effect=OSError()):
                with self.assertRaises(OSError):
                    store.update(self.history)
            self.assertEqual(store.read(), (undone, False))
            store.update(self.history)
            store.latest.write_bytes(b"{")
            self.assertEqual(store.read(), (undone, True))
            store.clear()
            self.assertTrue(all(p.read_bytes() == self.old.pack() for p in prior))

    def test_matcher_and_executable_plan_have_different_responsibilities(self):
        from forge import kernel
        from forge.round_slots import assign
        doc = f.compile_design(self.doc)
        plan = doc["plan"]
        kernel._validate(plan)
        cut = plan["ops"][-1]
        self.assertEqual(cut["id"], "companion")
        # A caller cannot submit an experimental name as a product operation.
        cut["id"] = "pencil"
        with self.assertRaisesRegex(kernel.KernelError, "Invalid round channel"):
            kernel._validate(plan)
        # A geometric check still attributes an individual cut to its supplied name.
        op = dict(id="pencil", shape="round_channel", origin=[0, 0, 4], size=[20, 4, 5])
        faces = [dict(type="slot_end", op="pencil", inward=True, axis=[0, 0, 1],
                      radius=2, depth=4, center=[cx, 2, 6], tip=[tx, 2, 6])
                 for cx, tx in ((2, 0), (18, 20))]
        self.assertEqual(assign([op], faces[::-1], native=True), {"pencil": faces})
        with self.assertRaisesRegex(ValueError, "misattributed"):
            assign([dict(op, id="pen")], faces, native=True)
        with self.assertRaisesRegex(ValueError, "repeated"):
            assign([op, op], faces + [dict(x, radius=3) for x in faces], native=False)

    def test_reserved_feature_and_preflight(self):
        d = read("mount-pair.features").current
        bad = deepcopy(d)
        bad["features"][2]["id"] = "companion"
        with self.assertRaisesRegex(catalog.DesignError, "reserved"):
            f.compile_design(bad)
        changed, key = h.append(d, "hole", "base", dict(x=32, y=73, diameter=4))
        maximum, reason = diameters.limit(f.compile_design(changed), {key})
        self.assertIn("companion", reason)
        self.assertAlmostEqual(maximum, 2*(11*math.cos(math.radians(27.5))-4-1))
        self.assertEqual(read("bin-pair.features").current["format"], f.V16)
