#!/usr/bin/env python3
"""Hook for AI coding agents -> Ricky.   agent_hook.py AGENT [EVENT]   (event JSON on stdin)

Works with the hook systems of Claude Code, Codex, Gemini CLI and Cursor (they all send one JSON
object on stdin). A prompt starts a session on the agent board, a permission request makes Ricky
wave, and a long job finishing makes him dance.

Always quiet and quick: never blocks the agent, prints only what the agent needs to see
("{}" for Gemini, {"continue": true} for Cursor's prompt hook), and exits 0 even if Ricky is off.
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wibblet import agents  # noqa: E402

START = {"userpromptsubmit", "beforeagent", "beforesubmitprompt"}
DONE = {"stop", "afteragent"}
NEEDS_YOU = {"notification", "permissionrequest"}


def pet_url():
    return os.environ.get("WIBBLET_PET_URL") or f"http://127.0.0.1:{os.environ.get('WIBBLET_PORT', '7777')}"


def token():
    try:
        with open(os.path.join(agents.HOME, "secrets", "api.token")) as f:
            return f.read().strip()
    except OSError:
        return ""


def post(payload):
    try:
        req = urllib.request.Request(pet_url() + "/api/agent", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json", "X-Wibblet-Token": token()},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=1) as r:
            r.read()
    except Exception:
        pass


def handle(agent, ev, event=""):
    """Record one hook event; returns the announcement sent to Ricky (or None)."""
    name = str(ev.get("hook_event_name") or event or "").replace("_", "").lower()
    sid = ev.get("session_id") or ev.get("conversation_id") or os.environ.get("GEMINI_SESSION_ID") or ""
    roots = ev.get("workspace_roots") or []
    cwd = ev.get("cwd") or (roots[0] if roots else "") or os.environ.get("GEMINI_CWD") or ""
    if name in START:
        agents.record(agent, "start", sid, ev.get("prompt", ""), cwd)
        return None
    if name in DONE:
        if ev.get("stop_hook_active"):  # the agent is continuing because of another Stop hook
            return None
        out = agents.record(agent, "done", sid, "", cwd)
    elif name in NEEDS_YOU:
        msg = str(ev.get("message", ""))
        if "waiting for your input" in msg.lower():  # Claude's idle reminder after a finished task
            return None
        out = agents.record(agent, "needs_you", sid, msg, cwd)
    else:
        return None
    if out:
        post(out)
    return out


def reply(agent, ev, event=""):
    """What to print so the agent carries on normally."""
    name = str(ev.get("hook_event_name") or event or "").lower()
    if agent == "gemini":
        return "{}"
    if agent == "cursor" and name == "beforesubmitprompt":
        return json.dumps({"continue": True})
    return ""


def run(agent, event=""):
    ev = {}
    try:
        ev = json.load(sys.stdin)
        if not isinstance(ev, dict):
            ev = {}
        handle(agent, ev, event)
    except Exception:
        pass
    out = reply(agent, ev, event)
    if out:
        print(out)
    sys.exit(0)


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "agent", sys.argv[2] if len(sys.argv) > 2 else "")
