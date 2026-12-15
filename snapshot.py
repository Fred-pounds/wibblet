#!/usr/bin/env python3
"""Remembers your desktop look before Wibblet changes it, so uninstalling puts it back exactly.

  snapshot.py save      record the current values (only the first time: never overwrites)
  snapshot.py restore   set every recorded value back
  snapshot.py show      print what's recorded

Saved in ~/.wibblet/restore.json. Settings that don't exist on this desktop are skipped.
"""
import json
import os
import subprocess
import sys

HOME = os.environ.get("WIBBLET_HOME") or os.path.expanduser("~/.wibblet")
FILE = os.path.join(HOME, "restore.json")
DOCK = "org.gnome.shell.extensions.dash-to-dock"
KEYS = [
    ("org.gnome.desktop.interface", "gtk-theme"),
    ("org.gnome.desktop.interface", "icon-theme"),
    ("org.gnome.desktop.interface", "cursor-theme"),
    ("org.gnome.desktop.interface", "color-scheme"),
    ("org.gnome.desktop.background", "picture-uri"),
    ("org.gnome.desktop.background", "picture-uri-dark"),
    ("org.gnome.desktop.background", "picture-options"),
    ("org.gnome.desktop.screensaver", "picture-uri"),
] + [(DOCK, k) for k in ("apply-custom-theme", "background-color", "background-opacity", "custom-background-color",
                         "custom-theme-shrink", "dash-max-icon-size", "dock-fixed", "dock-position", "extend-height",
                         "running-indicator-style", "show-apps-at-top", "transparency-mode")]


def _get(schema, key):
    try:
        r = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(force=False):
    """Record the look before Wibblet. Keeps the first recording; adds keys it didn't have yet."""
    old = {} if force else load()
    changed = False
    for schema, key in KEYS:
        name = f"{schema} {key}"
        if name in old:
            continue
        val = _get(schema, key)
        if val is not None:
            old[name] = val
            changed = True
    if changed:
        os.makedirs(HOME, exist_ok=True)
        with open(FILE + ".tmp", "w") as f:
            json.dump(old, f, indent=1)
        os.replace(FILE + ".tmp", FILE)
    return old


def restore():
    saved = load()
    for name, val in saved.items():
        schema, key = name.split(" ", 1)
        subprocess.run(["gsettings", "set", schema, key, val], capture_output=True)
    return len(saved)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "save":
        print(f"Recorded {len(save())} desktop settings.")
    elif cmd == "restore":
        print(f"Put back {restore()} desktop settings.")
    else:
        for k, v in load().items():
            print(f"{k} = {v}")
