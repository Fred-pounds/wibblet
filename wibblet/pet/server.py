"""Ricky's local web server (127.0.0.1): the start page, Fun Zone and the /api used by
the games, VS Code, the terminal, Claude hooks and the MCP server."""
import wibblet.pet  # noqa: F401  (GTK setup)
import hmac
import json
import os
import random
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from gi.repository import GLib

from wibblet.ai import brain
from wibblet import core

from wibblet.pet.config import LIVE, PORT, read_live


PET = None  # the Ricky window, for the local server's reactions


# ---------------------------------------------------------------- web server
class StartPageHandler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=os.path.join(wibblet.PACKAGE_DIR, "startpage"), **kw)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")  # no other site can frame Ricky's buttons
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def _host_ok(self):
        """Only answer requests addressed to this machine (stops DNS-rebinding sites reading your data)."""
        return self.headers.get("Host", "") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def _caller_ok(self):
        """Who may change things: Ricky's own pages, or local programs that know the secret token."""
        origin = self.headers.get("Origin")
        if origin:
            return origin in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")
        if self.headers.get("Sec-Fetch-Site") == "same-origin":
            return True
        tok = self.headers.get("X-Wibblet-Token", "")
        return bool(tok) and hmac.compare_digest(tok, core.api_token())

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _bytes(self, data, ctype, filename=None):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def _writing_get(self, parts):
        """Your own writing (see writing.py). Only our pages may ask, and nothing here leaves the computer."""
        from wibblet import writing
        try:
            if not parts:
                return self._json(writing.status())
            if parts == ["deleted"]:
                return self._json({"entries": writing.entries(deleted=True)})
            if parts == ["search"]:
                from urllib.parse import parse_qs
                q = parse_qs(self.path.partition("?")[2]).get("q", [""])[0]
                return self._json({"ids": writing.search(q)})
            if parts == ["highlights"]:
                return self._json({"highlights": writing.highlights()})
            if parts[0] == "year" and len(parts) == 2:
                return self._json(writing.year(parts[1]))
            if parts == ["export"]:
                return self._bytes(writing.export_zip(), "application/zip",
                                   time.strftime("wibblet-writing-%Y-%m-%d.zip"))
            if parts[0] == "media" and len(parts) == 2:
                return self._bytes(*writing.read_media(parts[1]))
            if len(parts) == 2 and parts[1] == "versions":
                return self._json({"versions": writing.versions(parts[0])})
            if len(parts) == 3 and parts[1] == "versions":
                return self._json(writing.version(parts[0], parts[2]))
            if len(parts) == 1:
                return self._json(writing.read(parts[0]))
        except writing.Locked:
            return self._json({"error": "locked", "locked": True}, 423)
        except (ValueError, OSError):
            return self._json({"error": "not found"}, 404)
        return self._json({"error": "not found"}, 404)

    def _writing_post(self, parts):
        from wibblet import writing
        query = dict(q.split("=", 1) for q in self.path.partition("?")[2].split("&") if "=" in q)
        n = int(self.headers.get("Content-Length") or 0)
        raw_parts = parts in (["media"], ["voice"])
        limit = writing.MAX_MEDIA if raw_parts else 4 * writing.MAX_CHARS + 65536
        if n > limit:
            return self._json({"error": "That's too big."}, 413)
        raw = self.rfile.read(n) if n > 0 else b""
        body = {}
        if not raw_parts:
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError):
                body = {}
            if not isinstance(body, dict):
                body = {}
        try:
            if parts == ["save"]:
                extra = {k: body[k] for k in ("notebook", "tags", "slug", "description", "opens", "snapshot")
                         if k in body}
                out = writing.save(body.get("id"), body.get("body", ""), body.get("title", ""),
                                   body.get("kind", "thought"), body.get("mood", ""), body.get("pinned"), **extra)
                if out.get("celebrate") and PET:  # a writing streak: your pet dances (it never sees the words)
                    days = out["celebrate"]
                    GLib.idle_add(lambda: PET.announce(f"🔥 {days} days of writing in a row! So proud of you ✍️",
                                                       "dance", False) and False)
                return self._json(out)
            if parts == ["lock", "unlock"]:
                ok = writing.unlock(body.get("passcode", ""))
                return self._json({"ok": ok} if ok else {"error": "That's not the passcode."}, 200 if ok else 403)
            if parts == ["lock", "now"]:
                writing.lock_now()
                return self._json({"ok": True})
            if parts == ["lock", "set"]:
                return self._json({"ok": writing.set_lock(body.get("passcode", ""))})
            if parts == ["lock", "remove"]:
                return self._json({"ok": writing.remove_lock(body.get("passcode", ""))})
            if parts == ["lock", "change"]:
                return self._json({"ok": writing.change_passcode(body.get("old", ""), body.get("new", ""))})
            if parts == ["media"]:
                return self._json({"name": writing.save_media(raw, query.get("ext", ""))})
            if parts == ["voice"]:
                return self._json(writing.voice_note(raw, query.get("keep") == "1"))
            if parts == ["highlight"]:
                return self._json(writing.add_highlight(body.get("id"), body.get("text")))
            if len(parts) == 3 and parts[0] == "highlight" and parts[2] == "remove":
                return self._json({"ok": writing.remove_highlight(parts[1])})
            if parts == ["import"]:
                return self._json({"added": writing.import_files(list(body.get("files") or []))})
            if parts == ["prefs"]:
                keys = ("goal", "nudge", "nudge_time", "sync_dir")
                return self._json({"prefs": writing.set_prefs(**{k: body[k] for k in keys if k in body})})
            if parts == ["assist"]:
                return self._json(writing.assist(body.get("id"), body.get("action")))
            if len(parts) == 2 and parts[1] in ("delete", "restore"):
                getattr(writing, parts[1])(parts[0])
                return self._json({"ok": True})
            if len(parts) == 3 and parts[1] == "restore-version":
                return self._json(writing.restore_version(parts[0], parts[2]))
        except writing.Locked:
            return self._json({"error": "locked", "locked": True}, 423)
        except FileNotFoundError:
            return self._json({"error": "not found"}, 404)
        except (ValueError, TypeError) as e:
            return self._json({"error": str(e)}, 400)
        return self._json({"error": "unknown"}, 404)

    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "forbidden"}, 403)
        if self.path.startswith("/api/state"):
            return self._json(core.public_state())
        if self.path.startswith("/api/todos"):
            return self._json({"todos": core.todos(include_done=True)})
        if self.path.startswith("/api/trophies"):
            return self._json({"trophies": core.trophies(), "stats": core.read_state().get("stats", {})})
        if self.path.startswith("/api/writing"):  # your own writing: private, so only our pages may read it
            if not self._caller_ok():
                return self._json({"error": "forbidden"}, 403)
            return self._writing_get(self.path.split("?")[0].strip("/").split("/")[2:])
        if self.path.startswith("/api/diary"):
            return self._json({"entries": brain.diary_entries(), "connected": brain.connected()})
        if self.path.split("?")[0] == "/dark.css":  # dark mode for every page (empty when it's off)
            body = b""
            if core.settings().get("dark", True):
                with open(os.path.join(wibblet.PACKAGE_DIR, "startpage", "dark.css"), "rb") as f:
                    body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/css")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()

    def do_POST(self):
        # Only Ricky's own pages and local programs with the token (blocks other sites and other users).
        if not self._host_ok() or not self._caller_ok():
            return self._json({"error": "forbidden"}, 403)
        if self.path.startswith("/api/quest/"):
            msgs = core.manual_quest(self.path.rsplit("/", 1)[-1])
            return self._json({"msgs": msgs, "state": core.public_state()})
        if self.path.startswith("/api/play/"):  # /api/play/<game>/<score>
            parts = self.path.split("?")[0].strip("/").split("/")
            if len(parts) == 4 and parts[3].isdigit():
                msgs = core.on_game(parts[2], int(parts[3]))
                return self._json({"msgs": msgs, "state": core.public_state()})
        if self.path.startswith("/api/writing/"):
            return self._writing_post(self.path.split("?")[0].strip("/").split("/")[2:])
        if self.path.startswith("/api/listen"):  # `fun listen`, e.g. from a keyboard shortcut
            if PET:
                GLib.idle_add(lambda: __import__("wibblet.pet.voice_ui", fromlist=["x"]).listen(PET) and False)
            return self._json({"ok": bool(PET)})
        if self.path.startswith(("/api/say", "/api/claude", "/api/agent", "/api/todo")):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n)) if 0 < n <= 8192 else {}
            except ValueError:
                body = {}
            if self.path.startswith("/api/say"):  # Ricky says something (from Claude, scripts...)
                text = str(body.get("text", ""))[:160]
                if text and PET:
                    GLib.idle_add(lambda: PET.announce(text, body.get("trick", "jump"), bool(body.get("notify"))) and False)
                return self._json({"ok": bool(text)})
            if self.path.startswith(("/api/agent", "/api/claude")):  # agent hooks (agents/hook.py)
                if self.path.startswith("/api/claude"):
                    body.setdefault("label", "Claude")  # hooks from before the agent board
                if PET:
                    GLib.idle_add(lambda: PET.agent_event(body) and False)
                return self._json({"ok": True})
            parts = self.path.split("?")[0].strip("/").split("/")  # api/todo/<id>/<done|remove> or api/todo/add
            if parts[2:3] == ["add"]:
                try:
                    item = core.add_todo(body.get("text", ""), body.get("due"), "you")
                except ValueError:
                    return self._json({"error": "empty"}, 400)
                return self._json({"item": item})
            if len(parts) == 4 and parts[2].isdigit():
                if parts[3] == "done":
                    hit, msgs = core.complete_todo(int(parts[2]))
                    if hit and PET:
                        GLib.idle_add(lambda: PET.announce(f"✅ {hit['text'][:50]}\n+{core.TODO_XP} XP!", "dance") and False)
                    return self._json({"ok": bool(hit), "msgs": msgs})
                if parts[3] == "remove":
                    return self._json({"ok": core.remove_todo(int(parts[2]))})
            return self._json({"error": "unknown"}, 404)
        if self.path.startswith("/api/react/"):  # VS Code / terminal reactions
            kind = self.path.split("?")[0].rsplit("/", 1)[-1]
            lines = {"commit": ("dance", "Commit! 🕺 Ship it!"), "test_pass": ("jump", "Tests passed! 🎉"),
                     "test_fail": (None, "Tests failed... we fix it together 💪"),
                     "cmd_fail": (None, "Oops, that command failed 😬"), "long_done": ("jump", "Your long command finished! ✅")}
            if kind in lines:
                core._emit(kind)
            if kind in lines and PET:
                trick, line = lines[kind]
                GLib.idle_add(lambda: (PET.do_trick(trick) if trick else None, PET.say(line, 5)) and False)
            return self._json({"ok": kind in lines})
        if self.path.startswith("/api/stick/"):  # put a sticker on the desktop
            sid = self.path.split("?")[0].rsplit("/", 1)[-1]
            st = core.read_state()
            if sid not in core.STICKERS_BY_ID or st.get("stickers", {}).get(sid, 0) < 1:
                return self._json({"error": "you don't have that sticker yet"}, 400)
            placed = (read_live("stickers") or {}).get("placed", [])
            if sum(1 for p in placed if p["id"] == sid) >= st["stickers"][sid]:
                return self._json({"msgs": ["All your copies of that one are already on the desktop!"]})
            # land in the open meadow (bottom right), clear of the cards; drag it anywhere after
            placed.append({"id": sid, "x": random.randint(1160, 1760), "y": random.randint(760, 850),
                           "rot": random.uniform(-14, 14), "key": f"{sid}-{time.time():.0f}"})
            with open(LIVE["stickers"], "w") as f:
                json.dump({"placed": placed}, f)
            return self._json({"msgs": ["Stuck it on your desktop! Drag it anywhere ✨"]})
        if self.path.startswith("/api/place/"):  # revisit a place from the journey (or follow the story again)
            pid = self.path.split("?")[0].rsplit("/", 1)[-1]
            info = core.story_info()
            if pid == "story":
                core.set_setting("place_view", None)
            elif pid in info["visited"] or pid == "meadow":
                core.set_setting("place_view", pid)
            else:
                return self._json({"error": "Ricky hasn't been there yet!"}, 400)
            subprocess.Popen([sys.executable, os.path.expanduser("~/.wibblet/desktop/wallpaper.py"), "--apply"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return self._json({"msgs": ["Travelling there... 🧳 (the wallpaper repaints in about 20 seconds)"]})
        if self.path.startswith("/api/scene/"):
            sid = self.path.split("?")[0].rsplit("/", 1)[-1]
            if sid not in core.read_state().get("scenes", ["classic"]):
                return self._json({"error": "locked"}, 400)
            core.set_setting("scene", sid)
            subprocess.Popen([sys.executable, os.path.expanduser("~/.wibblet/desktop/wallpaper.py"), "--apply"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return self._json({"msgs": ["Painting your new wallpaper... 🎨 (about 20 seconds)"]})
        if self.path.startswith("/api/sounds/"):
            on = self.path.rstrip("/").endswith("on")
            core.set_setting("sounds", on)
            return self._json({"msgs": ["Sounds on 🔊" if on else "Sounds muted 🔇"]})
        return self._json({"error": "not found"}, 404)


def start_server():
    core.api_token()  # make sure the token exists before anyone needs it
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), StartPageHandler)
    except OSError:
        return
    threading.Thread(target=srv.serve_forever, daemon=True).start()
