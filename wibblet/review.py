"""Your week in review: every Sunday evening, Ricky looks back at the last 7 days.

It gathers what Wibblet already knows (the diary, minutes per kind of app, XP, quests, focus,
breaks, finished and overdue to-dos, study sessions, jobs Ricky did) and turns it into a short
story: what went well, what slipped, and one thing to try next week. With a brain it's written
in Ricky's voice; without one, a friendly built-in version. Saved in ~/.wibblet/reviews/.
"""
import datetime
import json
import os
import time

from wibblet import core

DIR = os.path.join(core.HOME, "reviews")
CATS = {"code": "coding", "docs": "documents", "design": "design", "browser": "browser", "chat": "chat",
        "media": "music & video", "games": "games", "files": "files", "other": "other apps"}


def week_key(end):
    y, w, _ = end.isocalendar()
    return f"{y}-W{w:02d}"


def _json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def gather(end=None):
    """The facts for the 7 days ending on `end` (a date, default today)."""
    end = end or datetime.date.today()
    days = [end - datetime.timedelta(days=6 - i) for i in range(7)]
    iso = [d.isoformat() for d in days]
    st = core.read_state()
    tally = st.get("daily", {})
    activity = _json(os.path.join(core.HOME, "activity.json"), {})
    diary_dir = os.path.join(core.HOME, "diary")
    t0 = time.mktime(days[0].timetuple())
    t1 = time.mktime((end + datetime.timedelta(days=1)).timetuple())

    per_day = []
    for d, k in zip(days, iso):
        mins = {c: round(v / 60) for c, v in (activity.get(k) or {}).items() if v >= 60}
        diary = _json(os.path.join(diary_dir, f"{k}.json"), {})
        per_day.append({"date": k, "day": d.strftime("%A"), "mins": mins, **tally.get(k, {}),
                        "diary": diary.get("title", ""), "mood": diary.get("mood", ""),
                        "place": diary.get("place", "")})
    xp = sum(x.get("xp", 0) for x in per_day)
    if not any("xp" in tally.get(k, {}) for k in iso):  # before daily tallies existed: use the XP history
        xp = sum(h["xp"] for h in st.get("history", []) if t0 <= h["t"] < t1)
    total = {}
    for x in per_day:
        for c, m in x["mins"].items():
            total[c] = total.get(c, 0) + m
    done = [t for t in core.todos(include_done=True) if t.get("done") and t0 <= t["done"] < t1]
    today = end.isoformat()
    overdue = [t for t in core.todos() if t.get("due") and t["due"] < today]
    facts = {
        "week": week_key(end), "from": iso[0], "to": iso[-1], "days": per_day, "xp": xp,
        "level": core.level_info(st["xp"])["level"], "streak": st.get("streak", 0),
        "minutes": dict(sorted(total.items(), key=lambda kv: -kv[1])),
        "focus_sessions": sum(x.get("focus_sessions", 0) for x in per_day),
        "quests_done": sum(x.get("quests_done", 0) for x in per_day),
        "breaks": sum(x.get("breaks", 0) for x in per_day),
        "commits": sum(x.get("commits", 0) for x in per_day),
        "todos_done": [t["text"][:70] for t in done][:15], "todos_done_n": len(done),
        "overdue": [t["text"][:70] for t in overdue][:8],
        "deadlines_next": [d for d in _json(os.path.join(core.HOME, "deadlines.json"), [])
                           if today < d["date"] <= (end + datetime.timedelta(days=7)).isoformat()],
    }
    try:
        from wibblet import study
        facts["study"] = [{"plan": p["name"], **{k: v for k, v in study.status(p, end).items() if k != "today"}}
                          for p in study.plans()]
    except Exception:
        facts["study"] = []
    try:
        from wibblet.ai import doer
        facts["ricky_jobs"] = [j["goal"][:60] for j in doer.jobs() if t0 <= j["t"] < t1][:5]
    except Exception:
        facts["ricky_jobs"] = []
    first = min(tally) if tally else None
    if not first or first > iso[0]:  # daily counts started mid-week: say "unknown", not "zero"
        for k in ("focus_sessions", "quests_done", "breaks", "commits"):
            facts[k] = None
        facts["note"] = "Quest, focus, break and commit counts aren't known for this week yet (tracking started " \
                        f"{first or 'today'}). Don't mention them."
    best = max(per_day, key=lambda x: (x.get("xp", 0), x["mins"].get("code", 0)))
    facts["best_day"] = best["day"] if best.get("xp") or best["mins"] else ""
    last = load((end - datetime.timedelta(days=7)).isoformat())
    if last:
        facts["last_week"] = {"xp": last["facts"].get("xp", 0),
                              "coding": last["facts"].get("minutes", {}).get("code", 0)}
    return facts


def _h(mins):
    return f"{mins // 60}h {mins % 60:02d}m" if mins >= 60 else f"{mins} min"


def offline(f):
    """A friendly review without the brain."""
    coding = f["minutes"].get("code", 0)
    good, slipped = [], []
    if f["todos_done_n"]:
        good.append(f"You finished {f['todos_done_n']} to-do{'s' if f['todos_done_n'] != 1 else ''}"
                    + (f", like \"{f['todos_done'][0]}\"" if f["todos_done"] else "") + ".")
    if coding:
        good.append(f"{_h(coding)} of coding" + (f", best on {f['best_day']}" if f["best_day"] else "") + ".")
    if f["focus_sessions"]:
        good.append(f"{f['focus_sessions']} focus session{'s' if f['focus_sessions'] != 1 else ''} done. 🍅")
    if f["quests_done"]:
        good.append(f"{f['quests_done']} quests cleared and {f['xp']} XP earned.")
    for s in f["study"]:
        if s["done"]:
            good.append(f"{s['done']} study session{'s' if s['done'] != 1 else ''} for {s['plan']}.")
        if s["missed"]:
            slipped.append(f"{s['missed']} study session{'s' if s['missed'] != 1 else ''} for {s['plan']} slipped.")
    if f["overdue"]:
        slipped.append(f"{len(f['overdue'])} to-do{'s are' if len(f['overdue']) != 1 else ' is'} overdue, "
                       f"like \"{f['overdue'][0]}\".")
    if f["breaks"] is not None and f["breaks"] < 5:
        slipped.append("Only a few real breaks. Your brain likes those!")
    if f["minutes"] and max(f["minutes"], key=f["minutes"].get) == "browser" and f["minutes"]["browser"] > 3 * max(1, coding):
        slipped.append(f"The browser took {_h(f['minutes']['browser'])}: more than everything else.")
    if any(s["missed"] for s in f["study"]):
        tip, todo = "Run fun study replan on Monday so the plan fits the days left.", "Re-plan my study sessions"
    elif f["overdue"]:
        tip, todo = f"Pick one overdue to-do and do it first thing Monday: \"{f['overdue'][0]}\".", f["overdue"][0]
    elif f["deadlines_next"]:
        d = f["deadlines_next"][0]
        tip, todo = f"{d['name']} is on {d['date']}: block time for it early in the week.", f"Plan time for {d['name']}"
    elif f["breaks"] is not None and f["breaks"] < 5:
        tip, todo = "Take a real break every couple of hours: stand up, water, stretch. 🌿", ""
    else:
        tip, todo = "Keep the rhythm: same time, same place, small steps. You're doing great.", ""
    return {"title": "Your week, in numbers and wins" if good else "A quiet week",
            "story": (f"This week you earned {f['xp']} XP and you're now level {f['level']}. "
                      + (f"Most of your screen time went to {CATS.get(next(iter(f['minutes'])), 'apps')}. "
                         if f["minutes"] else "")
                      + ("Here's what stood out." if good else "Some weeks are for resting. That counts too. 💙")),
            "went_well": good[:4] or ["You showed up. That's the first step. 💙"], "slipped": slipped[:3],
            "suggestion": tip, "todo": todo, "by": "ricky"}


def with_brain(f):
    from wibblet.ai import brain
    facts = dict(f, days=[{k: v for k, v in d.items() if v not in ("", {}, 0)} for d in f["days"]])
    out = brain.generate(
        brain.persona() + "\n\nWrite the user's weekly review from these facts. Be warm, specific and honest; "
        "praise real wins, name what slipped kindly, no guilt. Use only the facts given. Reply with JSON only: "
        '{"title": "short fun title", "story": "3-5 sentences about the week, like a friend recapping it", '
        '"went_well": ["up to 4 short specific wins"], "slipped": ["up to 3 short things that slipped"], '
        '"suggestion": "ONE concrete thing to try next week", "todo": "the suggestion as a short to-do, or empty"}',
        [("user", json.dumps(facts, ensure_ascii=False)[:9000])], as_json=True, temperature=0.7, timeout=60)
    if not isinstance(out, dict) or not out.get("story"):
        raise brain.BrainError("my brain wrote something odd")
    clean = {"title": str(out.get("title", ""))[:70] or "Your week",
             "story": str(out["story"])[:1200],
             "went_well": [str(x)[:160] for x in out.get("went_well") or []][:4],
             "slipped": [str(x)[:160] for x in out.get("slipped") or []][:3],
             "suggestion": str(out.get("suggestion", ""))[:240],
             "todo": str(out.get("todo") or "")[:100], "by": "brain"}
    return clean


def path(key):
    return os.path.join(DIR, f"{key}.json")


def load(key):
    return _json(path(key), None)


def latest():
    try:
        keys = sorted(n[:-5] for n in os.listdir(DIR) if n.endswith(".json"))
    except OSError:
        return None
    return load(keys[-1]) if keys else None


def make(end=None, use_brain=True):
    """Gather, write (brain if possible, else offline) and save. Returns the review."""
    f = gather(end)
    text = None
    if use_brain:
        try:
            from wibblet.ai import brain
            if brain.connected():
                text = with_brain(f)
        except Exception:
            text = None
    text = text or offline(f)
    review = {"key": f["to"], "week": f["week"], "made": time.time(), "facts": f, **text}
    os.makedirs(DIR, exist_ok=True)
    with open(path(f["to"]), "w") as fh:  # named by the last day, so `fun review now` never blocks Sunday's
        json.dump(review, fh, indent=1, ensure_ascii=False)
    return review


def due(now=None):
    """The end date of a week that needs its review: Sunday from 17:00, or Monday morning if missed."""
    now = now or datetime.datetime.now()
    d = now.date()
    if d.weekday() == 6 and now.hour >= 17:
        end = d
    elif d.weekday() == 0 and now.hour < 14:
        end = d - datetime.timedelta(days=1)
    else:
        return None
    return None if load(end.isoformat()) else end


def stats_line(f):
    bits = [f"⭐ {f['xp']} XP"]
    for key, icon, word in (("quests_done", "🎯", "quests"), ("focus_sessions", "🍅", "focus"),
                            ("todos_done_n", "✅", "to-dos"), ("breaks", "🌿", "breaks")):
        if f.get(key) is not None:
            bits.append(f"{icon} {f[key]} {word}")
    if f["minutes"].get("code"):
        bits.append(f"💻 {_h(f['minutes']['code'])} coding")
    return " · ".join(bits)


def as_text(r):
    f = r["facts"]
    lines = [f"📜 {r['title']}  ({f['from']} → {f['to']})", "", r["story"], ""]
    if r["went_well"]:
        lines += ["🌟 Went well:"] + [f"  • {x}" for x in r["went_well"]] + [""]
    if r["slipped"]:
        lines += ["🌧️ Slipped:"] + [f"  • {x}" for x in r["slipped"]] + [""]
    if r["suggestion"]:
        lines += [f"💡 Next week: {r['suggestion']}", ""]
    lines.append(stats_line(f))
    return "\n".join(lines)
