"""Choose your pet: which little creature lives on your desktop, its name and its colour.

The pet is still "Ricky" in the code and the docs; what you see and hear uses the name you pick.
Setting `pet`: {"kind": "cat", "name": "Mochi", "skin": "natural" | "bubblegum" | "rainbow" | "auto"}.
"""
import os
import re

from wibblet import core

# id -> how it looks. sx/sy stretch the body, eye_y moves the eyes, head picks what grows on top.
CHARACTERS = {
    "ricky": {"name": "Ricky", "emoji": "🫧", "label": "Blob", "color": (0.36, 0.78, 1.0), "head": "antenna",
              "sx": 1.0, "sy": 1.0, "eye_y": -6,
              "about": "a tiny round blue cartoon blob with an antenna"},
    "cat": {"name": "Mochi", "emoji": "🐱", "label": "Cat", "color": (1.0, 0.66, 0.32), "head": "cat",
            "sx": 1.04, "sy": 0.94, "eye_y": -5,
            "about": "a tiny round orange cartoon cat with pointy ears, whiskers and a curly tail"},
    "bunny": {"name": "Pip", "emoji": "🐰", "label": "Bunny", "color": (0.8, 0.72, 1.0), "head": "bunny",
              "sx": 0.96, "sy": 1.0, "eye_y": -5,
              "about": "a tiny round lilac cartoon bunny with long floppy ears"},
    "frog": {"name": "Lily", "emoji": "🐸", "label": "Frog", "color": (0.45, 0.86, 0.45), "head": "frog",
             "sx": 1.16, "sy": 0.84, "eye_y": -27,
             "about": "a tiny round green cartoon frog with big bulgy eyes and a wide smile"},
    "sprout": {"name": "Sprout", "emoji": "🌱", "label": "Sprout", "color": (0.55, 0.9, 0.72), "head": "sprout",
               "sx": 1.0, "sy": 1.0, "eye_y": -6,
               "about": "a tiny round mint-green cartoon plant buddy with two leaves growing on top"},
}
ORDER = ["ricky", "cat", "bunny", "frog", "sprout"]
SKINS = {"natural": "Its own colour", "bubblegum": "🍬 Bubblegum", "rainbow": "🌈 Rainbow"}
_NAME_OK = re.compile(r"^[^\x00-\x1f<>&\"\\{}]{1,20}$")


def current():
    """The chosen pet: its look plus id, name and skin. Old setups (no setting) are Ricky with auto skins."""
    p = core.settings().get("pet") or {}
    kind = p.get("kind") if p.get("kind") in CHARACTERS else "ricky"
    ch = dict(CHARACTERS[kind])
    ch["id"] = kind
    ch["name"] = p.get("name") or ch["name"]
    ch["skin"] = p.get("skin") if p.get("skin") in (*SKINS, "auto") else "auto"
    return ch


_cache = {"mtime": None, "name": None}


def name():
    """The pet's name. Cheap enough to call while drawing: re-reads settings only when they change."""
    try:
        st = os.stat(core.SETTINGS_FILE)
        m = (st.st_ino, st.st_mtime_ns, st.st_size)  # every save writes a new file (new inode)
    except OSError:
        m = 0
    if m != _cache["mtime"]:
        _cache["mtime"], _cache["name"] = m, current()["name"]
    return _cache["name"]


def check_name(text):
    text = " ".join((text or "").split())
    if not _NAME_OK.match(text):
        raise ValueError("A name needs 1 to 20 letters (no < > & \" \\ { }).")
    return text


def skins_for(level):
    unlocked = core.unlocked(level)
    return ["natural"] + [s for s in ("bubblegum", "rainbow") if s in unlocked]


def choose(kind=None, name=None, skin=None):
    """Change the pet. A new kind without a name gets that kind's own name. Returns current()."""
    p = dict(core.settings().get("pet") or {})
    if kind is not None:
        if kind not in CHARACTERS:
            raise ValueError(f"Pick one of: {', '.join(ORDER)}")
        if kind != p.get("kind", "ricky") and name is None:
            p.pop("name", None)
        p["kind"] = kind
        p.setdefault("skin", "natural")
    if name is not None:
        p["name"] = check_name(name)
    if skin is not None:
        if skin not in (*SKINS, "auto"):
            raise ValueError(f"Pick one of: {', '.join(SKINS)}")
        p["skin"] = skin
    if p.get("name") == CHARACTERS[p.get("kind", "ricky")]["name"]:
        p.pop("name")
    core.set_setting("pet", p)
    return current()


def named(text, who=None):
    """Swap "Ricky" for the pet's name in something it says or shows."""
    who = who or name()
    if not text or who == "Ricky":
        return text
    return re.sub(r"\bRicky\b", who, text)
