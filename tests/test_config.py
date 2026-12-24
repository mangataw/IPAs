import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.config import ROOT, validate


class ConfigTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for directory in ("config", "templates", "assets"):
            shutil.copytree(ROOT / directory, self.root / directory)
        shutil.copytree(ROOT / "tests/fixtures/apps", self.root / "apps")
        self.app = self.root / "apps/paper-clock/app.json"

    def invalid(self, path, change, message):
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError) as raised:
            validate(self.root)
        self.assertIn(str(path), str(raised.exception))
        self.assertIn(message, str(raised.exception))

    def test_fixture_isolation(self):
        (self.root / "tests/fixtures").mkdir(parents=True)
        (self.root / "apps").rename(self.root / "tests/fixtures/apps")
        self.assertEqual(validate(self.root), [])

    def test_templates_and_version_fixtures(self):
        apps = validate(self.root)
        self.assertEqual(len(apps), 2)
        for app in apps:
            path = self.root / "apps" / app["id"] / "versions.json"
            versions = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual([item["version"] for item in versions], ["1.1", "1.0"])
            for item in versions:
                self.assertRegex(item["sha256"], r"^[a-f0-9]{64}$")
                self.assertIn("example.invalid", item["downloadURL"])

    def test_required_field(self):
        self.invalid(self.app, lambda app: app.pop("developer"), "developer")

    def test_directory_id(self):
        self.invalid(self.app, lambda app: app.update(id="wrong"), "directory")

    def test_asset_pattern(self):
        self.invalid(self.app, lambda app: app["source"].update(assetPattern="["), "assetPattern")

    def test_duplicate_bundle(self):
        path = self.root / "apps/pocket-screen/app.json"
        self.invalid(path, lambda app: app.update(bundleIdentifier="org.example.paper-clock"), "duplicate")

    def test_duplicate_source_id(self):
        path = self.root / "config/categories.json"
        self.invalid(path, lambda rows: rows[1].update(identifier=rows[0]["identifier"]), "duplicate")

    def test_direct_url(self):
        path = self.root / "templates/app-direct.json"
        self.invalid(path, lambda app: app["source"].update(url="http://example.invalid/x"), "url")
