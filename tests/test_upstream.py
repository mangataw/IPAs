import unittest
from unittest.mock import Mock

import test_import
from test_ipa import package
from tools.config import read
from tools.upstream import releases, sync_app


class UpstreamTests(unittest.TestCase):
    setUp = test_import.ImportTests.setUp
    app = test_import.ImportTests.app

    def test_pages(self):
        client = Mock()
        client.api.side_effect = [[1,2],[3]]
        self.assertEqual(list(releases(client,"owner/repo",2)),[1,2,3])

    def test_multiple_releases_retry_and_replace(self):
        directory = self.app("demo","github")
        app = read(directory/"app.json")
        client = test_import.MockClient()
        feed = []
        calls = []
        failed = set()
        def publish(n):
            asset = dict(client.assets[0],name=f"Sample-{n}.ipa",id=n,
                         browser_download_url=f"https://example.invalid/{n}")
            feed.append(dict(tag_name=f"v{n}",published_at=f"2026-01-0{n}T12:00:00Z",assets=[asset]))
        def download(url,path):
            calls.append(url)
            if url in failed:
                raise TimeoutError("temporary")
            path.write_bytes(package(version=url[-1]))
        client.download = download
        client.api = lambda repo,resource: feed
        publish(1)
        publish(2)
        self.assertEqual(sync_app(self.root,app,client)[0],[("v2","upgrade")])
        publish(3)
        publish(4)
        failed.add("https://example.invalid/3")
        self.assertTrue(sync_app(self.root,app,client)[1])
        failed.clear()
        self.assertEqual(sync_app(self.root,app,client)[0],[("v3","backfill")])
        count = len(calls)
        self.assertEqual(sync_app(self.root,app,client),([],[]))
        self.assertEqual(len(calls),count)
        feed[-1]["assets"][0]["id"] = 99
        client.download = lambda url,path:path.write_bytes(package(version="4",icon=b"changed"))
        self.assertIn(("v4","conflict"),sync_app(self.root,app,client)[0])
        self.assertIn("replaced",[row["status"] for row in read(directory/"versions.json")])

    def test_asset_filter(self):
        directory = self.app("demo","github")
        app = read(directory/"app.json")
        client = test_import.MockClient()
        entry = dict(tag_name="v1",published_at="2026-01-01T00:00:00Z",assets=[])
        client.api = lambda *args:[entry]
        self.assertTrue(sync_app(self.root,app,client)[1])
        asset = dict(client.assets[0],name="Sample-one.ipa")
        entry["assets"] = [asset,asset]
        self.assertTrue(sync_app(self.root,app,client)[1])
        entry["assets"] = [asset,dict(asset,name="Other-two.ipa")]
        self.assertEqual(sync_app(self.root,app,client)[1],[])
