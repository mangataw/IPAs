import shutil
import tempfile
import unittest
from pathlib import Path

from test_ipa import package
from tools.config import ROOT, read
from tools.import_release import import_direct, import_tag
from tools.versions import json_bytes


class MockClient:
    def __init__(self):
        self.data = package()
        self.assets = [{"name":"Demo.ipa","id":1,"updated_at":"2026-01-01T00:00:00Z",
                        "browser_download_url":"https://example.invalid/v1.ipa"}]

    def api(self,repo,resource):
        return dict(tag_name=resource.split("/")[-1],assets=self.assets,target_commitish="same")

    def download(self,url,path):
        path.write_bytes(self.data)


class ImportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("config","templates","assets"):
            shutil.copytree(ROOT / name,self.root / name)
        self.client = MockClient()

    def app(self,key,kind="release"):
        directory = self.root / "apps" / key
        directory.mkdir(parents=True)
        app = read(self.root / f"templates/app-{kind}.json")
        app.update(id=key,appPermissions=dict(entitlements=[],privacy={}))
        if kind == "release":
            app["source"]["tagPrefix"] = key+"-v"
        (directory / "app.json").write_bytes(json_bytes(app))
        return directory

    def test_two_tags_and_preview(self):
        for key,tag in (("one-player","one-player-v1.0-b10"),("two","two-v1.0")):
            directory = self.app(key)
            self.client.data = package(bundle="org.example."+key)
            self.assertEqual(import_tag(self.root,self.client,tag,True),"upgrade")
            self.assertFalse((directory/"versions.json").exists())
            self.assertEqual(import_tag(self.root,self.client,tag),"upgrade")
            self.assertEqual(import_tag(self.root,self.client,tag),"duplicate")

    def test_invalid_then_retry(self):
        directory = self.app("demo")
        assets = self.client.assets
        for tag,attachments in (("demo-v1.0",[]),("demo-v1.0",assets*2),
                                ("demo-v2",assets),("demo-v1.0-b9",assets)):
            self.client.assets = attachments
            with self.assertRaises(ValueError):
                import_tag(self.root,self.client,tag)
            self.assertFalse((directory/"versions.json").exists())
        self.assertEqual(import_tag(self.root,self.client,"demo-v1.0"),"upgrade")

    def test_direct(self):
        self.app("demo","direct")
        self.assertEqual(import_direct(self.root,self.client,"demo"),"upgrade")
