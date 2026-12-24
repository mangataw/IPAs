"""Select a standard PNG from the primary app icon declarations."""
import struct
import zlib
from zipfile import BadZipFile


def valid_png(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    offset = 8
    has_pixels = False
    while offset + 12 <= len(data):
        length, = struct.unpack_from(">I", data, offset)
        end = offset + 8 + length
        if end + 4 > len(data):
            return False
        chunk = data[offset + 4:end]
        if zlib.crc32(chunk) != int.from_bytes(data[end:end + 4]):
            return False
        kind = chunk[:4]
        if offset == 8 and (kind != b"IHDR" or length != 13):
            return False
        has_pixels |= kind == b"IDAT" and length > 0
        if kind == b"IEND":
            return length == 0 and has_pixels and end + 4 == len(data)
        offset = end + 4
    return False


def extract_icon(archive, folder, info):
    icons = info.get("CFBundleIcons", {})
    primary = icons.get("CFBundlePrimaryIcon", {}) if isinstance(icons, dict) else {}
    names = primary.get("CFBundleIconFiles", []) if isinstance(primary, dict) else []
    names = names or info.get("CFBundleIconFiles") or [info.get("CFBundleIconFile")]
    if not isinstance(names, list):
        return None
    entries = {entry.filename: entry for entry in archive.infolist()}
    for name in reversed(names):
        if not isinstance(name, str) or "/" in name or "\\" in name:
            continue
        stem = name.removesuffix(".png")
        for suffix in ("@3x.png", "@2x.png", ".png"):
            entry = entries.get(f"{folder}/{stem}{suffix}")
            if entry and entry.file_size <= 4_000_000:
                try:
                    data = archive.read(entry)
                    if valid_png(data):
                        return data
                except (BadZipFile, RuntimeError, OSError, zlib.error):
                    continue
    return None


def icon_url(app, directory, source):
    for filename in ("icon.png", "auto-icon.png"):
        if (directory / filename).is_file():
            return f"{source['baseURL']}/apps/{app['id']}/{filename}"
    return app.get("iconURL") or f"{source['baseURL']}/{source['defaultIcon']}"
