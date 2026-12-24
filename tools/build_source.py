import argparse
from pathlib import Path

from tools.config import ROOT, read, validate
from tools.icons import icon_url
from tools.versions import atomic_write, installable, json_bytes
from tools.verify_source import verify


def listing(app, directory, source):
    archive = directory / "versions.json"
    history = installable(read(archive)) if archive.exists() else []
    if not history:
        return None
    permissions = app.get("appPermissions")
    if not isinstance(permissions, dict):
        raise ValueError(f"{directory}: confirm appPermissions before listing")
    versions = []
    for row in history:
        version = dict(version=row["version"], date=row["releaseDate"], size=row["size"],
                       downloadURL=row["downloadURL"], buildVersion=row["build"],
                       buildNumber=row["build"], localizedDescription=row.get("notes", ""))
        if row.get("minOSVersion"):
            version["minOSVersion"] = row["minOSVersion"]
        versions.append(version)
    first = versions[0]
    stable = [v for v, row in zip(versions, history) if not row["prerelease"]]
    if not stable or first != stable[0]:
        raise ValueError(f"{directory}: confirm a default stable release")
    return dict(name=app["name"], bundleIdentifier=app["bundleIdentifier"],
                developerName=app["developer"], localizedDescription=app["description"],
                iconURL=icon_url(app, directory, source), appPermissions=permissions,
                versions=versions, releaseChannels=[dict(track="stable", releases=stable)],
                version=first["version"], versionDate=first["date"], size=first["size"],
                versionDescription=first["localizedDescription"], downloadURL=first["downloadURL"])


def sources(root, previous):
    apps = validate(root)
    source = read(root / "config/source.json")
    categories = read(root / "config/categories.json")
    entries = []
    for app in apps:
        if app["enabled"]:
            entry = listing(app, root / "apps" / app["id"], source)
            if entry:
                entries.append((app["category"], entry))
    outputs = {}

    def add(filename, identifier, name, listings):
        old = previous / filename
        if not listings and old.exists() and read(old)["apps"]:
            raise ValueError(f"{filename}: refusing to clear populated source")
        doc = dict(name=name, identifier=identifier, sourceURL=f"{source['baseURL']}/{filename}",
                   apps=listings, news=[])
        verify(doc)
        outputs[filename] = json_bytes(doc)

    add("apps.json", source["identifier"], source["name"], [app for _, app in entries])
    if source["categorySources"]:
        for category in categories:
            group = [app for key, app in entries if key == category["id"]]
            if len(group) > 50:
                raise ValueError(f"{category['id']}: exceeds 50 apps")
            add(f"apps-{category['id']}.json", category["identifier"], category["name"], group)
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.root
    for filename, data in sources(args.root, output).items():
        atomic_write(output / filename, data)
