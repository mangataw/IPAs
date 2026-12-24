"""Scan the publication window from the first imported release through today."""
import re
from datetime import datetime
from urllib.error import HTTPError
from zipfile import BadZipFile

from tools.config import read
from tools.import_release import asset_for, ingest
from tools.versions import atomic_write, json_bytes

RECOVERABLE = (ValueError, OSError, BadZipFile)


def releases(client, repo, per_page=100):
    page = 1
    while True:
        batch = client.api(repo,f"?per_page={per_page}&page={page}")
        yield from batch
        if len(batch) < per_page:
            break
        page += 1


def sync_app(root, app, client, *, force=False, tag=None):
    source = app["source"]
    folder = root / "apps" / app["id"]
    archive = folder / "versions.json"
    rows = read(archive) if archive.exists() else []
    cache_path = root / "cache/releases" / (app["id"]+".json")
    cache = read(cache_path) if cache_path.exists() else {}
    known = {r["tag"]:r for r in rows if r.get("tag")}
    dates = [datetime.fromisoformat(r["releaseDate"]) for r in rows if r.get("dateSource") == "release"]
    candidates = []
    errors, changes = [], []
    for release in releases(client,source["repository"]):
        name = release["tag_name"]
        if release.get("draft") or (tag and name != tag):
            continue
        if release.get("prerelease") and (not source.get("includePrereleases") or (not rows and not tag)):
            continue
        if not re.fullmatch(source.get("tagPattern",".*"),name):
            continue
        date = datetime.fromisoformat(release["published_at"])
        if not tag and dates and date < min(dates) and name not in known:
            continue
        candidates.append((date,name,release))
    if tag and not candidates:
        errors.append(f"{app['id']}: no matching release {tag}")
    for _, name, release in sorted(candidates,key=lambda item:item[:2],reverse=True):
        try:
            asset = asset_for(release,source["assetPattern"])
            identity = [asset["id"],asset["updated_at"],asset["browser_download_url"]]
            previous = known.get(name,{})
            archived = [previous.get(k) for k in ("assetId","assetUpdatedAt","downloadURL")]
            if not force and previous.get("status") == "available" and identity in (cache.get(name),archived):
                continue
            change = ingest(root,app,client,identity[2],asset=asset,release=release)
            if change in ("review","conflict"):
                errors.append(f"{app['id']} {name}: {change}")
            changes.append((name,change))
            cache[name] = identity
            atomic_write(cache_path,json_bytes(cache))
            if not rows and not tag:
                break
        except RECOVERABLE as exc:
            errors.append(f"{app['id']} {name}: {exc}")
            if isinstance(exc,HTTPError):
                if exc.code == 410 and name in known:
                    latest = read(archive)
                    for row in latest:
                        if row["tag"] == name and row["downloadURL"] == identity[2]:
                            row["status"] = "unavailable"
                    atomic_write(archive,json_bytes(latest))
                if exc.code in (403,429):
                    break
    return changes,errors
