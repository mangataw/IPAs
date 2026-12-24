"""Validate source configuration without network access. Run with python -m tools.config."""
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
REPOSITORY = r"[\w.-]+/[\w.-]+"


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def field(path, data, name, kind=str, pattern=None):
    value = data.get(name) if isinstance(data, dict) else None
    if not isinstance(value, kind) or (kind is str and not value.strip()):
        raise ValueError(f"{path}: missing or invalid {name}")
    if pattern and not re.fullmatch(pattern, value):
        raise ValueError(f"{path}: invalid {name}")
    return value


def url(path, data, key):
    value = field(path, data, key)
    try:
        parts = urlsplit(value)
        valid = parts.scheme == "https" and parts.hostname and parts.username is None
        temporary_keys = {"token", "access_token", "signature", "sig", "expires"}
        keys = {key.lower() for key, _ in parse_qsl(parts.query, keep_blank_values=True)}
        signed = keys & temporary_keys or any(k.startswith(("x-amz-", "x-goog-")) for k in keys)
        if not valid or signed or any(c.isspace() for c in value):
            raise ValueError
    except ValueError as exc:
        raise ValueError(f"{path}: invalid stable HTTPS {key}") from exc


def unique(seen, key, path):
    if key in seen:
        raise ValueError(f"{path}: duplicate {key} (also in {seen[key]})")
    seen[key] = path


def validate_app(path, categories, expected_id=None):
    app = read(path)
    app_id = field(path, app, "id", pattern=SLUG)
    if expected_id is not None and app_id != expected_id:
        raise ValueError(f"{path}: id must match directory {expected_id}")
    for key in ("name", "developer", "description"):
        field(path, app, key)
    for key in ("openSource", "enabled", "syncEnabled"):
        field(path, app, key, bool)
    if field(path, app, "category") not in categories:
        raise ValueError(f"{path}: unknown category")
    if "bundleIdentifier" in app:
        field(path, app, "bundleIdentifier", pattern=r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
    if "iconURL" in app:
        url(path, app, "iconURL")
    source = field(path, app, "source", dict)
    kind = field(path, source, "type")
    if kind == "github":
        field(path, source, "repository", pattern=REPOSITORY)
        for key in ("assetPattern", "tagPattern"):
            if key == "tagPattern" and key not in source:
                continue
            try:
                re.compile(field(path, source, key))
            except re.error as exc:
                raise ValueError(f"{path}: {key}: {exc}") from exc
        if "includePrereleases" in source:
            field(path, source, "includePrereleases", bool)
    elif kind == "release":
        field(path, source, "tagPrefix")
    elif kind == "direct":
        url(path, source, "url")
    else:
        raise ValueError(f"{path}: unknown source.type {kind}")
    return app


def validate(root=ROOT):
    path = root / "config/source.json"
    source = read(path)
    for key in ("name", "branch", "identifier"):
        field(path, source, key)
    field(path, source, "repository", pattern=REPOSITORY)
    field(path, source, "categorySources", bool)
    url(path, source, "baseURL")
    icon = root / field(path, source, "defaultIcon")
    if not icon.resolve().is_relative_to(root.resolve()) or not icon.is_file():
        raise ValueError(f"{path}: invalid defaultIcon")
    identifiers = {source["identifier"]: path}
    categories = {}
    path = root / "config/categories.json"
    entries = read(path)
    if not isinstance(entries, list):
        raise ValueError(f"{path}: expected category list")
    for entry in entries:
        unique(categories, field(path, entry, "id", pattern=SLUG), path)
        unique(identifiers, field(path, entry, "identifier"), path)
        field(path, entry, "name")
    for kind in ("github", "release", "direct"):
        path = root / f"templates/app-{kind}.json"
        if validate_app(path, categories)["source"]["type"] != kind:
            raise ValueError(f"{path}: incorrect template source.type")
    bundles, prefixes, apps = {}, {}, []
    for path in sorted((root / "apps").glob("*/app.json")):
        app = validate_app(path, categories, path.parent.name)
        if "bundleIdentifier" in app:
            unique(bundles, app["bundleIdentifier"].lower(), path)
        if app["source"]["type"] == "release":
            unique(prefixes, app["source"]["tagPrefix"], path)
        apps.append(app)
    return apps


if __name__ == "__main__":
    try:
        print(f"Configuration valid ({len(validate())} apps)")
    except ValueError as error:
        raise SystemExit(str(error))
