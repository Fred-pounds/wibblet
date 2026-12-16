"""Guards the module layout: every file's names resolve, no import is unused, and both apps' packages import."""
import glob
import os
import subprocess
import sys
import unittest

from tests import ROOT


class TestStructure(unittest.TestCase):
    def test_no_missing_names(self):
        # every module, tests included: no undefined names, no unused imports
        files = [f for f in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True)
                 if "/packaging/tree/" not in f and "/dist/" not in f]
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_names.py"), *files],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_packages_import(self):
        code = ("import sys; sys.path.insert(0, %r)\n"
                "import ui.manager, ricky.pet\n"
                "assert len(ui.manager.Manager.CLASSES) >= 9\n"
                "assert hasattr(ricky.pet.Bloop, 'brain_tick') and hasattr(ricky.pet.Bloop, 'on_draw')\n") % ROOT
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
