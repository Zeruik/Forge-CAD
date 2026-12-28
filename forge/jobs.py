"""Bounded CAD worker, receipts and local event ledger. No Qt or native imports."""

from __future__ import annotations

import os
import subprocess
import sysconfig
import sys
import tempfile
import time
from threading import Thread
import uuid
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from .plugins import compile_design
from .projects import DESIGN_LIMIT, atomic_write, decode, encode, read_limited, sha


class JobError(RuntimeError):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class Product:
    fingerprint: str
    metrics: dict
    mesh: dict
    step: bytes
    stl: bytes
    timings: dict

    @classmethod
    def receive(cls, directory: Path, fingerprint: str, elapsed: int):
        info = decode(read_limited(directory / "result.json", 16 << 20), 16 << 20)
        step = read_limited(directory / "model.step", 16 << 20)
        stl = read_limited(directory / "model.stl", 16 << 20)
        metrics = info["metrics"]
        if info.get("fingerprint") != fingerprint:
            raise JobError("integrity", "Stale design reference.")
        if info["hashes"] != {"step": sha(step), "stl": sha(stl)}:
            raise JobError("integrity", "STEP or STL digest mismatch.")
        if (
            metrics.get("solids") != 1
            or not all(metrics.get(k) is True for k in ("valid", "closed", "step_valid", "stl_valid"))
            or not info["mesh"]["triangles"]
        ):
            raise JobError("integrity", "Incomplete geometric checks.")
        return cls(fingerprint, metrics, info["mesh"], step, stl, {**info["timings"], "total_ms": elapsed})


class Ledger:
    """Store last 80 state changes, never raw input, geometry, file paths or exceptions."""

    def __init__(self, root: Path | None):
        self.path = root / "tasks.json" if root else None
        self.events = deque(maxlen=80)
        self.writable = True
        if self.path and self.path.is_file():
            try:
                rows = decode(read_limited(self.path))["events"]
                for row in rows[-80:]:
                    if (set(row) == {"state", "ms", "time"} and row["state"] in STATES
                            and type(row["ms"]) is int and type(row["time"]) is int):
                        self.events.append(row)
            except (OSError, KeyError, ValueError, TypeError):
                self.events.clear()
        self.interrupted = bool(self.events and self.events[-1]["state"] == "running")
        if self.interrupted:
            self.record("interrupted")

    def record(self, state: str, elapsed: int = 0):
        if state not in STATES:
            raise ValueError("Unknown ledger state")
        self.events.append({"state": state, "ms": elapsed, "time": int(time.time())})
        if self.path:
            try:
                atomic_write(self.path, encode({"events": list(self.events)}), replace=True, durable=False)
                self.writable = True
            except OSError:
                self.writable = False


STATES = {"running", "interrupted", "complete", "cancelled", "timeout", "crashed",
          "integrity", "storage", "rejected", "missing-kernel", "exported", "saved"}


def child_environment(folder: str) -> dict:
    # A reliability boundary, not an OS sandbox. User API keys and shell configuration
    # are never forwarded. The worker accepts structured, validated designs only.
    env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "SystemDrive", "COMSPEC",
                                             "LANG", "LC_ALL") if key in os.environ}
    env.update(TMP=folder, TEMP=folder, TMPDIR=folder, HOME=folder, USERPROFILE=folder,
               FORGE_WORKER="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               MKL_NUM_THREADS="1", TBB_NUM_THREADS="1")
    if os.name == "nt":
        env["PATH"] = str(Path(env["SystemRoot"]) / "System32")
    else:
        env["PATH"] = os.defpath
    return env


class Runner:
    """One warm subprocess per document. Cancellation always destroys its private state."""

    def __init__(self, root: Path | None = None, *, timeout: float = 150):
        self.ledger = Ledger(root)
        self.timeout = timeout
        self._child = None
        self._work = None
        self._id = None
        self._draining = None
        self._started = 0.0
        self._fingerprint = ""
        self._read_attempts = 0
        self._retire = False

    @property
    def busy(self):
        return self._id is not None

    @property
    def elapsed_ms(self):
        return round((time.monotonic() - self._started) * 1000) if self.busy else 0

    def _spawn(self):
        if not self._retire and self._child is not None and self._child.poll() is None:
            return
        self._stop()
        if self._child is not None or (self._draining is not None and self._draining.is_alive()):
            raise OSError("Previous CAD worker is still exiting")
        self._retire = False
        self._work = tempfile.TemporaryDirectory(prefix="forge-cad-", ignore_cleanup_errors=True)
        env = child_environment(self._work.name)
        command = [sys.executable, "-I", "-B", "-u"]
        if os.name == "nt" and sys.prefix != sys.base_prefix:
            # Windows venv python.exe is a redirector. Killing only that launcher
            # would leave the native process alive with an open working directory.
            command[0] = sys._base_executable
            command.append("-S")
            env["FORGE_LIBRARY"] = sysconfig.get_path("platlib")
        self._child = subprocess.Popen(
            [*command, str(Path(__file__).with_name("_worker.py").resolve())],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=env, cwd=self._work.name,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def start(self, design: dict) -> None:
        if self.busy:
            raise RuntimeError("A CAD task is active")
        spec = compile_design(design)
        self._read_attempts = 0
        self._id = uuid.uuid4().hex
        self._fingerprint = spec["fingerprint"]
        self._started = time.monotonic()
        self.ledger.record("running")
        request = encode({"id": self._id, "fingerprint": self._fingerprint, "design": spec["design"]})
        try:
            self._spawn()
            self._child.stdin.write(request)
            self._child.stdin.flush()
        except OSError as exc:
            self._fail("crashed")
            raise JobError("crashed") from exc

    def poll(self) -> Product | None:
        if not self.busy:
            return None
        root = Path(self._work.name)
        reply = root / (self._id + ".reply")
        directory = root / self._id
        try:
            if not reply.is_file():
                if self._child.poll() is not None:
                    raise JobError("crashed")
                if time.monotonic() - self._started >= self.timeout:
                    raise JobError("timeout")
                return None
            status = decode(read_limited(reply, DESIGN_LIMIT))
            if status["status"] != "ok":
                code = status["status"]
                if code not in {"storage", "rejected", "missing-kernel"}:
                    code = "integrity"
                raise JobError(code, status.get("detail", ""))
            result = Product.receive(directory, self._fingerprint, self.elapsed_ms)
            try:
                for name in ("model.step", "model.stl", "result.json"):
                    (directory / name).unlink()
                directory.rmdir()
                reply.unlink()
            except OSError:
                # Antivirus and indexers can hold files briefly after validation.
                # Recycle this worker and its temporary root before the next job.
                self._retire = True
        except JobError as exc:
            self._fail(exc.code)
            raise
        except OSError as exc:
            self._read_attempts += 1
            if self._read_attempts < 8 and self.elapsed_ms < 1000 * self.timeout:
                return None
            self._fail("storage")
            raise JobError("storage", f"Read error {exc.errno}.") from exc
        except (ValueError, KeyError, TypeError) as exc:
            self._fail("integrity")
            raise JobError("integrity", "Invalid result metadata.") from exc
        self.ledger.record("complete", self.elapsed_ms)
        self._id = None
        return result

    def build(self, design: dict) -> Product:
        self.start(design)
        while (product := self.poll()) is None:
            time.sleep(0.02)
        return product

    def _fail(self, state: str):
        self.ledger.record(state, self.elapsed_ms)
        self._id = None
        self._stop()

    def cancel(self):
        if self.busy:
            self._fail("cancelled")

    @staticmethod
    def _release(child, work):
        if child is not None:
            child.wait()
            try:
                child.stdin.close()
            except OSError:
                pass
        if work is not None:
            work.cleanup()

    def _stop(self):
        child, work = self._child, self._work
        self._child = self._work = None
        if child is not None and child.poll() is None:
            child.kill()
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                # A slow filesystem can delay even a killed worker. Keep its
                # own directory alive until exit without blocking Qt.
                self._draining = Thread(target=self._release, args=(child, work), daemon=True)
                try:
                    self._draining.start()
                except RuntimeError:
                    self._child, self._work = child, work
                    self._draining = None
                return
        self._release(child, work)

    def close(self):
        self.cancel()
        self._stop()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
