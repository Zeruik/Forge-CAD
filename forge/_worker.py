"""Private, isolated-mode subprocess entry point. No Python supplied by documents."""

import os
import sys
from pathlib import Path

if __name__ == "__main__" and not __package__:
    # -I excludes both CWD and PYTHONPATH. Load the sibling package only.
    if sys.flags.no_site and "FORGE_LIBRARY" in os.environ:
        sys.path.append(os.environ["FORGE_LIBRARY"])
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from time import perf_counter

from forge.plugins import compile_design
from forge.projects import DESIGN_LIMIT, atomic_write, decode, encode, sha


def _discard_unclaimed(directory, identity):
    """On control-pipe loss, clean only the last directory this worker created."""
    if identity is None:
        return
    try:
        if directory.is_symlink() or not os.path.samestat(identity, directory.stat(follow_symlinks=False)):
            return
        for name in ("model.step", "model.stl", "result.json"):
            (directory / name).unlink(missing_ok=True)
        directory.with_suffix(".reply").unlink(missing_ok=True)
        directory.rmdir()  # Never recurse or touch files added by somebody else.
    except OSError:
        pass  # The owner may already have removed it, or a filesystem lock may remain.


def run():
    if not sys.flags.isolated or os.environ.get("FORGE_WORKER") != "1":
        return 2
    destination = identity = None
    while True:
        try:
            line = sys.stdin.buffer.readline(DESIGN_LIMIT + 1)
        except (OSError, ValueError):
            line = b""
        if not line:
            _discard_unclaimed(destination, identity)
            break
        request = decode(line, DESIGN_LIMIT)
        key = request["id"]
        if type(key) is not str or len(key) != 32 or any(c not in "0123456789abcdef" for c in key):
            return 2
        destination = Path(key)
        destination.mkdir(mode=0o700)
        identity = destination.stat(follow_symlinks=False)
        try:
            work = compile_design(request["design"])
            if request["fingerprint"] != work["fingerprint"]:
                return 2
            start = perf_counter()
            from forge.kernel import build, KernelError
            loaded = perf_counter()
            result = build(work["plan"], destination)
            built = perf_counter()
            result.update(
                fingerprint=work["fingerprint"],
                timings={"kernel_ms": round(1000 * (built - loaded), 2),
                         "load_ms": round(1000 * (loaded - start), 2)},
                hashes={ext: sha((destination / f"model.{ext}").read_bytes())
                        for ext in ("step", "stl")},
            )
            atomic_write(destination / "result.json", encode(result), durable=False)
            reply = {"status": "ok"}
        except ImportError:
            reply = {"status": "missing-kernel"}
        except OSError:
            reply = {"status": "storage"}
        except Exception as exc:
            # Only explicit kernel messages may cross the private process boundary.
            detail = str(exc)[:160] if "KernelError" in locals() and isinstance(exc, KernelError) else ""
            reply = {"status": "rejected", "detail": detail}
        atomic_write(Path(key + ".reply"), encode(reply), durable=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
