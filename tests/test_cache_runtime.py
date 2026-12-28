"""Exercise the Windows cache helper without contacting an upstream."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from tools import cache_runtime as cache


class CacheTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.item = dict(name="test.zip", size=6, sha256=sha256(b"abcdef").hexdigest(),
                         url="https://www.python.org/test.zip")
        self.target = self.root / "test.zip"

    def reply(self, data, span=None):
        response = BytesIO(data)
        response.status = 206 if span else 200
        response.headers = {"Content-Range": span}
        return response

    @mock.patch.object(cache, "build_opener")
    def test_resume_and_server_restart(self, build):
        for second in (self.reply(b"def", "bytes 3-5/6"), self.reply(b"abcdef")):
            request = build.return_value.open
            request.side_effect = [self.reply(b"abc"), second]
            cache.cache(self.root, self.item)
            self.assertEqual(request.call_args.args[0].get_header("Range"), "bytes=3-")
            self.assertEqual(self.target.read_bytes(), b"abcdef")
            self.target.unlink()

    @mock.patch.object(cache, "build_opener")
    def test_reject_inconsistent_range_and_corrupt_download(self, build):
        for second in (self.reply(b"def", "bytes 3-5/7"), self.reply(b"xyz", "bytes 3-5/6")):
            build.return_value.open.side_effect = [self.reply(b"abc"), second]
            with self.assertRaises(ValueError):
                cache.cache(self.root, self.item)
            self.assertFalse(list(self.root.iterdir()))

    @mock.patch.object(cache, "build_opener")
    def test_verify_missing_reuse_and_protect_existing(self, build):
        with self.assertRaises(ValueError):
            cache.cache(self.root, self.item, verify=True)
        self.target.write_bytes(b"abcdef")
        cache.cache(self.root, self.item)
        self.target.write_bytes(b"abcdeg")
        with self.assertRaises(ValueError):
            cache.cache(self.root, self.item)
        self.assertEqual(self.target.read_bytes(), b"abcdeg")
        build.assert_not_called()
