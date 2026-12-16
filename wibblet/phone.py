"""Phone reminders (opt-in) through ntfy: a free, open-source push service with Android and iPhone apps.

    fun phone setup      makes your private channel and shows how to subscribe on your phone
    fun phone test       sends a test reminder
    fun phone off        stops sending (on to restart)

What goes to the phone: reminders only. An agent needs you or finished a long job, today's
study session, focus/break timers, the weekly review, and anything an agent asks Ricky to
tell you. Not XP, quests or chatter.

Privacy:
  - Off until you set it up. Your channel name is random, so nobody can guess it.
  - Messages pass through the ntfy server (ntfy.sh unless you host your own), and they aren't
    end-to-end encrypted. Turn details off (`fun phone details off`) and the phone only gets
    "Ricky has a reminder for you"; host your own ntfy and nothing leaves your network.
  - By default, only while you're away from the laptop (idle 5+ minutes or locked).
  - A self-hosted server's access token lives in ~/.wibblet/secrets/ntfy.token and goes only in a header.
"""
import ipaddress
import json
import os
import secrets
import threading
import time
import urllib.parse
import urllib.request

from wibblet import core

DEFAULT_SERVER = "https://ntfy.sh"
PRESENCE = os.path.join(core.HOME, "presence.json")
SENT = os.path.join(core.HOME, "phone-sent.json")
TOKEN = os.path.join(core.HOME, "secrets", "ntfy.token")
AWAY_AFTER = 300   # seconds idle before you count as away
DAILY_CAP = 40
UA = "Wibblet/1.0"


def config():
    c = core.settings().get("phone") or {}
    return {"on": bool(c.get("on")), "server": c.get("server") or DEFAULT_SERVER, "topic": c.get("topic", ""),
            "details": c.get("details", True), "away_only": c.get("away_only", True)}


def _save(**changes):
    c = config()
    c.update(changes)
    core.set_setting("phone", c)
    return c


def check_server(url):
    """https anywhere; plain http only to this computer or your own network."""
    u = urllib.parse.urlparse(str(url).strip().rstrip("/"))
    if u.scheme not in ("https", "http") or not u.hostname:
        raise ValueError("That doesn't look like a server address (e.g. https://ntfy.example.com)")
    if u.scheme == "http":
        try:
            private = ipaddress.ip_address(u.hostname).is_private
        except ValueError:
            private = u.hostname in ("localhost",) or u.hostname.endswith((".local", ".lan", ".home"))
        if not private:
            raise ValueError("Use https for a server on the internet (http only for your own network)")
    return f"{u.scheme}://{u.netloc}{u.path}".rstrip("/")


def new_topic():
    abc = "abcdefghjkmnpqrstuvwxyz23456789"  # no l/1, o/0, i: easy to type on a phone
    return "ricky-" + "".join(secrets.choice(abc) for _ in range(15))  # ~74 bits: nobody can guess it


def setup(server=None):
    c = config()
    return _save(on=True, server=check_server(server) if server else c["server"],
                 topic=c["topic"] or new_topic())


def link(c=None):
    c = c or config()
    return f"{c['server']}/{c['topic']}" if c["topic"] else ""


def token():
    try:
        with open(TOKEN) as f:
            return f.read().strip()
    except OSError:
        return ""


def save_token(t):
    t = str(t).strip()
    os.makedirs(os.path.dirname(TOKEN), mode=0o700, exist_ok=True)
    if not t:
        if os.path.exists(TOKEN):
            os.remove(TOKEN)  # our own one-line secret file; nothing to keep
        return
    fd = os.open(TOKEN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(t)


# ---------------------------------------------------------------- are you at the laptop?
def note_presence(idle_ms):
    """Ricky calls this every few seconds with how long you've been idle."""
    try:
        with open(PRESENCE + ".tmp", "w") as f:
            json.dump({"t": time.time(), "idle": idle_ms / 1000}, f)
        os.replace(PRESENCE + ".tmp", PRESENCE)
    except OSError:
        pass


def away(now=None):
    now = now or time.time()
    try:
        with open(PRESENCE) as f:
            p = json.load(f)
    except (OSError, ValueError):
        return False
    if now - p.get("t", 0) > 600:  # Ricky hasn't checked in: probably asleep or off, nothing to compare
        return False
    return p.get("idle", 0) + (now - p["t"]) >= AWAY_AFTER


# ---------------------------------------------------------------- sending
def _recent(now):
    try:
        with open(SENT) as f:
            return [x for x in json.load(f) if now - x["t"] < 86400]
    except (OSError, ValueError):
        return []


def should_send(title, body, now=None, force=False):
    """(yes/no, why not)."""
    now = now or time.time()
    c = config()
    if not c["on"] or not c["topic"]:
        return False, "phone reminders are off"
    if force:
        return True, ""
    if c["away_only"] and not away(now):
        return False, "you're at the laptop"
    sent = _recent(now)
    if len(sent) >= DAILY_CAP:
        return False, "daily limit reached"
    key = f"{title}|{body}"
    if any(x["k"] == key and now - x["t"] < 600 for x in sent):
        return False, "just sent that"
    return True, ""


def _post(c, title, body, tags, priority):
    if not c["details"]:
        from wibblet import characters
        title, body = f"💙 {characters.name()}", f"{characters.name()} has a reminder for you. Open your laptop to see it."
    data = {"topic": c["topic"], "title": title[:120], "message": body[:1000] or title[:120],
            "tags": tags or [], "priority": priority}
    headers = {"Content-Type": "application/json", "User-Agent": UA}
    if token():
        headers["Authorization"] = f"Bearer {token()}"
    req = urllib.request.Request(c["server"], data=json.dumps(data).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=8) as r:
        r.read()


def push(title, body="", tags=None, priority=3, force=False, wait=False):
    """Send a reminder if the settings allow it. Returns (sent?, reason). Never raises."""
    now = time.time()
    ok, why = should_send(title, body, now, force)
    if not ok:
        return False, why
    sent = _recent(now) + [{"t": now, "k": f"{title}|{body}"}]
    try:
        with open(SENT, "w") as f:
            json.dump(sent[-DAILY_CAP:], f)
    except OSError:
        pass
    result = {}

    def go():
        try:
            _post(config(), title, body, tags, priority)
            result["ok"] = True
        except Exception as e:  # never print the token or the topic
            result["err"] = getattr(e, "reason", None) or getattr(e, "code", None) or type(e).__name__
    if wait:
        go()
        return bool(result.get("ok")), "" if result.get("ok") else f"couldn't reach the server ({result.get('err')})"
    threading.Thread(target=go, daemon=True).start()
    return True, ""
