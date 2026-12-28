"""Fail closed on unexpected tracked material before publishing Forge.

Checks the staged tree and reachable history. A human still needs to inspect
the captures, third-party attributions and proposed destination separately.
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import tomllib
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
AUTHOR = "TechABJ"
CONTACT = "zeruik@qq.com"
REPO = "https://github.com/Zeruik/Forge-CAD"
TOP = {".gitattributes", ".gitignore", "LICENSE", "NOTICE", "README.md", "README.zh-CN.md",
       "CHANGELOG.md", "requirements.lock", "pyproject.toml", "sbom.cdx.json"}
DIRS = {
    "docs": {".md", ".json", ".html", ".css"},
    "docs/images": {".png"},
    "examples": {".json"},
    "forge": {".py"},
    "forge/assets": {".ico", ".svg", ".png"},
    "tests": {".py"},
    "tools": {".py", ".cs"},
    "packaging": {".py"},
    "packaging/linux": {".py"},
    "packaging/windows": {".cs", ".json", ".manifest"},
    ".github/workflows": {".yml"},
}
PRIVATE = {"AGENTS.md", "PROJECT-MISSION.md", "MASTER-PLAN.md", "DECISIONS.md", "STATUS.md"}
PERSONAL = re.compile(r"(?i)\b[A-Z]:[\\/]+(?:users|work|code|projects|desktop|documents)[\\/]"
                      r"|/(?:home|Users|mnt/[a-z])/[A-Za-z0-9_.-]+/"
                      r"|[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}")
SENSITIVE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{24,}"
    r"|github_pat_[A-Za-z0-9_]{25,}|(?:sk|xox[baprs])-[A-Za-z0-9_-]{24,}"
    r"|AKIA[0-9A-Z]{16}|https?://[^/\s<>]+:[^/\s<>]+@"
    r"|(?i:bearer +[A-Za-z0-9._-]{22,}|(?:api[_-]?key|password|passwd|token)\s*[:=]\s*['\"][^'\"]{12,}['\"])"
)


def ensure(ok, reason):
    if not ok:
        raise SystemExit(f"Publication check failed / {reason}")


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, cwd=ROOT, check=True,
                          stdout=subprocess.PIPE).stdout


def scan_text(data, label):
    text = data.decode("utf-8")
    ensure("\x00" not in text, f"unexpected binary in {label}")
    for n, line in enumerate(text.splitlines(), 1):
        found = PERSONAL.findall(line)
        ensure(all(value == CONTACT for value in found), f"unreviewed address or home path in {label} line {n}")
        ensure(not SENSITIVE.search(line), f"possible credential in {label} line {n}")
        for variant in {str(ROOT), ROOT.as_posix(), str(ROOT).replace("\\", "\\\\")}:
            ensure(variant.casefold() not in line.casefold(), f"local root in {label} line {n}")
        if ROOT.name.casefold().endswith(" forge"):
            ensure(ROOT.name.split()[0].casefold() not in line.casefold(), f"obsolete label in {label} line {n}")
    return text


def scan_png(data, label):
    ensure(data.startswith(b"\x89PNG\r\n\x1a\n"), f"bad image {label}")
    offset = 8
    while offset + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, offset)
        ensure(kind in {b"IHDR", b"IDAT", b"IEND", b"pHYs", b"sRGB", b"gAMA",
                        b"cHRM", b"PLTE", b"tRNS"}, f"unreviewed image metadata in {label}")
        offset += size + 12
        if kind == b"IEND":
            ensure(offset == len(data), f"unexpected image tail {label}")
            return
    ensure(False, f"incomplete image {label}")


def inspect(name, data):
    path = PurePosixPath(name)
    ensure(re.fullmatch(r"[A-Za-z0-9_./-]+", name) and ".." not in path.parts and
           path.name not in PRIVATE, f"private or unexpected entry {name}")
    ensure(name in TOP or path.suffix in DIRS.get(str(path.parent), ()), f"entry outside allowlist {name}")
    ensure(len(data) <= 3 << 20, f"oversized blob {name}")
    if path.suffix == ".png":
        scan_png(data, name)
    elif path.suffix == ".ico":
        ensure(name == "forge/assets/forge.ico" and data[:4] == b"\x00\x00\x01\x00", "unexpected icon")
        count, = struct.unpack_from("<H", data, 4)
        ensure(1 <= count <= 12, "icon entry count")
        for idx in range(count):
            size, offset = struct.unpack_from("<II", data, 14 + 16 * idx)
            scan_png(data[offset:offset + size], name)
    else:
        raw = scan_text(data, name)
        if path.suffix == ".json":
            json.loads(raw)


def entries(raw, stage):
    rows = {}
    for element in raw.split(b"\0"):
        if not element:
            continue
        header, key = element.split(b"\t", 1)
        mode, second, third = header.split()
        ensure(mode in (b"100644", b"100755"), "symlink or non-file entry")
        ensure((third == b"0") if stage else (second == b"blob"), "unexpected file type or conflict")
        rows[key.decode()] = second if stage else third
    return rows


def audit():
    ensure(Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() == ROOT, "wrong working tree")
    for field, expected in (("name", AUTHOR), ("email", CONTACT)):
        ensure(git("config", "--local", "--get", "user." + field).decode().strip() == expected,
               "unexpected local author")
    remotes = git("remote").decode().splitlines()
    ensure(remotes in ([], ["origin"]), "unexpected remote")
    if remotes:
        for flags in ([], ["--push"]):
            values = git("remote", "get-url", "--all", *flags, "origin").decode().splitlines()
            ensure(values == [REPO + ".git"], "unexpected GitHub destination")
    index = entries(git("ls-files", "--stage", "-z"), True)
    ensure(TOP.issubset(index), "incomplete staged root")
    objects = {(key, oid) for key, oid in index.items()}
    commits = git("rev-list", "--all").splitlines()
    for rev in commits:
        sha = rev.decode()
        details = git("show", "-s", "--format=%an%x00%ae%x00%cn%x00%ce%x00%B", sha)
        name, email, author, contact, body = details.split(b"\0", 4)
        ensure([x.decode() for x in (name, email, author, contact)] == [AUTHOR, CONTACT, AUTHOR, CONTACT],
               f"unreviewed history author {sha[:10]}")
        scan_text(body, "commit " + sha[:10])
        objects.update(entries(git("ls-tree", "-rz", sha), False).items())
    ids = sorted({oid for _, oid in objects})
    stream = io.BytesIO(git("cat-file", "--batch", data=b"".join(oid + b"\n" for oid in ids)))
    contents = {}
    for oid in ids:
        ident, typ, size = stream.readline().split()
        ensure(ident == oid and typ == b"blob", "unexpected object")
        contents[oid] = stream.read(int(size))
        ensure(stream.read(1) == b"\n", "invalid batch stream")
    for name, oid in sorted(objects):
        inspect(name, contents[oid])
    staged = {name: contents[oid] for name, oid in index.items()}
    project = tomllib.loads(staged["pyproject.toml"].decode())["project"]
    version = project["version"]
    ensure(project["authors"] == [{"name": AUTHOR, "email": CONTACT}] and
           project["urls"]["Repository"] == REPO and project["name"] == "forge-cad", "project metadata")
    for file in ("forge/__init__.py", "README.md", "README.zh-CN.md", "CHANGELOG.md", "NOTICE",
                 "docs/Windows.md", "docs/Linux.md", "requirements.lock", "packaging/linux/install.py"):
        ensure(version.encode() in staged[file], "version mismatch " + file)
    ensure(json.loads(staged["sbom.cdx.json"])["metadata"]["component"]["version"] == version, "SBOM version")
    ensure(not git("diff", "--name-only"), "unstaged tracked edits")
    ensure(not git("ls-files", "--others", "--exclude-standard"), "review remaining untracked files")
    print(f"Verified Forge {version} / {len(staged)} index entries, {len(ids)} blobs, {len(commits)} commits")
    print("README SHA-256", hashlib.sha256(staged["README.md"]).hexdigest())
    return staged


if __name__ == "__main__":
    audit()
