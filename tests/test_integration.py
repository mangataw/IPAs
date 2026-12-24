import unittest
from urllib.error import HTTPError

import test_import
from test_ipa import package
from tools.config import read
from tools.sync import parser, run
from tools.upstream import sync_app
from tools.versions import json_bytes, merge


class IntegrationTests(unittest.TestCase):
    setUp = test_import.ImportTests.setUp
    app = test_import.ImportTests.app

    def test_missed_hosted_releases_and_retry(self):
        self.app("one")
        self.app("two")
        tags = ["one-v1.0","one-v2.0","two-v1.0"]
        feed = {tag:dict(tag_name=tag,published_at="2026-01-01T12:00:00Z",
                         assets=[dict(self.client.assets[0],id=i,browser_download_url="https://example.invalid/"+tag)])
                for i,tag in enumerate(tags)}
        packages = {tag:package(version=tag.split("-v")[1],bundle="org.example."+tag.split("-")[0]) for tag in tags}
        self.client.api = lambda repo,resource: list(feed.values()) if resource.startswith("?") else feed[resource.split("/")[-1]]
        failed = {"one-v2.0"}
        def download(url,path):
            tag = url.rsplit("/",1)[1]
            if tag in failed:
                raise TimeoutError("temporary")
            path.write_bytes(packages[tag])
        self.client.download = download
        options = parser().parse_args(["--root",str(self.root)])
        self.assertTrue(run(options,self.client)[1])
        self.assertEqual(len(read(self.root/"apps.json")["apps"]),2)
        failed.clear()
        self.assertFalse(run(options,self.client)[1])
        rows = read(self.root/"apps/one/versions.json")
        self.assertEqual([r["version"] for r in rows],["2.0","1.0"])
        self.assertEqual(run(options,self.client),([],[]))

    def test_gone_and_transient(self):
        directory = self.app("demo","github")
        app = read(directory/"app.json")
        asset = dict(self.client.assets[0],name="Sample-x.ipa")
        self.client.api = lambda *args:[dict(tag_name="v1",published_at="2026-01-01T12:00:00Z",assets=[asset])]
        sync_app(self.root,app,self.client)
        archive = directory/"versions.json"
        before = archive.read_bytes()
        def timeout(url,path):
            raise TimeoutError()
        self.client.download = timeout
        sync_app(self.root,app,self.client,force=True)
        self.assertEqual(before,archive.read_bytes())
        def gone(url,path):
            raise HTTPError(url,410,"gone",{},None)
        self.client.download = gone
        sync_app(self.root,app,self.client,force=True)
        self.assertEqual(read(archive)[0]["status"],"unavailable")

    def test_backfill_below_unavailable_record(self):
        directory = self.app("demo")
        app = read(directory/"app.json")
        from test_versions import release
        rows = []
        for v in ("1","3","2"):
            app,rows,_ = merge(app,rows,release(v,"1",v))
        rows[0]["status"] = "unavailable"
        _,rows,action = merge(app,rows,release("1.5","1","x"))
        self.assertEqual(action,"backfill")
        self.assertEqual([r["version"] for r in rows if r["status"]=="available"],["2","1.5","1"])

    def test_one_upstream_rate_limited(self):
        for key in ("one","two"):
            directory = self.app(key,"github")
            path = directory/"app.json"
            app = read(path)
            app["source"]["repository"] = "example/"+key
            path.write_bytes(json_bytes(app))
        def query(repo,resource):
            if repo == "example/one":
                raise HTTPError(repo,429,"rate limited",{},None)
            return [dict(tag_name="v1",published_at="2026-01-01T12:00:00Z",
                         assets=[dict(self.client.assets[0],name="Sample-two.ipa")])]
        self.client.api = query
        changed,errors = run(parser().parse_args(["--root",str(self.root)]),self.client)
        self.assertTrue(any("429" in e for e in errors))
        self.assertIn("apps/two/versions.json",changed)
        self.assertEqual(len(read(self.root/"apps.json")["apps"]),1)
