"""Host-relative bore positions must survive geometry changes, history and explicit copies."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from forge import catalog, features as f, feature_history as h
from forge.projects import decode, encode, sha


def center(doc, tag="lift"):
    return f.compile_design(doc)["reference"]["bores"][tag]["center"][:2]


class CenterHole(TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "examples/nest.features.json"
        self.original = f.loads(path.read_bytes())
        self.first = h.History.first(self.original)
        self.linked = h.center_hole(self.original, "lift")

    def tearDown(self):
        self.assertEqual(self.original, self.first.current)

    def test_resize_offset_translate_and_freeze(self):
        changes = {"seat_length": "7 cm", "seat_width": 50}
        self.assertEqual(center(h.edit(self.original, changes)), [37, 40])
        moved = h.move_pocket(h.edit(self.linked, changes), "seat", {"x": 20, "y": 16})
        self.assertEqual(center(moved), [55, 41])
        self.assertEqual(moved["fields"]["lift_x"], {"layout": "center"})
        frozen = h.edit(moved, {"lift_y": 41})
        changed = h.edit(frozen, {"seat_length": 80, "seat_width": 60})
        self.assertEqual(center(changed), [60, 41])
        self.assertEqual(center(changed, "datum"), [130, 40])
        self.assertEqual(center(changed, "mount__r2c2"), [92, 68])

    def test_driver_and_host_identity(self):
        doc, key = h.append(h.derived_case(), "hole", "well", {"x": 60, "y": 40, "diameter": 4})
        linked = h.center_hole(doc, key)
        changed = h.edit(linked, {"length": 140, "width": 100, "thickness": 4})
        self.assertEqual(center(changed, key), [70, 50])
        self.assertEqual(f.compile_design(changed)["solved"][key+"_x"]["target"], "well")
        with self.assertRaises(catalog.DesignError):
            h.remove(changed, 3)

    def test_only_dedicated_single_hole_axes(self):
        for key in ("seat_x", "lift_diameter", "mount_pitch_x", "mount_y", "length"):
            with self.subTest(key=key), self.assertRaises(f.Conflict) as ctx:
                h.edit(self.original, {key: "=center"})
            self.assertEqual(ctx.exception.code, "center")
        for target in ("seat", "mount", "absent"):
            with self.assertRaises(catalog.DesignError):
                h.center_hole(self.original, target)
        shared = self.first.current
        shared["features"][-1]["y"] = "lift_y"
        del shared["fields"]["datum_y"]
        with self.assertRaises(f.Conflict):
            h.center_hole(shared, "lift")
        for version in (f.FORMAT, f.V2):
            with self.assertRaises(f.Conflict):
                f.compile_design({**self.linked, "format": version})

    def test_recenter_collision_and_exact_web(self):
        doc, tag = h.append(f.plate(), "hole", "base", {"x": 20, "y": 10, "diameter": 4})
        doc, other = h.append(doc, "hole", "base", {"x": 65, "y": 40, "diameter": 4})
        linked = h.center_hole(doc, tag)
        self.assertEqual(center(linked, tag), [60, 40])
        with self.assertRaises(f.Conflict) as ctx:
            h.edit(linked, {"length": 120.002})
        self.assertEqual(ctx.exception.code, "collision")
        self.assertEqual(set(ctx.exception.conflicts), {tag, other})
        self.assertEqual(center(linked, tag), [60, 40])

    def test_compatibility_copies_preserve_the_selected_revision(self):
        timeline = self.first.change(self.linked).change(h.edit(self.linked, {"seat_length": 90}))
        self.assertEqual(center(timeline.current), [57, 40])
        for snapshot, version in ((timeline.rc3_copy(), f.V2), (timeline.rc2_copy(), f.FORMAT)):
            frozen = f.loads(snapshot)
            self.assertEqual(frozen["format"], version)
            self.assertEqual(center(frozen), [57, 40])
            self.assertEqual(f.compile_design(frozen)["plan"], f.compile_design(timeline.current)["plan"])
            self.assertEqual(center(h.edit(frozen, {"seat_length": 95})), [57, 40])
            self.assertEqual("layout" in frozen["fields"]["mount_pitch_x"], version == f.V2)
        self.assertEqual(center(h.edit(timeline.current, {"seat_length": 95})), [59.5, 40])

    def test_undo_redo_version_isolation_and_failure(self):
        future = self.first.change(self.linked)
        undone = future.move(-1)
        data = decode(undone.pack())
        self.assertEqual(data["format"], h.V3)
        self.assertEqual(h.History.unpack(undone.pack()).move(1), future)
        data.pop("sha256")
        data["format"] = h.V2
        with self.assertRaisesRegex(catalog.DesignError, "versions disagree"):
            h.History.unpack(encode({**data, "sha256": sha(encode(data))}))
        with TemporaryDirectory() as tmp:
            store = h.Checkpoints(Path(tmp))
            old = Path(tmp, "features.v2.current.json")
            old.write_bytes(self.first.pack())
            self.assertEqual(store.read(), (None, False))
            store.update(undone)
            store.update(future)
            store.latest.write_bytes(b"{")
            self.assertEqual(store.read(), (undone, True))
            store.clear()
            self.assertEqual(old.read_bytes(), self.first.pack())
