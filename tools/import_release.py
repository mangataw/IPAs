"""Import a single release or direct URL into a local checkout."""
import argparse
import json
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from tools.config import ROOT, read, url, validate
from tools.ipa import inspect_ipa
from tools.versions import atomic_write, json_bytes, preview


class Client:
    def api(self, repository, resource):
        address = f"https://api.github.com/repos/{repository}/releases{resource}"
        request = Request(address, headers={"Accept":"application/vnd.github+json",
                                            "User-Agent":"IPAs-sync"})
        with urlopen(request, timeout=45) as response:
            return json.load(response)

    def download(self, address, path):
        url("download", {"url":address}, "url")
        with urlopen(address, timeout=90) as response, path.open("wb") as output:
            shutil.copyfileobj(response, output, length=1024 * 1024)


def match_release(apps, tag):
    matches = [app for app in apps if app["source"]["type"] == "release"
               and tag.startswith(app["source"]["tagPrefix"])]
    if len(matches) != 1:
        raise ValueError(f"{tag}: expected one matching release prefix")
    app = matches[0]
    tail = tag.removeprefix(app["source"]["tagPrefix"])
    match = re.fullmatch(r"(.+?)(?:-b([0-9.]+))?", tail)
    if not match:
        raise ValueError(f"{tag}: missing version")
    return app, match.groups()


def asset_for(release, pattern):
    matches = [a for a in release["assets"] if re.fullmatch(pattern,a["name"])]
    if len(matches) != 1:
        raise ValueError(f"{release['tag_name']}: expected one matching IPA, found {len(matches)}")
    return matches[0]


def ingest(root, app, client, address, *, release=None, asset=None, expected=None, dry_run=False):
    url("download", {"url":address}, "url")
    directory = root / "apps" / app["id"]
    with tempfile.TemporaryDirectory() as tmp:
        package = Path(tmp) / "download.ipa"
        client.download(address, package)
        metadata, icon = inspect_ipa(package)
    if expected:
        for key, value in zip(("version","build"), expected):
            if value is not None and metadata[key] != value:
                raise ValueError(f"{app['id']}: mismatched {key}")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    release = release or {}
    asset = asset or {}
    date = release.get("published_at") or app["source"].get("releaseDate")
    record = dict(metadata, downloadURL=address, releaseDate=date or now, firstSeen=now,
                  dateSource="release" if date else "firstSeen", source=app["source"]["type"],
                  tag=release.get("tag_name"), assetId=asset.get("id"),
                  assetUpdatedAt=asset.get("updated_at"), status="available",
                  notes=release.get("body") or app["source"].get("notes",""),
                  prerelease=bool(release.get("prerelease")))
    locked, rows, action = preview(directory,record)
    if not dry_run and action != "duplicate":
        for row in rows:
            if row["sha256"] == record["sha256"]:
                row.setdefault("action", action)
        atomic_write(directory / "app.json",json_bytes(locked))
        atomic_write(directory / "versions.json",json_bytes(rows))
        from tools.versions import installable
        available = installable(rows)
        if icon and available and available[0]["sha256"] == record["sha256"] and action != "conflict":
            atomic_write(directory / "auto-icon.png",icon)
    return action


def import_tag(root, client, tag, dry_run=False):
    apps = validate(root)
    app, expected = match_release(apps,tag)
    repo = read(root / "config/source.json")["repository"]
    release = client.api(repo, "/tags/" + quote(tag,safe=""))
    if release["tag_name"] != tag or release.get("draft"):
        raise ValueError(f"{tag}: expected a published release")
    asset = asset_for(release,r"(?i).+\.ipa")
    return ingest(root,app,client,asset["browser_download_url"],release=release,
                  asset=asset,expected=expected,dry_run=dry_run)


def import_direct(root, client, app_id, dry_run=False):
    app = next((a for a in validate(root) if a["id"] == app_id and a["source"]["type"] == "direct"),None)
    if not app:
        raise ValueError(f"{app_id}: expected a direct source")
    return ingest(root,app,client,app["source"]["url"],dry_run=dry_run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--tag")
    group.add_argument("--direct",metavar="APP_ID")
    parser.add_argument("--root",type=Path,default=ROOT)
    parser.add_argument("--dry-run",action="store_true")
    args = parser.parse_args()
    operation = import_tag if args.tag else import_direct
    print(operation(args.root,Client(),args.tag or args.direct,args.dry_run))
