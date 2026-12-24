import argparse
from datetime import datetime
from pathlib import Path

from tools.config import field, read, url


def verify(doc):
    for key in ("name", "identifier"):
        field("source", doc, key)
    url("source", doc, "sourceURL")
    bundles = set()
    for app in field("source", doc, "apps", list):
        bundle = field("app", app, "bundleIdentifier")
        if bundle in bundles:
            raise ValueError(f"duplicate bundle {bundle}")
        bundles.add(bundle)
        for key in ("name", "developerName", "localizedDescription"):
            field(bundle, app, key)
        url(bundle, app, "iconURL")
        permissions = field(bundle, app, "appPermissions", dict)
        entitlements = field(bundle, permissions, "entitlements", list)
        privacy = field(bundle, permissions, "privacy", dict)
        if not all(isinstance(v, str) for v in [*entitlements, *privacy.values()]):
            raise ValueError(f"{bundle}: invalid permission declarations")
        versions = field(bundle, app, "versions", list)
        stable = [c["releases"] for c in app["releaseChannels"] if c["track"] == "stable"]
        if not versions or len(stable) != 1 or not stable[0] or stable[0][0] != versions[0]:
            raise ValueError(f"{bundle}: inconsistent default")
        if any(v not in versions for v in stable[0]):
            raise ValueError(f"{bundle}: stable release outside version history")
        for v in versions:
            datetime.fromisoformat(field(bundle, v, "date"))
            url(bundle, v, "downloadURL")
            field(bundle, v, "version")
            if type(v["size"]) is not int or v["size"] <= 0 or field(bundle, v, "buildVersion") != v["buildNumber"]:
                raise ValueError(f"{bundle}: invalid size/build")
        for key, version_key in (("version","version"),("size","size"),("downloadURL","downloadURL"),
                                 ("versionDate","date"),("versionDescription","localizedDescription")):
            if app[key] != versions[0][version_key]:
                raise ValueError(f"{bundle}: inconsistent {key}")
    return len(bundles)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    print(f"{verify(read(parser.parse_args().file))} apps verified")
