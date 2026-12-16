"""Study mode: turn a deadline into a spaced revision plan.

    plan = study.make("Algorithms exam", "2026-12-20", ["Sorting", "Graphs", "DP"])

Each topic gets a first "learn" session, then short reviews 1, 3 and 7 days later (spaced
repetition: you remember far more when you come back to a topic just as you start to forget it).
The day before the deadline is a full review. Sessions fit a daily study budget, busy calendar
days get less, and every session becomes a to-do (due that day) so it shows on the Today card,
in `fun todo`, and to Claude. Doing today's session completes the 📚 study quest.
Missed sessions? `fun study replan` spreads what's left over the days that remain.
"""
import datetime
import json
import math
import os
import time
import uuid

from wibblet import core

FILE = os.path.join(core.HOME, "study.json")
CAL = os.path.join(core.HOME, "calendar-cache.json")
REVIEW_GAPS = (1, 3, 7)  # days after first learning a topic
SESSION = 45             # minutes for a learn session; reviews are shorter
REVIEW = 20
ICON = {"learn": "📚", "review": "🔁", "final": "🎯"}


def _today():
    return datetime.date.today()


def load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"plans": []}


def save(data):
    tmp = FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, FILE)


def busy_days():
    """{date: how busy} from the calendar cache: all-day events count 4, timed ones 1."""
    try:
        with open(CAL) as f:
            evs = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for e in evs:
        d = datetime.date.fromtimestamp(e.get("start", 0)).isoformat()
        out[d] = out.get(d, 0) + (4 if e.get("allday") else 1)
    return out


def budget_for(day, daily, busy):
    """Minutes to study on a day: weekends get a bit more, busy days half."""
    mins = daily + (daily // 3 if day.weekday() >= 5 else 0)
    if busy.get(day.isoformat(), 0) >= 4:
        mins //= 2
    return max(REVIEW, mins)


def schedule(topics, start, deadline, daily=90, busy=None):
    """The plan as [{"date", "topic", "kind", "mins"}]. Pure: no files touched.
    Study days run from `start` to the day before `deadline`."""
    topics = [t.strip() for t in topics if t and t.strip()][:30]
    if not topics:
        raise ValueError("Give me at least one topic to study")
    days = [start + datetime.timedelta(days=i) for i in range((deadline - start).days)]
    if not days:
        raise ValueError("That deadline is today or already past, so there's no time to plan. Good luck! 🍀")
    busy = busy or {}
    final = days[-1] if len(days) >= 2 else None
    learn_days = days[:-1] if final else days
    # learn everything in the first ~70% of the time, leaving room for reviews
    span = max(1, math.ceil(len(learn_days) * 0.7)) if len(learn_days) > 2 else len(learn_days)
    per_day = math.ceil(len(topics) / span)
    left = {d: budget_for(d, daily, busy) for d in days}
    out, reviews, queue = [], [], list(topics)
    for d in learn_days:
        # reviews that are due first (oldest first), then new topics
        for r in sorted([r for r in reviews if r[0] <= d], key=lambda r: r[0]):
            if left[d] >= REVIEW:
                out.append({"date": d.isoformat(), "topic": r[1], "kind": "review", "mins": REVIEW})
                left[d] -= REVIEW
                reviews.remove(r)
        n = 0
        while queue and n < per_day and (left[d] >= SESSION or n == 0):
            t = queue.pop(0)
            out.append({"date": d.isoformat(), "topic": t, "kind": "learn", "mins": SESSION})
            left[d] -= SESSION
            n += 1
            for gap in REVIEW_GAPS:
                due = d + datetime.timedelta(days=gap)
                if due < (final or deadline):
                    reviews.append((due, t))
    for t in queue:  # more topics than days: squeeze them onto the last learning day
        out.append({"date": learn_days[-1].isoformat(), "topic": t, "kind": "learn", "mins": SESSION})
    if final:
        out.append({"date": final.isoformat(), "topic": "All topics: past papers and weak spots", "kind": "final",
                    "mins": budget_for(final, daily, busy)})
    return out


def _todo_text(name, s):
    return f"{ICON[s['kind']]} {name}: {'review ' if s['kind'] == 'review' else ''}{s['topic']} ({s['mins']} min)"


def _add_sessions(plan, sessions):
    for s in sessions:
        item = core.add_todo(_todo_text(plan["name"], s), s["date"], "study")
        plan["sessions"].append(dict(s, todo=item["id"]))


def make(name, date, topics, daily=90):
    """Make a plan for a deadline and put its sessions on the to-do list. Replaces an older plan
    for the same deadline (its open sessions are taken off the list)."""
    name = str(name).strip()[:60]
    if not name:
        raise ValueError("Which exam or deadline is it for?")
    iso = core.parse_due(date) if date else None
    if not iso:
        raise ValueError("I couldn't read that date. Try friday, in 10 days or 2026-12-20")
    due = datetime.date.fromisoformat(iso)
    daily = max(20, min(600, int(daily)))
    sessions = schedule(topics, _today(), due, daily, busy_days())
    drop(name, quiet=True)
    plan = {"id": uuid.uuid4().hex[:8], "name": name, "date": due.isoformat(), "topics": list(topics),
            "daily": daily, "created": time.time(), "sessions": []}
    _add_sessions(plan, sessions)
    ensure_deadline(name, due.isoformat())
    data = load()
    data["plans"].append(plan)
    save(data)
    if today_sessions():
        core.ensure_study_quest()
    return plan


DEADLINES = os.path.join(core.HOME, "deadlines.json")


def deadlines():
    try:
        with open(DEADLINES) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def deadline_date(name):
    """The date of a deadline on the Today card whose name matches, or None."""
    low = str(name).strip().lower()
    items = deadlines()
    hit = next((d for d in items if d["name"].lower() == low), None) or \
        next((d for d in items if low and (low in d["name"].lower() or d["name"].lower() in low)), None)
    return hit["date"] if hit else None


def ensure_deadline(name, date):
    """Put the exam on the Today card's countdown if it isn't there yet."""
    items = deadlines()
    if not any(d["name"].lower() == name.lower() for d in items):
        items.append({"name": name, "date": date})
        with open(DEADLINES, "w") as f:
            json.dump(items, f, indent=1)


def _done_ids():
    return {t["id"] for t in core.todos(include_done=True) if t.get("done")}


def _open_ids():
    return {t["id"] for t in core.todos() if not t.get("done")}


def find(name):
    name = str(name).strip().lower()
    plans = load()["plans"]
    return next((p for p in plans if p["name"].lower() == name), None) or \
        next((p for p in plans if name and name in p["name"].lower()), None)


def drop(name, quiet=False):
    """Remove a plan and its open sessions (finished ones stay as done to-dos)."""
    data = load()
    p = find(name)
    if not p:
        return False
    open_ids = _open_ids()
    for s in p["sessions"]:
        if s.get("todo") in open_ids:
            core.remove_todo(s["todo"])
    data["plans"] = [x for x in data["plans"] if x["id"] != p["id"]]
    save(data)
    return True


def replan(name):
    """Spread every unfinished session over the days that are left (from today)."""
    data = load()
    p = next((x for x in data["plans"] if x["id"] == (find(name) or {}).get("id")), None)
    if not p:
        return None
    done = _done_ids()
    open_ids = _open_ids()
    todo_topics = []
    for s in p["sessions"]:
        if s.get("todo") in done:
            continue
        if s.get("todo") in open_ids:
            core.remove_todo(s["todo"])
        if s["kind"] == "learn":
            todo_topics.append(s["topic"])
    p["sessions"] = [s for s in p["sessions"] if s.get("todo") in done]
    due = datetime.date.fromisoformat(p["date"])
    learned = [s["topic"] for s in p["sessions"] if s["kind"] == "learn"]
    if due > _today():
        if todo_topics:
            new = schedule(todo_topics, _today(), due, p["daily"], busy_days())
        else:  # everything learned: just keep reviewing what's done
            new = schedule(learned or ["Everything"], _today(), due, p["daily"], busy_days())
            new = [dict(s, kind="review", mins=REVIEW) if s["kind"] == "learn" else s for s in new]
        _add_sessions(p, new)
    save(data)
    if today_sessions():
        core.ensure_study_quest()
    return p


def status(p, today=None):
    """{done, total, missed, today: [sessions], days_left}"""
    today = (today or _today()).isoformat()
    done = _done_ids()
    ss = p["sessions"]
    return {"done": sum(1 for s in ss if s.get("todo") in done), "total": len(ss),
            "missed": sum(1 for s in ss if s["date"] < today and s.get("todo") not in done),
            "today": [s for s in ss if s["date"] == today and s.get("todo") not in done],
            "days_left": (datetime.date.fromisoformat(p["date"]) - datetime.date.fromisoformat(today)).days}


def plans(active_only=True):
    today = _today().isoformat()
    return [p for p in load()["plans"] if not active_only or p["date"] >= today]


def today_sessions():
    """Open sessions due today across all plans: [(plan name, session)]."""
    return [(p["name"], s) for p in plans() for s in status(p)["today"]]


def suggest_topics(name, notes=""):
    """Ask the brain for a topic list (5–10 short topics). Raises brain.BrainError."""
    from wibblet.ai import brain
    out = brain.generate(
        "You help a student plan revision. Reply with JSON only: {\"topics\": [\"short topic\", ...]} "
        "with 5 to 10 topics, in a sensible learning order, each under 6 words.",
        [("user", f"Exam or deadline: {name}\nWhat the student told us: {notes or 'nothing more'}")],
        as_json=True, temperature=0.4)
    topics = [str(t).strip()[:50] for t in (out or {}).get("topics", []) if str(t).strip()]
    if not topics:
        raise brain.BrainError("My brain couldn't think of topics. Type a few yourself?")
    return topics[:10]
