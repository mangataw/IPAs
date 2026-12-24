import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.build_source import sources
from tools.config import ROOT, read
from tools.simulate_client import select
from tools.versions import json_bytes


class SourceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("config","assets","templates"):
            shutil.copytree(ROOT / name,self.root / name)
        shutil.copytree(ROOT / "tests/fixtures/apps",self.root / "apps")

    def build(self):
        return sources(self.root,self.root)

    def test_devices_and_determinism(self):
        data = self.build()
        self.assertEqual(data,self.build())
        apps = json.loads(data["apps.json"])["apps"]
        self.assertEqual(len(apps),2)
        for app in apps:
            self.assertEqual(len(app["versions"]),2)
            for client in ("sidestore","altstore","livecontainer"):
                self.assertEqual(select(app,client)["downloadURL"],app["downloadURL"])
                self.assertEqual(select(app,client,"15.0")["version"],
                                 "1.1" if client == "livecontainer" else "1.0")

    def test_category_limit_and_empty(self):
        path = self.root / "config/source.json"
        path.write_bytes(json_bytes(dict(read(path),categorySources=True)))
        origin = self.root / "apps/paper-clock"
        for number in range(50):
            if number == 49:
                self.assertEqual(len(json.loads(self.build()["apps-utilities.json"])["apps"]),50)
            key = "app-" + str(number)
            target = origin.parent / key
            shutil.copytree(origin,target)
            path = target / "app.json"
            path.write_bytes(json_bytes(dict(read(path),id=key,bundleIdentifier="org.example."+key)))
        with self.assertRaisesRegex(ValueError,"50"):
            self.build()

    def test_empty_and_disabled(self):
        path = self.root / "config/source.json"
        path.write_bytes(json_bytes(dict(read(path),categorySources=True)))
        original = self.build()
        for path in (self.root / "apps").glob("*/app.json"):
            path.write_bytes(json_bytes(dict(read(path),enabled=False)))
        self.assertTrue(all(not json.loads(value)["apps"] for value in self.build().values()))
        (self.root / "apps.json").write_bytes(original["apps.json"])
        with self.assertRaisesRegex(ValueError,"clear"):
            self.build()
