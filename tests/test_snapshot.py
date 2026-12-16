"""Uninstall puts the desktop back exactly: wibblet/snapshot.py against a fake gsettings that remembers values."""
import os
import stat
import tempfile

from tests.base import WibbletTest
from wibblet import snapshot

FAKE = '''#!/usr/bin/env python3
import json, sys
db = sys.argv[0] + ".json"
try:
    with open(db) as f:
        d = json.load(f)
except Exception:
    d = {}
cmd, schema, key = sys.argv[1:4]
if schema.endswith("dash-to-dock"):
    sys.exit(1)  # this desktop has no dock extension: must be skipped, not fail
if cmd == "get":
    print(d.get(schema + " " + key, "'original'"))
else:
    d[schema + " " + key] = sys.argv[4]
    with open(db, "w") as f:
        json.dump(d, f)
'''


class TestSnapshot(WibbletTest):
    def setUp(self):
        super().setUp()
        self.bin = tempfile.mkdtemp()
        path = os.path.join(self.bin, "gsettings")
        with open(path, "w") as f:
            f.write(FAKE)
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        self.old_path = os.environ["PATH"]
        os.environ["PATH"] = self.bin + os.pathsep + self.old_path
        snapshot.FILE = os.path.join(snapshot.HOME, "restore.json")
        if os.path.exists(snapshot.FILE):
            os.remove(snapshot.FILE)

    def tearDown(self):
        os.environ["PATH"] = self.old_path

    def gs(self, *a):
        import subprocess
        return subprocess.run(["gsettings", *a], capture_output=True, text=True).stdout.strip()

    def test_first_look_is_kept_and_restored(self):
        saved = snapshot.save()
        self.assertEqual(saved["org.gnome.desktop.interface gtk-theme"], "'original'")
        self.assertFalse(any("dash-to-dock" in k for k in saved))  # missing schema skipped
        # Wibblet changes things...
        self.gs("set", "org.gnome.desktop.interface", "gtk-theme", "'Yaru-magenta-dark'")
        self.gs("set", "org.gnome.desktop.background", "picture-uri", "'file:///wibblet.xml'")
        # ...and a later save must NOT overwrite the original with Wibblet's values
        snapshot.save()
        self.assertEqual(snapshot.load()["org.gnome.desktop.interface gtk-theme"], "'original'")
        snapshot.restore()
        self.assertEqual(self.gs("get", "org.gnome.desktop.interface", "gtk-theme"), "'original'")
        self.assertEqual(self.gs("get", "org.gnome.desktop.background", "picture-uri"), "'original'")
