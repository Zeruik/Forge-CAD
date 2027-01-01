#!/usr/bin/env python3
"""Forge 0.2.0.dev18+f1912.2 offline Linux installer and per-prefix maintenance tool.

Original implementation by TechABJ. This module handles the five specific
wheel layouts in the release, without invoking pip, build backends or hooks.
"""

from __future__ import annotations

import argparse
import base64
from contextlib import ExitStack, contextmanager
import csv
import errno
from email.parser import BytesParser
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

VERSION = "0.2.0.dev18+f1912.2"
APP = f"forge_cad-{VERSION}-py3-none-any.whl"
MANIFEST = ".forge-install.json"
HERE = Path(__file__).resolve()
TAGS = {
    "cadquery-ocp-proxy": "py3-none-any",
    "cadquery-ocp-novtk": "cp312-cp312-manylinux_2_28_x86_64",
    "shiboken6": "cp310-abi3-manylinux_2_34_x86_64",
    "pyside6-essentials": "cp310-abi3-manylinux_2_34_x86_64",
}
BOOT = b"""from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "packages"))
from forge.__main__ import main

raise SystemExit(main())
"""


class InstallError(ValueError):
    """An actionable installation or integrity error."""


def require(ok, message):
    if not ok:
        raise InstallError(message)


def host():
    require(sys.platform == "linux" and sys.implementation.name == "cpython"
            and sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32
            and os.uname().machine == "x86_64", "Use Linux x86-64 with CPython 3.12.")
    name = os.confstr("CS_GNU_LIBC_VERSION") or ""
    match = re.fullmatch(r"glibc (\d+)\.(\d+)", name)
    require(match and tuple(map(int, match.groups())) >= (2, 34), "glibc 2.34+ is required.")


def sha(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def reading(path, directory=None):
    # Never follow a replaced file or block on a named pipe.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory), "rb") as src:
        info = os.fstat(src.fileno())
        require(stat.S_ISREG(info.st_mode), f"Expected a regular file at {path.name}.")
        yield src, info


def read_small(path, limit=4 << 20):
    with reading(path) as (src, info):
        require(info.st_size <= limit, f"{path.name} is too large.")
        return src.read(limit + 1)


def fingerprint(src, info):
    return [hashlib.file_digest(src, "sha256").hexdigest(), stat.S_IMODE(info.st_mode)]


def create(path, data, executable=False, make_parent=True):
    """Create exclusively, then hash the bytes read back from the filesystem."""
    if make_parent:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags, 0o700 if executable else 0o600), "w+b") as dst:
        original = os.fstat(dst.fileno())
        try:
            if isinstance(data, bytes):
                dst.write(data)
            else:
                shutil.copyfileobj(data, dst, 1 << 20)
            dst.seek(0)
            record = fingerprint(dst, original)
            if isinstance(data, bytes):
                require(record[0] == sha(data), f"Write verification failed for {path.name}.")
            return record
        except BaseException:
            if os.path.samestat(original, path.lstat()):
                path.unlink()
            raise


def clean_member(name):
    return (isinstance(name, str) and "\\" not in name and "\x00" not in name
            and all(p not in ("", ".", "..") for p in name.split("/")))


def release():
    # SHA256SUMS detects corruption within a bundle. The independently obtained
    # tarball digest is the trust anchor. Never take a path from this list.
    folder = HERE.parent
    sums = {}
    for line in read_small(folder / "SHA256SUMS").decode().splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line)
        require(match, "Malformed SHA256SUMS.")
        name = match[2].removeprefix("./")
        require(name not in sums and clean_member(name), "Ambiguous SHA256SUMS entry.")
        sums[name] = match[1].lower()
    lock = read_small(folder / "requirements.lock")
    require(sums.get("install.py") == sha(read_small(HERE))
            and sums.get("requirements.lock") == sha(lock) and APP in sums,
            "Installer, lock or Forge wheel does not match the release manifest.")
    return lock, sums[APP]


def dependencies(lock):
    """Accept exact pins and hashes only. No URLs, includes or pip options."""
    pins = {}
    for line in re.sub(r"\\\r?\n", " ", lock.decode()).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([\w-]+)==([0-9.]+)((?:\s+--hash=sha256:[0-9a-f]{64})+)", line)
        require(match, "Unexpected directive or missing hash in requirements.lock.")
        key = match[1].lower().replace("_", "-")
        require(key in TAGS and key not in pins, "Unexpected or duplicate dependency.")
        pins[key] = (match[2], set(re.findall(r"sha256:([0-9a-f]{64})", match[3])))
    require(pins.keys() == TAGS.keys(), "Incomplete dependency lock.")
    return pins


def inspect_wheel(archive, name):
    package, version, tag = name.removesuffix(".whl").split("-", 2)
    info = f"{package}-{version}.dist-info"
    listing = f"{info}/RECORD"
    files = set()
    size = 0
    require(len(archive.infolist()) <= 12_000, "Excessive wheel entry count.")
    for entry in archive.infolist():
        key = entry.filename
        kind = stat.S_IFMT(entry.external_attr >> 16)
        require(clean_member(key.removesuffix("/")) and entry.orig_filename == key
                and not key.endswith(".pth") and not key.partition("/")[0].endswith(".data"),
                "Unsupported wheel path.")
        if entry.is_dir():
            require(kind in (0, stat.S_IFDIR), "Invalid wheel directory.")
            continue
        require(kind in (0, stat.S_IFREG) and key not in files,
                "Special or duplicate wheel entry.")
        files.add(key)
        size += entry.file_size
    require(size <= 1 << 30, "Excessive wheel size.")
    for key in (listing, f"{info}/METADATA", f"{info}/WHEEL"):
        require(key in files and archive.getinfo(key).file_size <= 4 << 20,
                f"Missing or oversized metadata in {name}.")
    meta = BytesParser().parsebytes(archive.read(f"{info}/METADATA"), headersonly=True)
    wheel = BytesParser().parsebytes(archive.read(f"{info}/WHEEL"), headersonly=True)
    require(meta.get("Name", "").lower().replace("-", "_") == package
            and meta.get("Version") == version and wheel.get("Wheel-Version") == "1.0"
            and wheel.get_all("Tag") == [tag], f"Unexpected package, version or ABI in {name}.")
    rows = {}
    for row in csv.reader(io.StringIO(archive.read(listing).decode())):
        require(len(row) == 3 and row[0] not in rows, "Malformed wheel RECORD.")
        member, digest, length = row
        if member == listing:
            require(not digest and not length, "Unexpected self-hash in RECORD.")
        else:
            require(member in files and re.fullmatch(r"sha256=[a-zA-Z0-9_-]{43}", digest)
                    and str(archive.getinfo(member).file_size) == length, "Invalid wheel RECORD.")
        rows[member] = digest
    require(files == rows.keys(), "Wheel contents do not match RECORD.")
    return rows, size


@contextmanager
def payload(wheelhouse):
    lock, app_digest = release()
    wheels = [(HERE.parent / APP, {app_digest})]
    for key, (version, hashes) in dependencies(lock).items():
        filename = f"{key.replace('-', '_')}-{version}-{TAGS[key]}.whl"
        wheels.append((wheelhouse / filename, hashes))
    missing = [path.name for path, _ in wheels[1:] if not path.exists()]
    require(not missing, "Missing offline wheels · 缺少离线依赖 " + ", ".join(missing)
            + ". Fill --wheelhouse and retry. 请补齐后重试。")
    with ExitStack() as stack:
        archives, seen, total = [], set(), 0
        for path, hashes in wheels:
            src, info = stack.enter_context(reading(path))
            require(info.st_size <= 512 << 20, f"Unexpected wheel size for {path.name}.")
            digest = hashlib.file_digest(src, "sha256").hexdigest()
            require(digest in hashes, f"SHA-256 mismatch for {path.name}.")
            src.seek(0)
            archive = stack.enter_context(ZipFile(src))
            rows, size = inspect_wheel(archive, path.name)
            require(not seen.intersection(rows), "Package paths overlap.")
            seen.update(rows)
            total += size
            archives.append((archive, rows))
        require({"forge/__init__.py", "forge/__main__.py", "forge/assets/mark-256.png"} <= seen,
                "Incomplete Forge wheel.")
        yield archives, total


def copy_packages(stage, archives):
    records, folders = {}, set()
    for archive, members in archives:
        for name, expected in members.items():
            key = "packages/" + name
            with archive.open(name) as src:
                mode = archive.getinfo(name).external_attr >> 16
                path = stage / key
                record = create(path, src, bool(mode & 0o111), path.parent not in folders)
                folders.add(path.parent)
            if expected:
                actual = base64.urlsafe_b64encode(bytes.fromhex(record[0])).decode().rstrip("=")
                require(expected == "sha256=" + actual, "Installed bytes do not match RECORD.")
            records[key] = record
    return records


def xdg(key, fallback):
    value = Path(os.environ.get(key, ""))
    if not value.is_absolute():
        home = Path(os.environ.get("HOME", ""))
        require(home.is_absolute(), "Set HOME to an absolute path.")
        value = home / fallback
    return value.resolve()


class Layout:
    """Keep local ownership records independent of the installed program."""

    def __init__(self, prefix):
        data = xdg("XDG_DATA_HOME", ".local/share")
        config = xdg("XDG_CONFIG_HOME", ".config")
        state = xdg("XDG_STATE_HOME", ".local/state")
        target = prefix or data / "forge-cad" / "versions" / VERSION
        require(not target.is_symlink(), "The target must not be a symlink.")
        self.root = target.resolve()
        require(self.root.name and not re.search(r"[\x00-\x1f\x7f]", str(self.root)),
                "Use a dedicated, non-root directory without control characters.")
        identity = sha(os.fsencode(self.root))[:20]
        self.key = f"forge-cad-{VERSION}-{identity}"
        self.anchor = state / "forge-cad" / "installations" / f"{self.key}.sha256"
        self.shortcuts = {
            "menu": data / "applications" / f"{self.key}.desktop",
            "autostart": config / "autostart" / f"{self.key}.desktop",
        }
        self.launcher = self.root / "bin" / "forge-cad"

    def desktop(self):
        # XDG desktop entry string escapes are decoded before Exec quoting.
        require(not any(c in str(self.root) for c in "%="),
                "Desktop entries require a path without '%' or '='. Omit desktop options.")
        command = re.sub(r'(["$\\\x60])', r'\\\1', str(self.launcher)).replace("\\", "\\\\")
        icon = str(self.root / "packages/forge/assets/mark-256.png").replace("\\", "\\\\")
        return (
            "[Desktop Entry]\nType=Application\n"
            f"Name=Forge {VERSION}\nGenericName=Parametric CAD\n"
            "GenericName[zh_CN]=参数化机械设计\n"
            f'Exec="{command}" gui\nIcon={icon}\n'
            "Terminal=false\nCategories=Science;Engineering;\n"
        ).encode()

    def validate_external(self, path):
        require(path.parent.resolve() == path.parent and not path.is_relative_to(self.root),
                "Installation, registration and desktop directories must be distinct and direct.")


def present(path):
    return path.exists() or path.is_symlink()


def install(layout, wheelhouse, options):
    root = layout.root
    require(not present(root), "Target exists. Choose a fresh --prefix for a parallel install.")
    for path in [layout.anchor, *(layout.shortcuts[k] for k in options)]:
        layout.validate_external(path)
        require(not present(path), f"Registration already exists for {path.name}.")
    entry = layout.desktop() if options else None
    with payload(wheelhouse) as (archives, size):
        root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(shutil.disk_usage(root.parent).free >= size + (32 << 20),
                "Insufficient free space at the selected destination.")
        with tempfile.TemporaryDirectory(prefix=".forge-stage-", dir=root.parent) as stage_dir:
            stage = Path(stage_dir)
            files = copy_packages(stage, archives)
            runner = shlex.join([str(Path(sys.executable).resolve()), "-I", "-B", "-S",
                                 str(root / "run.py")])
            launcher = f'#!/bin/sh\nexec {runner} "$@"\n'.encode()
            files["bin/forge-cad"] = create(stage / "bin/forge-cad", launcher, executable=True)
            require(os.access(stage / "bin/forge-cad", os.X_OK),
                    "Choose a filesystem that permits launching the program.")
            files["run.py"] = create(stage / "run.py", BOOT)
            files["manage.py"] = create(stage / "manage.py", read_small(HERE))

            # Publish into an exclusively reserved, previously absent prefix.
            # XDG entries may live on other filesystems, so compensate on failure.
            created, shortcuts = {}, {}
            reserved = False
            try:
                for key in options:
                    path = layout.shortcuts[key]
                    record = create(path, entry)
                    created[path] = record
                    shortcuts[key] = [sha(os.fsencode(path)), record]
                metadata = json.dumps({
                    "schema": 1, "version": VERSION, "id": layout.key,
                    "files": files, "shortcuts": shortcuts,
                }, sort_keys=True, separators=(",", ":")).encode()
                manifest_hash, _ = create(stage / MANIFEST, metadata)
                created[layout.anchor] = create(layout.anchor, (manifest_hash + "\n").encode())
                root.mkdir(mode=0o700)
                reserved = True
                stage.rename(root)
            except BaseException:
                if stage.exists():
                    if reserved:
                        remove_empty(root)
                    for path, record in created.items():
                        check_file(path, record, remove=True)
                raise
    print(f"Installed Forge {VERSION}\nLaunch with {shlex.quote(str(layout.launcher))}")
    print("Verify with " + shlex.join([sys.executable, "-I", "-B", str(root / "manage.py"), "verify"]))


def load_manifest(layout):
    root = layout.root
    require(root.is_dir() and not root.is_symlink(), "Installation directory not found.")
    require(not layout.anchor.is_symlink() and layout.anchor.is_file(),
            "Registration missing. Check the prefix, user and original XDG_STATE_HOME.")
    layout.validate_external(layout.anchor)
    data = read_small(root / MANIFEST)
    require(read_small(layout.anchor, 128) == (sha(data) + "\n").encode(),
            "Registration and installation manifest disagree. No files will be removed.")
    manifest = json.loads(data)
    require(manifest["schema"] == 1 and manifest["version"] == VERSION
            and manifest["id"] == layout.key
            and manifest["files"]["manage.py"][0] == sha(read_small(HERE)),
            "Use the original installer or this installation's manage.py.")
    files = manifest["files"]
    for key in files:
        require(clean_member(key) and (key.startswith("packages/")
                or key in ("manage.py", "run.py", "bin/forge-cad")), "Unsafe installation record.")
    extras = {}
    for key, (identity, record) in manifest["shortcuts"].items():
        path = layout.shortcuts[key]
        layout.validate_external(path)
        require(sha(os.fsencode(path)) == identity,
                "Use the original XDG_DATA_HOME and XDG_CONFIG_HOME.")
        extras[path] = record
    return files, extras


def check_file(path, record, remove, directory=None):
    try:
        with reading(path, directory) as (src, before):
            if fingerprint(src, before) != record:
                return "changed"
        if remove:
            now = os.stat(path, dir_fd=directory, follow_symlinks=False)
            if not os.path.samestat(before, now):
                return "changed"
            os.unlink(path, dir_fd=directory)
        return "ok"
    except FileNotFoundError:
        return "missing"
    except (InstallError, IsADirectoryError):
        return "changed"
    except OSError as exc:
        if exc.errno in {errno.ELOOP, errno.ENXIO}:
            return "changed"
        raise


def inspect_tree(root, files, remove):
    # Walk only registered subdirectories, relative to open directory handles.
    # Neither a replaced leaf nor a replaced parent may redirect deletion.
    groups = {}
    for name, info in files.items():
        path = Path(name)
        for parent in path.parents:
            groups.setdefault(parent, {})
        groups[path.parent][path.name] = info
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    with ExitStack() as scope:
        base = os.open(root, flags)
        scope.callback(os.close, base)
        for folder in sorted(groups, key=lambda p: len(p.parts), reverse=True):
            records = groups[folder]
            with ExitStack() as handles:
                current = base
                try:
                    for part in folder.parts:
                        parent = current
                        current = os.open(part, flags, dir_fd=parent)
                        handles.callback(os.close, current)
                except OSError as exc:
                    if exc.errno not in {errno.ENOENT, errno.ENOTDIR, errno.ELOOP}:
                        raise
                    state = "missing" if exc.errno == errno.ENOENT else "changed"
                    yield from (state for _ in records)
                    continue
                for name, record in records.items():
                    yield check_file(Path(name), record, remove, current)
                if remove and folder.parts:
                    try:
                        os.rmdir(folder.name, dir_fd=parent)
                    except OSError:
                        pass  # Preserve nonempty directories and all unmanaged data.


def remove_empty(path):
    try:
        if path.resolve() == path and not path.is_symlink():
            path.rmdir()
    except OSError:
        # Nonempty directories, including unmanaged user files, must survive.
        pass


def maintain(layout, remove):
    root = layout.root
    files, shortcuts = load_manifest(layout)
    # Keep the management tool available for retry after a transient error.
    files["manage.py"] = files.pop("manage.py")
    results = [check_file(path, item, remove) for path, item in shortcuts.items()]
    results.extend(inspect_tree(root, files, remove))
    changed, missing = results.count("changed"), results.count("missing")
    if not remove:
        require(not (changed or missing),
                f"Verification failed. {changed} changed, {missing} missing.")
        print(f"Verified {len(results)} registered files for Forge {VERSION}.")
        return
    (root / MANIFEST).unlink()
    layout.anchor.unlink()
    remove_empty(root)
    print(f"Unregistered Forge {VERSION}. Kept {changed} changed files and all unregistered data.")
    if present(root):
        print("Some files remain in the installation directory. Review them before reusing it.")


def parser():
    cli = argparse.ArgumentParser(
        description=f"Forge {VERSION} by TechABJ | Offline Linux user installation. No sudo.",
        epilog=("Verify the release archive first. Keep its requirements.lock and SHA256SUMS "
                "beside install.py and the original Forge wheel. Read docs/Linux.md for "
                "wheelhouse preparation. Verify and uninstall need only the installed manage.py "
                "or this same installer, with the original XDG paths."),
    )
    commands = cli.add_subparsers(dest="command", required=True)
    descriptions = {
        "check": "Check release and wheel hashes without installing.",
        "install": "Install to a new directory. No menu or autostart by default.",
        "verify": "Re-read registered files and report missing or changed entries.",
        "uninstall": "Unregister this copy and remove only unchanged managed files.",
    }
    for name, help_text in descriptions.items():
        cmd = commands.add_parser(name, help=help_text, description=help_text)
        if name in {"install", "check"}:
            cmd.add_argument("--wheelhouse", type=Path, default=HERE.parent / "wheelhouse",
                             help="Directory of four pinned Linux wheels (default ./wheelhouse beside installer).")
        if name != "check":
            cmd.add_argument("--prefix", type=Path,
                             help=(f"Exact installation directory (default $XDG_DATA_HOME/forge-cad/versions/{VERSION}, "
                                   "or the containing directory of manage.py)."))
        if name == "install":
            cmd.add_argument("--menu", action="store_true", help="Add a user application menu entry.")
            cmd.add_argument("--autostart", action="store_true",
                             help="Start Forge when this user signs in to an XDG desktop.")
    return cli


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command in ("install", "check"):
            host()
        require(sys.platform == "linux", "Use this package on Linux.")
        if args.command == "check":
            with payload(args.wheelhouse) as (archives, size):
                print(f"Verified {len(archives)} wheel archives. Raw payload size {size} bytes.")
        else:
            target = args.prefix or (HERE.parent if HERE.name == "manage.py" else None)
            layout = Layout(target)
            if args.command == "install":
                options = [key for key in layout.shortcuts if getattr(args, key)]
                install(layout, args.wheelhouse, options)
            else:
                maintain(layout, remove=args.command == "uninstall")
        return 0
    except KeyboardInterrupt:
        print("Cancelled.", file=sys.stderr)
        return 130
    except InstallError as problem:
        print(f"Forge: {problem}", file=sys.stderr)
    except OSError as problem:
        item = Path(problem.filename).name if problem.filename else "filesystem"
        print(f"Forge: {item} ({problem.strerror}). Check access and free space.", file=sys.stderr)
    except (ValueError, KeyError, IndexError, TypeError, BadZipFile, csv.Error, RuntimeError):
        print("Forge: malformed archive, metadata or installation record.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main())
