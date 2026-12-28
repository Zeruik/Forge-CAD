"""Exercise the same command line as a user, including actual CAD readback."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def invoke(*args, fail=False):
    call = subprocess.run([sys.executable, "-B", "-m", "forge", *args],
                          cwd=ROOT, capture_output=True, timeout=180)
    if call.returncode != (2 if fail else 0) or b"Traceback" in call.stderr:
        raise AssertionError(call.stderr.decode("utf8", "replace"))
    return call.stderr if fail else json.loads(call.stdout)


def workflow(directory):
    base = ROOT / "examples/bracket.json"
    edits = ROOT / "examples/relations.json"
    patch, new, restored, bundle = (directory / name for name in
                                   ("edit.json", "new.json", "restored.json", "snapshot.zip"))
    preview = invoke("graph", "plan", base, edits, "-o", patch)
    assert preview["stage"] == "analytical_only"
    change = preview["patch"]
    initial = patch.read_bytes()
    invoke("graph", "plan", base, edits, "-o", patch, fail=True)
    assert patch.read_bytes() == initial
    applied = invoke("graph", "apply", base, patch, "-o", new)
    assert applied["graph_sha256"] == change["target"] == hashlib.sha256(new.read_bytes()).hexdigest()
    assert applied["parent_sha256"] == change["base"]
    assert invoke("graph", "diff", base, new) == change
    assert json.loads(new.read_bytes())["params"]["spacing"] == 78
    assert b"Stale" in invoke("graph", "apply", new, patch, "-o", restored, fail=True)
    assert not restored.exists()
    snapshot = invoke("graph", "export", new, "-o", bundle)
    assert snapshot["snapshot_sha256"] == hashlib.sha256(bundle.read_bytes()).hexdigest()
    assert snapshot["receipt"]["design_sha256"] == invoke("check", bundle)["design_sha256"]
    assert snapshot["receipt"]["reference_volume"] == preview["reference_mm3"]["after"]
    undo = invoke("graph", "apply", new, patch, "--reverse", "-o", restored)
    assert undo["parent_sha256"] == change["target"]
    assert undo["graph_sha256"] == change["base"]
    assert not invoke("graph", "diff", base, restored)["changes"]
    return [preview, applied, snapshot, undo]


class GraphCommands(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory(prefix="支架 CAD ") as folder:
            workflow(Path(folder))

    def test_invalid_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            edits = Path(folder, "edits.json")
            output = Path(folder, "proposal.json")
            for data in ('{"length":"=width","width":"=length"}',
                         '{"hole":6,"hole":8}', '{"width":"=hole*height"}'):
                edits.write_text(data, encoding="utf8")
                invoke("graph", "plan", "examples/bracket.json", edits, "-o", output, fail=True)
                self.assertFalse(output.exists())

    def test_worker_failure_does_not_publish(self):
        from argparse import Namespace
        from unittest.mock import patch
        from forge import graph_cli
        from forge.jobs import JobError

        with tempfile.TemporaryDirectory() as folder:
            base = ROOT / "examples/bracket.json"
            proposal = Path(folder, "proposal.json")
            output = Path(folder, "graph.json")
            graph_cli.run(Namespace(action="plan", design=base,
                                    edits=ROOT / "examples/relations.json", out=proposal))
            original = proposal.read_bytes()
            with patch.object(graph_cli.Runner, "build", side_effect=JobError("timeout")):
                with self.assertRaises(JobError):
                    graph_cli.run(Namespace(action="apply", design=base, patch=proposal,
                                            reverse=False, out=output))
            self.assertFalse(output.exists())
            self.assertEqual(proposal.read_bytes(), original)
