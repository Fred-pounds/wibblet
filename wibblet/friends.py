"""Friends mode: a friend's Ricky can visit your desktop over the same Wi-Fi / LAN.

Off by default. When on, Ricky listens on port 7778 for visits signed with your shared
friend code (HMAC-SHA256), so only friends who know the code can send one. A visit carries
just a name, a level, a colour number and a short message; nothing else is shared.
"""
import hashlib
import hmac
import json
import os
import secrets
import socket
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from wibblet import core

PORT = 7778
CODE_FILE = os.path.join(core.HOME, "secrets", "friend.code")
VISIT_FILE = os.path.join(core.HOME, "visit.json")
COLOURS = [(1.0, 0.48, 0.72), (0.49, 0.88, 0.54), (1.0, 0.64, 0.36), (0.71, 0.55, 1.0), (1.0, 0.85, 0.3), (0.43, 0.94, 0.88)]
COLOUR_NAMES = ["pink", "green", "orange", "purple", "yellow", "mint"]
WORDS = ("mango kente drum river moon star cocoa palm jollof kenkey tiger lion zebra gecko comet cloud "
         "sunny rainy breezy lucky happy jumpy sleepy bouncy").split()


def enabled():
    return bool(core.settings().get("friends", False))


def code():
    try:
        with open(CODE_FILE) as f:
            return f.read().strip()
    except OSError:
        return None


def set_code(c=None):
    c = (c or "-".join(secrets.choice(WORDS) for _ in range(4))).strip().lower()
    os.makedirs(os.path.dirname(CODE_FILE), mode=0o700, exist_ok=True)
    fd = os.open(CODE_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(c)
    return c


def my_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packet is sent; this just picks the LAN interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _sign(c, body):
    return hmac.new(c.encode(), body.encode(), hashlib.sha256).hexdigest()


def _clean(s, n):
    return "".join(ch for ch in str(s) if ch.isprintable())[:n]


def send_visit(host, msg=""):
    """Send your Ricky to a friend's desktop. Returns their reply text."""
    c = code()
    if not c:
        raise RuntimeError("No friend code yet. Run: fun friends on")
    st = core.public_state()
    name = core.settings().get("friend_name") or os.environ.get("USER", "friend")
    payload = json.dumps({"name": _clean(name, 20), "level": int(st["level"]),
                          "col": int(core.settings().get("friend_colour", 0)) % len(COLOURS),
                          "msg": _clean(msg, 70), "t": int(time.time())}, ensure_ascii=False)
    body = json.dumps({"payload": payload, "sig": _sign(c, payload)}).encode()
    req = urllib.request.Request(f"http://{host}:{PORT}/visit", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r).get("reply", "ok")


class _Handler(BaseHTTPRequestHandler):
    last = {}  # ip -> time of last accepted visit

    def log_message(self, *a):
        pass

    def _reply(self, code_, obj):
        data = json.dumps(obj).encode()
        self.send_response(code_)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._reply(200, {"wibblet": True})

    def do_POST(self):
        ip = self.client_address[0]
        if self.path != "/visit":
            return self._reply(404, {"error": "nope"})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 2048:
            return self._reply(413, {"error": "too big"})
        if time.time() - self.last.get(ip, 0) < 30:
            return self._reply(429, {"error": "Ricky needs a rest between visits (30 s)"})
        try:
            outer = json.loads(self.rfile.read(n))
            payload, sig = outer["payload"], outer["sig"]
            c = code()
            if not c or not hmac.compare_digest(_sign(c, payload), str(sig)):
                return self._reply(403, {"error": "wrong friend code"})
            p = json.loads(payload)
            if abs(time.time() - int(p["t"])) > 300:
                return self._reply(403, {"error": "clock too far off"})
            visit = {"t": time.time(), "name": _clean(p["name"], 20) or "friend",
                     "level": max(1, min(999, int(p["level"]))), "col": int(p["col"]) % len(COLOURS),
                     "msg": _clean(p.get("msg", ""), 70)}
        except (ValueError, KeyError, TypeError):
            return self._reply(400, {"error": "bad visit"})
        self.last[ip] = time.time()
        tmp = VISIT_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(visit, f, ensure_ascii=False)
        os.replace(tmp, VISIT_FILE)
        self.server.on_visit(visit)
        self._reply(200, {"reply": f"{core.PET_NAME} waves back! 👋"})


def serve(on_visit):
    """Start listening for visits (in a thread). Returns the server so it can be shut down."""
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), _Handler)
    srv.on_visit = on_visit
    import threading
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
