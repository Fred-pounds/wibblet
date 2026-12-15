#!/usr/bin/env python3
"""Gathers your personal pictures from across your home folder into ~/Pictures/Gallery.

Pictures are added as hard links: they look and open like normal files, take no extra
disk space, and deleting one from the Gallery never touches the original.
Skipped on purpose: screenshots, project/code folders, datasets (folders with lots of
images), app assets, hidden folders, and duplicates (same content).
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time

HOME = os.path.expanduser("~")
GALLERY = os.path.join(HOME, "Pictures", "Gallery")
STATE = os.path.join(HOME, ".wibblet", "gallery.json")
EXTS = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif")
MIN_BYTES = 40_000
PRUNE = {"node_modules", "snap", "Android", "Arduino", "build", "dist", "venv", "__pycache__",
         "site-packages", "vendor", "Pods", "target", "ios", "android", "Screenshots", "Gallery"}
# Code folders are full of icons and test images, not your photos. Skip more by adding
#   "gallery_skip": ["Documents/my_lab", "apps"]   to ~/.wibblet/settings.json
PROJECT_ROOTS = ("Documents/Projects", "Documents/projects", "Documents/GitHub", "Documents/code", "Projects",
                 "projects", "code", "Code", "src", "dev", "repos", "git", "workspace", "go", "AndroidStudioProjects")


def skip_roots():
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import core
        extra = core.settings().get("gallery_skip") or []
    except Exception:
        extra = []
    return PROJECT_ROOTS + tuple(str(x).strip("/") for x in extra)
CODEY = re.compile(r"/(resources|extensions|public|assets|media|img|images|icons|readme|[^/]+\.xcassets|archive[^/]*)/", re.I)
TOP = {"Downloads", "Pictures", "Desktop", "Documents"}
DATASET = 60  # a folder (other than the top ones) with more images than this is a dataset


def candidates():
    roots = skip_roots()
    for root, dirs, files in os.walk(HOME):
        rel = os.path.relpath(root, HOME)
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in PRUNE
                   and not os.path.join(rel, d).lstrip("./").startswith(roots)]
        if CODEY.search("/" + rel + "/"):
            continue
        pics = [f for f in files if f.lower().endswith(EXTS) and not f.lower().startswith(("screenshot", "screen shot"))]
        if rel not in TOP and rel != "." and len(pics) > DATASET:
            continue
        for f in pics:
            p = os.path.join(root, f)
            try:
                if os.path.getsize(p) >= MIN_BYTES and not os.path.islink(p):
                    yield p
            except OSError:
                pass


def digest(p):
    h = hashlib.sha1()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sync(verbose=False):
    os.makedirs(GALLERY, exist_ok=True)
    seen = set()
    inodes = set()
    for f in os.listdir(GALLERY):
        p = os.path.join(GALLERY, f)
        try:
            st = os.stat(p)
            inodes.add((st.st_dev, st.st_ino))
            seen.add(digest(p))
        except OSError:
            pass
    added = 0
    for src in candidates():
        st = os.stat(src)
        if (st.st_dev, st.st_ino) in inodes:
            continue
        d = digest(src)
        if d in seen:
            continue
        name = os.path.basename(src)
        dst = os.path.join(GALLERY, name)
        stem, ext = os.path.splitext(name)
        k = 2
        while os.path.exists(dst):
            dst = os.path.join(GALLERY, f"{stem} ({k}){ext}")
            k += 1
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)  # different disk: fall back to a copy
        seen.add(d)
        inodes.add((st.st_dev, st.st_ino))
        added += 1
        if verbose:
            print("+", os.path.relpath(src, HOME))
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as fh:
        json.dump({"last_sync": time.time(), "added": added}, fh)
    return added


if __name__ == "__main__":
    n = sync(verbose="-v" in sys.argv)
    total = len([f for f in os.listdir(GALLERY) if f.lower().endswith(EXTS)])
    print(f"📸 Added {n} new pictures. Gallery has {total}: {GALLERY}")
