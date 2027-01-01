"""Strict data interchange, immutable edit history and transactional local writes."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import stat
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import catalog, graph
from .catalog import DesignError

HISTORY_LIMIT = 64
PROJECT_LIMIT = 128 * 1024
GRAPH_PROJECT_LIMIT = 512 * 1024
DESIGN_LIMIT = 8 * 1024


def _bad_document():
    return DesignError(
        "Invalid Forge data. Check the format, revision and checksum.",
        "无法读取工程。请检查文件格式、版本和校验值。",
    )


def _strict_pairs(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise _bad_document()
        obj[k] = v
    return obj


def _invalid_number(_):
    raise _bad_document()


def decode(data: bytes, limit: int = PROJECT_LIMIT):
    """Reject duplicate keys, ill-formed UTF-8, large numbers and excessive nesting."""
    if not isinstance(data, bytes) or not 0 < len(data) <= limit:
        raise _bad_document()
    try:
        obj = json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=_strict_pairs,
            parse_constant=_invalid_number,
        )
        if type(obj) is not dict:
            raise _bad_document()
        # Exponent overflow can produce infinity even with parse_constant.
        encode(obj)
        return obj
    except (ValueError, RecursionError, OverflowError) as exc:
        raise _bad_document() from exc


def encode(data: dict, *, pretty=False) -> bytes:
    options = {"indent": 2} if pretty else {"separators": (",", ":")}
    return (json.dumps(
        data, allow_nan=False, sort_keys=True, ensure_ascii=False, **options
    ) + "\n").encode("utf-8")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_limited(path: Path, limit: int = PROJECT_LIMIT) -> bytes:
    if not path.is_file() or path.stat().st_size > limit:
        raise _bad_document()
    with path.open("rb") as source:
        data = source.read(limit + 1)
    if not data or len(data) > limit:
        raise _bad_document()
    return data


@contextmanager
def _staged_file(path: Path, data: bytes, *, replace: bool, durable=True):
    """Write beside the destination. Only the caller publishes the completed file."""
    if path.is_symlink() or (path.exists() and not stat.S_ISREG(path.stat().st_mode)):
        raise FileExistsError("Destination is not a regular file")
    if path.exists() and not replace:
        raise FileExistsError("Choose a new file name")
    fd, name = tempfile.mkstemp(prefix=".forge-", suffix=".tmp", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            if durable:
                os.fsync(stream.fileno())
        yield temp
    finally:
        temp.unlink(missing_ok=True)


def atomic_write(path: Path, data: bytes, *, replace=False, durable=True):
    """Publish a fully flushed file. Never replace a destination by default."""
    with _staged_file(path, data, replace=replace, durable=durable) as temp:
        if replace:
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)  # On Windows rename never replaces an existing file.
        else:
            os.link(temp, path)  # POSIX rename would silently replace a competing file.


class UnsupportedRevision(DesignError):
    """A checksum-valid history contains a design schema this reader cannot load."""

    def __init__(self, index: int, count: int, cursor: int):
        where = " (redo)" if index > cursor else ""
        suffix = "（重做）" if index > cursor else ""
        self.summary_en = f"Unsupported revision {index + 1}/{count}{where}"
        self.summary_zh = f"无法读取修订 {index + 1}/{count}{suffix}"
        super().__init__(
            self.summary_en + ". Keep the original. Open it in a compatible version and save a separate copy. "
            "Undo retains redo.",
            self.summary_zh + "。请保留原件，在兼容版本中打开并另存独立副本。撤销仍会保留重做记录。",
        )


def normalized(raw: dict) -> dict:
    if isinstance(raw, dict) and raw.get("schema") == 2:
        return graph.validate(raw)
    catalog.plan(raw)
    return catalog.design(raw["kind"], raw["params"])


@dataclass(frozen=True, slots=True)
class Timeline:
    """Only move the live cursor after the candidate has produced a valid solid."""

    revisions: tuple[bytes, ...]
    cursor: int

    @classmethod
    def first(cls, design: dict) -> Timeline:
        return cls((encode(normalized(design)),), 0)

    @property
    def current(self) -> dict:
        return self.at(self.cursor)

    @property
    def document(self):
        return decode(self.revisions[self.cursor], DESIGN_LIMIT)

    @property
    def has_graph(self):
        return any(decode(row, DESIGN_LIMIT)["schema"] == 2 for row in self.revisions)

    @property
    def fingerprint(self) -> str:
        return sha(encode(self.current))

    def at(self, index: int) -> dict:
        if type(index) is not int or not 0 <= index < len(self.revisions):
            raise IndexError("Revision outside the active timeline")
        doc = decode(self.revisions[index], DESIGN_LIMIT)
        return graph.flatten(doc) if doc["schema"] == 2 else doc

    def move(self, index: int) -> Timeline:
        self.at(index)
        return Timeline(self.revisions, index)

    def change(self, design: dict) -> Timeline:
        item = encode(normalized(design))
        if item == self.revisions[self.cursor]:
            return self
        items = (self.revisions[: self.cursor + 1] + (item,))[-HISTORY_LIMIT:]
        return Timeline(items, len(items) - 1)

    def pack(self) -> bytes:
        linked = self.has_graph
        payload = {
            "format": "forge.project/2" if linked else "forge.project/1",
            "cursor": self.cursor,
            "revisions": [decode(row, DESIGN_LIMIT) for row in self.revisions],
        }
        return encode({**payload, "sha256": sha(encode(payload))}, pretty=not linked)

    @classmethod
    def unpack(cls, data: bytes) -> Timeline:
        obj = decode(data, GRAPH_PROJECT_LIMIT)
        if len(data) > PROJECT_LIMIT and obj.get("format") != "forge.project/2":
            raise _bad_document()
        if "format" not in obj:
            return cls.first(obj)  # A standalone versioned design is a one-step project.
        if set(obj) != {"format", "cursor", "revisions", "sha256"}:
            raise _bad_document()
        items, cursor, digest = obj["revisions"], obj["cursor"], obj.pop("sha256")
        if (
            obj["format"] not in ("forge.project/1", "forge.project/2")
            or type(items) is not list or not 1 <= len(items) <= HISTORY_LIMIT
            or type(cursor) is not int or not 0 <= cursor < len(items)
            or type(digest) is not str or not digest.isascii()
            or not hmac.compare_digest(sha(encode(obj)), digest)
        ):
            raise _bad_document()
        # Only attribute an error to a specific revision after envelope validation.
        # A future schema must not fall through to the stand-alone v1 validator.
        for index, row in enumerate(items):
            if isinstance(row, dict) and type(row.get("schema")) is int and row["schema"] > 2:
                raise UnsupportedRevision(index, len(items), cursor)
        result = cls(tuple(encode(normalized(row)) for row in items), cursor)
        if result.has_graph != (obj["format"] == "forge.project/2"):
            raise _bad_document()
        return result

    @classmethod
    def open(cls, path: Path) -> Timeline:
        return cls.unpack(read_limited(path, GRAPH_PROJECT_LIMIT))


class ProtectedSnapshot(OSError):
    """An unrecognized project or storage location must survive a version switch."""


class RotationUncertain(OSError):
    """A second fault or another writer prevented a verified rollback."""


class CopyRetained(OSError):
    """An external copy was verified but recovery storage could not be retired."""


def _sync_directory(path: Path):
    """Order directory entries on POSIX. Windows promises only process-level recovery here."""
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class Recovery:
    """Two ordinary generations and a temporary, restart-visible previous project."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(exist_ok=True, parents=True, mode=0o700)
        self.latest = root / "session.forge"
        self.backup = root / "previous.forge"
        self.pending = root / "previous-pending-v1.forge"
        self._uncertain = False
        self._protected = False
        self._stranded: bytes | None = None
        self._discover_pending()

    def _discover_pending(self):
        # Never infer success from duplicate slots, nor adopt a changed rescue
        # during a session. An unknown record blocks rotation and clearing.
        if self._protected or self.has_previous_copy:
            return
        try:
            project, raw = self._snapshot(self.pending)
        except OSError:
            self._protected = True
            return
        if raw is not None:
            if project is None:
                self._protected = True
            else:
                self._stranded = raw
                self._uncertain = True

    @property
    def has_previous_copy(self) -> bool:
        return self._stranded is not None

    @property
    def pending_protected(self) -> bool:
        return self._protected or self.has_previous_copy

    def check_clearable(self):
        self._discover_pending()
        if self._protected:
            raise ProtectedSnapshot("Unverified recovery record")
        if self.has_previous_copy:
            raise RotationUncertain("Save the previous project before clearing recovery")

    @staticmethod
    def _require_bytes(path: Path, raw: bytes):
        # Compare to an already validated full history, including hidden redo.
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size != len(raw):
            raise ProtectedSnapshot("Recovery record changed")
        try:
            if read_limited(path, GRAPH_PROJECT_LIMIT) != raw:
                raise ProtectedSnapshot("Recovery record changed")
        except DesignError as exc:
            raise ProtectedSnapshot("Unreadable recovery record") from exc

    def _require_pair(self, current: bytes, previous: bytes):
        self._require_bytes(self.backup, previous)
        self._require_bytes(self.latest, current)

    def _discard_pending(self, raw: bytes):
        self._require_bytes(self.pending, raw)
        self.pending.unlink()

    def save_previous_copy(self, path: Path):
        """Retain the disk rescue until an independent new name reads back exactly."""
        raw = self._stranded
        if raw is None:
            raise OSError("No previous project to save")
        if path.suffix.lower() != ".forge" or path.resolve().is_relative_to(self.root.resolve()):
            raise OSError("Choose a new .forge file outside recovery storage")
        self._require_bytes(self.pending, raw)
        atomic_write(path, raw)
        _sync_directory(path.parent)
        self._require_bytes(path, raw)
        try:
            self._discard_pending(raw)
        except OSError as exc:
            raise CopyRetained("Copy verified. Recovery cleanup failed") from exc
        self._stranded = None

    def read(self) -> tuple[Timeline | None, bool]:
        damaged = False
        for path in (self.latest, self.backup):
            if path.is_symlink():
                damaged = True
                continue
            if not path.exists():
                continue
            try:
                return Timeline.open(path), damaged
            except (DesignError, OSError):
                damaged = True
        return None, damaged

    @staticmethod
    def _snapshot(path: Path) -> tuple[Timeline | None, bytes | None]:
        """Read once. Keep exact bytes for rollback, including a noncanonical representation."""
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None, None
        if not stat.S_ISREG(info.st_mode) or info.st_size > GRAPH_PROJECT_LIMIT:
            raise ProtectedSnapshot()
        if not info.st_size:
            return None, b""
        try:
            raw = read_limited(path, GRAPH_PROJECT_LIMIT)
        except DesignError as exc:
            raise ProtectedSnapshot() from exc
        try:
            return Timeline.unpack(raw), raw
        except ValueError as exc:
            # A readable cursor can hide an unsupported redo. Preserve structured
            # snapshots even on checksum errors. Keep the truncated-file fallback.
            try:
                json.loads(raw.decode("utf-8-sig"))
            except json.JSONDecodeError:
                return None, raw
            except (ValueError, RecursionError):
                pass
            raise ProtectedSnapshot() from exc

    def _restore_previous(self, current: bytes, previous: bytes | None, guarded: bool):
        # Only undo our own write. Keep the valid duplicate on the first rotation.
        try:
            self._require_pair(current, current)
            if guarded and previous is not None:
                self._require_bytes(self.pending, previous)
                os.replace(self.pending, self.backup)
            elif previous is not None and previous != current:
                # Preserve the legacy truncated-file fallback, never offer it as a project.
                atomic_write(self.backup, previous, replace=True)
        except OSError as exc:
            self._uncertain = True
            raise RotationUncertain() from exc

    def update(self, timeline: Timeline):
        # Check for a previous interruption even on a no-op startup commit.
        self.check_clearable()
        if self._uncertain:
            raise RotationUncertain()
        last, current = self._snapshot(self.latest)
        older, previous = self._snapshot(self.backup)
        if last == timeline:
            return
        try:
            data = timeline.pack()
            if Timeline.unpack(data) != timeline:
                raise ProtectedSnapshot()
        except ValueError as exc:
            raise ProtectedSnapshot() from exc
        if last is None:
            atomic_write(self.latest, data, replace=True)
            return

        # Stage both replacements before putting either name at risk. Do not
        # evict B from (A, B) until the separate B reads back after the barrier.
        guarded = older is not None and previous != current
        try:
            with (_staged_file(self.latest, data, replace=True) as incoming,
                  _staged_file(self.backup, current, replace=True) as outgoing):
                if guarded:
                    atomic_write(self.pending, previous)
                    _sync_directory(self.root)
                    self._require_pair(current, previous)
                    self._require_bytes(self.pending, previous)
                try:
                    os.replace(outgoing, self.backup)
                except OSError:
                    if guarded:
                        self._require_bytes(self.backup, previous)
                        self._discard_pending(previous)
                    raise
                # The old current may be the only valid history. Confirm both
                # copies before releasing its name, including the first rotation.
                self._require_pair(current, current)
                try:
                    os.replace(incoming, self.latest)
                except OSError:
                    self._restore_previous(current, previous, guarded)
                    raise
                if guarded:
                    _sync_directory(self.root)
                    self._require_pair(data, current)
                    self._discard_pending(previous)
        except OSError as exc:
            # Cleanup errors must not hide a pending recovery from the workbench.
            self._discover_pending()
            if self._protected:
                raise ProtectedSnapshot() from exc
            if self._uncertain and not isinstance(exc, RotationUncertain):
                raise RotationUncertain() from exc
            raise

    def clear(self):
        self.check_clearable()
        for path in (self.latest, self.backup):
            path.unlink(missing_ok=True)
        self._uncertain = False
