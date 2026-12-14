#!/usr/bin/env python3
"""Ricky's MCP connector: lets Claude (Claude Code, the Claude desktop app) use Ricky as your personal agent.

Claude can read your day (to-dos, deadlines, calendar, quests, focus), add / finish / remove to-dos,
and make Ricky tell you something (speech bubble + desktop / phone notification).
Everything stays on this laptop: it reads ~/.funbox and talks to Ricky at 127.0.0.1:7777.

Plain MCP over stdio (JSON-RPC 2.0, one message per line); no extra packages needed.
"""
import datetime
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

VERSION = "1.0.0"
PET_URL = os.environ.get("FUNBOX_PET_URL", "http://127.0.0.1:7777")  # Ricky's local server
INSTRUCTIONS = (
    "Ricky is the user's desktop pet and personal to-do agent on their Ubuntu laptop. "
    "When you make a plan, a study schedule, a list of next steps or bugs to fix for the user, offer to put the "
    "steps on Ricky's to-do list with add_todos (short, action-first items, with due dates when there are any). "
    "Use get_my_day to see what the user has on (to-dos, deadlines, calendar, quests) before planning their time. "
    "Mark items finished with complete_todo when the user says they're done. Use notify_me sparingly: "
    "for things the user asked to be reminded of, or when a long job you ran has finished."
)


def _post(path, payload):
    try:
        req = urllib.request.Request(PET_URL + path, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            return json.load(r)
    except Exception:
        return None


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
    quests = []
    for q in st["quests"]:
        quests.append(f"{q['name']} ({'done' if q['done'] else str(q['progress']) + '/' + str(q['goal'])})")
    lines.append("\nToday's Funbox quests: " + "; ".join(quests))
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
        core.notify("💙 Ricky", msg)
        return "Ricky isn't running, so I sent a plain desktop notification."
    return "Ricky told the user (speech bubble + notification)."


TOOLS = {
    "get_my_day": (t_get_my_day, "Everything the user has on: open to-dos, deadlines, upcoming calendar events, "
                   "today's Funbox quests and the focus timer. Use before planning the user's time.",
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
                           "serverInfo": {"name": "ricky", "title": "Ricky (Funbox)", "version": VERSION},
                           "instructions": INSTRUCTIONS})
    if method == "ping":
        return reply(mid, {})
    if method == "tools/list":
        return reply(mid, {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (_, d, s) in TOOLS.items()]})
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
