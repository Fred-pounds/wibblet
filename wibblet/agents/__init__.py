"""What your AI agents are doing right now: Claude Code, Codex, Gemini CLI...

Each agent's hooks call bin/agent_hook.py (agents/hook.py), which records sessions here (~/.wibblet/agents.json):
    working    you sent a prompt and the agent is on it
    needs_you  it's waiting for your permission or answer
    done       it finished (Ricky dances if it took a while)
The agent board card and `fun agents` read the same file. Only the first words of each prompt are
kept, only on this computer, and sessions are forgotten after a day.
Kept small and import-light: hooks run on every prompt and must be quick.
"""
import fcntl
import json
import os
import time
from contextlib import contextmanager

HOME = os.environ.get("WIBBLET_HOME") or os.path.expanduser("~/.wibblet")
FILE = os.path.join(HOME, "agents.json")
AGENTS = {"claude": ("Claude", "🟠"), "codex": ("Codex", "⚪"), "gemini": ("Gemini", "🔷"),
          "cursor": ("Cursor", "⬛"), "opencode": ("OpenCode", "🟩")}
STATES = ("working", "needs_you", "done")
ANNOUNCE_AFTER = 45     # seconds: only long jobs make Ricky dance
FORGET_DONE = 3 * 3600  # finished sessions leave the board after 3 h
STALE = 6 * 3600        # a "working" session with no news for 6 h was probably closed


def label(agent):
    return AGENTS.get(agent, (agent.title()[:12], "🤖"))


def short(text, n=48):
    words = " ".join(str(text or "").split())
    return words[:n] + ("…" if len(words) > n else "")


@contextmanager
def _locked():
    os.makedirs(HOME, exist_ok=True)
    with open(FILE + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            with open(FILE) as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        yield data
        cutoff = time.time() - 86400
        data = {k: v for k, v in data.items() if isinstance(v, dict) and v.get("t", 0) > cutoff}
        tmp = FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f)
        os.replace(tmp, FILE)


def record(agent, kind, session="", text="", cwd="", now=None):
    """Note an event. kind: start | done | needs_you. Returns what Ricky should announce, or None."""
    now = now or time.time()
    agent = str(agent)[:20]
    key = f"{agent}:{str(session)[:80] or 'default'}"
    project = os.path.basename(str(cwd).rstrip("/"))[:30] if cwd else ""
    with _locked() as data:
        s = data.get(key) or {"agent": agent, "start": now, "what": "", "project": project}
        if project:
            s["project"] = project
        if kind == "start":
            s.update(state="working", start=now, what=short(text) or s.get("what", ""), note="")
        elif kind == "needs_you":
            s.update(state="needs_you", note=short(text, 80))
        elif kind == "done":
            was_working = s.get("state") in ("working", "needs_you")
            s.update(state="done", secs=int(now - s.get("start", now)) if was_working else 0, note="")
        else:
            return None
        s["t"] = now
        data[key] = s
        out = dict(s, kind=kind, label=label(agent)[0])
    if kind == "done" and out.get("secs", 0) < ANNOUNCE_AFTER:
        return None
    return out


def sessions(now=None):
    """Current sessions, the ones needing you first, then working, then recently done."""
    now = now or time.time()
    try:
        with open(FILE) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for key, s in data.items():
        if not isinstance(s, dict) or s.get("state") not in STATES:
            continue
        if s["state"] == "done" and now - s.get("t", 0) > FORGET_DONE:
            continue
        if s["state"] != "done" and now - s.get("t", 0) > STALE:
            continue
        out.append(dict(s, key=key, label=label(s.get("agent", ""))[0], icon=label(s.get("agent", ""))[1]))
    order = {"needs_you": 0, "working": 1, "done": 2}
    return sorted(out, key=lambda s: (order[s["state"]], -s.get("t", 0)))


def summary(now=None):
    """A few words for Ricky's bubble / the CLI: '2 working · 1 needs you'."""
    ss = sessions(now)
    n = {k: sum(1 for s in ss if s["state"] == k) for k in STATES}
    bits = []
    if n["needs_you"]:
        bits.append(f"{n['needs_you']} need{'s' if n['needs_you'] == 1 else ''} you")
    if n["working"]:
        bits.append(f"{n['working']} working")
    if n["done"]:
        bits.append(f"{n['done']} done")
    return " · ".join(bits) or "no agents running"


def ago(secs):
    secs = max(0, int(secs))
    if secs < 60:
        return f"{secs}s"
    if secs < 3600:
        return f"{secs // 60}m"
    return f"{secs // 3600}h{(secs % 3600) // 60:02d}"


def clear_done():
    with _locked() as data:
        for k in [k for k, v in data.items() if isinstance(v, dict) and v.get("state") == "done"]:
            data.pop(k)
