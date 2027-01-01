"""Read-only handoff of ordinary projects between side-by-side installations.

Older releases own their shared directory. Never construct a Recovery there:
even taking over a stale lock would be a write to the old installation.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import stat

from . import PROFILE_FOLDER
from .projects import (
    GRAPH_PROJECT_LIMIT, ProtectedSnapshot, Recovery, Timeline, UnsupportedRevision, _sync_directory,
    atomic_write, decode, sha,
)


LEGACY_FILES = {
    "current": "session.forge",
    "previous": "previous.forge",
    "pending": "previous-pending-v1.forge",
}


class OlderSessionBusy(OSError):
    """The older directory has a lock, including an apparently stale one."""


class SelectionChanged(OSError):
    """The selected generation changed while the file picker was open."""


class CopyUnconfirmed(OSError):
    """A new entry may exist. Never retry by replacing it."""


@dataclass(frozen=True)
class Record:
    slot: str
    timeline: Timeline
    raw: bytes

    @classmethod
    def active(cls, timeline: Timeline) -> Record:
        return cls("active", timeline, timeline.pack())

    @property
    def digest(self) -> str:
        return sha(self.raw)


@dataclass(frozen=True)
class Unavailable:
    en: str = "Invalid or unsupported. Kept in place."
    zh: str = "已损坏或版本不兼容，原件已保留。"


def _linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def closed_folder(folder: Path) -> bool:
    try:
        info = folder.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISDIR(info.st_mode) or _linked(folder):
        raise ProtectedSnapshot("Shared recovery is not a regular directory")
    try:
        (folder / "session.lock").lstat()
    except FileNotFoundError:
        return True
    raise OlderSessionBusy()


@dataclass(frozen=True)
class Profiles:
    base: Path

    @property
    def legacy(self) -> Path:
        return self.base / "project-v2"

    @property
    def current(self) -> Path:
        return self.base / PROFILE_FOLDER

    def check_current(self):
        legacy, current = self.legacy.resolve(), self.current.resolve()
        if _linked(self.current) or current.is_relative_to(legacy) or legacy.is_relative_to(current):
            raise ProtectedSnapshot("Recovery locations must be distinct")

    def has_legacy_location(self) -> bool:
        try:
            return self.legacy.is_dir()
        except OSError:
            return False

    def reserved(self, path: Path) -> bool:
        """Cover explicit paths, older siblings, and aliases into those folders."""
        try:
            for target, base in ((path.absolute(), self.base.absolute()),
                                 (path.resolve(), self.base.resolve())):
                if target.is_relative_to(base):
                    parts = target.relative_to(base).parts
                    if parts:
                        first = parts[0].casefold()
                        if first == "project-v2" or first.startswith("project-v2-"):
                            return True
        except (OSError, RuntimeError):
            return True
        return False

    def _available(self) -> bool:
        return closed_folder(self.legacy)

    def review(self) -> list[tuple[str, Record | Unavailable]]:
        """A missing row is absent. An unreadable row stays visible but disabled."""
        if not self._available():
            return []
        rows = []
        for slot, name in LEGACY_FILES.items():
            try:
                timeline, raw = Recovery._snapshot(self.legacy / name)
                if raw is None:
                    continue
                if timeline is None or "format" not in decode(raw, GRAPH_PROJECT_LIMIT):
                    raise ProtectedSnapshot()
                rows.append((slot, Record(slot, timeline, raw)))
            except (OSError, ValueError) as error:
                reason = error.__cause__
                if isinstance(reason, UnsupportedRevision):
                    rows.append((slot, Unavailable(reason.summary_en, reason.summary_zh)))
                else:
                    rows.append((slot, Unavailable()))
        if not self._available():
            raise SelectionChanged()
        return rows

    def _recheck(self, record: Record):
        if record.slot == "active":
            return
        if record.slot not in LEGACY_FILES:
            raise SelectionChanged()
        try:
            if not self._available():
                raise SelectionChanged()
            Recovery._require_bytes(self.legacy / LEGACY_FILES[record.slot], record.raw)
        except OlderSessionBusy:
            raise
        except OSError as exc:
            raise SelectionChanged() from exc

    def save_copy(self, record: Record, path: Path) -> str:
        """Keep source bytes including hidden redo. Never rotate or acknowledge a slot."""
        if path.suffix.casefold() != ".forge" or self.reserved(path):
            raise ValueError("Choose a new .forge file outside recovery")
        if Timeline.unpack(record.raw) != record.timeline:
            raise SelectionChanged()
        self._recheck(record)
        atomic_write(path, record.raw)
        try:
            _sync_directory(path.parent)
            Recovery._require_bytes(path, record.raw)
            self._recheck(record)
        except OSError as exc:
            raise CopyUnconfirmed() from exc
        return record.digest
