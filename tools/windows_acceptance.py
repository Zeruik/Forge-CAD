"""Exercise the actual unsigned installer, launcher, CLI and uninstaller in fresh folders."""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import tomllib


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def exercise(exe: Path, out: Path, cache: Path, online=False):
    require(sys.platform == "win32", "Use a standard Windows account")
    require(exe.is_file() and cache.is_dir(), "Need the built installer and verified offline cache")
    require(not out.exists() and not out.is_symlink(), "Use a fresh evidence directory")
    out.mkdir(parents=True)
    target = out / "原型 装配"
    empty = out / "empty"
    empty.mkdir()
    staging = out / "tmp"
    staging.mkdir()
    env = os.environ.copy()
    env.update(TEMP=str(staging), TMP=str(staging), QT_QPA_PLATFORM="offscreen",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    report = {"administrator": bool(ctypes.windll.shell32.IsUserAnAdmin()),
              "setup_sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
              "checks": []}

    def run(label, command, expected=0, expect_json=False):
        before = time.perf_counter()
        attempt = subprocess.run(command, env=env, cwd=out, capture_output=True, timeout=600,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
        record = {"name": label, "seconds": round(time.perf_counter() - before, 3),
                  "code": attempt.returncode, "expected": expected}
        print(record, flush=True)
        report["checks"].append(record)
        (out / "lifecycle.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        require(attempt.returncode == expected, label)
        return json.loads(attempt.stdout) if expect_json else attempt.stdout.strip()

    def install(where, folder=cache, portable=False):
        command = [exe, "--quiet", "--target", where]
        if folder is not None:
            command.extend(["--offline", folder])
        return command + (["--portable"] if portable else [])

    def no_leaks():
        require(not target.exists() and not list(out.glob(".forge-install-*")), "failed setup leaked staging files")

    run("offline missing", install(target, empty), 5)
    no_leaks()
    lock = json.loads((Path(__file__).resolve().parents[1] / "packaging/windows/runtime.lock.json")
                      .read_text(encoding="utf8"))
    (empty / lock[0]["name"]).write_bytes(b"intentionally truncated")
    run("offline truncated", install(target, empty), 4)
    no_leaks()
    run("reject too long", install(out / ("t" * 105)), 3)
    run("reject occupied folder", install(empty), 3)
    run("portable offline", install(target, portable=True))
    run("repeat", install(target), 3)
    run("portable verify", [exe, "--verify", target])
    launch = target / "Forge.exe"
    require(launch.is_file() and (target / "Forge.portable").exists(), "portable files")
    run("launcher zh", [launch, "--self-test", "--zh"])
    run("relaunch en", [launch, "--self-test", "--en"])
    run("launcher invalid argument", [launch, "--unexpected"], 2)
    require(not (target / "user-data").exists(), "private diagnostic persisted state")
    python = [target / "runtime" / "python.exe", "-I", "-B", "-X", "utf8", "-m", "forge"]
    job = target / "我的 夹具.zip"
    result = run("installed build", [*python, "build", target / "examples/fixture.json", "-o", job], expect_json=True)
    verify = run("installed check", [*python, "check", job], expect_json=True)
    require(verify["digests_match"] and hashlib.sha256(job.read_bytes()).hexdigest() == result["sha256"], "bundle")
    run("installed refuse overwrite", [*python, "build", target / "examples/fixture.json", "-o", job], 2)
    synthetic = target / "user-data" / "session.forge"
    synthetic.parent.mkdir()
    synthetic.write_bytes(b"recovery sentinel")
    note = target / "examples" / "my design.forge"
    note.write_bytes(b"handmade")
    manifest = target / ".forge-install"
    original = manifest.read_bytes()
    fake = hashlib.sha256(note.read_bytes()).hexdigest().encode() + b"\texamples/my design.forge\r\n"
    manifest.write_bytes(original + fake)
    run("reject forged uninstall list", [exe, "--remove", target], 4)
    require(launch.is_file() and note.read_bytes() == b"handmade", "tampered list removed data")
    manifest.write_bytes(original)
    changed = target / "examples" / "bracket.json"
    changed.write_bytes(b"locally edited")
    run("detect changes", [exe, "--verify", target], 11)
    run("remove preserving edits", [exe, "--remove", target], 11)
    require(not launch.exists() and not (target / ".forge-install").exists(), "registered files remain")
    require(changed.read_bytes() == b"locally edited" and note.read_bytes() == b"handmade" and
            synthetic.read_bytes() == b"recovery sentinel" and
            hashlib.sha256(job.read_bytes()).hexdigest() == result["sha256"], "modified files were disturbed")
    run("refuse unmanaged folder", [exe, "--remove", target], 4)
    require(len(str(out)) < 88, "Use a shorter evidence directory for the 90-character path test")
    ordinary = out / ("A" * (89 - len(str(out))))
    run("standard install 90 chars", install(ordinary, None if online else cache))
    require(not (ordinary / "Forge.portable").exists() and not (ordinary / ".forge-links").exists(), "unexpected flags")
    run("standard verify", [exe, "--verify", ordinary])
    run("standard private startup", [ordinary / "Forge.exe", "--self-test"])
    run("standard remove", [exe, "--remove", ordinary])
    require(not ordinary.exists(), "empty install not removed")
    report["complete"] = True
    report["standard_online"] = online
    (out / "lifecycle.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[1]
    version = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf8"))["project"]["version"]
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path, default=repo / f"dist/Forge-{version}-Setup-x64.exe")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--online", action="store_true", help="exercise HTTPS retrieval for the second installation")
    args = parser.parse_args()
    exercise(args.exe.resolve(), args.out.resolve(), args.cache.resolve(), args.online)
