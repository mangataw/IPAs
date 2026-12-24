import unittest
from unittest.mock import patch

import test_import
from tools.config import read
from tools.sync import commit_files, parser, run
from tools.versions import atomic_write, json_bytes


class SyncTests(unittest.TestCase):
    setUp = test_import.ImportTests.setUp
    app = test_import.ImportTests.app

    def sync(self,*flags):
        return run(parser().parse_args(["--root",str(self.root),*flags]),self.client)

    def test_preview_history_and_rebuild(self):
        directory = self.app("demo","direct")
        before = (directory/"app.json").read_bytes()
        changes, errors = self.sync("--direct","demo","--dry-run")
        self.assertFalse(errors)
        self.assertIn("CHANGELOG.md",changes)
        self.assertFalse((self.root/"README.md").exists())
        self.assertEqual(before,(directory/"app.json").read_bytes())
        self.sync("--direct","demo")
        page = (directory/"README.md").read_text(encoding="utf8")
        for label in ("SHA-256","Build 10","下载 IPA","15.0"):
            self.assertIn(label,page)
        monthly = list((self.root/"docs/history").glob("*.md"))
        self.assertIn("升级",monthly[0].read_text(encoding="utf8"))
        self.assertEqual(self.sync("--offline"),([],[]))

    def test_validation_preserves_outputs(self):
        directory = self.app("demo","direct")
        self.sync("--direct","demo")
        feed = (self.root/"apps.json").read_bytes()
        path = directory/"app.json"
        app = read(path)
        app.pop("appPermissions")
        path.write_bytes(json_bytes(app))
        with self.assertRaisesRegex(ValueError,"appPermissions"):
            self.sync("--offline")
        self.assertEqual((self.root/"apps.json").read_bytes(),feed)

    def test_rollback(self):
        path = self.root/"README.md"
        path.write_bytes(b"old")
        def fail_once(target,data):
            if target.name == "CHANGELOG.md":
                raise OSError("interrupted")
            return atomic_write(target,data)
        with patch("tools.sync.atomic_write",side_effect=fail_once), self.assertRaises(OSError):
            commit_files(self.root,{"README.md":b"new","CHANGELOG.md":b"other"})
        self.assertEqual(path.read_bytes(),b"old")
        self.assertFalse((self.root/"cache/pending.json").exists())
