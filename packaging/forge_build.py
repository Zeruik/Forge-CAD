"""First-party, dependency-free PEP 517 wheel builder for this pure-Python package."""

from __future__ import annotations

from base64 import urlsafe_b64encode
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SPEC = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
VERSION = SPEC["version"]
SLUG = SPEC["name"].replace("-", "_")
STEM = f"{SLUG}-{VERSION}"
INFO = STEM + ".dist-info"


def app_files():
    package = ROOT / "forge"
    sources = sorted(package.glob("*.py"))
    images = sorted(p for p in (package / "assets").iterdir() if p.suffix in {".svg", ".ico", ".png"})
    for path in sources + images:
        if path.is_symlink():
            raise ValueError("Package symlinks are not supported")
        data = path.read_bytes()
        if path.suffix in {".py", ".svg"}:
            data = data.replace(b"\r\n", b"\n")
        yield path.relative_to(ROOT).as_posix(), data


def zip_entry(archive, name, content):
    info = ZipInfo(name)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    name = STEM + "-py3-none-any.whl"
    path = Path(wheel_directory) / name
    owner = SPEC["authors"][0]
    metadata = [
        "Metadata-Version: 2.4",
        f"Name: {SPEC['name']}",
        f"Version: {VERSION}",
        f"Summary: {SPEC['description']}",
        f"Author-email: {owner['name']} <{owner['email']}>",
        f"Requires-Python: {SPEC['requires-python']}",
        f"Project-URL: Repository, {SPEC['urls']['Repository']}",
        "License-File: LICENSE",
        "License-File: NOTICE",
        *("Requires-Dist: " + dep for dep in SPEC["dependencies"]),
        "", "",
    ]
    lines = StringIO()
    listing = csv.writer(lines, lineterminator="\n")
    with ZipFile(path, "w") as archive:
        def add(key, data):
            zip_entry(archive, key, data)
            digest = urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
            listing.writerow([key, "sha256=" + digest, len(data)])

        for key, data in app_files():
            add(key, data)
        add(INFO + "/METADATA", "\n".join(metadata).encode())
        add(INFO + "/WHEEL", b"Wheel-Version: 1.0\nGenerator: forge_build\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        scripts = "\n".join(f"{k} = {v}" for k, v in SPEC["scripts"].items())
        add(INFO + "/entry_points.txt", ("[console_scripts]\n" + scripts + "\n").encode())
        for filename in ("LICENSE", "NOTICE"):
            add(INFO + "/licenses/" + filename, (ROOT / filename).read_text(encoding="utf8").encode())
        listing.writerow([INFO + "/RECORD", "", ""])
        zip_entry(archive, INFO + "/RECORD", lines.getvalue().encode())
    return name


if __name__ == "__main__":
    target = ROOT / "dist"
    target.mkdir(exist_ok=True)
    print(build_wheel(target))
