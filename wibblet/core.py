"""Wibblet core: XP, levels, unlocks and daily quests shared by the pet,
the terminal, the arcade and the start page. State lives in ~/.wibblet/state.json."""
import datetime
import fcntl
import json
import re
import contextlib
import os
import random
import subprocess
import sys
import time
from contextlib import contextmanager

from wibblet import APP_DIR

HOME = os.environ.get("WIBBLET_HOME") or os.path.expanduser("~/.wibblet")  # tests point this elsewhere
STATE_FILE = os.path.join(HOME, "state.json")
LOCK_FILE = os.path.join(HOME, ".lock")
LEVEL_FILE = os.path.join(HOME, "level")  # tiny cache read by the bash prompt

PET_NAME = "Ricky"
try:
    with open(os.path.join(APP_DIR, "VERSION")) as _f:
        VERSION = _f.read().strip()
except OSError:
    VERSION = "dev"

QUEST_POOL = [
    {"id": "water", "name": "Drink water", "icon": "💧", "goal": 3, "xp": 30, "manual": True},
    {"id": "stretch", "name": "Stretch for a minute", "icon": "🤸", "goal": 1, "xp": 20, "manual": True},
    {"id": "tabs", "name": "Close 10 browser tabs", "icon": "🗂️", "goal": 1, "xp": 25, "manual": True},
    {"id": "commit_noon", "name": "Commit before noon", "icon": "🌞", "goal": 1, "xp": 40},
    {"id": "commits", "name": "Make 3 commits", "icon": "📦", "goal": 3, "xp": 40},
    {"id": "breaks", "name": "Take 2 real breaks", "icon": "🌿", "goal": 2, "xp": 30},
    {"id": "arcade", "name": "Play an arcade round", "icon": "🕹️", "goal": 1, "xp": 20},
    {"id": "pet", "name": f"Pet {PET_NAME} 5 times", "icon": "🫧", "goal": 5, "xp": 15},
    {"id": "focus", "name": "2 focus hours", "icon": "🎯", "goal": 2, "xp": 40},
]
QUESTS_BY_ID = {q["id"]: q for q in QUEST_POOL}
# not in the random pool: it's today's quest whenever a study plan has a session today
STUDY_QUEST = {"id": "study", "name": "Do today's study session", "icon": "📚", "goal": 1, "xp": 40}
QUESTS_BY_ID["study"] = STUDY_QUEST


def _pool():
    """Built-in quests plus any from enabled plugins."""
    try:
        from wibblet import plugins
        return QUEST_POOL + plugins.quests()
    except Exception:
        return QUEST_POOL


def _quest_def(quest_id):
    return QUESTS_BY_ID.get(quest_id) or next((q for q in _pool() if q["id"] == quest_id), None)


def _emit(event, **data):
    """Let plugins react (they run in the background; errors are logged, never raised)."""
    try:
        from wibblet import plugins
        plugins.emit(event, **data)
    except Exception:
        pass
SMART_XP = 35


def quest_meta(state, quest_id):
    """Quest definition; "smart" is the one Ricky's brain wrote for today."""
    if quest_id == "smart":
        sq = state.get("smart_quest") or {}
        return {"id": "smart", "name": sq.get("name", "Smart quest"), "icon": sq.get("icon", "🧠"), "goal": 1,
                "xp": SMART_XP, "manual": True, "smart": True, "why": sq.get("why", "")}
    # a quest from a plugin that has since been turned off still shows, it just can't be found
    return _quest_def(quest_id) or {"id": quest_id, "name": "Quest from a removed plugin", "icon": "🧩",
                                     "goal": 1, "xp": 5, "manual": True}
QUESTS_PER_DAY = 4

# Unlocks: level -> (key, label). The pet and start page read these.
UNLOCKS = [
    (2, "party_hat", "🎉 Party hat for Ricky"),
    (3, "shades", "😎 Cool shades"),
    (4, "bubblegum", "🍬 Bubblegum skin"),
    (5, "crown", "👑 Royal crown (replaces the hat)"),
    (6, "sparkles", "✨ Sparkle aura"),
    (8, "rainbow", "🌈 Rainbow skin"),
    (10, "wizard", "🧙 Wizard hat"),
]

RANKS = ["Sprout", "Rookie", "Explorer", "Hero", "Champion", "Legend", "Mythic"]

COMMIT_XP = 15
FOCUS_HOUR_XP = 25
BREAK_XP = 10


# ---------------------------------------------------------------- levels
# Loot stickers: (id, emoji, name, rarity). Dropped by quests, level-ups, focus sessions, bosses.
STICKERS = [
    ("cat", "🐱", "Kitty", "common"), ("dog", "🐶", "Puppy", "common"), ("frog", "🐸", "Froggo", "common"),
    ("duck", "🐥", "Chick", "common"), ("cookie", "🍪", "Cookie", "common"), ("donut", "🍩", "Donut", "common"),
    ("pizza", "🍕", "Pizza", "common"), ("taco", "🌮", "Taco", "common"), ("star", "⭐", "Star", "common"),
    ("heart", "💖", "Sparkle Heart", "common"), ("flower", "🌼", "Daisy", "common"), ("cactus", "🌵", "Cactus", "common"),
    ("rocket", "🚀", "Rocket", "common"), ("music", "🎧", "Headphones", "common"), ("plant", "🪴", "Plant", "common"),
    ("panda", "🐼", "Panda", "rare"), ("fox", "🦊", "Fox", "rare"), ("octopus", "🐙", "Octopus", "rare"),
    ("rainbow", "🌈", "Rainbow", "rare"), ("ufo", "🛸", "UFO", "rare"), ("crown", "👑", "Crown", "rare"),
    ("gem", "💎", "Gem", "rare"), ("robot", "🤖", "Robot", "rare"), ("palm", "🌴", "Palm", "rare"),
    ("drum", "🥁", "Djembe Beat", "rare"), ("ghost", "👻", "Ghosty", "rare"),
    ("unicorn", "🦄", "Unicorn", "epic"), ("dragon", "🐉", "Dragon", "epic"), ("phoenix", "🐦‍🔥", "Phoenix", "epic"),
    ("trophy", "🏆", "Golden Trophy", "epic"), ("comet", "☄️", "Comet", "epic"), ("crystal", "🔮", "Crystal Ball", "epic"),
    ("bloop", "💙", "Golden Ricky", "legendary"), ("galaxy", "🌌", "Galaxy", "legendary"),
]
STICKERS_BY_ID = {s[0]: s for s in STICKERS}
RARITY_WEIGHT = {"common": 60, "rare": 28, "epic": 10, "legendary": 2}

# Weekly bosses (Monday to Sunday). Damage comes from what you do during the week.
BOSSES = [
    {"id": "kraken", "name": "Commit Kraken", "icon": "🐙", "stat": "commits", "goal": 15,
     "how": "make 15 git commits"},
    {"id": "golem", "name": "Quest Golem", "icon": "🗿", "stat": "quests", "goal": 14,
     "how": "finish 14 daily quests"},
    {"id": "phantom", "name": "Focus Phantom", "icon": "👻", "stat": "focus", "goal": 8,
     "how": "complete 8 focus sessions"},
]
# Wallpaper scenes unlocked by beating weekly bosses, in order.
SCENES = [("classic", "Classic Wibblet Land"), ("blossom", "Cherry Blossom"), ("snow", "Snowy Wibblet Land"),
          ("autumn", "Autumn Glow"), ("candy", "Candy Land"), ("aurora", "Aurora Nights")]
SETTINGS_FILE = os.path.join(HOME, "settings.json")
SOUND_DIR = os.path.join(HOME, "sounds")
FOCUS_XP = 30


def xp_for_next(level):
    return 100 + 50 * (level - 1)


def level_info(total_xp):
    level, rest = 1, total_xp
    while rest >= xp_for_next(level):
        rest -= xp_for_next(level)
        level += 1
    need = xp_for_next(level)
    return {
        "level": level,
        "into": rest,
        "need": need,
        "pct": round(100 * rest / need, 1),
        "rank": RANKS[min((level - 1) // 2, len(RANKS) - 1)],
    }


def unlocked(level):
    return [key for lv, key, _ in UNLOCKS if level >= lv]


def next_unlock(level):
    for lv, _, label in UNLOCKS:
        if lv > level:
            return {"level": lv, "label": label}
    return None


# ---------------------------------------------------------------- storage
def _today():
    return datetime.date.today().isoformat()


def _fresh_state():
    return {
        "xp": 0,
        "history": [],
        "inbox": [],
        "day": None,
        "quests": [],
        "streak": 0,
        "last_full_day": None,
        "last_break": time.time(),
        "stats": {"commits": 0, "breaks": 0, "arcade_best": 0, "pets": 0},
        "since": _today(),
        "stickers": {},
        "boss": None,
        "scenes": ["classic"],
    }


def _roll_quests(state):
    today = _today()
    if state.get("day") == today:
        return
    # streak: did we finish every quest yesterday?
    yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    if state.get("day") == yesterday and state["quests"] and all(q["done"] for q in state["quests"]):
        state["streak"] = state.get("streak", 0) + 1
        state["stats"]["best_streak"] = max(state["stats"].get("best_streak", 0), state["streak"])
    else:
        state["streak"] = 0
    rng = random.Random(today)
    pool = _pool()
    manual = [q for q in pool if q.get("manual")]
    auto = [q for q in pool if not q.get("manual")]
    picks = [rng.choice(manual)] + rng.sample(auto, QUESTS_PER_DAY - 1)
    try:
        from wibblet import study
        if study.today_sessions():
            picks[-1] = STUDY_QUEST
    except Exception:
        pass
    state["day"] = today
    state["quests"] = [{"id": q["id"], "progress": 0, "done": False} for q in picks]


@contextmanager
def state_lock():
    """Load the state under an exclusive lock and save it on exit."""
    os.makedirs(HOME, exist_ok=True)
    with open(LOCK_FILE, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            state = _fresh_state()
            if os.path.exists(STATE_FILE):
                try:
                    with open(STATE_FILE) as f:
                        state.update(json.load(f))
                except (json.JSONDecodeError, OSError):
                    pass
            _roll_quests(state)
            yield state
            tmp = STATE_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(state, f, indent=1)
            os.replace(tmp, STATE_FILE)
            with open(LEVEL_FILE, "w") as f:
                f.write(str(level_info(state["xp"])["level"]))
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def read_state():
    """Read without rewriting the file (unless a new day needs new quests)."""
    os.makedirs(HOME, exist_ok=True)
    with open(LOCK_FILE, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        try:
            state = _fresh_state()
            if os.path.exists(STATE_FILE):
                try:
                    with open(STATE_FILE) as f:
                        state.update(json.load(f))
                except (json.JSONDecodeError, OSError):
                    pass
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
    if state.get("day") != _today():
        with state_lock() as s:  # rolls and saves today's quests
            return json.loads(json.dumps(s))
    return state


# ---------------------------------------------------------------- actions
def _push(state, kind, text):
    state["inbox"] = (state.get("inbox", []) + [{"t": time.time(), "kind": kind, "text": text}])[-30:]


def _desktop_notify(title, body):
    try:
        subprocess.Popen(["notify-send", "-a", "Wibblet", "-i", "starred", title, body],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def notify(title, body, phone=False):
    """A real desktop notification. phone=True: it's a reminder, so it may also go to the phone
    (only if phone reminders are set up; see phone.py)."""
    from wibblet import characters
    title, body = characters.named(title), characters.named(body)
    if settings().get("notify", True):
        _desktop_notify(title, body)
    if phone:
        try:
            from wibblet import phone as _phone
            _phone.push(title, body)
        except Exception:
            pass


def _bump(state, key, n=1):
    state["stats"][key] = state["stats"].get(key, 0) + n
    _tally(state, key, n)


def _tally(state, key, n=1):
    """Per-day counts for the weekly review (kept 70 days): xp, quests_done, breaks, commits..."""
    days = state.setdefault("daily", {})
    today = _today()
    days.setdefault(today, {})[key] = days.get(today, {}).get(key, 0) + n
    for old in sorted(days)[:-70]:
        days.pop(old)


# Trophy room: (id, icon, name, how, value(state, stats) -> number, goal)
TROPHIES = [
    ("first_quest", "🌱", "First Steps", "Finish your first quest", lambda s, t: t.get("quests_done", 0), 1),
    ("quests_50", "📜", "Quest Hero", "Finish 50 quests", lambda s, t: t.get("quests_done", 0), 50),
    ("quests_250", "👑", "Quest Legend", "Finish 250 quests", lambda s, t: t.get("quests_done", 0), 250),
    ("full_day", "🏆", "Perfect Day", "Finish all quests in one day", lambda s, t: t.get("full_days", 0), 1),
    ("full_days_10", "🌟", "Ten Perfect Days", "10 days with every quest done", lambda s, t: t.get("full_days", 0), 10),
    ("streak_3", "🔥", "On Fire", "A 3-day streak", lambda s, t: max(s.get("streak", 0), t.get("best_streak", 0)), 3),
    ("streak_7", "☄️", "Week of Fire", "A 7-day streak", lambda s, t: max(s.get("streak", 0), t.get("best_streak", 0)), 7),
    ("streak_30", "🌋", "Unstoppable", "A 30-day streak", lambda s, t: max(s.get("streak", 0), t.get("best_streak", 0)), 30),
    ("focus_1", "🍅", "Tomato Time", "Finish a focus session", lambda s, t: t.get("focus_sessions", 0), 1),
    ("focus_25", "🧘", "Deep Focus", "25 focus sessions", lambda s, t: t.get("focus_sessions", 0), 25),
    ("focus_100", "🛡️", "Focus Master", "100 focus sessions", lambda s, t: t.get("focus_sessions", 0), 100),
    ("commits_10", "💾", "Committed", "10 git commits", lambda s, t: t.get("commits", 0), 10),
    ("commits_100", "🚀", "Ship It", "100 git commits", lambda s, t: t.get("commits", 0), 100),
    ("boss_1", "💥", "Boss Slayer", "Defeat a weekly boss", lambda s, t: t.get("bosses", 0), 1),
    ("boss_5", "⚔️", "Boss Hunter", "Defeat 5 weekly bosses", lambda s, t: t.get("bosses", 0), 5),
    ("chapter_3", "🗺️", "Explorer", "Reach Neon City", lambda s, t: len((s.get("story") or {}).get("visited", [])), 3),
    ("all_places", "🌍", "World Traveller", "Visit all 6 places", lambda s, t: len((s.get("story") or {}).get("visited", [])), 6),
    ("season_2", "🚀", "Season Finale", "Finish a whole season of Ricky's Journey",
     lambda s, t: (s.get("story") or {}).get("season", 1) - 1, 1),
    ("stickers_10", "📒", "Sticker Fan", "Collect 10 different stickers", lambda s, t: len(s.get("stickers", {})), 10),
    ("pets_100", "🫧", "Best Friends", "Pet Ricky 100 times", lambda s, t: t.get("pets", 0), 100),
    ("breaks_20", "☕", "Break Champion", "Take 20 breaks", lambda s, t: t.get("breaks", 0), 20),
    ("todo_1", "✅", "Ticked Off", "Finish a to-do", lambda s, t: t.get("todos_done", 0), 1),
    ("todo_25", "📋", "Getting Things Done", "Finish 25 to-dos", lambda s, t: t.get("todos_done", 0), 25),
    ("todo_100", "🦾", "Task Machine", "Finish 100 to-dos", lambda s, t: t.get("todos_done", 0), 100),
    ("level_5", "⭐", "Level 5", "Reach level 5", lambda s, t: level_info(s["xp"])["level"], 5),
    ("level_10", "💫", "Level 10", "Reach level 10", lambda s, t: level_info(s["xp"])["level"], 10),
    ("level_20", "🌠", "Level 20", "Reach level 20", lambda s, t: level_info(s["xp"])["level"], 20),
    ("hop_500", "🐸", "Super Hopper", "Score 500 in Ricky Hop", lambda s, t: t.get("best", {}).get("hop", 0), 500),
    ("blaster_2000", "👾", "Word Wizard", "Score 2000 in Word Blaster", lambda s, t: t.get("best", {}).get("blaster", 0), 2000),
    ("fish_150", "🎣", "Captain's Friend", "Score 150 in Harbour Fishing", lambda s, t: t.get("best", {}).get("fishing", 0), 150),
    ("sled_cabin", "🛷", "Storm Beater", "Reach the cabin in Peak Sled Dash", lambda s, t: t.get("best", {}).get("sled", 0), 300),
]


def trophies(state=None):
    s = state or read_state()
    t = s.get("stats", {})
    got_at = s.get("trophies", {})
    out = []
    for tid, icon, name, how, fn, goal in TROPHIES:
        try:
            v = fn(s, t)
        except Exception:
            v = 0
        out.append({"id": tid, "icon": icon, "name": name, "how": how, "value": min(v, goal), "goal": goal,
                    "got": v >= goal, "when": got_at.get(tid)})
    return out


def _check_trophies(state):
    """Celebrate trophies the moment they're earned."""
    have = state.setdefault("trophies", {})
    msgs = []
    for tr in trophies(state):
        if tr["got"] and tr["id"] not in have:
            have[tr["id"]] = _today()
            line = f"🏆 Trophy unlocked: {tr['icon']} {tr['name']}!"
            _push(state, "trophy", line)
            msgs.append(line)
            notify("🏆 Trophy unlocked!", f"{tr['icon']} {tr['name']}: {tr['how']}")
    return msgs


def _award(state, xp, reason):
    before = level_info(state["xp"])["level"]
    state["xp"] += xp
    _tally(state, "xp", xp)
    state["history"] = (state.get("history", []) + [{"t": time.time(), "xp": xp, "reason": reason}])[-40:]
    after = level_info(state["xp"])["level"]
    msgs = [f"+{xp} XP  {reason}"]
    msgs += _story_step(state, xp)
    if after > before:
        line = f"LEVEL UP! You are now level {after}!"
        new = [label for lv, _, label in UNLOCKS if before < lv <= after]
        if new:
            line += "  Unlocked: " + ", ".join(new)
        msgs.append(line)
        _push(state, "levelup", line)
        _desktop_notify(f"🎉 Level {after}!", line)
        _emit("level_up", level=after)
        msgs += _drop_sticker(state, "level up", min_rarity="rare")
    else:
        _push(state, "xp", msgs[0])
    return msgs + _check_trophies(state)


def _progress(state, quest_id, n=1):
    msgs = []
    for q in state["quests"]:
        if q["id"] != quest_id or q["done"]:
            continue
        meta = quest_meta(state, quest_id)
        q["progress"] = min(meta["goal"], q["progress"] + n)
        if q["progress"] >= meta["goal"]:
            q["done"] = True
            _bump(state, "quests_done")
            text = f"Quest complete: {meta['icon']} {meta['name']}"
            _push(state, "quest", text)
            _emit("quest_done", id=quest_id, name=meta["name"])
            msgs.append(text)
            msgs += _award(state, meta["xp"], f"quest: {meta['name']}")
            msgs += _drop_sticker(state, "quest")
            msgs += _boss_hit(state, "quests")
            if all(x["done"] for x in state["quests"]):
                _bump(state, "full_days")
                msgs += _award(state, 50, "ALL daily quests done! 🏆")
                _desktop_notify("🏆 All quests done!", "Bonus +50 XP. You're on fire.")
    return msgs


def award(xp, reason):
    with state_lock() as s:
        return _award(s, xp, reason)


# ---------------------------------------------------------------- to-do list (you, Claude, or Ricky add to it)
TODO_FILE = os.path.join(HOME, "todos.json")
TODO_XP = 10
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def parse_due(s):
    """'today', 'tomorrow', 'fri', 'friday', 'in 3 days', 'next week', '2026-12-24' -> ISO date (or None)."""
    if not s:
        return None
    s = str(s).strip().lower()
    today = datetime.date.today()
    try:
        return datetime.date.fromisoformat(s[:10]).isoformat()
    except ValueError:
        pass
    if s in ("today", "tonight"):
        return today.isoformat()
    if s in ("tomorrow", "tmr", "tmrw"):
        return (today + datetime.timedelta(days=1)).isoformat()
    if s == "next week":
        return (today + datetime.timedelta(days=7)).isoformat()
    m = re.match(r"in (\d+) (day|days|week|weeks)$", s)
    if m:
        n = int(m.group(1)) * (7 if m.group(2).startswith("week") else 1)
        return (today + datetime.timedelta(days=n)).isoformat()
    for i, d in enumerate(WEEKDAYS):
        if s.replace("next ", "") in (d, d[:3]):
            ahead = (i - today.weekday()) % 7
            if s.startswith("next ") and ahead == 0:
                ahead = 7
            return (today + datetime.timedelta(days=ahead)).isoformat()
    return None


@contextlib.contextmanager
def _todo_lock():
    with open(TODO_FILE + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(TODO_FILE) as f:
                items = json.load(f)
        except (OSError, ValueError):
            items = []
        box = {"items": items}
        yield box
        tmp = TODO_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(box["items"], f, indent=1, ensure_ascii=False)
        os.replace(tmp, TODO_FILE)


def todos(include_done=False):
    """Open to-dos first: overdue / soonest due, then undated, oldest first. Done ones (last 7 days) after."""
    try:
        with open(TODO_FILE) as f:
            items = json.load(f)
    except (OSError, ValueError):
        items = []
    today = datetime.date.today()
    for t in items:
        t["days"] = (datetime.date.fromisoformat(t["due"]) - today).days if t.get("due") else None
    open_ = sorted((t for t in items if not t.get("done")),
                   key=lambda t: (t["due"] is None, t.get("due") or "", t["created"]))
    if not include_done:
        return open_
    week = time.time() - 7 * 86400
    return open_ + sorted((t for t in items if t.get("done") and t["done"] > week), key=lambda t: -t["done"])


def add_todo(text, due=None, source="you", note=""):
    text = " ".join(str(text).split())[:120]
    if not text:
        raise ValueError("empty to-do")
    with _todo_lock() as box:
        nid = max([t["id"] for t in box["items"]] + [0]) + 1
        item = {"id": nid, "text": text, "due": parse_due(due) if due else None, "source": source,
                "note": str(note)[:300], "created": time.time(), "done": None}
        box["items"].append(item)
        box["items"] = [t for t in box["items"] if not t.get("done") or t["done"] > time.time() - 30 * 86400]
    due = item["due"]
    return {**item, "days": (datetime.date.fromisoformat(due) - datetime.date.today()).days if due else None}


def complete_todo(tid):
    with _todo_lock() as box:
        hit = next((t for t in box["items"] if t["id"] == int(tid) and not t.get("done")), None)
        if not hit:
            return None, []
        hit["done"] = time.time()
    with state_lock() as s:
        _bump(s, "todos_done")
        msgs = _award(s, TODO_XP, f"done: {hit['text'][:40]}")
    _emit("todo_done", text=hit["text"], source=hit.get("source", "you"))
    if hit.get("source") == "study":
        msgs += progress("study")
    return hit, msgs


def remove_todo(tid):
    with _todo_lock() as box:
        n = len(box["items"])
        box["items"] = [t for t in box["items"] if t["id"] != int(tid)]
        return len(box["items"]) < n


def progress(quest_id, n=1):
    with state_lock() as s:
        return _progress(s, quest_id, n)


def on_commit():
    with state_lock() as s:
        _bump(s, "commits")
        msgs = _award(s, COMMIT_XP, "git commit")
        msgs += _progress(s, "commits")
        msgs += _boss_hit(s, "commits")
        if datetime.datetime.now().hour < 12:
            msgs += _progress(s, "commit_noon")
        return msgs


def on_break():
    with state_lock() as s:
        s["last_break"] = time.time()
        _bump(s, "breaks")
        return _award(s, BREAK_XP, "took a break") + _progress(s, "breaks")


def on_focus_hour():
    with state_lock() as s:
        return _award(s, FOCUS_HOUR_XP, "an hour of focus") + _progress(s, "focus")


def on_pet():
    with state_lock() as s:
        s["stats"]["pets"] = s["stats"].get("pets", 0) + 1
        return _progress(s, "pet")


def on_arcade(score):
    with state_lock() as s:
        best = s["stats"].get("arcade_best", 0)
        msgs = []
        if score > best:
            s["stats"]["arcade_best"] = score
            msgs.append(f"NEW HIGH SCORE: {score}!")
        xp = max(5, min(50, score))
        return msgs + _award(s, xp, f"arcade score {score}") + _progress(s, "arcade")


# Desktop activities: score -> XP, with a daily XP cap per game so it stays fair.
GAMES = {
    # name: (points per XP, min XP, counts as arcade quest)
    "bubble": (8, 5, True),
    "hop": (6, 5, True),
    "memory": (4, 5, True),
    "blaster": (6, 5, True),
    "doodle": (1, 10, False),
    "wheel": (1, 10, False),
    "fortune": (1, 2, False),
    "fishing": (6, 5, True),   # story games: good scores also push Ricky's journey forward
    "sled": (7, 5, True),
}
STORY_GAMES = {"fishing": 150, "sled": 250}  # score for a bonus journey boost
GAME_DAILY_CAP = 80


def on_game(game, score):
    if game not in GAMES:
        return []
    per, min_xp, arcade = GAMES[game]
    score = max(0, min(int(score), 100000))
    with state_lock() as s:
        today = _today()
        caps = s.get("game_xp", {})
        if caps.get("day") != today:
            caps = {"day": today}
        used = caps.get(game, 0)
        cap = 10 if game == "fortune" else GAME_DAILY_CAP
        xp = min(max(min_xp, score // per), 40, cap - used)
        msgs = []
        if game in ("bubble", "hop", "memory", "blaster", "fishing", "sled"):
            best = s["stats"].setdefault("best", {})
            if score > best.get(game, 0):
                best[game] = score
                msgs.append(f"NEW BEST in {game}: {score}! 🏅")
        if xp > 0:
            caps[game] = used + xp
            msgs += _award(s, xp, f"played {game}")
        else:
            msgs.append("Daily XP for this game is maxed. Play for fun! 🎈")
        if game in STORY_GAMES and score >= STORY_GAMES[game] and caps.get(game + "_story", 0) < 2:
            caps[game + "_story"] = caps.get(game + "_story", 0) + 1  # twice a day per game
            msgs.append("🗺️ +20 journey steps! Ricky moves closer to the next place.")
            msgs += _story_step(s, 20)
        s["game_xp"] = caps
        if arcade:
            msgs += _progress(s, "arcade")
        if game == "wheel" and time.time() - s.get("last_break", 0) > 20 * 60:
            s["last_break"] = time.time()  # a wheel break feeds Ricky too
            msgs += _progress(s, "breaks")
        return msgs


def _drop_sticker(state, reason, min_rarity=None, rarity=None):
    order = ["common", "rare", "epic", "legendary"]
    pool = [x for x in STICKERS if (rarity and x[3] == rarity) or
            (not rarity and (not min_rarity or order.index(x[3]) >= order.index(min_rarity)))]
    sid, emoji, name, rar = random.choices(pool, weights=[RARITY_WEIGHT[x[3]] for x in pool])[0]
    got = state.setdefault("stickers", {})
    new = sid not in got
    got[sid] = got.get(sid, 0) + 1
    text = f"🎁 Loot drop! {emoji} {name} ({rar}{', NEW!' if new else ''})"
    _push(state, "loot", text)
    return [text]


def _week():
    y, w, _ = datetime.date.today().isocalendar()
    return f"{y}-W{w:02d}"


def _current_boss(state):
    week = _week()
    b = state.get("boss")
    if not b or b.get("week") != week:
        y, w = map(int, week.replace("-W", " ").split())
        meta = BOSSES[(y * 53 + w) % len(BOSSES)]
        b = {"week": week, "id": meta["id"], "damage": 0, "beaten": False}
        state["boss"] = b
    return b


def _boss_hit(state, stat, n=1):
    b = _current_boss(state)
    meta = next(m for m in BOSSES if m["id"] == b["id"])
    if b["beaten"] or meta["stat"] != stat:
        return []
    b["damage"] = min(meta["goal"], b["damage"] + n)
    if b["damage"] < meta["goal"]:
        return []
    b["beaten"] = True
    _bump(state, "bosses")
    msgs = [f"💥 You defeated the {meta['icon']} {meta['name']}!"]
    _push(state, "boss", msgs[0])
    msgs += _award(state, 100, f"beat the {meta['name']}")
    msgs += _drop_sticker(state, "boss", min_rarity="epic")
    have = state.setdefault("scenes", ["classic"])
    nxt = next((sid for sid, _ in SCENES if sid not in have), None)
    if nxt:
        have.append(nxt)
        name = dict(SCENES)[nxt]
        line = f"🖼️ New wallpaper unlocked: {name}! Pick it in the sticker album."
        _push(state, "scene", line)
        _desktop_notify("🖼️ New wallpaper unlocked!", name)
        msgs.append(line)
    return msgs


def boss_info(state=None):
    s = state or read_state()
    b = dict(_current_boss(s))
    meta = next(m for m in BOSSES if m["id"] == b["id"])
    end = datetime.date.today() + datetime.timedelta(days=6 - datetime.date.today().weekday())
    return {**meta, **b, "hp": meta["goal"] - b["damage"], "days_left": (end - datetime.date.today()).days}


def on_focus_session(minutes=25):
    with state_lock() as s:
        _bump(s, "focus_sessions")
        msgs = _award(s, FOCUS_XP, f"{minutes} min focus session 🍅")
        msgs += _progress(s, "focus")
        msgs += _drop_sticker(s, "focus")
        msgs += _boss_hit(s, "focus")
        return msgs


def day_number(state=None):
    s = state or read_state()
    try:
        since = datetime.date.fromisoformat(s.get("since") or _today())
    except ValueError:
        since = datetime.date.today()
    return (datetime.date.today() - since).days + 1


def ensure_since():
    with state_lock() as s:
        s.setdefault("since", _today())
        s.setdefault("stickers", {})
        s.setdefault("scenes", ["classic"])
        _current_boss(s)


# ---------------------------------------------------------------- Ricky's Journey (story mode)
PLACES = {
    "village": ("Pepperleaf Village", "🛖"), "forest": ("Whispering Forest", "🌲"), "city": ("Neon City", "🏙️"),
    "harbour": ("Sunny Harbour", "⛵"), "mountains": ("Frosty Peaks", "🏔️"), "space": ("The Star Garden", "🚀"),
    "meadow": ("Wibblet Land", "🌈"),
}
# (place, title, story, things Ricky says while he's there, XP to reach the next chapter)
STORY = [
    ("village", "Home in Pepperleaf Village",
     "Ricky lives in Pepperleaf Village, where the cocoa trees whisper and everybody waves hello. "
     "One windy morning a paper kite crash-lands at his door. Tied to it is an old map with a glowing note: "
     "\u201cFind the Star Seed at the top of the world.\u201d Ricky packs a bag of plantain chips and steps onto the road.",
     ["Grandma Akosua says the road starts at the big baobab 🌳", "This kite map smells like adventure... 🗺️",
      "Every quest you finish is a step on my journey! 👣", "The goats are cheering for us 🐐",
      "Plantain chips: packed. Courage: packed. Let's go! 🎒"], 120),
    ("forest", "The Whispering Forest",
     "The trees here are so tall they tickle the clouds. A tiny firefly called Blink offers to light the way, "
     "but only if Ricky promises to keep going, even when it gets dark.",
     ["Did that tree just whisper my name? 🌲", "Blink the firefly is lighting our path ✨",
      "Shh... a deer is watching us 🦌", "Keep going, even when it's dark. That's the promise! 💪"], 160),
    ("city", "Neon City",
     "Honk honk! Buses, music, food stalls and a million lights. Ricky gets a little lost, makes friends with a taxi "
     "driver called Kofi, and spots the next clue on a giant billboard: \u201cThe Star Seed sails from Sunny Harbour.\u201d",
     ["So many lights! 🏙️", "Kofi the taxi driver says hi! 🚕", "The buses here play music 🎶",
      "Mmm, something smells like kelewele 🤤", "City tip: look up. The billboards hide clues 👀"], 200),
    ("harbour", "Sunny Harbour",
     "Salty wind, squawking seagulls and boats of every colour. Captain Ama lets Ricky ride her fishing boat across "
     "the bay, as long as he helps pull in the nets.",
     ["Ahoy! ⛵", "The seagulls keep stealing my chips 😤", "Captain Ama says: pull, Ricky, pull! 🎣",
      "I can see the Frosty Peaks across the water 🏔️"], 220),
    ("mountains", "Frosty Peaks",
     "Brrr! Snow for the very first time! Ricky climbs step by step, with a friendly yeti called Mumu carrying the "
     "snacks. At the very top, something is glowing under the snow...",
     ["SNOW! It's so cold and fluffy ❄️", "Mumu the yeti gives the best hugs 🤗", "One more step... and another 🧗",
      "Something is glowing at the top... ✨"], 260),
    ("space", "The Star Garden",
     "It's the Star Seed! The moment Ricky touches it, WHOOSH, a rocket made of stardust carries him into space. "
     "He plants the seed among the planets and a brand-new star blinks on. It's named after YOU.",
     ["We're in SPACE! 🚀", "Floating is fun! Wheee 🌌", "Hi, aliens! 👽", "That new star is yours. Look up tonight ⭐"], 300),
    ("village", "Home Sweet Home",
     "Ricky floats back down to Pepperleaf Village. Everyone runs out to hear the story, and the new star twinkles over "
     "the village every night. But Grandma Akosua just smiles: \u201cThere's another map in that kite, you know...\u201d",
     ["Home sweet home 🏡", "Everyone wants to hear the story!", "Another map?! Here we go again 😄"], 150),
]


def _story(state):
    return state.setdefault("story", {"chapter": 0, "steps": 0, "season": 1, "visited": ["village"]})


def _story_step(state, xp):
    st = _story(state)
    st["steps"] += xp
    msgs = []
    while st["steps"] >= STORY[st["chapter"]][4]:
        st["steps"] -= STORY[st["chapter"]][4]
        st["chapter"] += 1
        if st["chapter"] >= len(STORY):  # season finale done: a new season starts on the road again
            st["chapter"], st["season"] = 1, st.get("season", 1) + 1
        place, title = STORY[st["chapter"]][0], STORY[st["chapter"]][1]
        if place not in st["visited"]:
            st["visited"].append(place)
        line = f"📖 New chapter! {PLACES[place][1]} {title}"
        _push(state, "story", line)
        msgs.append(line)
        if settings().get("place_view") not in (None, place):
            set_setting("place_view", None)  # follow the story to the new place
        try:  # repaint the wallpaper as the new place (takes ~20 s, in the background)
            subprocess.Popen([sys.executable, os.path.join(HOME, "desktop", "wallpaper.py"), "--apply", "--place", place],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass
    return msgs


def current_place(state=None):
    s = state or read_state()
    st = s.get("story") or {"chapter": 0, "visited": ["village"]}
    view = settings().get("place_view")
    if view and (view in st.get("visited", []) or view == "meadow"):
        return view
    return STORY[st["chapter"]][0]


def story_info(state=None):
    s = state or read_state()
    st = s.get("story") or {"chapter": 0, "steps": 0, "season": 1, "visited": ["village"]}
    i = st["chapter"]
    place, title, text, lines, goal = STORY[i]
    nxt = STORY[(i + 1) % len(STORY)] if i + 1 < len(STORY) else STORY[1]
    return {
        "chapter": i, "number": i + 1, "season": st.get("season", 1), "title": title, "text": text, "lines": lines,
        "place": place, "place_name": PLACES[place][0], "emoji": PLACES[place][1],
        "steps": st["steps"], "goal": goal, "frac": min(1.0, st["steps"] / goal),
        "next_place": nxt[0], "next_name": PLACES[nxt[0]][0], "next_emoji": PLACES[nxt[0]][1],
        "visited": st.get("visited", ["village"]), "showing": current_place(s),
        "chapters": [{"n": k + 1, "title": c[1], "place": c[0], "emoji": PLACES[c[0]][1],
                      "status": "done" if k < i or st.get("season", 1) > 1 else "current" if k == i else "locked"}
                     for k, c in enumerate(STORY)],
    }


# ---------------------------------------------------------------- settings + sounds
def geocode(q):
    """Look up a city (Open-Meteo, free, no key). Returns {"name","country","lat","lon"} or None.
    Raises OSError when offline."""
    import urllib.parse
    import urllib.request
    url = "https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + urllib.parse.quote(q.strip())
    with urllib.request.urlopen(url, timeout=15) as r:
        hit = (json.load(r).get("results") or [None])[0]
    if not hit:
        return None
    return {"name": hit["name"], "country": hit.get("country", ""), "lat": hit["latitude"], "lon": hit["longitude"]}


def apply_dark(on):
    """Switch dark mode: setting, system colour scheme, wallpaper sky, and restart the widgets."""
    set_setting("dark", bool(on))
    try:  # remember the look before Wibblet first changes it
        sys.path.insert(0, APP_DIR)  # snapshot.py is a program next to pet.py
        import snapshot
        snapshot.save()
    except Exception:
        pass
    subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "color-scheme",
                    "prefer-dark" if on else "default"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wp = os.path.join(HOME, "desktop", "wallpaper.py")
    if os.path.exists(wp) and settings().get("install_mode", "full") == "full":  # only the fun desktop owns the wallpaper
        subprocess.Popen([sys.executable, wp, "--apply"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    subprocess.run(["pkill", "-f", r"^(/usr/bin/)?python3 .*/\.wibblet/app/widgets\.py$"])
    fw = os.path.expanduser("~/.local/bin/fun-widgets")
    if os.path.exists(fw):
        time.sleep(0.8)
        subprocess.Popen([fw], start_new_session=True)


TOKEN_FILE = os.path.join(HOME, "secrets", "api.token")


def api_token():
    """Secret for programs talking to Ricky's local server (MCP, hooks, fun, VS Code). Made once, 0600."""
    try:
        with open(TOKEN_FILE) as f:
            t = f.read().strip()
        if t:
            return t
    except OSError:
        pass
    import secrets as _secrets
    os.makedirs(os.path.dirname(TOKEN_FILE), mode=0o700, exist_ok=True)
    t = _secrets.token_urlsafe(32)
    fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(t)
    return t


def pet_post(path, payload=None, timeout=3, url=None):
    """POST to Ricky's local server with the token. Returns the JSON reply, or None if Ricky isn't running."""
    import urllib.request
    url = url or os.environ.get("WIBBLET_PET_URL", "http://127.0.0.1:7777")
    try:
        req = urllib.request.Request(url + path, data=json.dumps(payload or {}).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "X-Wibblet-Token": api_token()})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except Exception:
        return None


def settings():
    try:
        with open(SETTINGS_FILE) as f:
            return {"sounds": True, "scene": "classic", **json.load(f)}
    except (OSError, ValueError):
        return {"sounds": True, "scene": "classic"}


def set_setting(key, value):
    s = settings()
    s[key] = value
    os.makedirs(HOME, exist_ok=True)
    tmp = SETTINGS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, indent=1)
    os.replace(tmp, SETTINGS_FILE)
    return s


def sound(name):
    """Play a short Wibblet sound (pop, chime, boing, levelup, loot, plug, tick, done) unless muted."""
    if not settings().get("sounds", True):
        return
    path = os.path.join(SOUND_DIR, f"{name}.wav")
    if not os.path.exists(path):
        return
    for player in ("paplay", "pw-play", "aplay"):
        try:
            subprocess.Popen([player, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except OSError:
            continue


def ensure_study_quest():
    """A study plan was just made with a session today: swap an untouched automatic quest for 📚."""
    with state_lock() as s:
        if any(q["id"] == "study" for q in s["quests"]):
            return False
        slot = next((i for i, q in enumerate(s["quests"]) if not q["done"] and not q["progress"]
                     and not (_quest_def(q["id"]) or {}).get("manual")), None)
        if slot is None:
            return False
        s["quests"][slot] = {"id": "study", "progress": 0, "done": False}
        return True


def manual_quest(quest_id):
    meta = _quest_def(quest_id)
    if quest_id != "smart" and (not meta or not meta.get("manual")):
        return []
    return progress(quest_id)


def set_smart_quest(name, icon, why=""):
    """Put today's smart quest in the manual-quest slot (if that slot isn't done yet)."""
    with state_lock() as s:
        if s.get("smart_day") == _today():
            return False
        slot = next((i for i, q in enumerate(s["quests"])
                     if (q["id"] == "smart" or (_quest_def(q["id"]) or {}).get("manual")) and not q["done"]), None)
        if slot is None:
            return False
        s["smart_quest"] = {"name": name[:48], "icon": icon[:4] or "🧠", "why": why[:160]}
        s["smart_day"] = _today()
        s["quests"][slot] = {"id": "smart", "progress": 0, "done": False}
        _push(s, "quest", f"🧠 New smart quest: {icon} {name}")
        return True


def public_state():
    """Everything the start page needs, in one JSON-friendly dict."""
    s = read_state()
    info = level_info(s["xp"])
    quests = []
    for q in s["quests"]:
        meta = quest_meta(s, q["id"])
        quests.append({**meta, **q})
    return {
        "xp": s["xp"],
        **info,
        "unlocked": unlocked(info["level"]),
        "next_unlock": next_unlock(info["level"]),
        "quests": quests,
        "streak": s.get("streak", 0),
        "stats": s["stats"],
        "history": s["history"][-8:][::-1],
        "battery": battery(),
        "pet_name": __import__("wibblet.characters", fromlist=["x"]).name(),
        "stickers": s.get("stickers", {}),
        "sticker_catalog": [{"id": a, "emoji": b, "name": c, "rarity": d} for a, b, c, d in STICKERS],
        "boss_week": boss_info(s),
        "scenes": [{"id": i, "name": n, "unlocked": i in s.get("scenes", ["classic"])} for i, n in SCENES],
        "scene": settings().get("scene", "classic"),
        "day_number": day_number(s),
        "story": story_info(s),
        "trophies": trophies(s),
    }


# ---------------------------------------------------------------- battery boss
def battery():
    base = "/sys/class/power_supply"
    try:
        for name in sorted(os.listdir(base)):
            if name.startswith("BAT"):
                with open(f"{base}/{name}/capacity") as f:
                    cap = int(f.read().strip())
                with open(f"{base}/{name}/status") as f:
                    status = f.read().strip()
                return {"hp": cap, "status": status, "boss": "Drainzilla"}
    except OSError:
        pass
    return None
