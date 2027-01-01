"""Build the Forge .NET Framework installer from reviewed inputs on Windows."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import windows_tree
sys.path.insert(0, str(ROOT / "packaging"))
from forge_build import VERSION, SPEC, app_files, zip_entry

SOURCE = ROOT / "packaging" / "windows"
OUT = ROOT / "dist"
BUILD = ROOT / "build" / "windows"
CSC = Path(os.environ["WINDIR"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"


COMPILER_HASH = "941a9cf3ea618d88d01a3dd6b1a45a06bcf07716a9f81ce4031caa3edd24a845"


@contextmanager
def compiler(archive):
    if archive is None:
        print("Development build with the Windows .NET Framework compiler. PE files may differ.")
        yield CSC
        return
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != COMPILER_HASH:
        raise ValueError("Unrecognized Microsoft.Net.Compilers.Toolset 4.14.0 archive")
    with tempfile.TemporaryDirectory(prefix="compiler-", dir=BUILD) as tmp, ZipFile(io.BytesIO(data)) as package:
        for file in package.namelist():
            parts = file.split("/")
            if len(parts) != 3 or parts[:2] != ["tasks", "net472"]:
                continue
            name = parts[-1]
            if (name in {"csc.exe", "csc.exe.config", "Microsoft.CodeAnalysis.dll",
                         "Microsoft.CodeAnalysis.CSharp.dll"}
                    or re.fullmatch(r"System\.[A-Za-z.]+\.dll", name)):
                Path(tmp, name).write_bytes(package.read(file))
        yield Path(tmp, "csc.exe")


def compile_cs(csc, stem, exe, *, payload=None):
    args = [str(csc), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", "/debug-",
            "/codepage:65001", "/out:" + str(exe),
            "/win32icon:" + str(ROOT / "forge/assets/forge.ico"), "/win32manifest:" + str(SOURCE / "app.manifest"),
            "/reference:System.dll", "/reference:System.Drawing.dll", "/reference:System.Core.dll",
            "/reference:System.Windows.Forms.dll", "/reference:System.IO.Compression.dll", "/reference:Microsoft.CSharp.dll"]
    if csc != CSC:
        args.extend(["/noconfig", "/deterministic+", "/pathmap:" + str(ROOT) + "=/Forge",
                     "/langversion:7.3", "/lib:" + str(CSC.parent)])
    if payload:
        args.append("/resource:" + str(payload) + ",ForgePayload")
        args.extend(str(SOURCE / name) for name in ["Inventory.cs", "Integration.cs", "Maintenance.cs"])
    subprocess.run(args + [str(BUILD / "Build.cs"), str(SOURCE / (stem + ".cs"))],
                   check=True, cwd=BUILD)


def metadata(payload_hash=""):
    tree = json.loads(windows_tree.TREE.read_text(encoding="utf8"))
    if tree["format"] != 1 or not re.fullmatch(r"[0-9a-f]{64}", tree["sha256"]):
        raise ValueError("Unexpected Windows file lock")
    entries = json.loads((SOURCE / "runtime.lock.json").read_text(encoding="utf8"))
    files = []
    for item in entries:
        url = urlsplit(item["url"])
        if (url.scheme != "https" or url.hostname not in {"www.python.org", "files.pythonhosted.org"}
                or not re.fullmatch(r"[A-Za-z0-9_.+-]+", item["name"])
                or not re.fullmatch(r"[a-f0-9]{64}", item["sha256"])
                or not 0 < item["size"] < 100000000 or not url.path.endswith("/" + item["name"])):
            raise ValueError("Review the Windows lock before building")
        values = [item["name"], item["sha256"], item["url"], str(item["size"]), item["package"]]
        files.append("new string[] { " + ", ".join(map(json.dumps, values)) + " }")
    if len(entries) != 5:
        raise ValueError("Unexpected dependency graph")
    owner = SPEC["authors"][0]
    # CLR needs four integers. Preserve the full development label in InformationalVersion.
    release, _, candidate = VERSION.partition(".dev")[0].partition("rc")
    numeric = release + "." + (candidate or "0")
    lines = [
        "using System.Reflection;",
        '[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.8")]',
        '[assembly: AssemblyMetadata("ProductId", "TechABJ.ForgeCAD")]',
        '[assembly: AssemblyMetadata("ReleaseChannel", "https://github.com/Zeruik/Forge-CAD/releases")]',
        '[assembly: AssemblyTitle("Forge")]',
        '[assembly: AssemblyProduct("Forge")]',
        f'[assembly: AssemblyDescription("Forge CAD | {owner["email"]}")]',
        f'[assembly: AssemblyCompany("{owner["name"]}")]',
        f'[assembly: AssemblyCopyright("Copyright © 2026 {owner["name"]}")]',
        f'[assembly: AssemblyVersion("{numeric}")]',
        f'[assembly: AssemblyFileVersion("{numeric}")]',
        f'[assembly: AssemblyInformationalVersion("{VERSION}")]',
        "internal static class Build {",
        f'  public const string Version = "{VERSION}";',
        f'  public const string RuntimeTree = "{tree["sha256"]}";',
        f'  public const string PayloadTree = "{payload_hash}";',
        "  public static readonly string[][] Files = new string[][] {",
        ",\n".join(files),
        "  };",
        "}",
    ]
    (BUILD / "Build.cs").write_text("\n".join(lines), encoding="utf8")


def build(csc):
    metadata()
    launch = BUILD / "Forge.exe"
    compile_cs(csc, "Launcher", launch)
    payload = BUILD / "payload.zip"
    with ZipFile(payload, "w") as archive:
        zip_entry(archive, "Forge.exe", launch.read_bytes())
        for key, data in app_files():
            zip_entry(archive, "app/" + key, data)
        for file in ("LICENSE", "NOTICE", "README.md", "README.zh-CN.md", "sbom.cdx.json", "CHANGELOG.md",
                     "docs/Guide.md", "docs/Guide.zh-CN.md", "docs/Verification.md", "docs/Privacy.md", "docs/RecoveryGuard.md", "docs/Switching.md",
                     "docs/Architecture.md", "docs/Windows.md", "docs/Linux.md", "docs/Rendering.md",
                     "docs/viewport-benchmark.json", "docs/verification.json",
                     "docs/Graph.md", "docs/Features.md", "examples/relations.json",
                     "examples/plate.features.json", "examples/case.features.json", "examples/symmetric.features.json",
                     "examples/nest.features.json", "examples/tray.features.json", "examples/holder.features.json",
                     "examples/organizer.features.json", "examples/alignment.features.json", "examples/saddle.features.json",
                     "examples/clearance.features.json", "examples/clearance.top.json", "examples/clearance.side.json", "examples/bench.features.json", "examples/jaws.features.json", "examples/transfer.features.json",
                     "docs/Paired.md", "examples/tray-start.json", "examples/tray-pair.json",
                     "examples/tray-pair.features.json", "examples/mount-pair.features.json", "examples/bin-pair.features.json",
                     "docs/Routing.md", "examples/desk.routing.json", "examples/cable-box.features.json", "examples/cable-box.round.json", "examples/cable-box.vertical.json", "examples/cable-box.inclined.json", "docs/Ports.md", "examples/desk.features.json", "examples/desk.ports.json", "docs/Sketch.md", "examples/symmetric-seat.features.json", "examples/symmetric-seat.rules.json", "examples/symmetric-seat.solved.json",
                     "examples/bracket.json", "examples/enclosure.json", "examples/fixture.json"):
            source = ROOT / file
            if source.is_file():
                zip_entry(archive, file, source.read_text(encoding="utf8").encode())
        for source in sorted((ROOT / "docs/images").glob("*.png")):
            zip_entry(archive, "docs/images/" + source.name, source.read_bytes())
    table = {}
    windows_tree.add_contents(payload, table)
    metadata(windows_tree.digest(table))
    target = OUT / f"Forge-{VERSION}-Setup-x64.exe"
    compile_cs(csc, "Setup", target, payload=payload)
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--compiler-archive", type=Path,
                     help="reviewed Microsoft.Net.Compilers.Toolset 4.14.0 NuGet file for deterministic output")
    options = cli.parse_args()
    OUT.mkdir(exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    with compiler(options.compiler_archive) as csc:
        build(csc)
