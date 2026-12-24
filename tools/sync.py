"""Stage collection, validate the full catalog and publish its file differences."""
import argparse
import base64
import json
import re
import shutil
import tempfile
from pathlib import Path

from tools.build_source import sources
from tools.catalog import documents
from tools.config import ROOT, read, validate
from tools.import_release import Client, import_direct, import_tag
from tools.upstream import RECOVERABLE, releases, sync_app
from tools.versions import atomic_write, json_bytes

OUTPUT = re.compile(r"(?:apps(?:-[a-z0-9-]+)?\.json|README\.md|CHANGELOG\.md|docs/history/\d{4}-\d{2}\.md|apps/[a-z0-9-]+/(?:README\.md|versions\.json|app\.json|auto-icon\.png)|cache/releases/[a-z0-9-]+\.json)")


def apply(root, updates):
    for name, data in updates.items():
        path = root / name
        if not OUTPUT.fullmatch(name) or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"invalid output path {name}")
        if data is None:
            path.unlink(missing_ok=True)
        else:
            atomic_write(path,data)


def recover(root):
    journal = root / "cache/pending.json"
    if journal.exists():
        saved = read(journal)
        apply(root,{k:base64.b64decode(v) if v is not None else None for k,v in saved.items()})
        journal.unlink()


def commit_files(root, updates):
    journal = root / "cache/pending.json"
    backup = {}
    for name in updates:
        path = root / name
        backup[name] = base64.b64encode(path.read_bytes()).decode() if path.exists() else None
    atomic_write(journal,json_bytes(backup))
    try:
        apply(root,updates)
    except BaseException:
        recover(root)
        raise
    journal.unlink()


def collect(stage, apps, client, options):
    errors = []
    if options.tag:
        action = import_tag(stage,client,options.tag)
        return [action] if action in ("review","conflict") else []
    if options.direct:
        action = import_direct(stage,client,options.direct)
        return [action] if action in ("review","conflict") else []
    active = [a for a in apps if a["syncEnabled"] and (not options.app or a["id"] == options.app)]
    if options.app and not active:
        raise ValueError("unknown or paused app")
    hosted = [a for a in active if a["source"]["type"] == "release"]
    if hosted:
        repo = read(stage / "config/source.json")["repository"]
        try:
            for item in releases(client,repo):
                tag = item["tag_name"]
                if item.get("draft") or not any(tag.startswith(a["source"]["tagPrefix"]) for a in hosted):
                    continue
                try:
                    from tools.import_release import match_release
                    app, _ = match_release(hosted,tag)
                    archive = stage / "apps" / app["id"] / "versions.json"
                    assets = item["assets"]
                    if archive.exists() and len(assets) == 1 and not options.force:
                        if any(r.get("tag")==tag and r.get("assetId")==assets[0]["id"]
                               and r.get("assetUpdatedAt")==assets[0]["updated_at"]
                               and r["status"]=="available" for r in read(archive)):
                            continue
                    action = import_tag(stage,client,tag)
                    if action in ("review","conflict"):
                        errors.append(f"{tag}: {action}")
                except RECOVERABLE as exc:
                    errors.append(f"{tag}: {exc}")
        except RECOVERABLE as exc:
            errors.append(str(exc))
    for app in active:
        try:
            kind = app["source"]["type"]
            if kind == "github":
                _, issues = sync_app(stage,app,client,force=options.force,tag=options.upstream_tag)
                errors.extend(issues)
            if kind == "direct":
                archive = stage / "apps" / app["id"] / "versions.json"
                if options.force or not archive.exists() or not any(r["downloadURL"] == app["source"]["url"] for r in read(archive)):
                    action = import_direct(stage,client,app["id"])
                    if action in ("review","conflict"):
                        errors.append(f"{app['id']}: {action}")
        except RECOVERABLE as exc:
            errors.append(f"{app['id']}: {exc}")
    return errors


def run(options,client=None):
    root = options.root.resolve()
    if options.dry_run and (root/"cache/pending.json").exists():
        raise ValueError("Interrupted write: run without --dry-run to recover")
    if not options.dry_run:
        recover(root)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in ("config","templates","assets","apps","cache/releases"):
            if (root/name).exists():
                shutil.copytree(root/name,stage/name)
        apps = validate(stage)
        errors = [] if options.offline else collect(stage,apps,client or Client(),options)
        apps = validate(stage)
        generated = sources(stage,root)
        generated.update(documents(stage,apps,read(stage/"config/source.json"),json.loads(generated["apps.json"])))
        for folder in ("apps","cache/releases"):
            for path in (stage/folder).rglob("*"):
                name = path.relative_to(stage).as_posix()
                if path.is_file() and OUTPUT.fullmatch(name) and name not in generated:
                    generated[name] = path.read_bytes()
        for path in root.glob("apps-*.json"):
            if OUTPUT.fullmatch(path.name) and path.name not in generated:
                generated[path.name] = None
        changed = {k:v for k,v in generated.items()
                   if not (root/k).exists() or (root/k).read_bytes() != v}
        if changed and not options.dry_run:
            commit_files(root,changed)
        return sorted(changed),errors


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--offline",action="store_true")
    group.add_argument("--tag")
    group.add_argument("--direct")
    group.add_argument("--upstream-tag")
    p.add_argument("--app")
    p.add_argument("--force",action="store_true")
    p.add_argument("--dry-run",action="store_true")
    return p


if __name__ == "__main__":
    options = parser().parse_args()
    if options.upstream_tag and not options.app:
        raise SystemExit("--upstream-tag requires --app")
    changed,errors = run(options)
    print("\n".join(changed) or "No changes")
    if errors:
        raise SystemExit("\n".join(errors))
