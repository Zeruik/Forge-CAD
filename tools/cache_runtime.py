"""Prepare the five official archives for an offline Windows Forge installation.

The script has no installation or execution step. It accepts the reviewed lock
from a local Forge source tree and only contacts the two upstream HTTPS hosts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from http.client import IncompleteRead
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "packaging" / "windows" / "runtime.lock.json"
MB = 1024 * 1024


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def checked(item):
    name, size, digest = item["name"], item["size"], item["sha256"]
    url = urlsplit(item["url"])
    if (not re.fullmatch(r"[a-zA-Z0-9_.+-]+\.(whl|zip)", name)
            or not re.fullmatch("[a-f0-9]{64}", digest)
            or type(size) is not int or not 0 < size < 100 * MB
            or url.netloc not in {"www.python.org", "files.pythonhosted.org"}
            or url.scheme != "https" or url.query or url.fragment or not url.path.endswith("/" + name)):
        raise ValueError("Unrecognized lock entry")
    return name, size, digest


def matches(path, size, digest):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == digest


def cache(directory, item, verify=False):
    name, size, digest = checked(item)
    target = directory / name
    if matches(target, size, digest):
        print("Verified", name)
        return
    if target.exists() or target.is_symlink():
        raise ValueError("Move the mismatched file aside first: " + name)
    if verify:
        raise ValueError("Missing " + name)
    opener = build_opener(Direct)
    with tempfile.TemporaryDirectory(dir=directory, prefix=".download-") as scratch:
        tmp = Path(scratch) / "archive"
        with tmp.open("xb") as sink:
            for attempt in range(4):
                offset = sink.tell()
                if offset == size:
                    break
                headers = {"Accept-Encoding": "identity"}
                if offset:
                    headers["Range"] = f"bytes={offset}-"
                try:
                    with opener.open(Request(item["url"], headers=headers), timeout=90) as stream:
                        if stream.status == 200:
                            sink.seek(0)
                            sink.truncate()
                        elif (not offset or stream.status != 206 or
                              stream.headers.get("Content-Range") != f"bytes {offset}-{size-1}/{size}"):
                            raise ValueError("Unexpected upstream response")
                        while part := stream.read(128 * 1024):
                            if sink.tell() + len(part) > size:
                                raise ValueError("Archive larger than lock")
                            sink.write(part)
                except (OSError, IncompleteRead):
                    if attempt == 3:
                        raise
            sink.flush()
            os.fsync(sink.fileno())
        if not matches(tmp, size, digest):
            raise ValueError("Archive verification failed for " + name)
        if os.name == "nt":
            tmp.rename(target)
        else:
            os.link(tmp, target)
    print("Cached", name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("directory", type=Path, help="packages directory beside the Windows installer")
    cli.add_argument("--verify", action="store_true", help="check the cache without network access")
    args = cli.parse_args()
    items = json.loads(LOCK.read_text(encoding="utf8"))
    if len(items) != 5 or len({checked(item)[0] for item in items}) != 5:
        cli.error("Unexpected dependency set")
    if not args.verify:
        args.directory.mkdir(parents=True, exist_ok=True)
    failures = []
    for item in items:
        try:
            cache(args.directory, item, args.verify)
        except (OSError, IncompleteRead, ValueError) as error:
            message = str(error) if isinstance(error, ValueError) else type(error).__name__
            failures.append(f"{item['name']} · {message}")
            if not args.verify:
                break
    if failures:
        hint = ("Offline check. Supply all missing or damaged files. 离线检查，请补齐缺失或损坏的文件。"
                if args.verify else
                "Retry with the same folder to reuse verified files. 重试时指定同一目录可复用已校验文件。")
        cli.exit(1, "\n".join(failures + [hint]) + "\n")
