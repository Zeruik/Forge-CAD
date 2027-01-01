"""Synchronize explicit Linux identity fields from pyproject and reject stale builds."""
import ast
import json
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[1]
NUMBER = r"\d+\.\d+\.\d+(?:(?:rc|\.dev)\d+)?(?:\+[a-z0-9.]+)?"


def check(root=ROOT, *, sync=False):
    spec = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]
    version = spec["version"]
    if not re.fullmatch(NUMBER, version):
        raise ValueError("Unsupported Forge version")
    fields = {
        "forge/__init__.py": ['__version__ = "'],
        "packaging/linux/install.py": ['"""Forge ', 'VERSION = "'],
        "NOTICE": ["Forge "],
        "requirements.lock": ["# Forge "],
    }
    updates = {}
    for name, prefixes in fields.items():
        path = root / name
        original = text = path.read_text("utf-8")
        for prefix in prefixes:
            pattern = "^" + re.escape(prefix) + NUMBER + '(?=[" \\n])'
            text, count = re.subn(pattern, prefix + version, text, flags=re.M)
            if count != 1:
                raise ValueError(f"Missing or repeated version in {name}")
        if name.endswith(".py"):
            key = "VERSION" if name.endswith("install.py") else "__version__"
            tree = ast.parse(text)
            writes = [n for n in ast.walk(tree) if isinstance(n, ast.Name)
                      and n.id == key and isinstance(n.ctx, ast.Store)]
            if len(writes) != 1:
                raise ValueError(f"Ambiguous version in {name}")
        if original != text:
            updates[path] = text
    path = root / "sbom.cdx.json"
    bom = json.loads(path.read_text("utf-8"))
    component = bom["metadata"]["component"]
    if component["name"] != "Forge":
        raise ValueError("Unexpected SBOM product")
    if component["version"] != version:
        component["version"] = version
        updates[path] = json.dumps(bom, indent=2, ensure_ascii=False) + "\n"
    if updates and not sync:
        raise ValueError("Version mismatch: " + ", ".join(p.name for p in updates))
    for path, text in updates.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    return version


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--sync", action="store_true")
    print(check(sync=parser.parse_args().sync))
