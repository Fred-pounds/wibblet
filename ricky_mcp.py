#!/usr/bin/env python3
"""Ricky's MCP connector: lets Claude (Claude Code, the Claude desktop app) use Ricky as your personal agent.

Claude can read your day (to-dos, deadlines, calendar, quests, focus), add / finish / remove to-dos,
and make Ricky tell you something (speech bubble + desktop / phone notification).
Everything stays on this laptop: it reads ~/.wibblet and talks to Ricky at 127.0.0.1:7777.

Plain MCP over stdio (JSON-RPC 2.0, one message per line); no extra packages needed.
"""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wibblet import core  # noqa: E402

VERSION = core.VERSION
PET_URL = os.environ.get("WIBBLET_PET_URL", "http://127.0.0.1:7777")  # Ricky's local server
def _named(text):
    """Agents should call the pet by the name its owner gave it."""
    from wibblet import characters
    return characters.named(text)


INSTRUCTIONS = (
    "Ricky (a Wibblet) is the user's desktop pet and personal to-do agent on their Ubuntu laptop. "
    "When you make a plan, a study schedule, a list of next steps or bugs to fix for the user, offer to put the "
    "steps on Ricky's to-do list with add_todos (short, action-first items, with due dates when there are any). "
    "Use get_my_day to see what the user has on (to-dos, deadlines, calendar, quests) before planning their time. "
    "For exams and other deadlines, make_study_plan builds a spaced revision plan (sessions land on the to-do "
    "list and Ricky reminds the user each day); suggest topics from what you know about the course and confirm "
    "them with the user first. "
    "Mark items finished with complete_todo when the user says they're done. Use notify_me sparingly: "
    "for things the user asked to be reminded of, or when a long job you ran has finished."
)


def _post(path, payload):
    return core.pet_post(path, payload, url=PET_URL)


def _when(t):
    d = t.get("days")
    if d is None:
        return "no due date"
    return "OVERDUE" if d < 0 else "due today" if d == 0 else "due tomorrow" if d == 1 else f"due {t['due']} (in {d} days)"


def _fmt(t):
    src = "" if t["source"] == "you" else f", added by {t['source']}"
    done = f", done {datetime.datetime.fromtimestamp(t['done']).strftime('%a %d %b')}" if t.get("done") else ""
    note = f"\n    note: {t['note']}" if t.get("note") else ""
    return f"#{t['id']} {t['text']} ({_when(t)}{src}{done}){note}"


# ---------------------------------------------------------------- tools
def t_get_my_day(_args):
    st = core.public_state()
    lines = [f"Now: {datetime.datetime.now().strftime('%A %d %B %Y, %H:%M')}"]
    todo = core.todos()
    lines.append(f"\nTo-do list ({len(todo)} open):" if todo else "\nTo-do list: empty")
    lines += ["  " + _fmt(t) for t in todo]
    try:
        with open(os.path.join(core.HOME, "deadlines.json")) as f:
            dl = sorted(json.load(f), key=lambda d: d["date"])
        if dl:
            lines.append("\nDeadlines:")
            lines += [f"  {d['name']}: {d['date']}" for d in dl]
    except (OSError, ValueError):
        pass
    try:
        with open(os.path.join(core.HOME, "calendar-cache.json")) as f:
            evs = [e for e in json.load(f) if e["start"] >= time.time() - 3600][:8]
        if evs:
            lines.append("\nCalendar (next events):")
            for e in evs:
                when = datetime.datetime.fromtimestamp(e["start"])
                lines.append(f"  {when.strftime('%a %d %b') + (' all day' if e['allday'] else when.strftime(' %H:%M'))}: {e['title']}")
    except (OSError, ValueError):
        pass
    try:
        from wibblet import study
        for p in study.plans():
            s = study.status(p)
            lines.append(f"\nStudy plan: {p['name']} on {p['date']}: {s['done']}/{s['total']} sessions done"
                         + (f", {s['missed']} missed" if s["missed"] else "")
                         + ("; today: " + ", ".join(f"{x['topic']} ({x['mins']} min)" for x in s["today"])
                            if s["today"] else ""))
    except (OSError, ValueError):
        pass
    quests = []
    for q in st["quests"]:
        quests.append(f"{q['name']} ({'done' if q['done'] else str(q['progress']) + '/' + str(q['goal'])})")
    lines.append("\nToday's Wibblet quests: " + "; ".join(quests))
    try:
        with open(os.path.join(core.HOME, "focus.json")) as f:
            fo = json.load(f)
        if fo.get("phase") and fo.get("until", 0) > time.time():
            lines.append(f"Focus timer: {fo['phase']}, {int((fo['until'] - time.time()) // 60)} min left")
    except (OSError, ValueError):
        pass
    lines.append(f"Level {st['level']} {st['rank']}, quest streak {st['streak']} days")
    return "\n".join(lines)


def t_list_todos(args):
    items = core.todos(include_done=bool(args.get("include_done")))
    return "\n".join(_fmt(t) for t in items) if items else "The to-do list is empty."


def t_add_todos(args):
    items = args.get("items") or []
    if isinstance(items, dict):
        items = [items]
    if not items or len(items) > 25:
        raise ValueError("give 1-25 items")
    source = str(args.get("source") or "Claude")[:30]
    added = []
    for it in items:
        if isinstance(it, str):
            it = {"text": it}
        added.append(core.add_todo(it.get("text", ""), it.get("due"), source, it.get("note", "")))
    n = len(added)
    _post("/api/say", {"text": f"📝 {source} added {n} to-do{'s' if n > 1 else ''} to my list!"
                               + (f"\n{added[0]['text'][:50]}" if n == 1 else ""), "trick": "jump"})
    bad = [it for it, a in zip(items, added) if isinstance(it, dict) and it.get("due") and not a["due"]]
    out = "Added:\n" + "\n".join("  " + _fmt(a) for a in added)
    if bad:
        out += "\n(Couldn't read some due dates; use YYYY-MM-DD, 'today', 'tomorrow', a weekday or 'in N days'.)"
    return out


def t_complete_todo(args):
    hit, msgs = None, []
    try:
        r = _post(f"/api/todo/{int(args['id'])}/done", {})  # through Ricky so he celebrates
        if r is not None:
            hit = r.get("ok")
            msgs = r.get("msgs", [])
        else:
            h, msgs = core.complete_todo(int(args["id"]))
            hit = bool(h)
    except (KeyError, ValueError):
        raise ValueError("id must be a to-do number")
    if not hit:
        return f"No open to-do #{args['id']}."
    return f"Marked #{args['id']} done. " + " ".join(msgs)


def t_remove_todo(args):
    return f"Removed #{args['id']}." if core.remove_todo(int(args["id"])) else f"No to-do #{args['id']}."


def t_notify_me(args):
    msg = str(args.get("message", "")).strip()[:160]
    if not msg:
        raise ValueError("message is empty")
    r = _post("/api/say", {"text": msg, "trick": "jump", "notify": True})
    if r is None:
        core.notify("💙 Ricky", msg, phone=True)
        return "Ricky isn't running, so I sent a plain desktop notification."
    return "Ricky told the user (speech bubble + notification)."


def t_make_study_plan(args):
    from wibblet import study
    name = str(args.get("name", "")).strip()
    topics = [str(t) for t in args.get("topics") or []]
    date = args.get("date") or study.deadline_date(name)
    if not name or not date:
        return "Need the exam/deadline name and its date (YYYY-MM-DD or a weekday)."
    try:
        p = study.make(name, date, topics, int(args.get("minutes_per_day") or 90))
    except ValueError as e:
        return str(e)
    _post("/api/say", {"text": f"📚 New study plan: {p['name']}! {len(p['sessions'])} sessions, let's go!",
                       "trick": "dance"})
    days = {}
    for s in p["sessions"]:
        days.setdefault(s["date"], []).append(f"{s['topic']} ({s['kind']}, {s['mins']} min)")
    return (f"Plan for {p['name']} on {p['date']}: {len(p['sessions'])} sessions added to the to-do list.\n"
            + "\n".join(f"  {d}: " + "; ".join(v) for d, v in days.items()))


def t_get_week_review(args):
    from wibblet import review
    r = review.make() if args.get("fresh") else review.latest()
    if not r:
        r = review.make()
    return review.as_text(r)


TOOLS = {
    "get_my_day": (t_get_my_day, "Everything the user has on: open to-dos, deadlines, upcoming calendar events, "
                   "today's Wibblet quests and the focus timer. Use before planning the user's time.",
                   {"type": "object", "properties": {}}),
    "list_todos": (t_list_todos, "List the user's to-dos (open ones first, sorted by due date).",
                   {"type": "object", "properties": {
                       "include_done": {"type": "boolean", "description": "Also show ones finished in the last 7 days"}}}),
    "add_todos": (t_add_todos, "Add one or more to-dos to the user's list (shown on their desktop, Ricky reminds them). "
                  "Keep each item short and action-first.",
                  {"type": "object", "required": ["items"], "properties": {
                      "items": {"type": "array", "minItems": 1, "maxItems": 25, "items": {
                          "type": "object", "required": ["text"], "properties": {
                              "text": {"type": "string", "description": "The task, max 120 chars"},
                              "due": {"type": "string", "description": "YYYY-MM-DD, today, tomorrow, a weekday, 'in N days' or 'next week'"},
                              "note": {"type": "string", "description": "Optional detail or link"}}}},
                      "source": {"type": "string", "description": "Who is adding (default 'Claude')"}}}),
    "complete_todo": (t_complete_todo, "Mark a to-do as done (the user gets XP and Ricky celebrates).",
                      {"type": "object", "required": ["id"], "properties": {"id": {"type": "integer"}}}),
    "remove_todo": (t_remove_todo, "Delete a to-do that is no longer needed (not for finished ones: use complete_todo).",
                    {"type": "object", "required": ["id"], "properties": {"id": {"type": "integer"}}}),
    "make_study_plan": (t_make_study_plan, "Make a spaced revision plan for an exam or deadline: a learn session per "
                        "topic, reviews 1/3/7 days later and a full review the day before, fitted to a daily time "
                        "budget and busy calendar days. Sessions go on the to-do list. Replaces an older plan for "
                        "the same exam.",
                        {"type": "object", "required": ["name", "topics"], "properties": {
                            "name": {"type": "string", "description": "e.g. 'Algorithms exam'"},
                            "date": {"type": "string", "description": "YYYY-MM-DD or a weekday; optional if it's "
                                                                       "already a deadline in get_my_day"},
                            "topics": {"type": "array", "minItems": 1, "maxItems": 30,
                                       "items": {"type": "string"}, "description": "in learning order"},
                            "minutes_per_day": {"type": "integer", "description": "default 90"}}}),
    "get_week_review": (t_get_week_review, "The user's week in review: XP, quests, focus, breaks, finished and "
                        "overdue to-dos, study progress, minutes per kind of app, and Ricky's write-up of what went "
                        "well, what slipped and one suggestion. Use for 'how was my week' or weekly planning.",
                        {"type": "object", "properties": {
                            "fresh": {"type": "boolean", "description": "Write a new one for the last 7 days "
                                                                        "instead of returning the latest saved one"}}}),
    "notify_me": (t_notify_me, "Have Ricky tell the user something right now: speech bubble on the desktop plus a "
                  "desktop notification (which may reach their phone). Use sparingly.",
                  {"type": "object", "required": ["message"], "properties": {
                      "message": {"type": "string", "description": "Short message, max 160 chars"}}}),
}


# ---------------------------------------------------------------- JSON-RPC over stdio
def reply(mid, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": mid}
    if error:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(req):
    method, mid, params = req.get("method"), req.get("id"), req.get("params") or {}
    if mid is None:  # a notification (e.g. notifications/initialized): no reply
        return
    if method == "initialize":
        return reply(mid, {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                           "capabilities": {"tools": {"listChanged": False}},
                           "serverInfo": {"name": "wibblet", "title": "Wibblet", "version": VERSION},
                           "instructions": _named(INSTRUCTIONS)})
    if method == "ping":
        return reply(mid, {})
    if method == "tools/list":
        return reply(mid, {"tools": [{"name": n, "description": _named(d), "inputSchema": s}
                                     for n, (_, d, s) in TOOLS.items()]})
    if method == "tools/call":
        name = params.get("name")
        if name not in TOOLS:
            return reply(mid, error={"code": -32602, "message": f"unknown tool {name}"})
        try:
            text = TOOLS[name][0](params.get("arguments") or {})
            return reply(mid, {"content": [{"type": "text", "text": text}], "isError": False})
        except Exception as e:
            return reply(mid, {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True})
    reply(mid, error={"code": -32601, "message": f"method not found: {method}"})


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            reply(None, error={"code": -32700, "message": "parse error"})
            continue
        for r in (req if isinstance(req, list) else [req]):
            handle(r)


if __name__ == "__main__":
    main()
