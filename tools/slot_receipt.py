"""Build one active slot revision in a serial worker. Never import a supplied STEP."""
import io
from pathlib import Path
import sys
from zipfile import ZIP_STORED, ZipFile, ZipInfo

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from forge import features, routing
from forge.projects import atomic_write, encode, read_limited, sha
from tools.slot_bridge import A, B, build
from tools.slot_workspace import Work

MAX = 8 * 1024 * 1024


def verify_rims(plan, stl):
    """Rotate the binary triangle coordinates back into each tool's frame."""
    for op in plan["ops"]:
        if op["id"] not in (A, B):
            continue
        box = op["origin"] + op["size"][:2] + [op["size"][2]-1]
        routing.verify_channel_stl(dict(design={"format": features.V15},
                                        plan=dict(volume=plan["volume"], ops=[op]),
                                        routing={"xyz_lwd_mm": {A: box}}), stl)


def product(work):
    plan, slots = work.solved()
    step, stl, volume, faces = build(plan)
    verify_rims(plan, stl)
    files = {"tray.step": step, "tray.stl": stl}
    report = dict(format="lab.slot-receipt/1", unit="mm", source=sha(work.source),
                  revision=work.fingerprint(), slots=slots, volume_mm3=round(volume, 6),
                  step_caps=sum(f["type"] == "slot_end" for f in faces),
                  sha256={name: sha(blob) for name, blob in files.items()})
    files["receipt.json"] = encode(report)
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_STORED) as archive:
        for name, data in files.items():
            info = ZipInfo(name)
            info.create_system = 3
            archive.writestr(info, data)
    data = buffer.getvalue()
    if len(data) > MAX:
        raise ValueError("Oversized export")
    return data


def publish(work, path, check=False):
    # Same-toolchain replay intentionally rejects non-identical regeneration.
    # Never execute, extract or feed untrusted archive contents to a CAD reader.
    previous = read_limited(path, MAX) if check else None
    data = product(work)
    if check:
        if previous != data:
            raise ValueError("Graph, geometry or toolchain differs")
    else:
        atomic_write(path, data)
    if read_limited(path, MAX) != data:
        raise ValueError("Export changed during readback")
    return sha(data)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--expect")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    work = Work.load(args.snapshot)
    if args.expect and work.fingerprint() != args.expect:
        parser.error("Stale revision")
    fingerprint = publish(work, args.package, args.check)
    print("SLOT_OK", work.fingerprint(), fingerprint, flush=True)
