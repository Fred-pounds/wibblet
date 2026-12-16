"""Ricky's download sorter: moves loose files in ~/Downloads into tidy folders by type.

Never deletes anything. Every batch of moves is logged so `fun tidy undo` can put it back.
Automatic mode only touches NEW downloads (arrived after sorting was switched on);
the old backlog is sorted only when you ask (`fun tidy all`).
"""
import json
import os
import subprocess
import time

from wibblet import core

FOLDERS = {
    "Documents": "pdf doc docx odt rtf txt md epub ppt pptx odp key xls xlsx ods csv tsv pages numbers",
    "Images": "jpg jpeg png gif webp avif svg heic heif bmp tif tiff dng raw cr2 nef ico psd xcf",
    "Videos": "mp4 mov mkv webm avi m4v wmv flv 3gp srt vtt",
    "Audio": "mp3 m4a aac wav ogg oga flac opus wma mid midi",
    "Installers": "deb rpm appimage apk run exe msi snap flatpakref dmg pkg",
    "Archives": "zip tar gz tgz xz bz2 7z rar zst",
    "Code": "py ipynb js ts jsx tsx html css json yaml yml sql sh c cpp h java kt dart go rs",
}
EXT = {e: folder for folder, exts in FOLDERS.items() for e in exts.split()}
SKIP_SUFFIX = (".crdownload", ".part", ".partial", ".tmp", ".download", ".opdownload")
SETTLE = 120          # leave files alone for 2 min (they may still be downloading)
STATE = os.path.join(core.HOME, "sorter.json")
LOG = os.path.join(core.HOME, "sorter-log.json")


def downloads():
    if os.environ.get("WIBBLET_DOWNLOADS"):  # tests (and unusual setups) can point elsewhere
        return os.environ["WIBBLET_DOWNLOADS"]
    try:
        d = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        d = ""
    return d if d and d != os.path.expanduser("~") and os.path.isdir(d) else os.path.expanduser("~/Downloads")


def _state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def enabled():
    return bool(core.settings().get("tidy", True))


def since():
    """When automatic sorting started (files that arrived before this are the 'backlog')."""
    st = _state()
    if "since" not in st:
        st["since"] = time.time()
        with open(STATE, "w") as f:
            json.dump(st, f)
    return st["since"]


def folder_for(name):
    if name.startswith(".") or name.lower().endswith(SKIP_SUFFIX):
        return None
    low = name.lower()
    if low.endswith((".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst")):
        return "Archives"
    ext = low.rsplit(".", 1)[-1] if "." in low else ""
    return EXT.get(ext)


def plan(new_only=True):
    """[(src, dst_folder_name)] for files that would move now."""
    d = downloads()
    cut = since() if new_only else None
    now = time.time()
    out = []
    try:
        names = os.listdir(d)
    except OSError:
        return []
    for n in names:
        p = os.path.join(d, n)
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if not os.path.isfile(p) or os.path.islink(p):
            continue
        if now - st.st_mtime < SETTLE or now - st.st_ctime < SETTLE:
            continue
        if cut is not None and max(st.st_ctime, st.st_mtime) < cut:
            continue
        f = folder_for(n)
        if f:
            out.append((p, f))
    return out


def _free(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    if base.endswith(".tar"):
        base, ext = base[:-4], ".tar" + ext
    i = 2
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


def _log_batch(moves):
    try:
        with open(LOG) as f:
            log = json.load(f)
    except (OSError, ValueError):
        log = []
    log.append({"t": time.time(), "moves": moves})
    with open(LOG, "w") as f:
        json.dump(log[-30:], f)


def tidy(new_only=True):
    """Move the files. Returns {folder: count}."""
    d = downloads()
    moves, counts = [], {}
    for src, folder in plan(new_only):
        dst_dir = os.path.join(d, folder)
        os.makedirs(dst_dir, exist_ok=True)
        dst = _free(os.path.join(dst_dir, os.path.basename(src)))
        try:
            os.rename(src, dst)  # same folder tree, so a rename: instant and safe
        except OSError:
            continue
        moves.append([src, dst])
        counts[folder] = counts.get(folder, 0) + 1
    if moves:
        _log_batch(moves)
    return counts


def undo():
    """Put the last batch back where it was. Returns how many files went back."""
    try:
        with open(LOG) as f:
            log = json.load(f)
    except (OSError, ValueError):
        return 0
    if not log:
        return 0
    batch = log.pop()
    back = 0
    for src, dst in batch["moves"]:
        if os.path.exists(dst) and not os.path.exists(src):
            try:
                os.rename(dst, src)
                back += 1
            except OSError:
                pass
    with open(LOG, "w") as f:
        json.dump(log, f)
    return back


def describe(counts):
    icons = {"Documents": "📄", "Images": "🖼️", "Videos": "🎬", "Audio": "🎵", "Installers": "📦",
             "Archives": "🗜️", "Code": "💻"}
    return ", ".join(f"{icons.get(k, '')} {v} {k}" for k, v in sorted(counts.items(), key=lambda x: -x[1]))
