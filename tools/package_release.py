"""Build and compare two unsigned local Forge release sets on Windows."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tomllib
from zipfile import ZipFile
import tarfile

root = Path(__file__).resolve().parents[1]
version = tomllib.loads((root / "pyproject.toml").read_text("utf8"))["project"]["version"]
out = root / "dist"
assets = [f"Forge-{version}-Setup-x64.exe", f"Forge-{version}-Linux-x86_64.tar.gz",
          f"forge_cad-{version}-py3-none-any.whl"]


def run(script, *options):
    subprocess.run([sys.executable, "-I", "-B", root / "tools" / script, *options], cwd=root, check=True)


def assemble(compiler):
    run("linux_build.py")
    run("windows_build.py", "--compiler-archive", compiler)
    with ZipFile(out / assets[2]) as wheel, ZipFile(root / "build/windows/payload.zip") as payload:
        if wheel.testzip() or payload.testzip():
            raise ValueError("Corrupt application package")
        for name in wheel.namelist():
            if name.startswith("forge/") and wheel.read(name) != payload.read("app/" + name):
                raise ValueError("Mismatched Windows application")
    with tarfile.open(out / assets[1]) as archive:
        wheel = archive.extractfile(f"Forge-{version}-Linux-x86_64/{assets[2]}")
        if wheel.read() != (out / assets[2]).read_bytes():
            raise ValueError("Mismatched Linux application")
    return "".join(hashlib.sha256((out / name).read_bytes()).hexdigest() + "  " + name + "\n"
                   for name in assets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("compiler", type=Path)
    archive = parser.parse_args().compiler.resolve(strict=True)
    if os.name != "nt":
        parser.error("Run this package build on Windows")
    first = assemble(archive)
    if first != assemble(archive):
        raise SystemExit("Builds differ. Do not publish.")
    (out / "SHA256SUMS").write_bytes(first.encode("ascii"))
    print(first)
