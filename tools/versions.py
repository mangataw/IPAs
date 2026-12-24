"""Immutable merge results. The array order persists the last selected default."""
import json
import os
import re
import tempfile
from pathlib import Path


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def atomic_write(path, data):
    path = Path(path)
    if path.is_file() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def components(value):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", value):
        return None
    parts = [int(n) for n in value.split(".")]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def rank(record):
    version = components(record["version"])
    build = components(record["build"])
    return (version, build) if version is not None and build is not None else None


def installable(records):
    return [r for r in records if r["status"] == "available"]


def merge(app, history, incoming):
    record = incoming.copy()
    bundle = record.pop("bundleIdentifier")
    if app.get("bundleIdentifier", bundle) != bundle:
        raise ValueError("Bundle ID changed")
    app = dict(app, bundleIdentifier=bundle)
    rows = [r.copy() for r in history]
    for old in rows:
        if old["downloadURL"] == record["downloadURL"] and old["sha256"] != record["sha256"]:
            old["status"] = "replaced"
    for old in rows:
        if old["sha256"] == record["sha256"] and old["status"] == "available":
            return app, rows, "duplicate" if rows == history else "replaced"
    if any((r["version"], r["build"]) == (record["version"], record["build"])
           and r["sha256"] != record["sha256"] for r in rows):
        record["status"] = "conflict"
        if not any(r["sha256"] == record["sha256"] for r in rows):
            rows.append(record)
        return app, rows, "conflict"
    rows = [r for r in rows if r["sha256"] != record["sha256"]]
    key = rank(record)
    if key is None or record["prerelease"]:
        if not installable(rows):
            record["status"] = "review"
        rows.append(record)
        return app, rows, "review"
    available = installable(rows)
    if available and rank(available[0]) is None:
        rows.append(record)
        return app, rows, "review"
    for i, old in enumerate(rows):
        if old["status"] != "available":
            continue
        if old["prerelease"] or rank(old) is None or key > rank(old):
            rows.insert(i, record)
            break
    else:
        rows.append(record)
    return app, rows, "upgrade" if installable(rows)[0] == record else "backfill"


def preview(app_dir, incoming):
    from tools.config import read
    path = app_dir / "versions.json"
    return merge(read(app_dir / "app.json"), read(path) if path.exists() else [], incoming)
