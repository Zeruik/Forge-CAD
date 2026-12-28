"""Produce the package-level inventory from the reviewed, locally cached archives."""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging"))
from forge_build import VERSION

LICENSES = {
    "cadquery-ocp-novtk": "Apache-2.0 AND (LGPL-2.1-only WITH OCCT-exception-1.0)",
    "cadquery-ocp-proxy": "Apache-2.0",
    "shiboken6": "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only",
    "pyside6-essentials": "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only",
    "cpython": "PSF-2.0",
}


def manifest(cache: Path):
    expected = set(re.findall(r"sha256:([0-9a-f]{64})", (ROOT / "requirements.lock").read_text()))
    windows = json.loads((ROOT / "packaging/windows/runtime.lock.json").read_text())
    expected.update(r["sha256"] for r in windows)
    seen = set()
    links = defaultdict(set)
    items = {}
    for file in sorted(cache.iterdir()):
        if not file.name.lower().startswith(("cadquery_ocp_", "shiboken6-", "pyside6_essentials-", "python-")):
            continue
        if file.suffix not in (".whl", ".zip"):
            continue
        with file.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest not in expected:
            continue
        seen.add(digest)
        name, version, _ = file.name.split("-", 2)
        name = name.lower().replace("_", "-")
        if name == "python":
            name = "cpython"
        item = items.setdefault(name, {
            "type": "library", "bom-ref": name, "name": name, "version": version,
            "licenses": [{"expression": LICENSES[name]}],
            "externalReferences": [],
        })
        assert item["version"] == version
        if name == "cpython":
            link = next(e["url"] for e in windows if e["sha256"] == digest)
            item["scope"] = "optional"
            item["description"] = "Embedded runtime for the Windows setup package"
        else:
            link = f"https://pypi.org/project/{name}/{version}/#files"
            item["purl"] = f"pkg:pypi/{name}@{version}"
        item["externalReferences"].append({
            "type": "distribution", "url": link, "comment": file.name,
            "hashes": [{"alg": "SHA-256", "content": digest}],
        })
        if name == "cadquery-ocp-novtk":
            platform = "linux" if "manylinux" in file.name else "windows"
            with ZipFile(file) as z:
                text = z.read("cadquery_ocp_novtk/THIRD-PARTY-NOTICES.txt").decode().replace("\r", "")
            for block in text.split("\n\n"):
                match = re.search(r"(?m)^  License: (.+)$", block)
                if not match:
                    continue
                title = block.splitlines()[0]
                lib, _, number = title.rpartition(" ")
                if not lib:
                    lib, number = title, ""
                key = platform + "-" + lib.replace(" ", "-").lower()
                record = {
                    "type": "library", "bom-ref": key, "name": lib, "version": number,
                    "licenses": [{"license": {"name": match[1]}}],
                    "properties": [{"name": "forge:platform", "value": platform}],
                }
                if not number:
                    record.pop("version")
                if key in items:
                    assert record == items[key], "Native records differ across wheels"
                items[key] = record
                links[name].add(key)
    if expected != seen:
        raise ValueError("Cache does not cover the complete reviewed lock")
    links["forge-cad"].update(("pyside6-essentials", "cadquery-ocp-novtk", "cpython"))
    links["pyside6-essentials"].add("shiboken6")
    links["cadquery-ocp-novtk"].add("cadquery-ocp-proxy")
    if len(links["cadquery-ocp-novtk"]) < 30:
        raise ValueError("Review the native notice layout")
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {"component": {
            "type": "application", "bom-ref": "forge-cad", "name": "Forge", "version": VERSION,
            "authors": [{"name": "TechABJ", "email": "zeruik@qq.com"}],
            "licenses": [{"license": {"name": "Forge public preview, see LICENSE"}}],
        }},
        "components": [items[key] for key in sorted(items)],
        "dependencies": [{"ref": lib, "dependsOn": sorted(links[lib])} for lib in sorted(["forge-cad", *items])],
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("cache", type=Path)
    data = manifest(cli.parse_args().cache)
    print(len(data["components"]), "component records")
    (ROOT / "sbom.cdx.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf8", newline="\n")
