import hashlib
import io
import plistlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from tools.config import ROOT
from tools.icons import icon_url
from tools.ipa import inspect_ipa


def package(version="1.0", build="10", bundle="org.example.test", fmt=plistlib.FMT_XML,
            mains=("Demo",), icon=None):
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        for main in mains:
            info = dict(CFBundleIdentifier=bundle, CFBundleVersion=build,
                        CFBundleIconFiles=["Icon"], MinimumOSVersion="15.0")
            if version:
                info["CFBundleShortVersionString"] = version
            archive.writestr(f"Payload/{main}.app/Info.plist", plistlib.dumps(info, fmt=fmt))
            archive.writestr(f"Payload/{main}.app/PlugIns/Widget.appex/Info.plist", b"ignored")
            if icon is not None:
                archive.writestr(f"Payload/{main}.app/Icon@2x.png", icon)
    return stream.getvalue()


class IpaTests(unittest.TestCase):
    def inspect(self, data):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "example.ipa"
            path.write_bytes(data)
            return inspect_ipa(path)

    def test_formats_hash_and_icons(self):
        image = (ROOT / "assets/default.png").read_bytes()
        for fmt in (plistlib.FMT_XML, plistlib.FMT_BINARY):
            data = package(fmt=fmt, icon=image)
            meta, icon = self.inspect(data)
            self.assertEqual((meta["version"], meta["build"], meta["minOSVersion"]), ("1.0","10","15.0"))
            self.assertEqual(meta["bundleIdentifier"], "org.example.test")
            self.assertEqual((meta["size"], meta["sha256"]), (len(data), hashlib.sha256(data).hexdigest()))
            self.assertEqual(icon, image)

    def test_invalid_packages(self):
        for data in (b"bad", package(mains=()), package(mains=("A","B")), package(version=None)):
            with self.assertRaises((ValueError, BadZipFile)):
                self.inspect(data)

    def test_icon_fallback(self):
        self.assertIsNone(self.inspect(package(icon=b"bad"))[1])
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            app = {"id":"x","iconURL":"https://example.invalid/fallback"}
            source = {"baseURL":"https://example.invalid","defaultIcon":"default.png"}
            self.assertEqual(icon_url(app, directory, source), app["iconURL"])
            (directory / "icon.png").write_bytes(b"manual")
            self.assertTrue(icon_url(app, directory, source).endswith("/x/icon.png"))
