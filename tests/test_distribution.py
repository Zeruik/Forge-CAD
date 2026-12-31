"""QA-only addition. The same read-only workflow continues to run all product gates."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


@unittest.skipUnless(
    os.getenv("GITHUB_ACTIONS") == "true"
    and os.getenv("GITHUB_REPOSITORY") == "Zeruik/Forge-CAD"
    and os.getenv("GITHUB_REF") == "refs/heads/verify/history-distribution"
    and os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch",
    "Manual distribution check on the isolated verification branch only",
)
class Distribution(unittest.TestCase):
    def test_pinned_builds_and_installed_editors(self):
        probe = Path(__file__).resolve().parents[1] / "tools/distribution_probe.py"
        result = subprocess.run([sys.executable, "-I", "-B", "-S", probe], timeout=1020)
        self.assertEqual(result.returncode, 0)
