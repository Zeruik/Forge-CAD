"""Linux lifecycle regression tests with the real app and tiny metadata-only dependencies.

These exercise installation, isolated CLI startup and removal. No Qt or OCCT
functionality is claimed here. Native release acceptance uses the real wheels.
"""

from __future__ import annotations

from base64 import urlsafe_b64encode
import contextlib
import csv
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "packaging" / "linux" / "install.py"
PINS = {
    "cadquery-ocp-proxy": ("8.0.1.2.0", "py3-none-any"),
    "cadquery-ocp-novtk": ("8.0.1.2.0", "cp312-cp312-manylinux_2_28_x86_64"),
    "shiboken6": ("6.12.1", "cp310-abi3-manylinux_2_34_x86_64"),
    "pyside6-essentials": ("6.12.1", "cp310-abi3-manylinux_2_34_x86_64"),
}


def load_module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def miniature_wheel(folder, name, pin, problem=None):
    """Generate data-only test fixtures. The outer lock covers even broken fixtures."""
    version, tag = pin
    stem = f"{name.replace('-', '_')}-{version}"
    output = folder / f"{stem}-{tag}.whl"
    info = stem + ".dist-info/"
    if problem == "version":
        version = "999.0"
    if problem == "platform":
        tag = "cp312-cp312-win_amd64"
    files = {
        info + "METADATA": f"Name: {name}\nVersion: {version}\n\n".encode(),
        info + "WHEEL": f"Wheel-Version: 1.0\nTag: {tag}\n\n".encode(),
        info + "licenses/NOTICE": b"Metadata-only local fixture",
    }
    if problem == "escape":
        files["../../escape"] = b"not a valid wheel member"
    if problem == "hook":
        files["unwanted.pth"] = b"# hooks are outside the supported layout"
    rows = io.StringIO()
    writer = csv.writer(rows)
    with ZipFile(output, "w") as z:
        z.writestr(info, b"")
        for key, data in files.items():
            member = ZipInfo(key)
            if problem == "link" and key.endswith("NOTICE"):
                member.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(member, data)
            if problem == "record":
                data = bytes(len(data))
            hashed = urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
            writer.writerow([key, "sha256=" + hashed, len(data)])
        writer.writerow([info + "RECORD", "", ""])
        z.writestr(info + "RECORD", rows.getvalue())
    return output


@unittest.skipUnless(sys.platform == "linux" and sys.version_info[:2] == (3, 12)
                     and os.uname().machine == "x86_64", "Requires the Linux release platform")
class LinuxLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.builder = load_module(ROOT / "packaging" / "forge_build.py")
        cls.version = cls.builder.VERSION

    def setUp(self):
        sandbox = TemporaryDirectory(prefix="forge-qa-")
        self.addCleanup(sandbox.cleanup)
        self.area = Path(sandbox.name)
        self.home = self.area / "home"
        self.data = self.area / "data"
        self.config = self.area / "config"
        self.state = self.area / "state"
        self.home.mkdir()
        self.env = {
            "HOME": str(self.home), "TMPDIR": str(self.area),
            "XDG_DATA_HOME": str(self.data), "XDG_CONFIG_HOME": str(self.config),
            "XDG_STATE_HOME": str(self.state), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
        }
        self.bundle = self.area / "release"
        self.cache = self.bundle / "wheelhouse"
        self.cache.mkdir(parents=True)
        self.program = self.bundle / "install.py"
        shutil.copyfile(INSTALLER, self.program)
        self.app = self.bundle / self.builder.build_wheel(self.bundle)
        self.lock = self.bundle / "requirements.lock"
        self.sums = self.bundle / "SHA256SUMS"
        self.default = self.data / "forge-cad" / "versions" / self.version
        self.prefix = self.area / "设计 部件 (A)'s $HOME"
        self.make_payload()

    def make_payload(self, problem=None):
        pins = []
        for name, pin in PINS.items():
            fixture = miniature_wheel(self.cache, name, pin, problem if name == "shiboken6" else None)
            pins.append(f"{name}=={pin[0]} \\\n    --hash=sha256:{digest(fixture)}\n")
        self.lock.write_text("# Local metadata-only test fixtures\n" + "".join(pins))
        self.update_sums()

    def update_sums(self):
        self.sums.write_text("".join(f"{digest(p)}  {p.name}\n"
                                     for p in (self.program, self.app, self.lock)))

    def invoke(self, *args, expected=0, env=None):
        result = subprocess.run(args, env=self.env if env is None else env, cwd=ROOT,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=60, encoding="utf8")
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
        return result.stdout if expected == 0 else result.stderr

    def command(self, *args, script=None, **kwargs):
        return self.invoke(sys.executable, "-I", "-B", "-S", script or self.program,
                           *args, **kwargs)

    def test_empty_cache_lists_all_dependencies_before_install(self):
        message = self.command("install", "--wheelhouse", self.cache / "empty", expected=1)
        self.assertIn("--wheelhouse", message)
        self.assertEqual(message.count(".whl"), 4)
        self.assertFalse(self.default.exists())

    def test_offline_preflight_and_real_cli(self):
        self.assertRegex(self.command("--help"), r"\bNo\s+sudo\b")
        self.assertIn("--autostart", self.command("install", "--help"))
        self.assertIn("5 wheel archives", self.command("check", "--wheelhouse", self.cache))
        self.assertFalse(self.default.exists())
        self.command("install")
        self.assertFalse((self.config / "autostart").exists())
        self.assertFalse((self.data / "applications").exists())
        launcher = self.default / "bin" / "forge-cad"
        self.assertEqual(self.invoke(launcher, "--version").strip(), "Forge " + self.version)
        plan = json.loads(self.invoke(launcher, "plan", "bracket length 110 mm"))
        self.assertEqual(plan["design"]["params"]["length"], 110)
        self.assertFalse(list(self.default.rglob("__pycache__")))
        self.assertIn("Verified", self.command("verify"))
        self.sums.unlink()
        manager = self.default / "manage.py"
        self.command("verify", script=manager)
        self.command("uninstall", script=manager)
        self.assertFalse(self.default.exists())

    def test_parallel_copies_and_explicit_desktop_entries(self):
        self.command("install")
        self.command("install", "--prefix", self.prefix, "--menu", "--autostart")
        self.assertIn("Forge", self.invoke(self.prefix / "bin" / "forge-cad", "--version"))
        menus = list((self.data / "applications").glob("*.desktop"))
        auto = list((self.config / "autostart").glob("*.desktop"))
        self.assertEqual((len(menus), len(auto)), (1, 1))
        self.assertEqual(menus[0].read_bytes(), auto[0].read_bytes())
        desktop = menus[0].read_text()
        self.assertIn('Exec="', desktop)
        self.assertIn(r"\\$HOME/bin/forge-cad" + '" gui', desktop)
        self.assertIn("mark-256.png", desktop)
        self.command("verify", "--prefix", self.prefix)
        self.command("uninstall", "--prefix", self.prefix)
        self.assertFalse(self.prefix.exists())
        self.assertFalse(menus[0].exists())
        self.assertFalse(auto[0].exists())
        self.command("verify")
        self.command("uninstall")

    def test_unchanged_files_only(self):
        self.command("install", "--prefix", self.prefix, "--menu")
        altered = self.prefix / "packages/forge/__init__.py"
        altered.write_text("# local changes")
        project = self.prefix / "user design.forge"
        project.write_bytes(b"project")
        session = self.data / "TechABJ/Forge/session.json"
        session.parent.mkdir(parents=True)
        session.write_bytes(b"user data")
        shortcut = next((self.data / "applications").glob("*.desktop"))
        shortcut.write_bytes(b"user customization")
        self.command("verify", "--prefix", self.prefix, expected=1)
        self.command("uninstall", "--prefix", self.prefix)
        self.assertEqual(altered.read_text(), "# local changes")
        self.assertEqual(project.read_bytes(), b"project")
        self.assertEqual(session.read_bytes(), b"user data")
        self.assertEqual(shortcut.read_bytes(), b"user customization")
        self.assertFalse((self.prefix / "bin/forge-cad").exists())

    def test_replaced_directory_cannot_redirect_removal(self):
        self.command("install")
        assets = self.default / "packages/forge/assets"
        elsewhere = self.area / "external-assets"
        assets.rename(elsewhere)
        assets.symlink_to(elsewhere, target_is_directory=True)
        outside = elsewhere / "mark-256.png"
        before = digest(outside)
        self.command("verify", expected=1)
        self.command("uninstall")
        self.assertTrue(assets.is_symlink())
        self.assertEqual(digest(outside), before)


    def test_existing_or_failed_target_preserves_previous_copy(self):
        self.command("install")
        self.command("install", expected=1)
        self.command("verify")
        self.app.write_bytes(self.app.read_bytes()[:-10])
        self.assertIn("SHA-256", self.command("install", "--prefix", self.prefix, expected=1))
        self.assertFalse(self.prefix.exists())
        self.builder.build_wheel(self.bundle)
        next(self.cache.glob("shiboken6-*.whl")).unlink()
        self.command("install", "--prefix", self.prefix, expected=1)
        self.assertFalse(self.prefix.exists())
        self.command("verify")
        self.command("uninstall")

    def test_unsafe_archives_and_wrong_record_fail_closed(self):
        for issue in ("escape", "link", "hook", "record", "platform", "version"):
            with self.subTest(issue=issue):
                self.make_payload(issue)
                self.command("install", "--prefix", self.prefix, "--menu", expected=1)
                self.assertFalse(self.prefix.exists())
                self.assertFalse((self.area / "escape").exists())
                self.assertFalse(list(self.area.glob(".forge-stage-*")))
                self.assertFalse(list(self.area.rglob("*.desktop")))

    def test_lock_and_release_hashes_enforced(self):
        self.lock.write_text(self.lock.read_text() + "--index-url placeholder\n")
        self.assertIn("release manifest", self.command("check", expected=1))
        self.update_sums()
        self.assertIn("directive", self.command("check", expected=1))
        self.make_payload()
        part = next(self.cache.glob("shiboken6-*.whl"))
        part.write_bytes(part.read_bytes() + b"changed")
        self.assertIn("SHA-256", self.command("check", expected=1))
        self.make_payload()
        self.sums.write_text(self.sums.read_text() + self.sums.read_text())
        self.command("install", expected=1)
        self.assertFalse(self.default.exists())

    def test_registration_binding_precedes_removal(self):
        self.command("install", "--autostart")
        env = self.env | {"XDG_CONFIG_HOME": str(self.area / "other-profile")}
        self.command("uninstall", env=env, expected=1)
        self.command("verify")
        different = self.bundle / "other.py"
        different.write_bytes(self.program.read_bytes() + b"\n# different installer\n")
        self.command("uninstall", script=different, expected=1)
        self.command("verify")
        manifest = self.default / ".forge-install.json"
        manifest.write_bytes(manifest.read_bytes() + b"\n")
        self.command("uninstall", expected=1)
        self.assertTrue((self.default / "bin/forge-cad").exists())
        self.assertTrue(list((self.config / "autostart").glob("*.desktop")))

    def test_cancelled_publication_compensates_shortcuts(self):
        self.command("install")
        installer = load_module(self.program)
        with patch.dict(os.environ, self.env, clear=True), \
                patch.object(Path, "rename", side_effect=KeyboardInterrupt()), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(installer.main(["install", "--prefix", str(self.prefix),
                                             "--menu", "--autostart"]), 130)
        self.assertFalse(self.prefix.exists())
        self.assertFalse(list(self.area.glob(".forge-stage-*")))
        self.assertFalse(list(self.area.rglob("*.desktop")))
        self.assertEqual(len(list(self.state.rglob("*.sha256"))), 1)
        self.command("verify")
        self.command("uninstall")

    def test_existing_registration_is_never_overwritten(self):
        installer = load_module(self.program)
        with patch.dict(os.environ, self.env, clear=True):
            slot = installer.Layout(self.prefix).shortcuts["autostart"]
        slot.parent.mkdir(parents=True)
        slot.write_bytes(b"pre-existing")
        self.command("install", "--prefix", self.prefix, "--autostart", expected=1)
        self.assertEqual(slot.read_bytes(), b"pre-existing")
        self.assertFalse(self.prefix.exists())

    def test_home_fallback_and_non_linux_rejection(self):
        env = self.env | {"XDG_DATA_HOME": "relative", "XDG_STATE_HOME": "", "XDG_CONFIG_HOME": ""}
        self.command("install", env=env)
        where = self.home / ".local/share/forge-cad/versions" / self.version
        self.assertTrue((where / "bin/forge-cad").is_file())
        self.command("uninstall", env=env)
        installer = load_module(self.program)
        with patch.object(sys, "platform", "other"):
            with self.assertRaises(installer.InstallError):
                installer.host()


if __name__ == "__main__":
    unittest.main()
