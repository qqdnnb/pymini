"""模板 APK 占位符回归：应用名/版本名必须能被等长替换。"""

from __future__ import annotations

import io
import os
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "template.apk")


def patch_name(arsc: bytes, name: str) -> bytes:
    placeholder = b"P" * 32
    index = arsc.find(placeholder)
    if index < 0:
        raise AssertionError("arsc 里找不到 32 字节占位")
    raw = name.encode("utf-8")[:32]
    result = bytearray(arsc)
    result[index:index + len(raw)] = raw
    for offset in range(index + len(raw), index + 32):
        result[offset] = 0x20
    return bytes(result)


def patch_version(manifest: bytes, version: str) -> bytes:
    needle = "V" * 12
    index = manifest.find(needle.encode("utf-16-le"))
    if index < 0:
        raise AssertionError("manifest 里找不到版本占位")
    padded = (version[:12] + " " * 12)[:12]
    raw = padded.encode("utf-16-le")
    result = bytearray(manifest)
    result[index:index + len(raw)] = raw
    return bytes(result)


class TestPackTemplate(unittest.TestCase):
    def test_name_placeholder(self):
        with zipfile.ZipFile(FIXTURE) as apk:
            arsc = apk.read("resources.arsc")
        self.assertIn(b"P" * 32, arsc)
        patched = patch_name(arsc, "我的应用")
        self.assertEqual(len(patched), len(arsc))
        self.assertIn("我的应用".encode("utf-8"), patched)
        self.assertNotIn(b"P" * 32, patched)

    def test_version_placeholder(self):
        with zipfile.ZipFile(FIXTURE) as apk:
            manifest = apk.read("AndroidManifest.xml")
        self.assertIn(("V" * 12).encode("utf-16-le"), manifest)
        patched = patch_version(manifest, "2.3.1")
        self.assertEqual(len(patched), len(manifest))
        self.assertIn("2.3.1".encode("utf-16-le"), patched)


if __name__ == "__main__":
    unittest.main()
