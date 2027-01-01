"""Create a deterministic Linux x86-64 user-install archive with no bundled dependencies."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging"))
from version_gate import check as check_identity
from forge_build import VERSION, build_wheel

DIST = ROOT / "dist"
PREFIX = f"Forge-{VERSION}-Linux-x86_64"
DOCS = (
    "docs/LinkedInputs.md", "examples/pencil-tray.history.json",
    "LICENSE", "NOTICE", "README.md", "README.zh-CN.md", "CHANGELOG.md", "sbom.cdx.json",
    "docs/Guide.md", "docs/Guide.zh-CN.md", "docs/Verification.md", "docs/Privacy.md", "docs/RecoveryGuard.md", "docs/Switching.md",
    "docs/Architecture.md", "docs/Linux.md", "docs/Rendering.md", "docs/Windows.md",
    "docs/viewport-benchmark.json", "docs/verification.json",
    "docs/Graph.md", "docs/Features.md", "examples/relations.json",
    "examples/plate.features.json", "examples/case.features.json", "examples/symmetric.features.json",
    "examples/nest.features.json", "examples/tray.features.json", "examples/holder.features.json",
    "examples/organizer.features.json", "examples/alignment.features.json", "examples/saddle.features.json",
    "examples/clearance.features.json", "examples/clearance.top.json", "examples/clearance.side.json", "examples/bench.features.json", "examples/jaws.features.json", "examples/transfer.features.json",
    "docs/Paired.md", "examples/tray-start.json", "examples/tray-pair.json",
    "examples/tray-pair.features.json", "examples/mount-pair.features.json", "examples/bin-pair.features.json",
    "docs/Routing.md", "examples/desk.routing.json", "examples/cable-box.features.json", "examples/cable-box.round.json", "examples/cable-box.vertical.json", "examples/cable-box.inclined.json", "docs/Ports.md", "examples/desk.features.json", "examples/desk.ports.json", "docs/Sketch.md", "examples/symmetric-seat.features.json", "examples/symmetric-seat.rules.json", "examples/symmetric-seat.solved.json",
    "examples/bracket.json", "examples/enclosure.json", "examples/fixture.json",
)


def assemble(smoke=False):
    if check_identity(ROOT) != VERSION:
        raise ValueError("Build version changed. Restart packaging.")
    DIST.mkdir(exist_ok=True)
    wheel = build_wheel(DIST)
    data = {wheel: (DIST / wheel).read_bytes()}
    for path in ["packaging/linux/install.py", "requirements.lock", *DOCS]:
        src = ROOT / path
        if smoke and path in DOCS and not src.exists():
            continue
        name = "install.py" if path.endswith("/install.py") else path
        data[name] = src.read_text(encoding="utf-8").encode("utf-8")
    for file in sorted((ROOT / "docs/images").glob("*.png")):
        data[file.relative_to(ROOT).as_posix()] = file.read_bytes()
    if f'VERSION = "{VERSION}"'.encode() not in data["install.py"]:
        raise ValueError("Linux version mismatch")
    data["SHA256SUMS"] = "".join(f"{hashlib.sha256(blob).hexdigest()}  {name}\n"
                                 for name, blob in sorted(data.items())).encode()
    target = DIST / (PREFIX + ("-smoke" if smoke else "") + ".tar.gz")
    with target.open("wb") as fp, gzip.GzipFile(filename="", fileobj=fp, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for name, blob in sorted(data.items()):
                entry = tarfile.TarInfo(f"{PREFIX}/{name}")
                entry.size, entry.mode = len(blob), 0o755 if name == "install.py" else 0o644
                archive.addfile(entry, io.BytesIO(blob))
    print(target.name, target.stat().st_size, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true", help="allow missing docs for a packaging dry run")
    assemble(parser.parse_args().smoke)
