"""Real Windows setup vs. a synthetic foreign program tree. No registry writes."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import os

parser = argparse.ArgumentParser()
parser.add_argument("installer", type=Path)
parser.add_argument("cache", type=Path)
parser.add_argument("out", type=Path)
args = parser.parse_args()
root = args.out.resolve()
root.mkdir(parents=True, exist_ok=False)
foreign = root / "legacy"
app = root / "Forge-CAD" / "current"
next_copy = root / "Forge-CAD" / "candidate"
before = {}


def check(value):
    if not value:
        raise RuntimeError("Unexpected coexistence state")


def run(*params, code=0):
    result = subprocess.run(params, cwd=root, timeout=500, creationflags=subprocess.CREATE_NO_WINDOW,
                            env={**os.environ, "QT_QPA_PLATFORM":"offscreen", "TEMP":str(root), "TMP":str(root)})
    print(params[1], result.returncode, flush=True)
    check(result.returncode == code)
    if before:
        check(snapshot() == before)


def snapshot():
    return {p.relative_to(foreign):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in foreign.rglob("*") if p.is_file()}


def legacy():
    for name in ("program/Forge.exe", "user/session.forge", "registry/protocol",
                 "registry/uninstall", "feed/releases", "data/project.forge"):
        file = foreign / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(b"synthetic 3.1.0 13D372AF-452B-46C3-A3EC-70A809779117")
    before.update(snapshot())


setup = args.installer.resolve()
cache = args.cache.resolve()


def install(where, expected=0):
    run(setup, "--quiet", "--target", where, "--offline", cache, code=expected)
    if not expected:
        check((where / ".forge-install").read_text().startswith("TechABJ.ForgeCAD\t"))
        run(where / "Forge.exe", "--self-test")


install(app)
legacy()
run(setup, "--remove", foreign / "program", code=4)
install(foreign / "program", 3)
install(app, 3)
run(setup, "--verify", app)
install(next_copy)
run(setup, "--verify", app)
run(setup, "--remove", next_copy)
run(app / "Forge.exe", "--self-test")
run(setup, "--remove", app)
check(not app.exists() and not next_copy.exists())
install(app)
run(setup, "--remove", app)
check(not app.exists())
print("PASS both orders, side-by-side candidate, refusal, rollback and uninstall")
