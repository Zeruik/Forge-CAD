"""Faults against our own isolated native worker and synthetic files only."""

from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase, mock

from forge.catalog import design, DesignError
from forge.delivery import check_bundle, export
from forge.jobs import Runner, JobError
from forge.projects import Timeline


class JobTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.runner = Runner(self.root)
        self.addCleanup(self.runner.close)
        self.part = design("bracket")

    def result_ready(self):
        folder = Path(self.runner._work.name)
        key = self.runner._id
        end = time.monotonic() + 150
        while not (folder / (key + ".reply")).is_file():
            self.assertIsNone(self.runner._child.poll())
            self.assertLess(time.monotonic(), end)
            time.sleep(0.025)
        return folder / key

    def finish_ready(self):
        """A published reply need not be readable on the same filesystem tick."""
        end = time.monotonic() + 5
        while (product := self.runner.poll()) is None:
            self.assertTrue(self.runner.busy)
            self.assertLess(time.monotonic(), end)
            time.sleep(0.035)
        return product

    def test_preflight_rejects_before_spawning(self):
        with self.assertRaises(DesignError):
            self.runner.start({**self.part, "ops": []})
        self.assertFalse(self.runner.busy)
        self.assertIsNone(self.runner._child)

    def test_cancel_timeout_process_loss_and_recovery(self):
        worker = self.runner
        worker.start(self.part)
        with self.assertRaises(RuntimeError):
            worker.start(self.part)
        first = worker._child
        folder = Path(worker._work.name)
        worker.cancel()
        self.assertIsNotNone(first.poll())
        self.assertFalse(folder.exists())
        self.assertEqual(worker.ledger.events[-1]["state"], "cancelled")
        worker.timeout = 0
        # Keep the real worker in readline: send the request except its delimiter.
        # A completed reply would take precedence over the deadline in poll().
        worker._spawn()
        child = worker._child
        write = child.stdin.write

        def hold_delimiter(data):
            self.assertTrue(data.endswith(b"\n"))
            self.assertNotIn(b"\n", data[:-1])
            return write(data[:-1])

        with mock.patch.object(child.stdin, "write", side_effect=hold_delimiter) as send:
            worker.start(self.part)
            send.assert_called_once()
        folder = Path(worker._work.name)
        limit = time.monotonic() + 5
        while worker.elapsed_ms <= 1000 * worker.timeout:
            self.assertLess(time.monotonic(), limit)
            time.sleep(0.001)
        self.assertIsNone(child.poll())
        self.assertFalse((folder / (worker._id + ".reply")).exists())
        with self.assertRaisesRegex(JobError, "timeout"):
            worker.poll()
        self.assertIsNotNone(child.poll())
        self.assertFalse(worker.busy)
        self.assertFalse(folder.exists())
        event = worker.ledger.events[-1]
        self.assertEqual(event["state"], "timeout")
        self.assertGreater(event["ms"], 1000 * worker.timeout)
        worker.timeout = 150
        worker.start(self.part)
        worker._child.kill()
        worker._child.wait(timeout=10)
        with self.assertRaisesRegex(JobError, "crashed"):
            worker.poll()
        product = worker.build(self.part)
        self.assertTrue(product.metrics["probes_valid"])
        self.assertEqual(worker.ledger.events[-1]["state"], "complete")
        timeline = Timeline.first(self.part)
        path = self.root / "recovered.zip"
        export(path, timeline, product)
        self.assertEqual(check_bundle(path.read_bytes())[0], timeline)

    def test_worker_pipe_loss_discards_only_its_native_results(self):
        self.runner.start(self.part)
        folder = self.result_ready()
        sentinel = folder / "keep.txt"
        sentinel.write_bytes(b"leave me")
        self.runner._child.stdin.close()
        self.assertEqual(self.runner._child.wait(timeout=20), 0)
        self.assertEqual(sentinel.read_bytes(), b"leave me")
        self.assertEqual(list(folder.iterdir()), [sentinel])
        self.assertFalse(folder.with_suffix(".reply").exists())

    def test_digest_mismatch_has_no_deliverable(self):
        self.runner.start(self.part)
        folder = self.result_ready()
        with (folder / "model.step").open("ab") as stream:
            stream.write(b"unapproved change")
        with self.assertRaisesRegex(JobError, "integrity") as ctx:
            self.finish_ready()
        self.assertIn("digest", ctx.exception.detail)
        self.assertIsNone(self.runner.poll())
        self.assertFalse(self.runner.busy)

    def test_locked_cleanup_cannot_masquerade_as_digest_mismatch(self):
        self.runner.start(self.part)
        folder = self.result_ready()
        original = Path.unlink

        def lock(path, *args, **kwargs):
            if path == folder / "model.stl":
                raise PermissionError("simulated file lock")
            return original(path, *args, **kwargs)

        with mock.patch.object(Path, "unlink", lock):
            product = self.finish_ready()
        self.assertTrue(product.metrics["step_valid"])
        self.assertTrue(self.runner._retire)
        self.assertEqual(self.runner.ledger.events[-1]["state"], "complete")
        self.runner.close()
        self.assertFalse(folder.exists())

    def test_locked_read_is_retried_while_outputs_stay_private(self):
        self.runner.start(self.part)
        self.result_ready()
        with mock.patch("forge.jobs.read_limited", side_effect=PermissionError("temporary lock")):
            self.assertIsNone(self.runner.poll())
            self.assertTrue(self.runner.busy)
        self.assertTrue(self.finish_ready().metrics["valid"])
