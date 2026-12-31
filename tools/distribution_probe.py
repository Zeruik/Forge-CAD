"""Installed ordinary and feature histories, version switching and independent geometric controls."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback


sys.path.insert(0, str(Path(__file__).resolve().parent))
from distribution_packages import (
    HERE, Installed, LINUX_REFERENCE, NEW, OLD, PY, ROOT, WIN, digest, note, prepare, store,
)


def restrict_network():
    """Further restrict this disposable Linux test process and its descendants, never the host."""
    if WIN:
        note("offline-scope", mode="explicit installer cache only", ip_restricted=False)
        return False
    import ctypes as c
    import errno
    import socket

    path = Path("/usr/lib/x86_64-linux-gnu/libseccomp.so.2")
    if not path.is_file():
        note("offline-scope", mode="wheelhouse only, no system libseccomp", ip_restricted=False)
        return False
    # Installed Ubuntu system library only. Deny new IP sockets by family, keeping local IPC.
    class Match(c.Structure):
        _fields_ = [("arg", c.c_uint), ("op", c.c_int), ("a", c.c_uint64), ("b", c.c_uint64)]

    api = c.CDLL(str(path))
    api.seccomp_init.argtypes = [c.c_uint32]
    api.seccomp_init.restype = c.c_void_p
    api.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    api.seccomp_rule_add_array.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint, c.POINTER(Match)]
    api.seccomp_load.argtypes = [c.c_void_p]
    api.seccomp_release.argtypes = [c.c_void_p]
    api.seccomp_release.restype = None
    ctx = api.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW for the ordinary existing policy
    assert ctx
    try:
        number = api.seccomp_syscall_resolve_name(b"socket")
        assert number >= 0
        for family in (socket.AF_INET, socket.AF_INET6):
            equal = Match(0, 4, family, 0)  # SCMP_CMP_EQ
            deny = 0x00050000 | errno.EACCES
            assert api.seccomp_rule_add_array(ctx, deny, number, 1, c.byref(equal)) == 0
        status = api.seccomp_load(ctx)
    finally:
        api.seccomp_release(ctx)
    if status:
        note("offline-scope", mode="wheelhouse only, filter unavailable", code=status, ip_restricted=False)
        return False
    note("offline-scope", mode="child process tree denies new IPv4/IPv6 sockets",
         ip_restricted=True, system_library=digest(path))
    return True


CHECK_IP = """
import errno, socket
for family in (socket.AF_INET, socket.AF_INET6):
    for kind in (socket.SOCK_STREAM, socket.SOCK_DGRAM):
        try:
            with socket.socket(family, kind):
                raise AssertionError("Unrestricted IP socket")
        except PermissionError as exc:
            assert exc.errno == errno.EACCES
"""


def snapshots(work):
    return {p.name: digest(p) for p in work.iterdir() if p.is_file() and p.suffix in {".json", ".forge", ".zip"}}


def children(out, work):
    keys = ("PATH", "WINDIR", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "LANG", "LC_ALL",
            "LD_LIBRARY_PATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")
    env = {k: os.environ[k] for k in keys if k in os.environ}
    home = out / "home"
    home.mkdir(mode=0o700)
    for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR",
              "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR"):
        env[k] = str(home)
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", QT_QPA_PLATFORM="offscreen",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PIP_NO_INDEX="1")

    def run(stage, *args, expected=0, reason=None, ui=None, proof=False):
        opts = dict(env)
        if ui:
            opts["QT_QPA_PLATFORM"] = ui
        proc = subprocess.run(args, env=opts, cwd=work, capture_output=True, timeout=360, close_fds=True,
                              creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
        if ui or proof:
            for line in proc.stdout.decode("utf8", "replace").splitlines():
                if line.startswith(("EDITOR ", "SOLID ", "CONTROL ", "HISTORY ")):
                    print(line, flush=True)
        note("command", stage=stage, code=proc.returncode, expected=expected)
        if proc.returncode != expected or (reason and reason not in proc.stderr):
            # Keep source locations, never terminal dumps, environment, raw paths or user input.
            rows = re.findall(rb'(history_editor_probe|distribution_geometry|feature_editor|app|dialogs|jobs)'
                              rb'\.py", line ([0-9]+)', proc.stderr)
            note("failure", stage=stage, lines=[[name.decode(), int(num)] for name, num in rows[-12:]],
                 error_types=[s.decode() for s in re.findall(rb"(?m)^([A-Za-z]+Error)\b", proc.stderr)[-4:]])
            raise AssertionError("Unexpected process result: " + stage)
        return proc.stdout

    return run


def installed_ui(app, phase, work):
    other = "features.v16." if app.version == OLD else "features.v13."
    state = work / "state"
    locked = lambda: {p.name: digest(p) for p in state.glob(other + "*.json")}
    protected, files = locked(), snapshots(work)
    if phase in ("upgrade", "rollback", "reinstall"):
        assert len(protected) == 2
    backend, wrapper = ("windows" if WIN else "offscreen"), []
    if not WIN and all(shutil.which(cmd) for cmd in ("xvfb-run", "Xvfb", "xauth", "ldd")):
        plugin = app.packages / "PySide6/Qt/plugins/platforms/libqxcb.so"
        if plugin.is_file():
            result = subprocess.run(["ldd", plugin], capture_output=True, timeout=12)
            if result.returncode == 0 and b"not found" not in result.stdout:
                backend = "xcb"
                wrapper = ["xvfb-run", "-a", "-s", "-screen 0 1600x1000x24 -nolisten tcp"]
    data = app.run("editor " + phase, *wrapper, *app.python, HERE / "history_editor_probe.py",
                   app.packages, phase, app.version, ui=backend)
    events = [json.loads(line[7:]) for line in data.splitlines() if line.startswith(b"EDITOR ")]
    assert events[-1] == dict(phase=phase, stage="closed")
    assert [e["backend"] for e in events if e["stage"] == "shown"] == [backend, backend]
    assert locked() == protected and files.items() <= snapshots(work).items()
    note("preserved", phase=phase, other_slots=len(protected), files=len(files))


def cache_error(out, cache):
    empty = out / "missing"
    empty.mkdir()
    damaged = out / "damaged"
    damaged.mkdir()
    if WIN:
        name = json.loads((ROOT / "packaging/windows/runtime.lock.json").read_bytes())[0]["name"]
        store(damaged / name, b"incomplete")
    else:
        wheels = sorted(cache.glob("*.whl"), key=lambda p: p.stat().st_size)
        store(damaged / wheels[0].name, b"incomplete")
        for src in wheels[1:]:
            shutil.copyfile(src, damaged / src.name)
    return empty, damaged


def build(app, work, name, output, feature=False):
    args = [*app.cli, *(["features"] if feature else [])]
    deliver = work / (output + ".zip")
    assert not deliver.exists()
    app.run("build " + output, *args, "build", work / name, "-o", deliver)
    app.run("read " + output, *args, "check", deliver)
    return deliver


def controls(work, candidate):
    pending = json.loads((work / "new-pending.forge").read_bytes())
    assert pending["cursor"] == 2 and len(pending["revisions"]) == 4
    pending["revisions"][-1]["params"]["spacing"] = 80
    store(work / "bad-redo.forge", json.dumps(pending).encode())
    alt = json.loads((work / "legacy.json").read_bytes())
    alt["params"].update(length=120, thickness=7, spacing=80)
    store(work / "wrong-pitch.json", json.dumps(alt).encode())
    build(candidate, work, "wrong-pitch.json", "wrong-pitch")
    changed = json.loads((work / "pair.json").read_bytes())["revisions"][-1]
    changed["routing"]["channel"]["offset"] = "22"
    store(work / "wrong-inset.json", json.dumps(changed).encode())
    wrong = build(candidate, work, "wrong-inset.json", "wrong-inset", True)
    check = candidate.run("different geometry", *candidate.cli, "features", "check", wrong,
                          "--against", work / "pair.json", expected=1)
    assert not json.loads(check)["matches"]


def main():
    assert __debug__ and sys.flags.no_site and sys.flags.isolated and sys.version_info[:2] == (3, 12)
    if sys.argv[1:] == ["--independent-linux"]:
        assert sys.platform == "linux" and os.getuid() != 0 and "GITHUB_ACTIONS" not in os.environ
        assert not (ROOT / ".work").is_symlink()
        out = ROOT / ".work/fg-history"
        out.parent.mkdir(mode=0o700, exist_ok=True)
        note("environment", kind="independent-linux")
    else:
        assert len(sys.argv) == 1
        assert os.getenv("GITHUB_REPOSITORY") == "Zeruik/Forge-CAD" and os.getenv("GITHUB_ACTIONS") == "true"
        assert os.getenv("GITHUB_REF") == "refs/heads/verify/history-distribution"
        assert os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" and os.getenv("RUNNER_ENVIRONMENT") == "github-hosted"
        assert os.getenv("RUNNER_ARCH") == "X64" and sys.platform in ("win32", "linux")
        assert Path(os.environ["GITHUB_WORKSPACE"]).resolve() == ROOT
        out = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) / "fg-history"
        note("environment", kind="github-hosted")
    out.mkdir(mode=0o700)
    original, builds, cache = prepare(out)
    exercise(out, original, builds, cache)


def exercise(out, original, builds, cache):
    work = out / "设计 cases"
    work.mkdir(mode=0o700)
    empty, damaged = cache_error(out, cache)
    run = children(out, work)
    blocked = restrict_network()
    if blocked:
        run("IP denial before install", *PY, "-c", CHECK_IP)

    previous = Installed(original, OLD, "RC12", out, run)
    first = Installed(builds[0], NEW, "A", out, run)
    second = Installed(builds[1], NEW, "B", out, run)
    previous.install(cache)
    for sample, name in (("bracket.json", "legacy.json"), ("cable-box.features.json", "box.json")):
        store(work / name, (previous.assets / "examples" / sample).read_bytes())
    installed_ui(previous, "origin", work)
    build(previous, work, "old-full.forge", "early")
    initial = snapshots(work)
    first.unavailable(empty, True)
    first.unavailable(damaged, False)
    assert initial == snapshots(work)
    first.install(cache)
    first.refuse_other(previous, cache)
    previous.refuse_other(first, cache)
    if blocked:
        run("installed IP denial", *first.python, "-c", CHECK_IP)
    installed_ui(first, "upgrade", work)
    build(first, work, "new.forge", "ordinary")
    controls(work, first)

    def preserve(installation, name):
        files = snapshots(work)
        state = {p: digest(p) for p in (work / "state").iterdir() if p.is_file()}
        expected = (work / name).read_bytes()
        kept = installation.uninstall(expected)
        assert files == snapshots(work)
        assert all(digest(p) == h for p, h in state.items())
        note("kept-on-remove", build=installation.label, documents=len(files), state=len(state),
             extra_project=digest(kept))
        return kept, expected

    protected = [preserve(first, "new.forge")]
    previous.start()
    for newer in ("hidden.json", "pair.json"):
        failed = work / "unexpected.zip"
        run("old refused " + newer, *previous.cli, "features", "build", work / newer, "-o", failed,
            expected=2, reason=b"Unsupported history version")
        assert not failed.exists()
    installed_ui(previous, "rollback", work)
    build(previous, work, "rollback.forge", "ordinary-old")

    second.install(cache)
    installed_ui(second, "reinstall", work)
    build(second, work, "reinstall.forge", "ordinary-back")
    build(second, work, "recovered.json", "rebuilt", True)
    protected.extend([preserve(second, "reinstall.forge"), preserve(previous, "old-full.forge")])
    assert all(path.read_bytes() == data for path, data in protected)
    assert initial.items() <= snapshots(work).items()
    if blocked:
        run("IP denial after uninstall", *PY, "-c", CHECK_IP)
    run("external geometry", *PY, HERE / "distribution_geometry.py", proof=True)
    tar, = builds[0].parent.glob("*.tar.gz")
    assert digest(tar) == LINUX_REFERENCE
    note("verified", documents=len(snapshots(work)), retained_projects=len(protected),
         original_rc12=digest(original), installer=digest(builds[0]), ip_restricted=blocked)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        lines = [(Path(line.filename).name, line.lineno) for line in traceback.extract_tb(exc.__traceback__)
                 if Path(line.filename).name in {"distribution_probe.py", "distribution_packages.py"}]
        note("failed", exception=type(exc).__name__, lines=lines)
        raise SystemExit(1) from None
