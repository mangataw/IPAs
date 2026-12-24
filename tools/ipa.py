"""Read selected members without unpacking the IPA to disk."""
import hashlib
import plistlib
import re
from zipfile import ZipFile
from xml.parsers.expat import ExpatError

from tools.icons import extract_icon


def inspect_ipa(path):
    with open(path, "rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        size = stream.seek(0, 2)
        with ZipFile(stream) as archive:
            mains = [entry for entry in archive.infolist()
                     if re.fullmatch(r"Payload/[^/\\]+\.app/Info\.plist", entry.filename)]
            if len(mains) != 1 or mains[0].file_size > 4_000_000:
                raise ValueError("Expected one bounded main application Info.plist")
            try:
                info = plistlib.loads(archive.read(mains[0]))
            except (ValueError, ExpatError) as exc:
                raise ValueError("Invalid main application Info.plist") from exc
            if not isinstance(info, dict):
                raise ValueError("Main Info.plist must contain a dictionary")
            result = {"size": size, "sha256": digest}
            for key, output in (("CFBundleIdentifier", "bundleIdentifier"),
                                ("CFBundleShortVersionString", "version"),
                                ("CFBundleVersion", "build"),
                                ("MinimumOSVersion", "minOSVersion")):
                value = info.get(key)
                if value is None and output == "minOSVersion":
                    continue
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"Invalid main bundle {key}")
                result[output] = value
            return result, extract_icon(archive, mains[0].filename.rsplit("/", 1)[0], info)
