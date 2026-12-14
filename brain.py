"""Ricky's brain: Google Gemini (your own free API key) for chat, smart quests, nudges and a diary.

What gets sent to Gemini: the time, your level/quests/streak, the story chapter, deadline names
and dates, upcoming calendar event titles, the weather, how many minutes you spent in each *kind*
of app today (code, browser, chat...), and what you type in the chat. Never window titles,
file contents, screenshots or the music you play. The key lives in ~/.funbox/secrets (only you
can read it) and is sent in a request header, never in a URL.
"""
import datetime
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request

import core

API = "https://generativelanguage.googleapis.com/v1beta"
SECRETS = os.path.join(core.HOME, "secrets")
KEY_FILE = os.path.join(SECRETS, "gemini.key")
USAGE_FILE = os.path.join(core.HOME, "brain_usage.json")
ACTIVITY_FILE = os.path.join(core.HOME, "activity.json")
CHAT_FILE = os.path.join(core.HOME, "chat.json")
DIARY_DIR = os.path.join(core.HOME, "diary")
DAILY_CAP = 180          # requests per day, well under the free tier
MIN_GAP = 2.0            # seconds between requests
_lock = threading.Lock()
_last_call = [0.0]
_cooldown = [0.0]


class BrainError(Exception):
    pass


# ---------------------------------------------------------------- key + model
def key():
    try:
        with open(KEY_FILE) as f:
            return f.read().strip() or None
    except OSError:
        return None


def connected():
    return bool(key()) and core.settings().get("brain", True)


def save_key(k):
    os.makedirs(SECRETS, mode=0o700, exist_ok=True)
    os.chmod(SECRETS, 0o700)
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(k.strip())


def forget():
    try:
        os.remove(KEY_FILE)
    except OSError:
        pass
    core.set_setting("brain_model", None)


def _request(path, body=None, k=None, timeout=40, retry=True):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"x-goog-api-key": k or key() or "", "Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        if e.code == 429:
            _cooldown[0] = time.time() + 600
            raise BrainError("I'm out of brain juice for a bit (Gemini free-tier limit). Try again later! 😴")
        if e.code in (400, 401, 403) and "API key" in msg:
            raise BrainError("Gemini didn't accept that key 🔑")
        if e.code in (500, 502, 503, 504):
            if retry:
                time.sleep(3)
                return _request(path, body, k, timeout, retry=False)
            raise BrainError("Gemini is busy right now (Google's side). I'll try again later 🧠💤")
        raise BrainError(f"Gemini error {e.code}: {msg[:120]}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        slow = isinstance(e, TimeoutError) or "timed out" in str(e)
        if slow and retry:  # Google is just slow sometimes: give it one more go
            return _request(path, body, k, timeout, retry=False)
        raise BrainError("Gemini is too slow right now. I'll try again soon 🐢" if slow
                         else "I can't reach Gemini right now (offline?) 📡")


def pick_model(k=None):
    """Ask Google which models this key can use and pick a fast 'flash' one."""
    data = _request("/models?pageSize=200", k=k)
    names = []
    for m in data.get("models", []):
        name = m.get("name", "").split("/", 1)[-1]
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if any(bad in name for bad in ("image", "tts", "audio", "live", "embed", "vision", "thinking", "learnlm",
                                       "robotics", "computer")):
            continue
        if "gemini" in name and "flash" in name:
            names.append(name)

    def rank(n):
        ver = [float(x) for x in re.findall(r"gemini-(\d+(?:\.\d+)?)", n)] or [0]
        return ("preview" not in n and "exp" not in n, ver[0], "lite" not in n, "latest" not in n)
    if not names:
        raise BrainError("This key can't use any Gemini Flash model 🤔")
    return sorted(names, key=rank)[-1]


def model():
    m = core.settings().get("brain_model")
    if not m:
        m = pick_model()
        core.set_setting("brain_model", m)
    return m


def _budget_ok():
    today = datetime.date.today().isoformat()
    try:
        with open(USAGE_FILE) as f:
            u = json.load(f)
    except (OSError, ValueError):
        u = {}
    if u.get("day") != today:
        u = {"day": today, "n": 0}
    if u["n"] >= DAILY_CAP:
        return False
    u["n"] += 1
    with open(USAGE_FILE, "w") as f:
        json.dump(u, f)
    return True


def generate(system, contents, as_json=False, temperature=0.9, timeout=40):
    """One Gemini call. contents: [("user"|"model", text), ...]"""
    if not key():
        raise BrainError("My brain isn't connected yet. Right-click me → 🧠 Connect Gemini")
    if time.time() < _cooldown[0]:
        raise BrainError("I'm resting my brain for a few minutes 😴")
    with _lock:
        if not _budget_ok():
            raise BrainError("I've thought a LOT today. Brain recharges tomorrow 🔋")
        wait = MIN_GAP - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
    cfg = {"temperature": temperature, "maxOutputTokens": 2048}
    if as_json:
        cfg["responseMimeType"] = "application/json"
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": r, "parts": [{"text": t}]} for r, t in contents],
            "generationConfig": cfg}
    try:
        data = _request(f"/models/{model()}:generateContent", body, timeout=timeout)
    except BrainError as e:
        if "404" in str(e) or "not found" in str(e).lower():  # model retired: pick again next time
            core.set_setting("brain_model", None)
        raise
    try:
        parts = data["candidates"][0]["content"]["parts"]
        out = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    except (KeyError, IndexError):
        out = ""
    if not out:
        raise BrainError("Hmm, my brain went blank. Ask me again? 🫧")
    if as_json:
        m = re.search(r"\{.*\}", out, re.S)
        try:
            return json.loads(m.group(0) if m else out)
        except ValueError:
            raise BrainError("My brain mumbled something odd 🤪")
    return out


# ---------------------------------------------------------------- what kind of app is in front
CATEGORIES = [
    ("code", ("code", "vscodium", "jetbrains", "android-studio", "terminal", "kgx", "tilix", "kitty", "alacritty",
              "wezterm", "ptyxis", "zed", "sublime", "cursor", "gedit", "texteditor", "postman", "dbeaver")),
    ("docs", ("libreoffice", "evince", "papers", "okular", "obsidian", "notion", "xournal", "zotero", "onlyoffice",
              "wps")),
    ("design", ("figma", "gimp", "inkscape", "blender", "krita", "pinta", "kdenlive", "shotcut", "freeshow")),
    ("chat", ("slack", "discord", "telegram", "whatsapp", "signal", "teams", "zoom", "element", "thunderbird",
              "geary", "evolution")),
    ("media", ("spotify", "rhythmbox", "vlc", "totem", "mpv", "celluloid", "showtime", "music")),
    ("browser", ("chrome", "chromium", "firefox", "brave", "edge", "opera", "vivaldi", "epiphany")),
    ("games", ("steam", "lutris", "heroic", "minecraft", "retroarch")),
    ("files", ("nautilus", "files", "file-roller")),
]
CAT_LABEL = {"code": "coding", "docs": "documents", "design": "design/media making", "chat": "chat & email",
             "media": "music/video", "browser": "browser", "games": "games", "files": "files", "other": "other apps"}


def categorize(wm_class):
    c = (wm_class or "").lower()
    if not c:
        return None
    if c.startswith("crx_"):  # Chrome "app" windows (Funbox games, YouTube Music...)
        return "media"
    for cat, keys in CATEGORIES:
        if any(k in c for k in keys):
            return cat
    return "other"


class Activity:
    """Minutes per kind of app per day, plus how long the current stretch has lasted."""

    def __init__(self):
        try:
            with open(ACTIVITY_FILE) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}
        self.cur, self.since, self.last = None, time.time(), time.time()
        self.dirty = 0

    def record(self, cat, idle=False):
        now = time.time()
        dt = min(60, now - self.last)
        self.last = now
        if idle or not cat:
            self.cur, self.since = None, now
            return
        if cat != self.cur:
            self.cur, self.since = cat, now
        day = datetime.date.today().isoformat()
        d = self.data.setdefault(day, {})
        d[cat] = d.get(cat, 0) + dt
        self.dirty += dt
        if self.dirty > 60:
            self.save()

    def save(self):
        self.dirty = 0
        keep = sorted(self.data)[-14:]
        self.data = {k: self.data[k] for k in keep}
        with open(ACTIVITY_FILE, "w") as f:
            json.dump(self.data, f)

    def stretch(self):
        return (self.cur, (time.time() - self.since) / 60)

    def summary(self, day=None):
        d = self.data.get(day or datetime.date.today().isoformat(), {})
        parts = [f"{CAT_LABEL.get(c, c)} {int(s // 60)} min" for c, s in sorted(d.items(), key=lambda x: -x[1])
                 if s >= 60]
        return ", ".join(parts) or "not much screen time tracked yet"


# ---------------------------------------------------------------- context Ricky knows about
def _deadlines():
    try:
        with open(os.path.join(core.HOME, "deadlines.json")) as f:
            items = json.load(f)
    except (OSError, ValueError):
        return []
    today = datetime.date.today()
    out = []
    for d in sorted(items, key=lambda x: x["date"]):
        days = (datetime.date.fromisoformat(d["date"]) - today).days
        if days >= -1:
            out.append(f"{d['name']} ({'today' if days == 0 else 'overdue' if days < 0 else f'in {days} days'})")
    return out[:5]


def _events():
    try:
        with open(os.path.join(core.HOME, "calendar-cache.json")) as f:
            evs = json.load(f)
    except (OSError, ValueError):
        return []
    now = time.time()
    out = []
    for e in evs:
        if e["start"] >= now - 3600 and e["start"] < now + 3 * 86400:
            when = datetime.datetime.fromtimestamp(e["start"]).strftime("%a %H:%M" if not e.get("allday") else "%a")
            out.append(f"{e['title']} ({when})")
    return out[:5]


def _when(days):
    if days is None:
        return ""
    return " (due today)" if days == 0 else " (OVERDUE)" if days < 0 else f" (due in {days} days)"


def context(activity=None):
    st = core.public_state()
    story = st["story"]
    w = None
    try:
        with open(os.path.join(core.HOME, "weather.json")) as f:
            w = json.load(f)
    except (OSError, ValueError):
        pass
    quests = "; ".join(q["name"] + (" DONE" if q["done"] else f" {q['progress']}/{q['goal']}")
                       for q in st["quests"])
    lines = [
        f"Now: {datetime.datetime.now().strftime('%A %d %B %Y, %H:%M')} (local time).",
        f"Level {st['level']} {st['rank']}, {st['xp']} XP, quest streak {st['streak']} days, Funbox day {st['day_number']}.",
        f"Today's quests: {quests}.",
        f"Story: chapter {story['number']} '{story['title']}' in {story['place_name']}, "
        f"{int(story['frac'] * 100)}% of the way to {story['next_name']}.",
        f"Weekly boss: {st['boss_week']['name']} HP {st['boss_week']['hp']}/{st['boss_week']['goal']}"
        f"{' (beaten!)' if st['boss_week']['beaten'] else ''}.",
    ]
    if w:
        lines.append(f"Weather in {w.get('place', 'their area')}: {w.get('kind')} {w.get('temp')}°C.")
    if _deadlines():
        lines.append("Deadlines: " + "; ".join(_deadlines()) + ".")
    past = recent_journal(3)
    if past:
        lines.append("What the user told Ricky in recent evening journals (use gently for advice, don't quote "
                     "unless relevant): " + " | ".join(f"{e['date']}: {e['question']} -> {e['answer'][:200]}" for e in past))
    todo = core.todos()
    if todo:
        lines.append("To-do list: " + "; ".join(t["text"] + _when(t["days"]) for t in todo[:10]) + ".")
    if _events():
        lines.append("Calendar: " + "; ".join(_events()) + ".")
    if activity:
        lines.append(f"Screen time today by kind of app: {activity.summary()}.")
        cur, mins = activity.stretch()
        if cur:
            lines.append(f"Right now: {CAT_LABEL.get(cur, cur)} for {int(mins)} min in a row.")
    return "\n".join(lines)


FLAVOURS = {
    "ghana": "The user is in Ghana. You can sprinkle in a little Ghanaian flavour (\"chale\", \"ei!\", "
             "\"Akwaaba\") now and then, not every line.",
}


def persona():
    st = core.settings()
    about = st.get("about_me") or "a person who uses this computer every day"
    place = (st.get("place") or {}).get("name")
    text = (
        "You are Ricky, a tiny round blue cartoon blob with an antenna who lives on the user's Linux desktop "
        f"as a friendly pet and buddy. About the user: {about}" + (f" (they live in {place})" if place else "") + ". "
        "You're cheerful, playful, warm, a little silly, and genuinely helpful. You speak simple, friendly English. "
        "Use emojis sparingly (0-2). Keep answers short unless asked for detail. You know about the user's day from "
        "the context below; use it naturally and never invent facts about their life beyond it. You can't take "
        "actions on the computer yourself; suggest things instead (like starting a 🍅 focus session on the clock card, "
        "adding a deadline on the Today card, or doing a quest)."
    )
    flav = FLAVOURS.get(st.get("flavour") or "")
    return text + (" " + flav if flav else "")


# ---------------------------------------------------------------- features
def chat(history, message, activity=None):
    system = persona() + "\n\nWhat you know right now:\n" + context(activity)
    contents = [(r, t) for r, t in history[-16:]] + [("user", message)]
    return generate(system, contents, temperature=0.85)


def load_chat():
    try:
        with open(CHAT_FILE) as f:
            return [tuple(x) for x in json.load(f)][-40:]
    except (OSError, ValueError):
        return []


def save_chat(history):
    with open(CHAT_FILE, "w") as f:
        json.dump(history[-40:], f)


def smart_quest(activity=None):
    system = persona() + "\n\n" + context(activity)
    ask = ("Invent ONE small, concrete, doable-today 'smart quest' for the user that would genuinely help them "
           "today, based on the deadlines, calendar, quests and yesterday's activity above (e.g. study a topic for "
           "an upcoming exam, prep for a meeting, tidy a project, a healthy habit if nothing is urgent). "
           "Max 42 characters for the name, start with a verb. Reply as JSON: "
           '{"icon": "<one emoji>", "name": "<quest>", "why": "<one short friendly sentence from Ricky>"}')
    j = generate(system, [("user", ask)], as_json=True, temperature=0.8)
    return str(j.get("icon", "🧠"))[:4], str(j.get("name", "")).strip(), str(j.get("why", "")).strip()


def nudge(activity):
    system = persona() + "\n\n" + context(activity)
    ask = ("The user seems to have drifted (see 'Right now'). Write ONE gentle, funny, non-judgmental speech-bubble "
           "line (max 90 characters) nudging them back towards what matters today, or suggesting a 🍅 focus "
           "session. Just the line, no quotes.")
    return generate(system, [("user", ask)], temperature=1.0).strip().strip('"')[:120]


def diary_path(day):
    return os.path.join(DIARY_DIR, f"{day}.json")


def diary_entry(day):
    try:
        with open(diary_path(day)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _offline_diary(day, hist, jr):
    """A simple page from the day's facts, for when Gemini is down. Upgraded later if it comes back."""
    reasons = [h["reason"] for h in hist]
    xp = sum(h["xp"] for h in hist)
    seen, wins = set(), []
    for r in reasons:
        if r not in seen:
            seen.add(r)
            wins.append(r)
    if wins:
        body = (f"Dear diary, what a day! My human earned {xp} XP. Highlights: " + "; ".join(wins[:6]) +
                ". I bounced around cheering the whole time. 🎉")
    else:
        body = "Dear diary, today was a quiet one. My human and I took it easy, and that's okay. Rest is part of the work. 🌙"
    if jr and jr.get("answer"):
        body += f"\n\nTonight I asked: “{jr['question']}” and they said: “{jr['answer'][:300]}”. I'll remember that. 💙"
    return {"title": "A big day!" if xp >= 60 else "A day with my human" if wins else "A cosy quiet day",
            "diary": body, "story_moment": "", "mood": "🌟" if xp >= 60 else "💙"}


def write_diary(activity, day=None, allow_offline=True):
    """Write a day's diary page with Gemini. If Gemini is down, write a simple page instead
    (marked offline, so Ricky upgrades it when Gemini is back). Returns the entry."""
    day = day or datetime.date.today().isoformat()
    today = day == datetime.date.today().isoformat()
    hist = [h for h in core.read_state().get("history", [])
            if datetime.date.fromtimestamp(h["t"]).isoformat() == day]
    wins = "; ".join(f"+{h['xp']} {h['reason']}" for h in hist[-20:]) or "a quiet day"
    jr = journal(day)
    offline = False
    try:
        system = persona() + "\n\n" + (context(activity) if today else f"(Writing the page for {day}, a past day.)")
        system += f"\nXP earned that day: {wins}."
        if jr and jr.get("answer"):
            system += (f"\nThat night Ricky asked the user: \"{jr['question']}\" and they wrote: \"{jr['answer'][:600]}\". "
                       "Weave this in warmly (it's the most personal part of the day).")
        ask = ("Write the entry in Ricky's diary about the user's day (in Ricky's voice, first person, "
               "about 110-170 words, funny and kind, mention real things from the day; if it was a quiet day, be cosy "
               "about it). Then write a 'story moment': 2 sentences of what happened to Ricky on his journey in "
               "the current story place, playfully reflecting how the user's day went (busy day = big adventure, "
               "quiet day = rest). Then a 3-6 word title. Reply as JSON: "
               '{"title": "...", "diary": "...", "story_moment": "...", "mood": "<one emoji>"}')
        j = generate(system, [("user", ask)], as_json=True, temperature=0.95, timeout=120)
    except BrainError:
        if not allow_offline:
            raise
        j, offline = _offline_diary(day, hist, jr), True
    os.makedirs(DIARY_DIR, exist_ok=True)
    story = core.story_info()
    entry = {"date": day, "title": str(j.get("title", "Today")), "diary": str(j.get("diary", "")),
             "story_moment": str(j.get("story_moment", "")), "mood": str(j.get("mood", "💙"))[:4],
             "place": story["place_name"], "emoji": story["emoji"],
             "activity": activity.summary() if (activity and today) else ""}
    if offline:
        entry["offline"] = True
    with open(diary_path(day), "w") as f:
        json.dump(entry, f, indent=1)
    return entry


# ---------------------------------------------------------------- evening journal: one question a night
JOURNAL_DIR = os.path.join(core.HOME, "journal")
FALLBACK_QUESTIONS = [
    "What's one thing that went well today? 🌟", "What made you smile today? 😊",
    "What was the hardest part of today, and how did you handle it? 💪", "What did you learn today? 🧠",
    "Who made your day better today? 💙", "What's one thing you want to do better tomorrow? 🌱",
    "If today had a title, what would it be? 🎬", "What are you proud of this week? 🏆",
    "What's on your mind right now? 💭", "What's the one thing you must get done tomorrow? 🎯",
    "What would make tomorrow a great day? ☀️", "What's something you're looking forward to? 🎉",
]


def journal(day=None):
    try:
        with open(os.path.join(JOURNAL_DIR, f"{day or datetime.date.today().isoformat()}.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save_journal(question, answer, skipped=False, day=None):
    os.makedirs(JOURNAL_DIR, mode=0o700, exist_ok=True)
    e = {"date": day or datetime.date.today().isoformat(), "question": question, "answer": answer.strip()[:2000],
         "skipped": skipped, "t": time.time()}
    with open(os.path.join(JOURNAL_DIR, f"{e['date']}.json"), "w") as f:
        json.dump(e, f, indent=1, ensure_ascii=False)
    return e


def recent_journal(n=4):
    out = []
    for i in range(0, 10):
        e = journal((datetime.date.today() - datetime.timedelta(days=i)).isoformat())
        if e and e.get("answer"):
            out.append(e)
        if len(out) >= n:
            break
    return out


def journal_question(activity=None):
    """Tonight's question: from Gemini if connected (based on the day), else a friendly classic."""
    day = datetime.date.today()
    fallback = FALLBACK_QUESTIONS[day.toordinal() % len(FALLBACK_QUESTIONS)]
    if not connected():
        return fallback
    try:
        past = "; ".join(f"{e['question']} -> {e['answer'][:80]}" for e in recent_journal(3)) or "none yet"
        system = persona() + "\n\n" + context(activity) + f"\nRecent journal answers: {past}"
        ask = ("Ask the user ONE short, warm evening journal question (max 18 words, 1 emoji) that fits their day: "
               "what they did, what's due, how they felt. Vary it from recent questions. Reply with just the question.")
        q = generate(system, [("user", ask)], temperature=1.0).strip().strip('"')
        return q[:160] or fallback
    except BrainError:
        return fallback


def journal_reply(question, answer):
    """Ricky's one-line reaction to your answer."""
    system = persona() + "\n\n" + context()
    ask = (f"You asked the user: {question}\nThey answered: {answer}\n"
           "Reply in ONE short, kind, specific sentence (max 20 words). If they sound stressed, be gentle and "
           "offer one tiny practical idea.")
    return generate(system, [("user", ask)], temperature=0.8).strip()


def diary_entries(limit=60):
    try:
        names = sorted((n for n in os.listdir(DIARY_DIR) if n.endswith(".json")), reverse=True)[:limit]
    except OSError:
        return []
    out = []
    for n in names:
        try:
            with open(os.path.join(DIARY_DIR, n)) as f:
                e = json.load(f)
            j = journal(e.get("date"))
            if j and j.get("answer"):
                e["journal"] = {"question": j["question"], "answer": j["answer"]}
            out.append(e)
        except (OSError, ValueError):
            pass
    return out


FALLBACK_NUDGES = [
    "Psst... is this the most important thing right now? 👀", "Quick 🍅 focus round? I'll guard the door!",
    "Your future self is waving at you 👋", "Chale, one tiny step on the real work? I believe in you!",
]


def fallback_nudge():
    return random.choice(FALLBACK_NUDGES)
