"""Read-only recovery handoff. Slot names identify formats, never a writer's build."""
from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import Path

from . import PROFILE_FOLDER, FEATURE_PREFIX, catalog, feature_history as history
from .native_review import inspect
from .projects import ProtectedSnapshot, read_limited, sha
from .switching import (CopyUnconfirmed, OlderSessionBusy, Profiles, SelectionChanged,
                        Unavailable, closed_folder)

# Only observed layouts. In particular, dev17 builds with the same version
# cannot be distinguished by this directory or its file names.
SOURCES = {
    "f1912": (PROFILE_FOLDER, FEATURE_PREFIX),
    "rc12": ("project-v2", "features.v13.0.2.0rc12"),
    "dev16": ("project-v2", "features.v16.0.2.0.dev16"),
    "dev17": ("project-v2-0.2.0.dev17+f198.2", "features.v16.0.2.0.dev17+f198.2"),
}
SLOTS = ("current", "previous", "pending")


@dataclass(frozen=True)
class Snapshot:
    source: str
    slot: str
    raw: bytes
    report: dict
    rc12_issue: tuple[str, str] | None

    @property
    def digest(self):
        return sha(self.raw)


def _read(profiles, source, slot):
    if source not in SOURCES or slot not in SLOTS:
        raise ValueError("Unknown recovery slot")
    folder, prefix = SOURCES[source]
    root = profiles.base / folder
    if not closed_folder(root):
        return None
    path = root / f"{prefix}.{slot}.json"
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ProtectedSnapshot()
    data = read_limited(path, history.LIMIT)
    if not closed_folder(root):
        raise SelectionChanged()
    return data


def _check(source, slot, raw):
    timeline, report = inspect(raw)
    if report["standalone"]:
        history.reject("Single design, not a recovery history.", "单份设计缺少恢复历史。")
    issue = None
    try:
        timeline.rc12_copy()
    except catalog.DesignError as exc:
        if source == "rc12":
            raise
        issue = (exc.en, exc.zh)
    return Snapshot(source, slot, raw, report, issue)


def review(profiles: Profiles, source: str):
    """Keep invalid rows visible. A lock blocks the entire selected family."""
    rows = {}
    for slot in SLOTS:
        if slot == "pending" and source not in ("dev17", "f1912"):
            continue
        try:
            raw = _read(profiles, source, slot)
            if raw is not None:
                rows[slot] = _check(source, slot, raw)
        except (OlderSessionBusy, SelectionChanged):
            raise
        except catalog.DesignError as exc:
            rows[slot] = Unavailable(exc.en, exc.zh)
        except (ValueError, OSError, RecursionError):
            rows[slot] = Unavailable()
    return rows


def _unchanged(profiles, record):
    try:
        if _read(profiles, record.source, record.slot) == record.raw:
            return
    except OlderSessionBusy:
        raise
    except (ValueError, OSError) as exc:
        raise SelectionChanged() from exc
    raise SelectionChanged()


def save_copy(profiles: Profiles, record: Snapshot, path: Path):
    """Explicit byte copy, with no normalization, acknowledgment or source writes."""
    if profiles.reserved(path):
        history.reject("Save outside the recovery folders.", "请在恢复目录以外另存。")
    if not isinstance(record, Snapshot) or record.digest != record.report["source_sha256"]:
        raise SelectionChanged()
    _unchanged(profiles, record)
    history.write_checked_copy(path, record.raw)
    try:
        _unchanged(profiles, record)
    except OSError as exc:
        raise CopyUnconfirmed() from exc
    return record.digest
