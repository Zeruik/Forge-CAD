"""Verified file delivery. Exports are bound to the selected, rebuilt revision."""

from __future__ import annotations

import io
import zipfile
import zlib
from pathlib import Path
from typing import NamedTuple

from . import __version__, graph
from .jobs import Product
from .plugins import compile_design
from .projects import GRAPH_PROJECT_LIMIT, Timeline, atomic_write, decode, encode, sha


def _provenance(timeline):
    if not timeline.has_graph:
        return {}
    index = timeline.cursor
    return {"graph_sha256": graph.fingerprint(timeline.document),
            "previous_revision_sha256": graph.fingerprint(decode(timeline.revisions[index - 1]))
            if index else None, "revision": index + 1}


def receipt(timeline: Timeline, product: Product) -> dict:
    if product.fingerprint != timeline.fingerprint:
        raise ValueError("The model is stale. Rebuild this revision before export.")
    spec = compile_design(timeline.current)
    return {
        **_provenance(timeline),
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
    return archive_data(timeline.pack(), product, receipt(timeline, product))


def archive_data(document, product, info):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for filename, contents in (
            ("design.forge", document), ("model.step", product.step),
            ("model.stl", product.stl), ("receipt.json", encode(info, pretty=True)),
        ):
            # Fixed ZIP metadata excludes local time, OS paths and usernames.
            entry = zipfile.ZipInfo(filename)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, contents, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


class Bundle(NamedTuple):
    design: Timeline | dict
    info: dict
    document: bytes
    step: bytes
    stl: bytes


def check_bundle(data: bytes, *, features_only=False) -> tuple[Timeline | dict, dict]:
    """Verify layout and digests without extraction. This is an integrity check only."""
    parts = read_bundle(data, features_only=features_only)
    return parts.design, parts.info


def read_bundle(data: bytes, *, features_only=False) -> Bundle:
    """Return validated metadata and both payloads from the same in-memory archive."""
    if not 0 < len(data) <= 32 << 20:
        raise ValueError("Unexpected archive size")
    expected = {"design.forge": GRAPH_PROJECT_LIMIT, "receipt.json": 128 << 10,
                "model.step": 16 << 20, "model.stl": 16 << 20}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if len(archive.infolist()) != len(expected) or set(archive.namelist()) != set(expected):
                raise ValueError("Unexpected members in bundle")
            for entry in archive.infolist():
                if (entry.file_size > expected[entry.filename] or entry.flag_bits & 1
                        or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                    raise ValueError("Unexpected bundle encoding")
            document = archive.read("design.forge")
            if features_only:
                from . import features
                timeline = features.loads(document)
                spec = features.compile_design(timeline)
                canonical = encode(spec["design"])
                # A short-lived development build wrote symmetric fields as v1.
                # Authenticate that original canonical form before migration.
                if timeline["format"] == features.V2 and decode(document).get("format") == features.FORMAT:
                    canonical = encode({**timeline, "format": features.FORMAT})
                identity = sha(canonical)
                provenance = {"recipe": spec["recipe"], **features.center_bindings(spec)}
            else:
                timeline = Timeline.unpack(document)
                identity = timeline.fingerprint
                provenance = _provenance(timeline)
            info = decode(archive.read("receipt.json"))
            stl = archive.read("model.stl")
            step = archive.read("model.step")
            hashes = {"design.forge": sha(document), "model.stl": sha(stl), "model.step": sha(step)}
            if features_only:
                features.check_claims(spec, info, stl)
            if features_only and any((key in info) != (key in provenance) for key in ("sketch", "ports", "routing")):
                raise ValueError("Unexpected or missing sketch references")
            if ("locating_guide" in info) != ("locating_guide" in provenance):
                raise ValueError("Unexpected or missing secondary guide")
            if ("locating_stop" in info) != ("locating_stop" in provenance):
                raise ValueError("Unexpected or missing locating stop")
            if ("outline_mm" in info) != ("outline_mm" in provenance):
                raise ValueError("Unexpected or missing sketch loop")
            if ("setbacks_mm" in info) != ("setbacks_mm" in provenance):
                raise ValueError("Unexpected or missing sketch dimensions")
            if ("wall_offsets" in info) != ("wall_offsets" in provenance):
                raise ValueError("Unexpected or missing wall offsets")
            if ("centered" in info) != ("centered" in provenance):
                raise ValueError("Unexpected or missing center bindings")
            if (info.get("format") != "forge.receipt/1" or info.get("sha256") != hashes
                    or any(info.get(k) != v for k, v in provenance.items())
                    or info.get("design_sha256") != identity):
                raise ValueError("Bundle integrity failure")
            return Bundle(timeline, info, document, step, stl)
    except (zipfile.BadZipFile, NotImplementedError, EOFError, zlib.error) as exc:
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
