import argparse
from pathlib import Path

from tools.config import read
from tools.versions import components

CLIENTS = ("sidestore", "livecontainer", "altstore")


def select(app, client, os_version=None):
    versions = app["versions"]
    if client == "sidestore":
        versions = next(c["releases"] for c in app["releaseChannels"] if c["track"] == "stable")
    if client == "livecontainer" or os_version is None:
        return versions[0]
    device = components(os_version)
    if device is None:
        raise ValueError("invalid device OS")
    return next((v for v in versions if components(v.get("minOSVersion", "0")) <= device), None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--client", choices=(*CLIENTS, "all"), default="all")
    parser.add_argument("--os")
    args = parser.parse_args()
    for app in read(args.file)["apps"]:
        for client in CLIENTS if args.client == "all" else (args.client,):
            selected = select(app, client, args.os)
            print(client, app["bundleIdentifier"], selected["downloadURL"] if selected else "incompatible")
