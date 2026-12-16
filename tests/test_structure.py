"""Guards the module layout: every file's names resolve, no import is unused, every import points at a real
module, and both apps' packages import."""
import ast
import glob
import importlib.util
import os
import subprocess
import sys
import unittest

from tests import ROOT


# Installed only for some features, or only on the speech engine's own Python: fine to be missing here.
OPTIONAL = {"anthropic", "faster_whisper", "numpy", "cryptography", "vosk", "pyaudio", "sounddevice"}


def app_files():
    return [f for f in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True)
            if "/packaging/tree/" not in f and "/dist/" not in f]


class TestStructure(unittest.TestCase):
    def test_every_import_exists(self):
        """Catches imports left pointing at a module that moved, even ones inside functions."""
        missing = set()
        for path in app_files():
            here = os.path.dirname(path)
            with open(path) as f:
                tree = ast.parse(f.read())
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    names = [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                    names = [n.module]
                else:
                    continue
                for name in names:
                    if name.split(".")[0] in OPTIONAL:
                        continue
                    # scripts like desktop/wallpaper.py import their neighbours; tests import packaging/build.py
                    # (code inside a package must use full names, so its own folder isn't searched)
                    in_package = os.path.exists(os.path.join(here, "__init__.py"))
                    extra = ([] if in_package else [here]) + [os.path.join(ROOT, "packaging")]
                    sys.path[:0] = extra
                    try:
                        found = importlib.util.find_spec(name) is not None
                    except ModuleNotFoundError:
                        found = False
                    finally:
                        del sys.path[:len(extra)]
                    if not found:
                        missing.add(f"{os.path.relpath(path, ROOT)}: {name}")
        self.assertEqual(sorted(missing), [])

    def test_top_level_is_tidy(self):
        """Code lives in folders: the programs in bin/, the code in wibblet/, the scripts in scripts/."""
        loose = [f for f in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, f))
                 and f not in {"README.md", "LICENSE", "CONTRIBUTING.md", ".gitignore"}]
        self.assertEqual(loose, [])

    def test_every_program_starts(self):
        """Each bin/ starter finds its main() (each run with arguments that only print)."""
        for name, args in (("fun.py", ["nope"]), ("launcher.py", ["version"]), ("snapshot.py", ["show"]),
                           ("connect_agents.py", ["--status"])):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "bin", name), *args], capture_output=True,
                               text=True, timeout=60, cwd="/", env=dict(os.environ, HOME=os.environ["WIBBLET_HOME"]))
            self.assertEqual(r.returncode, 0, f"{name}: {r.stderr}")
        for path in glob.glob(os.path.join(ROOT, "bin", "*.py")):
            with open(path) as f:
                tree = ast.parse(f.read())
            mod = next(n.module for n in tree.body if isinstance(n, ast.ImportFrom) and n.module.startswith("wibblet"))
            self.assertTrue(hasattr(importlib.import_module(mod), "main"), path)
            self.assertTrue(os.access(path, os.X_OK), path)

    def test_no_missing_names(self):
        files = app_files()  # every module, tests included: no undefined names, no unused imports
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_names.py"), *files],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_packages_import(self):
        code = ("import sys; sys.path.insert(0, %r)\n"
                "import wibblet.widgets.manager, wibblet.pet.pet\n"
                "assert len(wibblet.widgets.manager.Manager.CLASSES) >= 9\n"
                "assert hasattr(wibblet.pet.pet.Bloop, 'brain_tick') and hasattr(wibblet.pet.pet.Bloop, 'on_draw')\n") % ROOT
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
