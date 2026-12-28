"""Strict data interchange, immutable edit history and transactional local writes."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import stat
import tempfile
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


def atomic_write(path: Path, data: bytes, *, replace=False, durable=True):
    """Publish a fully flushed file. Never replace a destination by default."""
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
        if replace:
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)  # On Windows rename never replaces an existing file.
        else:
            os.link(temp, path)  # POSIX rename would silently replace a competing file.
    finally:
        temp.unlink(missing_ok=True)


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
        result = cls(tuple(encode(normalized(row)) for row in items), cursor)
        if result.has_graph != (obj["format"] == "forge.project/2"):
            raise _bad_document()
        return result

    @classmethod
    def open(cls, path: Path) -> Timeline:
        return cls.unpack(read_limited(path, GRAPH_PROJECT_LIMIT))


class Recovery:
    """Two generations of validated designs. No file names, prompts or meshes."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(exist_ok=True, parents=True, mode=0o700)
        self.latest = root / "session.forge"
        self.backup = root / "previous.forge"

    def read(self) -> tuple[Timeline | None, bool]:
        damaged = False
        for path in (self.latest, self.backup):
            if not path.exists():
                continue
            try:
                return Timeline.open(path), damaged
            except (DesignError, OSError):
                damaged = True
        return None, damaged

    def update(self, timeline: Timeline):
        if self.latest.exists():
            try:
                last = Timeline.open(self.latest)
            except (DesignError, OSError):
                last = None
            if last is not None and last != timeline:
                atomic_write(self.backup, last.pack(), replace=True)
        atomic_write(self.latest, timeline.pack(), replace=True)

    def clear(self):
        for path in (self.latest, self.backup):
            path.unlink(missing_ok=True)
