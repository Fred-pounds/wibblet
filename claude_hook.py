#!/usr/bin/env python3
"""Claude Code hook -> Ricky.

  UserPromptSubmit  remember when a task started (and its first words, kept only on this laptop)
  Stop              if the task took 45 s or more, Ricky dances: "Claude finished: ..."
  Notification      Claude needs your permission / answer: Ricky waves + notification

Always quiet and quick: prints nothing (stdout from UserPromptSubmit would be added to Claude's context),
never blocks Claude, and exits 0 even if Ricky isn't running.
"""
import json
import os
import sys
import time
import urllib.request

HOME = os.environ.get("FUNBOX_HOME") or os.path.expanduser("~/.funbox")
SESSIONS = os.path.join(HOME, "claude-sessions.json")
MIN_SECS = 45


def token():
    try:
        with open(os.path.join(HOME, "secrets", "api.token")) as f:
            return f.read().strip()
    except OSError:
        return ""


def post(payload):
    try:
        req = urllib.request.Request("http://127.0.0.1:7777/api/claude", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json", "X-Funbox-Token": token()},
                                     method="POST")
        urllib.request.urlopen(req, timeout=1).read()
    except Exception:
        pass


def load():
    try:
        with open(SESSIONS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(data):
    cutoff = time.time() - 86400
    data = {k: v for k, v in data.items() if v.get("t", 0) > cutoff}
    tmp = SESSIONS + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, SESSIONS)


def main():
    try:
        ev = json.load(sys.stdin)
    except ValueError:
        return
    name = ev.get("hook_event_name") or (sys.argv[1] if len(sys.argv) > 1 else "")
    sid = str(ev.get("session_id", ""))[:80]
    if name == "UserPromptSubmit":
        words = " ".join(str(ev.get("prompt", "")).split())
        data = load()
        data[sid] = {"t": time.time(), "what": words[:48] + ("..." if len(words) > 48 else "")}
        save(data)
    elif name == "Stop":
        if ev.get("stop_hook_active"):
            return
        data = load()
        s = data.pop(sid, None)
        if s:
            save(data)
            secs = time.time() - s["t"]
            if secs >= MIN_SECS:
                post({"kind": "done", "text": s.get("what", ""), "secs": int(secs)})
    elif name == "Notification":
        msg = str(ev.get("message", ""))
        if "waiting for your input" in msg.lower():  # the idle reminder after a finished task: Stop covered it
            return
        post({"kind": "needs_you", "text": msg[:80]})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
