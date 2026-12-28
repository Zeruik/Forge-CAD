"""Verified file delivery. Exports are bound to the selected, rebuilt revision."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from . import __version__
from .jobs import Product
from .plugins import compile_design
from .projects import Timeline, atomic_write, decode, encode, sha


def receipt(timeline: Timeline, product: Product) -> dict:
    if product.fingerprint != timeline.fingerprint:
        raise ValueError("The model is stale. Rebuild this revision before export.")
    spec = compile_design(timeline.current)
    return {
        "format": "forge.receipt/1",
        "application": "Forge " + __version__,
        "unit": "mm",
        "design_sha256": product.fingerprint,
        "recipe": spec["recipe"],
        "kernel": spec["kernel"],
        "operations": [op["id"] for op in spec["plan"]["ops"]],
        "reference_volume": spec["plan"]["volume"],
        "constraints": spec["plan"]["checks"],
        "metrics": product.metrics,
        "sha256": {"design.forge": sha(timeline.pack()), "model.step": sha(product.step),
                   "model.stl": sha(product.stl)},
        "scope": "Geometric checks and file readback only. No load, manufacturing or hardware tests.",
    }


def bundle(timeline: Timeline, product: Product) -> bytes:
    info = receipt(timeline, product)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for filename, contents in (
            ("design.forge", timeline.pack()), ("model.step", product.step),
            ("model.stl", product.stl), ("receipt.json", encode(info, pretty=True)),
        ):
            # Fixed ZIP metadata excludes local time, OS paths and usernames.
            entry = zipfile.ZipInfo(filename)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, contents, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def check_bundle(data: bytes) -> tuple[Timeline, dict]:
    """Verify layout and digests without extraction. This is an integrity check only."""
    if not 0 < len(data) <= 32 << 20:
        raise ValueError("Unexpected archive size")
    expected = {"design.forge": 128 << 10, "receipt.json": 128 << 10,
                "model.step": 16 << 20, "model.stl": 16 << 20}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if len(archive.infolist()) != len(expected) or set(archive.namelist()) != set(expected):
                raise ValueError("Unexpected members in bundle")
            for entry in archive.infolist():
                if (entry.file_size > expected[entry.filename] or entry.flag_bits & 1
                        or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                    raise ValueError("Unexpected bundle encoding")
            timeline = Timeline.unpack(archive.read("design.forge"))
            info = decode(archive.read("receipt.json"))
            hashes = {name: sha(archive.read(name)) for name in expected if name != "receipt.json"}
            if (info.get("format") != "forge.receipt/1" or info.get("sha256") != hashes
                    or info.get("design_sha256") != timeline.fingerprint):
                raise ValueError("Bundle integrity failure")
            return timeline, info
    except (zipfile.BadZipFile, NotImplementedError, EOFError) as exc:
        raise ValueError("Invalid ZIP data") from exc


def export(path: Path, timeline: Timeline, product: Product, *, replace=False):
    if product.fingerprint != timeline.fingerprint:
        raise ValueError("Stale build")
    suffix = path.suffix.lower()
    if suffix in (".stp", ".step"):
        data = product.step
    elif suffix == ".stl":
        data = product.stl
    elif suffix == ".zip":
        data = bundle(timeline, product)
        check_bundle(data)
    elif suffix == ".json":
        data = encode(receipt(timeline, product), pretty=True)
    elif suffix == ".forge":
        data = timeline.pack()
    else:
        raise ValueError("Unsupported export format")
    atomic_write(path, data, replace=replace)
    return sha(data)
