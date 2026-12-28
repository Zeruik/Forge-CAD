"""Data-only jobs, project boundaries and transactions. No CAD installation needed."""

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile

from forge import catalog
from forge.delivery import bundle, check_bundle, export
from forge.jobs import Ledger, Product, child_environment
from forge.plugins import compile_design, manifest
from forge.projects import HISTORY_LIMIT, Timeline, Recovery, atomic_write, decode, encode, sha


class ProjectTests(TestCase):
    def setUp(self):
        self.work = TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.path = Path(self.work.name)
        self.a = Timeline.first(catalog.design("bracket"))
        self.b = self.a.change(catalog.design("fixture"))

    def test_branching_immutable_history(self):
        d = self.a.current
        d["params"]["length"] = 101
        self.assertEqual(self.a.current["params"]["length"], 96)
        self.assertIs(self.a.change(self.a.current), self.a)
        branch = self.b.move(0).change(d)
        self.assertEqual(branch.cursor, 1)
        self.assertEqual(branch.at(1)["params"]["length"], 101)
        self.assertEqual(self.b.current["kind"], "fixture")
        self.assertEqual(self.a.fingerprint, self.b.move(0).fingerprint)
        self.assertEqual(Timeline.unpack(branch.pack()), branch)
        with self.assertRaises(IndexError):
            self.b.move(-1)
        with self.assertRaises(IndexError):
            self.b.move(True)

    def test_bounded_history(self):
        timeline = self.a
        for i in range(HISTORY_LIMIT + 4):
            timeline = timeline.change(catalog.design("bracket", {"length": 110 + i}))
        self.assertEqual(len(timeline.revisions), HISTORY_LIMIT)
        self.assertEqual(timeline.cursor, HISTORY_LIMIT - 1)
        self.assertEqual(Timeline.unpack(timeline.pack()), timeline)

    def test_corruption_unknown_fields_and_untrusted_op_lists(self):
        raw = decode(self.b.pack())
        raw["revisions"][0]["params"]["length"] = 100
        with self.assertRaises(catalog.DesignError):
            Timeline.unpack(encode(raw))
        for key in ("ops", "path", "callback", "plugin", "class", "script"):
            with self.subTest(key=key), self.assertRaises(catalog.DesignError):
                Timeline.unpack(encode({**self.a.current, key: "refused"}))
        for bad in (b"", b"\0", b"[]", b'{"k":0,"k":1}', b'{"p":{"x":1,"x":2}}',
                    b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1e9999}', b"[" * 1600 + b"]" * 1600,
                    b'{"a":"' + b"0" * 150000 + b'"}', b'{"x":"\\udcff"}'):
            with self.subTest(prefix=bad[:12]), self.assertRaises(catalog.DesignError):
                decode(bad)

    def test_malformed_revision_cannot_be_hidden_in_history(self):
        raw = decode(self.b.pack())
        raw.pop("sha256")
        raw["revisions"][0]["params"]["hole"] = 0
        with self.assertRaises(catalog.DesignError):
            Timeline.unpack(encode({**raw, "sha256": sha(encode(raw))}))

    def test_atomic_write_keeps_older_bytes_on_failure(self):
        path = self.path / "合成 测试.forge"
        atomic_write(path, self.a.pack())
        with self.assertRaises(FileExistsError):
            atomic_write(path, self.b.pack())
        with mock.patch("os.replace", side_effect=OSError("disk unavailable")), self.assertRaises(OSError):
            atomic_write(path, self.b.pack(), replace=True)
        self.assertEqual(Timeline.open(path), self.a)
        self.assertEqual(list(self.path.iterdir()), [path])
        atomic_write(path, self.b.pack(), replace=True)
        self.assertEqual(Timeline.open(path), self.b)

    def test_recovery_uses_previous_generation(self):
        r = Recovery(self.path)
        self.assertEqual(r.read(), (None, False))
        r.update(self.a)
        r.update(self.b)
        self.assertEqual(r.read(), (self.b, False))
        r.latest.write_bytes(b"truncated")
        self.assertEqual(r.read(), (self.a, True))
        r.update(self.b)
        self.assertEqual(Timeline.open(r.backup), self.a)
        r.clear()
        self.assertEqual(r.read(), (None, False))

    def test_registry_is_closed_and_has_no_user_paths(self):
        ids = {t["id"] for t in manifest()}
        for kind in catalog.PARTS:
            compiled = compile_design(catalog.design(kind))
            self.assertIn(compiled["recipe"], ids)
            self.assertEqual(compiled["kernel"], "forge.solid.occt")
        with self.assertRaises(catalog.DesignError):
            compile_design({**self.a.current, "kind": "../extension"})

    def test_ledger_detects_interrupted_build(self):
        sink = Ledger(self.path)
        sink.record("running")
        self.assertTrue(Ledger(self.path).interrupted)
        self.assertFalse(Ledger(self.path).interrupted)
        for i in range(90):
            sink.record("complete", i)
        self.assertEqual(len(Ledger(self.path).events), 80)
        self.assertEqual(set(sink.events[-1]), {"state", "time", "ms"})
        with self.assertRaises(ValueError):
            sink.record("raw request")
        sink.path.write_bytes(b"bad data")
        self.assertFalse(Ledger(self.path).events)

    def test_isolated_environment(self):
        with mock.patch.dict("os.environ", {"UNRELATED_SETTING": "test", "PYTHONPATH": "test",
                                            "QT_PLUGIN_PATH": "test"}):
            child = child_environment(str(self.path))
        self.assertNotIn("UNRELATED_SETTING", child)
        self.assertNotIn("PYTHONPATH", child)
        self.assertNotIn("QT_PLUGIN_PATH", child)
        self.assertEqual(child["HOME"], str(self.path))

    def test_bundle_integrity_and_stale_revision(self):
        # This fixture tests byte transport only. Actual geometry is covered by worker tests.
        product = Product(self.a.fingerprint, {}, {}, b"step-fixture", b"stl-fixture", {})
        with self.assertRaises(ValueError):
            export(self.path / "stale.step", self.b, product)
        data = bundle(self.a, product)
        self.assertEqual(check_bundle(data)[0], self.a)
        self.assertEqual(bundle(self.a, product), data)
        for member in ("model.step", "model.stl", "design.forge", "receipt.json", "../outside"):
            out = io.BytesIO()
            with ZipFile(io.BytesIO(data)) as before, ZipFile(out, "w") as after:
                for name in before.namelist():
                    after.writestr(name, before.read(name) if member != name else b"tampered")
                if member.startswith("."):
                    after.writestr(member, b"tampered")
            with self.assertRaises(ValueError):
                check_bundle(out.getvalue())
        self.assertEqual(list(self.path.iterdir()), [])
