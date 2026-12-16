"""Packages: the launcher's version logic, and what goes into the .deb and wheel."""
import os
import sys
import unittest
import zipfile

from tests.base import WibbletTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "packaging"))
import build  # noqa: E402
from wibblet import launcher  # noqa: E402


class TestLauncher(WibbletTest):
    def test_versions(self):
        v = launcher.version_tuple
        self.assertGreater(v("1.0.10"), v("1.0.9"))
        self.assertGreater(v("1.1.0"), v("1.0.99"))
        self.assertEqual(v("1.0.0rc1"), (1, 0, 1))

    def test_bundled_version_matches(self):
        from wibblet import core
        self.assertEqual(launcher.bundled(), core.VERSION)


class TestBuild(unittest.TestCase):
    def test_file_list(self):
        fs = build.files()
        for must in ("bin/launcher.py", "scripts/install.sh", "scripts/uninstall.sh", "wibblet/VERSION", "bin/pet.py",
                     "wibblet/phone.py", "wibblet/pet/__init__.py", "wibblet/startpage/index.html",
                     "desktop/ricky_art.py", "desktop/system/login-screen.sh", "addons/gnome-extension/extension.js"):
            self.assertIn(must, fs)
        for f in fs:
            self.assertFalse(f.startswith(("tests/", "tools/", "dist/", ".github/", "secrets/")), f)
            self.assertNotIn("__pycache__", f)
            self.assertFalse(f.endswith((".env", ".key", ".pyc")), f)

    def test_every_installed_file_is_packaged(self):
        """install.sh copies files and folders from the project: each must be in the package."""
        fs = set(build.files())
        with open(os.path.join(ROOT, "scripts", "install.sh")) as f:
            text = f.read()
        import re
        names = set(re.findall(r'"\$SRC"/([\w./-]+)', text))
        self.assertIn("bin", names)
        for name in names:
            name = name.rstrip("/")
            self.assertTrue(name in fs or any(f.startswith(name + "/") for f in fs), name)

    def test_wheel(self):
        tmp = self.enterContext(__import__("tempfile").TemporaryDirectory())
        old = build.DIST
        build.DIST = tmp
        try:
            path = build.build_wheel("9.9.9")
        finally:
            build.DIST = old
        z = zipfile.ZipFile(path)
        names = z.namelist()
        self.assertIn("wibblet/tree/bin/launcher.py", names)
        self.assertIn("wibblet = wibblet:main", z.read("wibblet-9.9.9.dist-info/entry_points.txt").decode())
        mode = z.getinfo("wibblet/tree/scripts/install.sh").external_attr >> 16
        self.assertTrue(mode & 0o111)
        self.assertEqual(len(z.read("wibblet-9.9.9.dist-info/RECORD").decode().strip().split("\n")), len(names))
