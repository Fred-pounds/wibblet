"""My writing: your own diary, thoughts, poems, stories, letters, blog drafts... written by you, for you.

Each piece is a plain Markdown file in ~/.wibblet/writing/ (only you can read the folder), so it's
yours to keep, back up or open in any editor:

    ---
    kind: poem
    title: Rain on the roof
    mood: 🥰
    created: 2026-12-15T21:04:11
    updated: 2026-12-15T21:30:02
    ---
    the words...

Private by design: nothing here is ever sent to a brain, an agent or the internet, and the pet's
"do things" jobs can't read it (it lives in a hidden folder, which the doer never touches).
"Delete" moves a piece to writing/deleted/, where the page can bring it back.
"""
import json
import os
import re
import time
from datetime import datetime

import core

KINDS = {  # id: (emoji, label, a gentle start for an empty page)
    "diary": ("📔", "Diary", "Dear diary,"),
    "thought": ("💭", "Thought", "Something on my mind…"),
    "poem": ("🪶", "Poem", "Untitled poem"),
    "story": ("📖", "Story", "Once upon a time…"),
    "letter": ("✉️", "Letter", "Dear…"),
    "song": ("🎵", "Song", "Verse 1"),
    "idea": ("💡", "Idea", "What if…"),
    "gratitude": ("🙏", "Gratitude", "Today I'm thankful for…"),
    "dream": ("🌙", "Dream", "Last night I dreamt…"),
    "note": ("📝", "Note", "Note to self"),
    "blog": ("📰", "Blog post", "A title people will click"),
}
MOODS = ["", "😄", "🙂", "😌", "🥰", "😐", "😔", "😢", "😤", "😴", "🤩"]
PROMPTS = [
    "What made you smile today?", "What's something you wish someone knew about you?",
    "Write a letter to yourself one year from now.", "Describe the place you feel most at home.",
    "What are you looking forward to?", "What's been taking up space in your head lately?",
    "Write about a small moment you want to remember.", "Who made a difference to you this week?",
    "What would you do if you weren't afraid?", "Describe today in five words, then explain them.",
    "What's a song that sounds like how you feel?", "Write a poem about the view from your window.",
    "What did you learn today, big or small?", "Three things you're grateful for, and why.",
    "What's a dream you keep coming back to?", "Write the first page of a story about a lost key.",
]
MAX_CHARS = 500_000  # about a 250-page book in one piece
WRITE_XP = 10  # once a day, for writing 50 words or more
_ID = re.compile(r"^\d{8}-\d{6}(-\d+)?$")


def folder(*parts):
    d = os.path.join(core.HOME, "writing", *parts)
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(os.path.join(core.HOME, "writing"), 0o700)
    return d


def _path(pid, deleted=False):
    if not _ID.match(pid or ""):
        raise ValueError("not a writing id")
    return os.path.join(folder("deleted") if deleted else folder(), pid + ".md")


def _now():
    return datetime.now().replace(microsecond=0).isoformat()


def words(text):
    return len(re.findall(r"\S+", text or ""))


def _parse(raw, pid):
    meta, body = {}, raw
    if raw.startswith("---\n"):
        end = raw.find("\n---\n", 4)
        if end > 0:
            for line in raw[4:end].splitlines():
                k, _, v = line.partition(":")
                meta[k.strip()] = v.strip()
            body = raw[end + 5:]
    kind = meta.get("kind") if meta.get("kind") in KINDS else "thought"
    created = meta.get("created") or pid[:4] + "-" + pid[4:6] + "-" + pid[6:8] + "T00:00:00"
    return {"id": pid, "kind": kind, "title": meta.get("title", ""), "mood": meta.get("mood", ""),
            "pinned": meta.get("pinned") == "yes", "created": created, "updated": meta.get("updated", created),
            "body": body}


def _dump(e):
    clean = {k: " ".join(str(e.get(k, "")).split()) for k in ("kind", "title", "mood", "created", "updated")}
    head = "\n".join(f"{k}: {v}" for k, v in clean.items() if v)
    if e.get("pinned"):
        head += "\npinned: yes"
    return f"---\n{head}\n---\n{e['body']}"


def read(pid, deleted=False):
    with open(_path(pid, deleted), encoding="utf-8") as f:
        return _parse(f.read(), pid)


def plain(text):
    """Markdown without its marks, for list previews."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(?m)^\s{0,3}(#{1,6}|>|[-*]|\d+[.)])\s+", "", text)
    text = re.sub(r"(?m)^\s*(---|\*\*\*|```.*)\s*$", "", text)
    return re.sub(r"[*_`]+", "", text)


def _summary(e):
    text = e["body"].strip()
    return {k: e[k] for k in ("id", "kind", "title", "mood", "pinned", "created", "updated")} | {
        "words": words(text), "preview": " ".join(plain(text).split())[:160]}


def entries(deleted=False):
    """Every piece, newest first (summaries: no full text)."""
    d = folder("deleted") if deleted else folder()
    out = []
    for name in os.listdir(d):
        if name.endswith(".md") and _ID.match(name[:-3]):
            try:
                out.append(_summary(read(name[:-3], deleted)))
            except (OSError, UnicodeDecodeError):
                continue
    return sorted(out, key=lambda e: e["created"], reverse=True)


def _new_id():
    base = datetime.now().strftime("%Y%m%d-%H%M%S")
    pid, n = base, 1
    while os.path.exists(_path(pid)):
        n += 1
        pid = f"{base}-{n}"
    return pid


def save(pid=None, body="", title="", kind="thought", mood="", pinned=None):
    """Create (no id) or update a piece. Returns its summary plus any XP message."""
    body = str(body or "")
    if len(body) > MAX_CHARS:
        raise ValueError("That's too long for one piece: split it into chapters?")
    if pid:
        e = read(pid)
    else:
        if not body.strip() and not str(title).strip():
            raise ValueError("empty")
        pid = _new_id()
        e = {"id": pid, "created": _now(), "pinned": False}
    e.update(body=body, title=str(title or "")[:200], kind=kind if kind in KINDS else "thought",
             mood=mood if mood in MOODS else "", updated=_now())
    if pinned is not None:
        e["pinned"] = bool(pinned)
    path = _path(pid)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(_dump(e))
    os.replace(tmp, path)
    out = _summary(e)
    out["msgs"] = _maybe_xp(out["words"])
    return out


def _maybe_xp(n):
    """A little XP the first time you write 50+ words in a day (nothing about what you wrote)."""
    if n < 50:
        return []
    today = datetime.now().strftime("%Y-%m-%d")
    if core.settings().get("wrote_on") == today:
        return []
    core.set_setting("wrote_on", today)
    return core.award(WRITE_XP, "wrote today") or []


def delete(pid):
    """Move to writing/deleted/ (bring it back with restore)."""
    os.replace(_path(pid), _path(pid, deleted=True))
    return True


def restore(pid):
    os.replace(_path(pid, deleted=True), _path(pid))
    return True


def stats():
    es = entries()
    days = sorted({e["created"][:10] for e in es}, reverse=True)
    streak, d = 0, datetime.now().date()
    have = set(days)
    if d.isoformat() not in have:  # a streak is still alive until the day ends
        d = d.fromordinal(d.toordinal() - 1)
    while d.isoformat() in have:
        streak += 1
        d = d.fromordinal(d.toordinal() - 1)
    month = datetime.now().strftime("%Y-%m")
    return {"pieces": len(es), "words": sum(e["words"] for e in es), "streak": streak,
            "this_month": sum(1 for e in es if e["created"].startswith(month))}


def meta():
    """What the page needs to draw its pickers (and a prompt for a blank page)."""
    import characters
    rnd = int(time.time() // 86400)
    return {"kinds": [{"id": k, "emoji": v[0], "label": v[1], "hint": v[2]} for k, v in KINDS.items()],
            "moods": MOODS, "prompt": PROMPTS[rnd % len(PROMPTS)], "prompts": PROMPTS,
            "pet": characters.name(), "pet_emoji": characters.current().get("emoji", "🫧"),
            "stats": stats(), "folder": folder()}


if __name__ == "__main__":  # quick look from a terminal
    print(json.dumps(stats(), indent=2))
