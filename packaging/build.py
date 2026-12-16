#!/usr/bin/env python3
"""Build Wibblet packages into dist/:

    python3 packaging/build.py            both
    python3 packaging/build.py deb        wibblet_<version>_all.deb   (sudo apt install ./that.deb)
    python3 packaging/build.py wheel      wibblet-<version>-py3-none-any.whl   (pipx install ./that.whl)

Both carry the same app tree and the `wibblet` launcher (bin/launcher.py), which installs Wibblet into each
user's home on first run. Only the standard library and dpkg-deb are needed. Set WIBBLET_MAINTAINER
("Name <email>") for the .deb's Maintainer field.
"""
import base64
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
LEAVE_OUT = ("tests/", "tools/", "docs/", "packaging/", ".github/", "dist/")
LEAVE_OUT_FILES = (".gitignore", "CONTRIBUTING.md")
WHEEL_NAME = "wibblet"  # PyPI name: wibblet
DEPENDS = ("python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, gir1.2-pango-1.0, "
           "libglib2.0-bin, libnotify-bin")
SUMMARY = "Your personal desktop pet that gets things done"


def version():
    with open(os.path.join(ROOT, "wibblet", "VERSION")) as f:
        return f.read().strip()


def files():
    """Every file that belongs in the app: tracked or new, never ignored ones (secrets, caches)."""
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout.split("\n")
    keep = []
    for f in out:
        if not f or f.startswith(LEAVE_OUT) or f in LEAVE_OUT_FILES or not os.path.isfile(os.path.join(ROOT, f)):
            continue
        if "__pycache__" in f or f.endswith((".pyc", ".vsix")):
            continue
        keep.append(f)
    return sorted(keep)


def executable(rel):
    return rel.endswith(".sh") or rel.startswith("bin/") or os.access(os.path.join(ROOT, rel), os.X_OK)


def icon(path, size=256):
    """Ricky's face for the app menu, drawn with the same code as his other pictures."""
    code = ("import sys, cairo; sys.path.insert(0, sys.argv[1]); import ricky_art as a; "
            "s = int(sys.argv[3]); im = cairo.ImageSurface(cairo.FORMAT_ARGB32, s, s); cr = cairo.Context(im); "
            "a.ricky(cr, s / 2, s * 0.6, s * 0.3); im.write_to_png(sys.argv[2])")
    subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "desktop"), path, str(size)], check=True)


# ---------------------------------------------------------------- .deb
DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=Wibblet
GenericName=Desktop pet
Comment={summary}
Exec=wibblet
Icon=wibblet
Terminal=false
Categories=Utility;
Keywords=pet;ricky;todo;quests;agent;
""".format(summary=SUMMARY)

BIN = """#!/bin/sh
# Wibblet launcher: sets your wibblet up on first run, then starts it.
exec python3 /usr/share/wibblet/bin/launcher.py "$@"
"""

POSTINST = """#!/bin/sh
set -e
if [ "$1" = configure ]; then
  echo "🫧 Wibblet is installed. Each person who wants a pet: open Wibblet from the app menu, or run: wibblet"
fi
exit 0
"""


def build_deb(ver):
    if not shutil.which("dpkg-deb"):
        sys.exit("dpkg-deb not found (it comes with dpkg on Debian/Ubuntu)")
    maint = os.environ.get("WIBBLET_MAINTAINER", "Wibblet contributors <wibblet@localhost>")
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "root")
        app = os.path.join(root, "usr/share/wibblet")
        for rel in files():
            dst = os.path.join(app, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(ROOT, rel), dst)
            os.chmod(dst, 0o755 if executable(rel) else 0o644)
        for rel, text, mode in (("usr/bin/wibblet", BIN, 0o755),
                                ("usr/share/applications/wibblet.desktop", DESKTOP_ENTRY, 0o644),
                                ("DEBIAN/postinst", POSTINST, 0o755)):
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
            os.chmod(p, mode)
        ico = os.path.join(root, "usr/share/icons/hicolor/256x256/apps/wibblet.png")
        os.makedirs(os.path.dirname(ico), exist_ok=True)
        icon(ico)
        os.chmod(ico, 0o644)
        doc = os.path.join(root, "usr/share/doc/wibblet")
        os.makedirs(doc, exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, "LICENSE"), os.path.join(doc, "copyright"))
        size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(root) for f in fs) // 1024
        with open(os.path.join(root, "DEBIAN/control"), "w") as f:
            f.write(f"Package: wibblet\nVersion: {ver}\nArchitecture: all\nMaintainer: {maint}\n"
                    f"Installed-Size: {size}\nDepends: {DEPENDS}\nRecommends: xwayland, python3-cryptography\n"
                    f"Section: utils\nPriority: optional\n"
                    f"Description: {SUMMARY}\n"
                    " A cosy cartoon desktop for Linux with a little pet who knows your day, cheers\n"
                    " you on, and takes to-dos from Claude and other AI agents. Local-first, bring\n"
                    " your own AI. Each user runs `wibblet` once to set up and name their own pet.\n")
        for d, dirs, _ in os.walk(root):
            for x in dirs:
                os.chmod(os.path.join(d, x), 0o755)
        os.makedirs(DIST, exist_ok=True)
        out = os.path.join(DIST, f"wibblet_{ver}_all.deb")
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, out], check=True,
                       stdout=subprocess.DEVNULL)
    return out


# ---------------------------------------------------------------- wheel (pipx install wibblet)
INIT = '''"""Wibblet for pipx: `wibblet` runs the bundled launcher with your system Python (the pet needs its GTK)."""
import os
import shutil
import subprocess
import sys

TREE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tree")


def main():
    py = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else (shutil.which("python3") or sys.executable)
    sys.exit(subprocess.call([py, os.path.join(TREE, "bin", "launcher.py"), *sys.argv[1:]]))
'''


def _record_line(name, data):
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return f"{name},sha256={digest},{len(data)}"


def build_wheel(ver):
    dist_info = f"{WHEEL_NAME}-{ver}.dist-info"
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
        readme = f.read()
    meta = (f"Metadata-Version: 2.1\nName: wibblet\nVersion: {ver}\nSummary: {SUMMARY}\n"
            f"License: MIT\nRequires-Python: >=3.10\nClassifier: Operating System :: POSIX :: Linux\n"
            f"Classifier: Environment :: X11 Applications :: GTK\nClassifier: Topic :: Desktop Environment\n"
            f"Description-Content-Type: text/markdown\n\n{readme}")
    entries = [(f"{WHEEL_NAME}/__init__.py", INIT.encode(), False)]
    for rel in files():
        with open(os.path.join(ROOT, rel), "rb") as f:
            entries.append((f"{WHEEL_NAME}/tree/{rel}", f.read(), executable(rel)))
    entries += [(f"{dist_info}/METADATA", meta.encode(), False),
                (f"{dist_info}/WHEEL", b"Wheel-Version: 1.0\nGenerator: wibblet-build\nRoot-Is-Purelib: true\n"
                                       b"Tag: py3-none-any\n", False),
                (f"{dist_info}/entry_points.txt", f"[console_scripts]\nwibblet = {WHEEL_NAME}:main\n".encode(), False)]
    record = [_record_line(n, d) for n, d, _ in entries] + [f"{dist_info}/RECORD,,"]
    entries.append((f"{dist_info}/RECORD", ("\n".join(record) + "\n").encode(), False))
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, f"{WHEEL_NAME}-{ver}-py3-none-any.whl")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data, exe in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))  # same input, same wheel
            info.external_attr = (0o100755 if exe else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return out


if __name__ == "__main__":
    what = sys.argv[1:] or ["deb", "wheel"]
    v = version()
    for w in what:
        print({"deb": build_deb, "wheel": build_wheel}[w](v))
