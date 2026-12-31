"""F19.6 distribution comparison. Only run in disposable project CI on the QA branch."""
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import tarfile
from urllib.request import urlopen
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = "446c188f61e2c1e48c70b7623aef4035f17db3dd"
TREE = "69e7197615994541b85d5b9f0b44800baed37ed6"
QA_ONLY = {
    "docs/Retention.md", "tests/test_distribution.py", "tools/distribution_probe.py",
    "tools/distribution_geometry.py", "tools/history_editor_probe.py", "tools/distribution_packages.py",
}
WIN = sys.platform == "win32"
OLD, NEW = "0.2.0rc12", "0.2.0.dev16"
SUFFIX = "Setup-x64.exe" if WIN else "Linux-x86_64.tar.gz"
RC12 = ("64e7cf8081107726bea23405499c1c6acadf23e23bfbb2d913657aa250eeb0c9" if WIN else
        "2f618fd8b22f5d74fdc0e89f58f44f0e9f10f7cf83bf14b94b679b814aced11d")
LEGACY_WHEEL = "12cefb4d712ff45ea412504453461db74c241945495bd9fb88e44203c29fd7dd"
LINUX_REFERENCE = "a638320a342184d9bc3c679c9f508e0ec8111dce52f689f0b212b1182027afaf"
ROSLYN = "941a9cf3ea618d88d01a3dd6b1a45a06bcf07716a9f81ce4031caa3edd24a845"
SBOM = {OLD: "e9a7e71dc17bd4d974a26a66609dd49f465bbb79d76f5e483708d2757bc484e4",
        NEW: "8f248dcece794a00dcdc8a7ba1c748c115b2f6a56ebe10a9d344b7148142a840"}
NOTICES = {OLD: "c3a0e2c3d6e7393234c84260c9c98de0b6d6b31cecd2de29df5e94b375e32b35",
           NEW: "89bc7e184ad64776f2d6cc9e0c259fa78da8782ba657bbc7978d2c6922cd1d8a"}
PY = (sys.executable, "-I", "-B", "-S", "-X", "utf8")


def note(event, **values):
    print("DISTRIBUTION", json.dumps(dict(event=event, **values), sort_keys=True), flush=True)


def digest(path):
    with path.open("rb") as stream:
        import hashlib
        return hashlib.file_digest(stream, "sha256").hexdigest()


def store(path, data):
    with path.open("xb") as f:
        f.write(data)


def fetch(url, dest, target, limit):
    # Only the two known public sources below. Do not use private registries or user credentials.
    with urlopen(url, timeout=90) as response:
        assert response.status == 200 and response.url.startswith("https://")
        body = response.read(limit + 1)
    assert len(body) <= limit and sha256(body).hexdigest() == target
    store(dest, body)
    note("fetched", file=dest.name, bytes=len(body), sha256=digest(dest))


def clean_source(parent):
    """Reconstruct exactly the candidate tree from tracked objects, even in a shallow QA checkout."""
    parent.mkdir()
    env = dict(os.environ, GIT_INDEX_FILE=str(parent / "fresh.index"))

    def git(*args, data=None):
        return subprocess.run(["git", *args], cwd=ROOT, env=env, input=data,
                              stdout=subprocess.PIPE, check=True, timeout=60).stdout

    rows = []
    omitted = set()
    for row in git("ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not row:
            continue
        info, path = row.split(b"\t", 1)
        mode, kind, oid = info.split()
        assert kind == b"blob" and mode in {b"100644", b"100755"}
        if path.decode() in QA_ONLY:
            omitted.add(path.decode())
        else:
            rows.append(row + b"\0")
    assert omitted == QA_ONLY or (not omitted and git("rev-parse", "HEAD").decode().strip() == BASE)
    assert len(rows) == 239
    git("update-index", "-z", "--index-info", data=b"".join(rows))
    assert git("write-tree").decode().strip() == TREE
    src = parent / "src"
    src.mkdir()
    git("checkout-index", "--all", "--prefix=" + src.as_posix() + "/")
    # Check on-disk bytes too, including line endings. There are no filters in the pinned product.
    for row in rows:
        info, path = row[:-1].split(b"\t", 1)
        obj = info.split()[-1].decode()
        data = (src / path.decode()).read_bytes()
        from hashlib import sha1
        assert sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest() == obj
    assert not (src / "dist").exists() and not (src / "build").exists()
    note("clean-source", label=parent.name, commit=BASE, tree=TREE, files=len(rows))
    return src


def examine(folder, version):
    assert digest(folder / "LICENSE") == "b92a3a5783f7aa9a6fac0f095b28071593556cd7c981818c2378e4002a74cb1e"
    assert digest(folder / "NOTICE") == NOTICES[version]
    assert digest(folder / "sbom.cdx.json") == SBOM[version]
    bom = json.loads((folder / "sbom.cdx.json").read_bytes())
    app = bom["metadata"]["component"]
    assert app["version"] == version and app["authors"] == [{"name": "TechABJ", "email": "zeruik@qq.com"}]
    assert len(bom["components"]) == 49 and all(c["licenses"] for c in bom["components"])
    for filename in ("examples/bracket.json", "examples/cable-box.features.json", "README.md", "README.zh-CN.md"):
        if filename.startswith("examples/"):
            assert (folder / filename).read_bytes() == (ROOT / filename).read_bytes()
        else:
            assert version in (folder / filename).read_text("utf8")
    note("inventory", version=version, sbom=SBOM[version], notice=NOTICES[version], licensed=len(bom["components"]))


def archive(setup, target, version):
    target.mkdir()
    prefix = setup.name.removesuffix(".tar.gz")
    with tarfile.open(setup) as archive:
        names = []
        for entry in archive.getmembers():
            assert entry.isfile() and entry.name.startswith(prefix + "/")
            names.append(entry.name[len(prefix)+1:])
        assert len(set(names)) == len(names)
        archive.extractall(target, filter="data")
    folder = target / prefix
    manifest = (folder / "SHA256SUMS").read_text("ascii").splitlines()
    checks = dict(line.split("  ", 1)[::-1] for line in manifest)
    assert len(checks) == len(manifest) and set(checks) == set(names) - {"SHA256SUMS"}
    assert all(digest(folder / name) == expected for name, expected in checks.items())
    wheel, = folder.glob("*.whl")
    if version == OLD:
        assert digest(wheel) == LEGACY_WHEEL
    else:
        assert wheel.read_bytes() == (setup.parent / wheel.name).read_bytes()
    assert (folder / "requirements.lock").read_text("utf8").splitlines()[1:] == (
        ROOT / "requirements.lock").read_text("utf8").splitlines()[1:]
    note("archive", version=version, internal_hashes=len(checks), wheel=digest(wheel))
    return folder


def build(src, compiler, label):
    def run(script, *args):
        # Each build uses a fresh source checkout, subprocess, compiler extraction and output path.
        proc = subprocess.run([*PY, src / script, *args], cwd=src, capture_output=True, timeout=180)
        if proc.returncode:
            errors = re.findall(rb"error (CS[0-9]+)", proc.stdout + proc.stderr)
            note("build-error", script=script, code=proc.returncode, diagnostics=[s.decode() for s in errors[:8]])
            raise AssertionError("Build failed")

    run("tools/linux_build.py")
    out = src / "dist"
    wheel, = out.glob("*.whl")
    tar, = out.glob("*.tar.gz")
    files = [wheel, tar]
    if WIN:
        assert digest(compiler) == ROSLYN
        run("tools/windows_build.py", "--compiler-archive", compiler)
        files += [out / f"Forge-{NEW}-Setup-x64.exe", src / "build/windows/payload.zip",
                  src / "build/windows/Forge.exe"]
        with ZipFile(src / "build/windows/payload.zip") as payload, ZipFile(wheel) as package:
            assert payload.testzip() is None and package.testzip() is None
            expected = {p for p in package.namelist() if p.startswith("forge/")}
            assert expected == {p[4:] for p in payload.namelist() if p.startswith("app/")}
            assert all(package.read(p) == payload.read("app/" + p) for p in expected)
    records = {p.name: {"sha256": digest(p), "size": p.stat().st_size} for p in files}
    note("build", label=label, signed=False, files=records, python=sys.version.split()[0],
         linux_matches_prior=digest(tar) == LINUX_REFERENCE)
    return files


def prepare(out):
    original = out / f"Forge-{OLD}-{SUFFIX}"
    fetch("https://github.com/Zeruik/Forge-CAD/releases/download/v" + OLD + "/" + original.name,
          original, RC12, 4 << 20)
    compiler = None
    if WIN:
        compiler = out / "compiler.nupkg"
        fetch("https://api.nuget.org/v3-flatcontainer/microsoft.net.compilers.toolset/4.14.0/"
              "microsoft.net.compilers.toolset.4.14.0.nupkg", compiler, ROSLYN, 40 << 20)
    results = []
    for label in ("A", "independent-B"):
        src = clean_source(out / label)
        files = build(src, compiler, label)
        results.append(files)
    for a, b in zip(*results, strict=True):
        assert a.name == b.name and a.read_bytes() == b.read_bytes()
    note("reproducible", artifacts=len(results[0]), hosts=1, clean_trees=2)
    if WIN:
        cache = ROOT / "dist/packages"
        subprocess.run([*PY, HERE / "cache_runtime.py", cache], cwd=ROOT, timeout=420, check=True)
        subprocess.run([*PY, HERE / "cache_runtime.py", cache, "--verify"], cwd=ROOT, timeout=90, check=True)
        locks = json.loads((ROOT / "packaging/windows/runtime.lock.json").read_bytes())
        assert {x["name"]: x["sha256"] for x in locks} == {p.name: digest(p) for p in cache.iterdir()}
    else:
        cache = ROOT / "wheelhouse"
        wheels = list(cache.glob("*.whl"))
        pins = re.findall(r"sha256:([a-f0-9]{64})", (ROOT / "requirements.lock").read_text("ascii"))
        assert len(wheels) == 4 and all(digest(p) in pins for p in wheels)
    note("offline-inputs", platform=sys.platform, archives=len(list(cache.iterdir())))
    installers = [row[0].parent / f"Forge-{NEW}-{SUFFIX}" for row in results]
    return original, installers, cache


class Installed:
    def __init__(self, setup, version, label, out, run):
        self.label, self.version, self.run = label, version, run
        dest = self.dest = out / ("并排 " + label)
        self.packages = dest / ("app" if WIN else "packages")
        self.python = (dest / "runtime/python.exe", "-I", "-B", "-X", "utf8") if WIN else PY
        self.cli = (*self.python, "-m", "forge") if WIN else (dest / "bin/forge-cad",)
        self.launch = (dest / "Forge.exe", "--self-test") if WIN else (*self.cli, "gui", "--self-test")
        self.setup = setup
        if WIN:
            self.assets = dest
            self.verify = (setup, "--verify", dest)
            self.remove = (setup, "--remove", dest)
        else:
            self.assets = archive(setup, out / ("release-" + label), version)
            self.verify = (*PY, dest / "manage.py", "verify")
            self.remove = (*PY, dest / "manage.py", "uninstall")

    def install_args(self, cache, target):
        if WIN:
            return (self.setup, "--quiet", "--target", target, "--offline", cache, "--portable")
        return (*PY, self.assets / "install.py", "install", "--prefix", target, "--wheelhouse", cache)

    def unavailable(self, cache, missing):
        kind = "empty" if missing else "damaged"
        expected = (5 if missing else 4) if WIN else 1
        reason = b"Missing offline wheels" if missing else b"SHA-256 mismatch"
        self.run(kind + " " + self.label, *self.install_args(cache, self.dest), expected=expected,
                 reason=None if WIN else reason)
        assert not self.dest.exists()
        assert not list(self.dest.parent.glob(".forge-install-*"))
        assert not list(self.dest.parent.glob(".forge-stage-*"))

    def install(self, cache):
        self.run("install " + self.label, *self.install_args(cache, self.dest))
        examine(self.assets, self.version)
        if WIN:
            assert (self.dest / "Forge.portable").is_file()
        if self.version == NEW:
            wheel, = self.setup.parent.glob("*.whl")
            with ZipFile(wheel) as package:
                for path in package.namelist():
                    if path.startswith("forge/"):
                        assert (self.packages / path).read_bytes() == package.read(path)
        self.start()

    def start(self):
        self.run("verify " + self.label, *self.verify)
        value = self.run("version " + self.label, *self.cli, "--version")
        assert value.strip() == ("Forge " + self.version).encode()
        self.run("launcher " + self.label, *self.launch)

    def refuse_other(self, other, cache):
        self.run("occupied " + self.label, *self.install_args(cache, other.dest),
                 expected=3 if WIN else 1, reason=None if WIN else b"Target exists")
        wrong = ((self.setup, "--remove", other.dest) if WIN else
                 (*self.remove, "--prefix", other.dest))
        self.run("refuse foreign uninstall " + self.label, *wrong,
                 expected=4 if WIN else 1, reason=None if WIN else b"Registration missing")
        self.run("still intact " + other.label, *other.verify)

    def uninstall(self, saved):
        keep = self.dest / "my project.forge"
        store(keep, saved)
        self.run("uninstall " + self.label, *self.remove)
        assert not self.launch[0].exists() and not self.cli[0].exists()
        assert not (self.packages / "forge/__init__.py").exists() and keep.read_bytes() == saved
        return keep
