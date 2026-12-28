"""Review the immutable Windows runtime file table before changing its tree digest."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "packaging" / "windows"
TREE = SOURCE / "tree.lock.json"


def digest(files):
    data = "".join(f"{files[key]}\t{key}\n" for key in sorted(files))
    return hashlib.sha256(data.encode("utf8")).hexdigest()


def add_contents(source, files, prefix=""):
    with ZipFile(source) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            key = prefix + entry.filename
            if (not key.isascii() or "\\" in key or ":" in key or any(ord(c) < 32 for c in key)
                    or any(s in ("", ".", "..") or s.endswith((" ", ".")) for s in key.split("/"))
                    or key in files):
                raise ValueError(f"Unexpected archive path in {source.name}")
            with archive.open(entry) as stream:
                files[key] = hashlib.file_digest(stream, "sha256").hexdigest()


def calculate(cache):
    files = {}
    for item in json.loads((SOURCE / "runtime.lock.json").read_text(encoding="utf8")):
        path = cache / item["name"]
        if path.name != item["name"] or path.stat().st_size != item["size"]:
            raise ValueError("Runtime input mismatch")
        with path.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != item["sha256"]:
                raise ValueError("Runtime hash mismatch")
        prefix = "runtime/" if item["package"] == "CPython" else "packages/"
        add_contents(path, files, prefix)
    if len({s.lower() for s in files}) != len(files):
        raise ValueError("Windows path collision")
    boot = b"python314.zip\r\n.\r\n..\\app\r\n..\\packages\r\n"
    files["runtime/python314._pth"] = hashlib.sha256(boot).hexdigest()
    return {"format": 1, "count": len(files), "sha256": digest(files)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("--write", action="store_true", help="replace the reviewed file table digest")
    args = parser.parse_args()
    result = calculate(args.cache)
    print(result)
    if args.write:
        TREE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n")
    elif json.loads(TREE.read_text(encoding="utf8")) != result:
        raise SystemExit("The file table differs from the reviewed runtime")
