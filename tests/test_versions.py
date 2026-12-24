import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.versions import atomic_write, merge


def release(version, build, digest):
    return dict(bundleIdentifier="org.example.a", version=version, build=build,
                sha256=digest, downloadURL="https://example.invalid/" + digest,
                prerelease=False, status="available")


class VersionTests(unittest.TestCase):
    def test_order_backfill_and_duplicate(self):
        rows, app = [], {}
        for v, b in (("1.2","1"),("1.3","1"),("1.1","1"),("1.3","2")):
            item = release(v,b,v+b)
            app, rows, _ = merge(app, rows, item)
        self.assertEqual([(r["version"],r["build"]) for r in rows],
                         [("1.3","2"),("1.3","1"),("1.2","1"),("1.1","1")])
        self.assertEqual(merge(app, rows, item), (app,rows,"duplicate"))

    def test_conflict_identity_and_review(self):
        item = release("1","1","a")
        app, rows, _ = merge({}, [], item)
        with self.assertRaisesRegex(ValueError,"Bundle ID"):
            merge(app, rows, dict(item,bundleIdentifier="other"))
        _, changed, result = merge(app, rows, dict(item,sha256="b"))
        self.assertEqual((result,[r["status"] for r in changed]), ("conflict",["replaced","conflict"]))
        for change in (dict(version="next"),dict(version="2",prerelease=True)):
            _, changed, result = merge(app, rows, dict(release("2","2","b"),**change))
            self.assertEqual((result, changed[0]), ("review",rows[0]))

    def test_interrupted_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "versions.json"
            atomic_write(path,b"old")
            with patch("tools.versions.os.replace",side_effect=OSError), self.assertRaises(OSError):
                atomic_write(path,b"new")
            self.assertEqual(path.read_bytes(),b"old")
            self.assertEqual(list(path.parent.iterdir()),[path])
