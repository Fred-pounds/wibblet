#!/usr/bin/env python3
"""Ricky, the Funbox desktop pet. Also serves the start page on 127.0.0.1:7777."""
import os

os.environ.setdefault("GDK_BACKEND", "x11")  # XWayland lets us place the window freely
os.environ["LC_TIME"] = "en_GB.UTF-8"  # English day/month names (calendar too)

import datetime  # noqa: E402
import fcntl  # noqa: E402
import json
import signal  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer  # noqa: E402

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_foreign("cairo")
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import core  # noqa: E402
import brain  # noqa: E402
import friends  # noqa: E402
import sorter  # noqa: E402

W, H = 250, 240
BODY_R = 36
FOOT_Y = H - 14          # where the feet touch the ground inside the window
SLEEP_AFTER = 180        # seconds of no input before Ricky naps
BREAK_AFTER = 300        # an idle stretch this long counts as a real break
HUNGRY_AFTER = 2 * 3600  # no break for this long -> hungry
PORT = 7777

OUTLINE = (0.17, 0.13, 0.25)
SKINS = {"default": (0.36, 0.78, 1.0), "bubblegum": (1.0, 0.48, 0.78)}

LINES = {
    "pet": ["Hehe, that tickles!", "Ricky Ricky! 💙", "Again! Again!", "Wheee!", "*happy wobble*",
            "You're my favourite human.", "Ta-daa! ✨", "I've been practising that one!"],
    "wake": ["Oh! You're back! 👀", "*yawn* ...I wasn't sleeping.", "Hi hi hi! Missed you!",
             "Break over? Let's GO! 🚀"],
    "hungry": ["I'm hungry... take a break? 🍪", "Psst. 2 hours! Stretch those legs!",
               "My tummy says: break time! 🥺", "Water? Snack? Walk? Anything? 🙏"],
    "idle": ["La la la~ 🎵", "Did you drink water? 💧", "You're doing great!", "Ricky.",
             "Commit early, commit often!", "*looks around curiously*", "Nice desktop you've got here."],
    "fed": ["Nom nom nom! 🍪 Thanks!", "Yum! Break XP for you!", "Refreshed! Let's go! ⚡"],
    "full": ["I'm still full! Come back later 😋"],
}


LIVE = {name: os.path.join(core.HOME, f"{name}.json") for name in ("weather", "focus", "gallery_now", "stickers")}


PET = None  # the Ricky window, for the local server's reactions


def read_live(name, max_age=None):
    try:
        with open(LIVE[name]) as f:
            data = json.load(f)
        if max_age and time.time() - data.get("t", 0) > max_age:
            return None
        return data
    except (OSError, ValueError):
        return None


def holiday(day=None):
    """Seasonal outfit for today: (outfit, greeting or None)."""
    import datetime
    d = day or datetime.date.today()
    first_friday_dec = next(datetime.date(d.year, 12, k) for k in range(1, 8)
                            if datetime.date(d.year, 12, k).weekday() == 4)
    ghana = core.settings().get("flavour") == "ghana"
    if ghana and d == first_friday_dec:
        return "straw", "Happy Farmers' Day! 🌾 Thank a farmer today!"
    if ghana and (d.month, d.day) in ((3, 6),):
        return "flag", "Happy Independence Day, Ghana! 🇬🇭 Freedom and justice!"
    if ghana and (d.month, d.day) == (7, 1):
        return "flag", "Happy Republic Day! 🇬🇭"
    if ghana and (d.month, d.day) == (9, 21):
        return "flag", "Happy Founders' Day! 🇬🇭"
    if (d.month, d.day) in ((12, 31), (1, 1)):
        return "newyear", "Happy New Year!! 🎆🥳"
    if (d.month, d.day) == (2, 14):
        return "hearts", "Happy Val's Day! 💖 You're loved!"
    if (d.month, d.day) == (10, 31):
        return "witch", "Boo! 🎃 Happy Halloween!"
    if d.month == 12 and d.day <= 26:
        return "santa", ("Merry Christmas!! 🎄🎁" if d.day == 25 else None)
    return None, None


def music_status():
    """('Playing', title) for the first playing media player, else (None, None)."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        names = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                              "ListNames", None, None, Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
        for n in names:
            if not n.startswith("org.mpris.MediaPlayer2."):
                continue
            props = bus.call_sync(n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll",
                                  GLib.Variant("(s)", ("org.mpris.MediaPlayer2.Player",)), None,
                                  Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
            if props.get("PlaybackStatus") == "Playing":
                title = (props.get("Metadata") or {}).get("xesam:title") or ""
                return "Playing", title
    except GLib.Error:
        pass
    return None, None


def hsv(h, s=0.65, v=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]


# ---------------------------------------------------------------- web server
class StartPageHandler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=os.path.join(HERE, "startpage"), **kw)

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/state"):
            return self._json(core.public_state())
        if self.path.startswith("/api/todos"):
            return self._json({"todos": core.todos(include_done=True)})
        if self.path.startswith("/api/trophies"):
            return self._json({"trophies": core.trophies(), "stats": core.read_state().get("stats", {})})
        if self.path.startswith("/api/diary"):
            return self._json({"entries": brain.diary_entries(), "connected": brain.connected()})
        if self.path.split("?")[0] == "/dark.css":  # dark mode for every page (empty when it's off)
            body = b""
            if core.settings().get("dark", True):
                with open(os.path.join(HERE, "startpage", "dark.css"), "rb") as f:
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
        # Only accept requests from our own page (blocks drive-by posts from other sites).
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            return self._json({"error": "forbidden"}, 403)
        if self.path.startswith("/api/quest/"):
            msgs = core.manual_quest(self.path.rsplit("/", 1)[-1])
            return self._json({"msgs": msgs, "state": core.public_state()})
        if self.path.startswith("/api/play/"):  # /api/play/<game>/<score>
            parts = self.path.split("?")[0].strip("/").split("/")
            if len(parts) == 4 and parts[3].isdigit():
                msgs = core.on_game(parts[2], int(parts[3]))
                return self._json({"msgs": msgs, "state": core.public_state()})
        if self.path.startswith("/api/say") or self.path.startswith("/api/claude") or self.path.startswith("/api/todo"):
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
            if self.path.startswith("/api/claude"):  # Claude Code hooks
                if PET:
                    GLib.idle_add(lambda: PET.claude_event(body) and False)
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
            subprocess.Popen([sys.executable, os.path.expanduser("~/.funbox/desktop/wallpaper.py"), "--apply"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return self._json({"msgs": ["Travelling there... 🧳 (the wallpaper repaints in about 20 seconds)"]})
        if self.path.startswith("/api/scene/"):
            sid = self.path.split("?")[0].rsplit("/", 1)[-1]
            if sid not in core.read_state().get("scenes", ["classic"]):
                return self._json({"error": "locked"}, 400)
            core.set_setting("scene", sid)
            subprocess.Popen([sys.executable, os.path.expanduser("~/.funbox/desktop/wallpaper.py"), "--apply"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return self._json({"msgs": ["Painting your new wallpaper... 🎨 (about 20 seconds)"]})
        if self.path.startswith("/api/sounds/"):
            on = self.path.rstrip("/").endswith("on")
            core.set_setting("sounds", on)
            return self._json({"msgs": ["Sounds on 🔊" if on else "Sounds muted 🔇"]})
        return self._json({"error": "not found"}, 404)


def start_server():
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), StartPageHandler)
    except OSError:
        return
    threading.Thread(target=srv.serve_forever, daemon=True).start()


# ---------------------------------------------------------------- the pet
class Particle:
    def __init__(self, x, y, kind):
        self.x, self.y, self.kind = x, y, kind
        a = random.uniform(-math.pi, 0)
        sp = random.uniform(2, 6)
        self.vx, self.vy = math.cos(a) * sp, math.sin(a) * sp - 2
        self.life = 1.0
        self.color = hsv(random.random(), 0.7)
        self.rot = random.uniform(0, 6)

    def step(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.25
        self.rot += 0.2
        self.life -= 0.02
        return self.life > 0



CHAT_CSS = b"""
.rchat { background: #1b1430; }
.rchat-head { background: #6b45c9; color: #fff; padding: 10px 14px; font-weight: 800; font-size: 15px; }
.rchat-me, .rchat-ricky, .rchat-wait { border-radius: 16px; padding: 8px 12px; margin: 4px 10px; font-size: 13px;
    border: 2.5px solid #0c0818; color: #efe9ff; }
.rchat-me { background: #5a4410; color: #fff3c4; }
.rchat-ricky { background: #2c2147; }
.rchat-wait { background: #251b3d; color: #b3a6d6; font-style: italic; }
.rchat-entry { border-radius: 14px; border: 2.5px solid #4a3d6e; padding: 6px 10px; background: #251b3d; color: #efe9ff;
    font-size: 13px; caret-color: #ff5fa2; }
.rchat-send { border-radius: 14px; border: 2.5px solid #0c0818; background: #d94a8a; color: #fff; font-weight: 800; }
.rchat-tip { color: #b3a6d6; font-size: 11px; margin: 2px 12px 6px; }
"""


class ChatWindow(Gtk.Window):
    """Talk to Ricky (powered by your Gemini key)."""

    def __init__(self, pet):
        super().__init__(title="Chat with Ricky")
        self.pet = pet
        self.history = brain.load_chat()
        self.set_default_size(440, 620)
        self.set_icon_name("face-smile")
        css = Gtk.CssProvider()
        css.load_from_data(CHAT_CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("rchat")
        head = Gtk.Label(label="💙  Ricky", xalign=0)
        head.get_style_context().add_class("rchat-head")
        box.pack_start(head, False, False, 0)
        self.scroll = Gtk.ScrolledWindow(vexpand=True)
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=8, margin_bottom=8)
        self.scroll.add(self.list)
        box.pack_start(self.scroll, True, True, 0)
        tip = Gtk.Label(label="Ask me anything: plan your day, explain stuff, or just chat 🫧", xalign=0)
        tip.get_style_context().add_class("rchat-tip")
        box.pack_start(tip, False, False, 0)
        row = Gtk.Box(spacing=8, margin_start=10, margin_end=10, margin_bottom=10)
        self.entry = Gtk.Entry(placeholder_text="Say something to Ricky...")
        self.entry.get_style_context().add_class("rchat-entry")
        self.entry.connect("activate", self.send)
        btn = Gtk.Button(label="Send ➤")
        btn.get_style_context().add_class("rchat-send")
        btn.connect("clicked", self.send)
        row.pack_start(self.entry, True, True, 0)
        row.pack_start(btn, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.add(box)
        if not self.history:
            self.bubble("model", "Hiii! I'm Ricky 💙 What are we doing today?")
        for r, t in self.history[-20:]:
            self.bubble(r, t)
        self.busy = False
        self.show_all()
        self.entry.grab_focus()

    def bubble(self, role, text, wait=False):
        lbl = Gtk.Label(label=text, xalign=0, wrap=True, selectable=not wait)
        lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lbl.set_max_width_chars(42)
        lbl.get_style_context().add_class("rchat-wait" if wait else "rchat-me" if role == "user" else "rchat-ricky")
        holder = Gtk.Box()
        holder.pack_end(lbl, False, False, 0) if role == "user" else holder.pack_start(lbl, False, False, 0)
        self.list.pack_start(holder, False, False, 0)
        holder.show_all()
        GLib.timeout_add(60, self.to_bottom)
        return holder

    def to_bottom(self):
        adj = self.scroll.get_vadjustment()
        adj.set_value(adj.get_upper())
        return False

    def send(self, *_):
        msg = self.entry.get_text().strip()
        if not msg or self.busy:
            return
        self.entry.set_text("")
        self.bubble("user", msg)
        wait = self.bubble("model", "Ricky is thinking... 🤔", wait=True)
        self.busy = True
        self.pet.say("🤔💭", 30)

        def work():
            try:
                reply, ok = brain.chat(self.history, msg, self.pet.activity), True
            except brain.BrainError as e:
                reply, ok = str(e), False
            GLib.idle_add(self.got, msg, reply, ok, wait)
        threading.Thread(target=work, daemon=True).start()

    def got(self, msg, reply, ok, wait):
        wait.destroy()
        self.bubble("model", reply)
        if ok:
            self.history += [("user", msg), ("model", reply)]
            brain.save_chat(self.history)
            self.pet.do_trick(random.choice(["jump", "dance", None]))
        self.pet.say(reply if len(reply) < 70 else "💬 (I replied in the chat!)", 4)
        self.busy = False
        return False


class JournalWindow(Gtk.Window):
    """Ricky's one evening question."""

    def __init__(self, pet, question):
        super().__init__(title="Ricky's question 📝")
        self.pet, self.question = pet, question
        self.set_default_size(470, 330)
        self.set_icon_name("face-smile")
        css = Gtk.CssProvider()
        css.load_from_data(CHAT_CSS + b"""
.jq { font-size: 16px; font-weight: 800; color: #efe9ff; margin: 14px 16px 6px; }
.jtext, .jtext text { font-size: 14px; color: #efe9ff; background: #251b3d; padding: 10px; caret-color: #ff5fa2; }
.jbox { border: 2.5px solid #4a3d6e; border-radius: 14px; background: #251b3d; margin: 4px 14px; }
.jskip { border-radius: 14px; border: 2.5px solid #0c0818; background: #33284f; color: #efe9ff; font-weight: 700; }
""")
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("rchat")
        head = Gtk.Label(label="📝  Ricky's evening question", xalign=0)
        head.get_style_context().add_class("rchat-head")
        box.pack_start(head, False, False, 0)
        q = Gtk.Label(label=question, xalign=0, wrap=True)
        q.set_max_width_chars(44)
        q.get_style_context().add_class("jq")
        box.pack_start(q, False, False, 0)
        frame = Gtk.ScrolledWindow(vexpand=True)
        frame.get_style_context().add_class("jbox")
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.view.get_style_context().add_class("jtext")
        frame.add(self.view)
        box.pack_start(frame, True, True, 0)
        tip = Gtk.Label(label="Only you and Ricky see this. It helps him write the diary and give better advice 💙",
                        xalign=0, wrap=True)
        tip.get_style_context().add_class("rchat-tip")
        box.pack_start(tip, False, False, 0)
        row = Gtk.Box(spacing=8, margin_start=14, margin_end=14, margin_bottom=12)
        skip = Gtk.Button(label="Skip tonight")
        skip.get_style_context().add_class("jskip")
        skip.connect("clicked", self.skip)
        save = Gtk.Button(label="Save 💙  (+10 XP)")
        save.get_style_context().add_class("rchat-send")
        save.connect("clicked", self.save)
        row.pack_end(save, False, False, 0)
        row.pack_end(skip, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.add(box)
        self.connect("delete-event", self.closing)
        self.done = False
        self.show_all()

    def closing(self, *_):
        """Closed with the window's X: counts as skipping tonight."""
        if not self.done:
            self.done = True
            brain.save_journal(self.question, "", skipped=True)
        return False

    def skip(self, *_):
        if not self.done:
            self.done = True
            brain.save_journal(self.question, "", skipped=True)
            self.pet.say("No worries! Sleep well later 🌙", 4)
        self.destroy()

    def save(self, *_):
        buf = self.view.get_buffer()
        answer = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True).strip()
        if not answer:
            return self.view.grab_focus()
        self.done = True
        brain.save_journal(self.question, answer)
        msgs = core.award(10, "evening journal 📝")
        self.pet.do_trick("dance")
        self.pet.say("Thank you for telling me 💙 " + (msgs[0] if msgs else ""), 5)
        self.destroy()
        if brain.connected():
            q = self.question
            self.pet._think(f"jreply-{time.time()}", lambda: brain.journal_reply(q, answer),
                            lambda r: self.pet.say(r, 9))


def connect_brain_dialog(pet):
    d = Gtk.Dialog(title="Connect Ricky's brain 🧠", modal=True)
    d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Connect", Gtk.ResponseType.OK)
    box = d.get_content_area()
    box.set_spacing(10)
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(16)
    lbl = Gtk.Label(xalign=0, wrap=True)
    lbl.set_max_width_chars(60)
    lbl.set_markup("Paste your <b>Gemini API key</b> (from <b>aistudio.google.com</b> → Get API key).\n\n"
                   "<small>It's saved only on this laptop (~/.funbox/secrets, readable just by you). Ricky sends Gemini "
                   "your quests, story, deadlines, calendar titles, weather, minutes per <i>kind</i> of app, and what "
                   "you type in the chat. Never window titles, files or screenshots. On the free tier Google may use "
                   "requests to improve its products.</small>")
    entry = Gtk.Entry(placeholder_text="Paste your Gemini API key here", visibility=False)
    entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    status = Gtk.Label(xalign=0)
    box.add(lbl)
    box.add(entry)
    box.add(status)
    d.show_all()
    while d.run() == Gtk.ResponseType.OK:
        k = entry.get_text().strip()
        if not k:
            continue
        status.set_markup("<i>Checking with Google...</i>")
        while Gtk.events_pending():
            Gtk.main_iteration()
        try:
            m = brain.pick_model(k)
        except brain.BrainError as e:
            status.set_markup(f"<span foreground='#e0405a'>{GLib.markup_escape_text(str(e))}</span>")
            continue
        brain.save_key(k)
        core.set_setting("brain_model", m)
        core.set_setting("brain", True)
        d.destroy()
        pet.confetti()
        pet.do_trick("spin")
        pet.say(f"My brain is ON! 🧠✨ Right-click me → 💬 Chat", 7)
        pet.brain_next = 0
        return
    d.destroy()


class BeatListener:
    """Feels the beat of whatever is playing so Ricky can dance in time.

    Reads the speakers' output (the sound card's "monitor", never the microphone) at a low
    rate, tracks bass loudness, spots the kick drums and estimates the tempo. Nothing is
    stored or sent anywhere; it only runs while music is playing."""
    RATE, CHUNK = 11025, 256

    def __init__(self):
        self.proc = None
        self.energy = 0.0      # 0..1, how loud the song is right now (relative)
        self.period = 0.5      # seconds per beat
        self.last_beat = time.monotonic()
        self.hit = 0.0         # 1 right after a kick, fades out
        self.onsets = []
        self.heard = 0.0       # last time we heard anything

    def alive(self):
        return self.proc is not None and self.proc.poll() is None and time.monotonic() - self.heard < 3

    def start(self):
        if self.proc is not None and self.proc.poll() is None:
            return
        if not core.settings().get("dance_listen", True) or not shutil.which("parec"):
            return
        try:
            self.proc = subprocess.Popen(
                ["parec", "-d", "@DEFAULT_MONITOR@", "--format=s16le", f"--rate={self.RATE}", "--channels=1",
                 "--latency-msec=25", "--raw", "--client-name=Ricky dance"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            self.proc = None
            return
        threading.Thread(target=self.loop, args=(self.proc,), daemon=True).start()

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
            except OSError:
                pass
        self.proc = None

    def loop(self, proc):
        import array
        lp = 0.0
        avg = 0.0
        peak = 1e-3
        loud = 300.0
        a = 0.07  # one-pole low-pass: keeps the kick drum / bass (~130 Hz)
        while proc.poll() is None:
            raw = proc.stdout.read(self.CHUNK * 2)
            if not raw:
                break
            buf = array.array("h", raw)
            bass = total = 0.0
            for x in buf:
                lp += a * (x - lp)
                bass += lp * lp
                total += x * x
            n = len(buf) or 1
            bass, total = math.sqrt(bass / n), math.sqrt(total / n)
            now = time.monotonic()
            if total > 30:
                self.heard = now
            loud = 0.998 * loud + 0.002 * total  # the song's usual loudness (~10 s)
            self.energy = 0.9 * self.energy + 0.1 * min(1.0, 0.6 * total / max(loud, 1.0))
            avg = 0.97 * avg + 0.03 * bass
            peak = max(bass, peak * 0.999)
            self.hit = max(0.0, self.hit - 0.08)
            # a kick: clearly above the recent average, and not too soon after the last one
            if bass > avg * 1.45 and bass > 0.12 * peak and now - (self.onsets[-1] if self.onsets else 0) > 0.27:
                self.onsets = [t for t in self.onsets if now - t < 8] + [now]
                self.hit = 1.0
                self.tempo()
                # nudge the beat grid towards the kick we just heard
                ph = ((now - self.last_beat) / self.period) % 1
                if ph < 0.35 or ph > 0.65:
                    self.last_beat = now
                else:
                    self.last_beat += (ph - 0.5) * 0.15 * self.period

    def tempo(self):
        """Most common gap between kicks (folded into 75-170 bpm)."""
        ts = self.onsets
        if len(ts) < 5:
            return
        votes = {}
        for i in range(len(ts)):
            for j in range(i + 1, min(i + 5, len(ts))):
                d = ts[j] - ts[i]
                for m in (1, 2, 3, 4):
                    g = d / m
                    if 0.35 <= g <= 0.8:
                        b = round(g / 0.01)
                        votes[b] = votes.get(b, 0) + 1.0 / m
        if votes:
            best = max(votes, key=lambda b: votes[b] + 0.5 * (votes.get(b - 1, 0) + votes.get(b + 1, 0)))
            self.period = 0.85 * self.period + 0.15 * best * 0.01

    def beat(self):
        """(beat number, phase 0..1 within the beat)"""
        x = (time.monotonic() - self.last_beat) / self.period
        return int(math.floor(x)), x % 1


class Bloop(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_title("Ricky")
        self.set_decorated(False)
        self.set_app_paintable(True)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_default_size(W, H)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK
                        | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_press)
        self.connect("button-release-event", self.on_release)
        self.connect("motion-notify-event", self.on_motion)
        self.connect("enter-notify-event", lambda *_: self._hover(True))
        self.connect("leave-notify-event", lambda *_: self._hover(False))
        self.connect("realize", self.on_realize)
        self.connect("destroy", Gtk.main_quit)

        wa = self._workarea()
        self._use_floor()
        self.x = float(random.randint(wa.x + 100, wa.x + wa.width - W - 100))
        self.focus_id, self.focus_rect, self.surface = None, None, "floor"
        self.hop = None
        self.hidden = False
        self.tracker_ok = None
        self.y = float(self.ground)
        self.vy = 0.0
        self.dir = random.choice([-1, 1])
        self.mode, self.mode_until = "walk", time.time() + 6
        self.t = 0.0
        self.blink_at = time.time() + 3
        self.trick, self.trick_start = None, 0.0
        self.bubble, self.bubble_until = None, 0.0
        self.particles = []
        self.hovered = False
        self.press = None
        self.dragging = False
        self.stay = False

        st = core.read_state()
        self.level = core.level_info(st["xp"])["level"]
        self.last_break = st.get("last_break", time.time())
        self.seen_inbox = max([e["t"] for e in st.get("inbox", [])] + [time.time()])
        self.public = core.public_state()
        self.idle_ms = 0
        self.idle_peak = 0
        self.active_secs = 0
        self.last_hungry_nag = 0.0
        self.batt = core.battery()
        self.last_charge_xp = 0.0
        self.batt_warned = set()
        self.music, self.music_title = False, ""
        self.visit = None
        self.next_visit = time.time() + random.uniform(180, 420)
        self.weather = None
        self.focusing = False
        self.outfit, greet = holiday()
        self.beats = BeatListener()
        self.activity = brain.Activity()
        self.act_t = 0.0
        self.brain_next = time.time() + 20
        self.brain_tried = {}
        self.last_nudge = self.last_praise = time.time()
        self.chat_win = None
        import atexit
        atexit.register(self.beats.stop)
        self.dance_move, self.dance_bar = "bounce", -1
        if greet:
            GLib.timeout_add_seconds(8, lambda: (self.confetti(), self.do_trick("dance"), self.say(greet, 6))[0] and False)
        core.ensure_since()

        self.idle_proxy = None
        try:
            self.idle_proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None, "org.gnome.Mutter.IdleMonitor",
                "/org/gnome/Mutter/IdleMonitor/Core", "org.gnome.Mutter.IdleMonitor", None)
        except GLib.Error:
            pass

        self.move(int(self.x), int(self.y))
        GLib.timeout_add(33, self.tick)
        GLib.timeout_add(350, self.focus_tick)
        GLib.timeout_add_seconds(2, self.slow_tick)
        GLib.timeout_add_seconds(20, self.battery_tick)
        GLib.timeout_add_seconds(45, self.chatter_tick)
        GLib.timeout_add_seconds(30, self.world_tick)
        GLib.timeout_add_seconds(30, self.brain_tick)
        GLib.timeout_add_seconds(4, self.panel_tick)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: self.open_chat() or True)
        GLib.idle_add(lambda: self.world_tick() and False)
        self.say(random.choice(["Hi! I'm Ricky! 💙 Right-click me!", "Ricky reporting for duty! 🫡"]), 5)

    # ---------- following the active window
    def _use_floor(self):
        wa = self._workarea()
        self.ground = wa.y + wa.height - H
        self.min_x, self.max_x = wa.x - 40, wa.x + wa.width - W + 40

    def _get_focus(self):
        try:
            res = Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
                "org.gnome.Shell", "/org/funbox/Tracker", "org.funbox.Tracker", "GetFocus",
                None, GLib.VariantType.new("(s)"), Gio.DBusCallFlags.NONE, 300, None)
            self.tracker_ok = True
            return json.loads(res.unpack()[0])
        except (GLib.Error, ValueError):
            if self.tracker_ok is None:
                self.tracker_ok = False
            return None

    def focus_tick(self):
        if self.visit:
            if time.time() < self.visit["until"] and self.mode != "drag":
                return True
            self.visit = None
            self.focus_id = "back-from-visit"  # forces a hop back to your window
            self.surface = None
        f = self._get_focus()
        if time.time() - self.act_t > 30:  # what *kind* of app is in front (for nudges + the diary)
            self.act_t = time.time()
            if not (f and f.get("skip")):
                self.activity.record(brain.categorize((f or {}).get("app")), idle=self.idle_ms > 120000)
        if f is None or f.get("skip"):
            return True
        if f.get("fullscreen"):
            if not self.hidden:  # don't sit on your movie or game
                self.hidden = True
                self.hide()
            return True
        if self.hidden:
            self.hidden = False
            self.show_all()

        wa = self._workarea()
        perch = bool(f) and not f.get("minimized") and f["y"] - 100 >= wa.y and f["w"] >= 140
        old_ground, old_surface, old_id, old_rect = self.ground, self.surface, self.focus_id, self.focus_rect
        if perch:
            self.surface = "window"
            self.ground = f["y"] - FOOT_Y
            lo, hi = f["x"] + 35 - W / 2, f["x"] + f["w"] - 35 - W / 2
            self.min_x, self.max_x = (lo, hi) if hi > lo else ((lo + hi) / 2,) * 2
        else:
            self.surface = "floor"
            self._use_floor()
        self.focus_id, self.focus_rect = f.get("id"), (f["x"], f["y"], f["w"], f["h"]) if f else None

        if self.stay or self.mode == "drag":
            return True
        if self.surface == old_surface and (self.surface == "floor" or self.focus_id == old_id):
            # same place: if the window moved, ride along with it
            if self.surface == "window" and old_rect and self.focus_rect != old_rect and self.mode != "hop":
                self.x += self.focus_rect[0] - old_rect[0]
                if self.mode in ("sit", "fall"):
                    self.y += self.ground - old_ground
            return True
        self.start_hop()
        return True

    def start_hop(self):
        tx = max(self.min_x, min(self.max_x, self.x))
        if self.max_x - self.min_x > 120 and abs(tx - self.x) < 1:
            tx = max(self.min_x, min(self.max_x, self.x + random.uniform(-80, 80)))
        dist = math.hypot(tx - self.x, self.ground - self.y)
        self.hop = {"x0": self.x, "y0": self.y, "x1": tx, "start": self.t,
                    "dur": min(1.1, 0.45 + dist / 1400), "height": 60 + min(140, dist * 0.15)}
        self.dir = 1 if tx >= self.x else -1
        if self.mode == "sleep":
            self.bubble = None
        self.mode = "hop"
        self.trick = None

    # ---------- helpers
    def _workarea(self):
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        return mon.get_workarea()

    def on_realize(self, *_):
        # only the pet itself catches the mouse; the rest of the window is click-through
        try:
            self.get_window().input_shape_combine_region(
                cairo.Region(cairo.RectangleInt(W // 2 - 55, FOOT_Y - 105, 110, 110)), 0, 0)
        except Exception:
            pass

    def _hover(self, on):
        self.hovered = on
        if on:
            self.public = core.public_state()
        return False

    def say(self, text, secs=4.5):
        self.bubble, self.bubble_until = text, time.time() + secs

    def skin(self):
        unlocked = core.unlocked(self.level)
        if "rainbow" in unlocked:
            return hsv((self.t * 0.08) % 1, 0.55)
        if "bubblegum" in unlocked:
            return SKINS["bubblegum"]
        return SKINS["default"]

    def hungry(self):
        return time.time() - self.last_break > HUNGRY_AFTER and self.mode != "sleep"

    def _think(self, key, fn, done, retry_after=900):
        """Run a brain job off the UI thread: once it works it's done for that key; if Gemini
        fails, try again after retry_after seconds (instead of giving up for the whole day)."""
        st = self.brain_tried.get(key)
        if st in ("busy", "done") or (isinstance(st, float) and time.time() - st < retry_after):
            return
        self.brain_tried[key] = "busy"

        def work():
            try:
                res = fn()
            except brain.BrainError as e:
                print("brain:", e, flush=True)
                self.brain_tried[key] = time.time()
                return
            except Exception as e:  # never let the brain crash Ricky
                print("brain error:", e, flush=True)
                self.brain_tried[key] = time.time()
                return
            self.brain_tried[key] = "done"
            GLib.idle_add(lambda: done(res) and False)
        threading.Thread(target=work, daemon=True).start()

    def brain_tick(self):
        now = time.time()
        hr = datetime.datetime.now().hour
        today = datetime.date.today().isoformat()
        cur, mins = self.activity.stretch()
        # gentle nudges and cheers (work even without the brain; smarter with it)
        if (cur in ("browser", "media", "chat", "games") and mins >= 50 and not self.focusing
                and now - self.last_nudge > 3600 and 8 <= hr <= 23 and self.mode != "drag"):
            self.last_nudge = now
            if brain.connected():
                self._think(f"nudge-{int(now)}", lambda: brain.nudge(self.activity), lambda t: self.say(t, 8))
            else:
                self.say(brain.fallback_nudge(), 7)
        if cur == "code" and mins >= 90 and now - self.last_praise > 7200:
            self.last_praise = now
            self.do_trick("dance")
            self.say("90 minutes of coding! 🔥 Stretch + water break? 💧", 7)
        # downloads: quietly tidy new files every couple of minutes
        if sorter.enabled() and now - getattr(self, "tidy_t", 0) > 120:
            self.tidy_t = now

            def tidy_done(c):
                if c:
                    n = sum(c.values())
                    self.say(f"🧹 Tidied {n} new download{'s' if n > 1 else ''}: {sorter.describe(c)}", 7)
            self._think(f"tidy-{now}", lambda: sorter.tidy(new_only=True), tidy_done)
        # evening journal question (works with or without the brain)
        if (20 <= hr < 24 and core.settings().get("journal", True) and not brain.journal(today)
                and not self.brain_tried.get(f"journal-{today}") and self.mode != "drag" and not self.focusing):
            self.ask_journal()
        if not brain.connected() or now < self.brain_next:
            return True
        self.brain_next = now + 60
        st = core.read_state()
        # this morning: the story moment from last night's diary
        if 6 <= hr < 12 and not self.brain_tried.get(f"moment-{today}"):
            self.brain_tried[f"moment-{today}"] = True
            y = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
            try:
                with open(os.path.join(brain.DIARY_DIR, f"{y}.json")) as fh:
                    moment = json.load(fh).get("story_moment")
                if moment:
                    GLib.timeout_add_seconds(25, lambda: self.say("📖 " + moment, 12) and False)
            except (OSError, ValueError):
                pass
        # today's smart quest
        if hr >= 6 and st.get("smart_day") != today:
            def made(res):
                icon, name, why = res
                if name and core.set_smart_quest(name, icon, why):
                    core.notify(f"{icon} Today's smart quest", name + (f"\n{why}" if why else ""))
                    self.confetti()
                    self.say(f"New smart quest! {icon} {name}" + (f"\n{why}" if why else ""), 10)
            self._think(f"quest-{today}", lambda: brain.smart_quest(self.activity), made)
        # tonight's diary
        jdone = brain.journal(today) is not None  # wait for tonight's answer (or skip) until 22:30
        page = brain.diary_entry(today)
        if (hr >= 21 and (jdone or now > time.mktime(datetime.datetime.now().replace(hour=22, minute=30).timetuple()))
                and page is None):
            self._think(f"diary-{today}", lambda: brain.write_diary(self.activity),
                        lambda e: (self.do_trick("dance"),
                                   self.say(f"I wrote today's diary 📔 “{e['title']}”. Right-click me → Ricky's diary", 9)))
        # pages written while Gemini was down get rewritten properly once it's back (today + last 3 days)
        for back in range(0, 4):
            day = (datetime.date.today() - datetime.timedelta(days=back)).isoformat()
            e = page if back == 0 else brain.diary_entry(day)
            if e and e.get("offline"):
                self._think(f"diary-up-{day}", lambda day=day: brain.write_diary(self.activity, day, allow_offline=False),
                            lambda e: self.say(f"Gemini's back, so I rewrote my diary page 📔 “{e['title']}”", 7),
                            retry_after=1800)
                break
        # missed nights (laptop off or asleep at 9pm): fill in the last 3 days the next morning
        if hr >= 7:
            st = core.read_state()
            for back in range(1, 4):
                d = datetime.date.today() - datetime.timedelta(days=back)
                day = d.isoformat()
                had_day = any(datetime.date.fromtimestamp(h["t"]) == d for h in st.get("history", [])) \
                    or brain.journal(day)
                if had_day and brain.diary_entry(day) is None:
                    self._think(f"diary-{day}", lambda day=day: brain.write_diary(None, day),
                                lambda e, day=day: self.say(f"I caught up on my diary for {day} 📔", 6))
                    break
        return True

    def panel_tick(self):
        """A tiny summary for the top-bar Ricky (read by the GNOME extension)."""
        try:
            ps = core.public_state()
            data = {"level": ps["level"], "rank": ps["rank"], "into": ps["into"], "need": ps["need"],
                    "xp": ps["xp"], "streak": ps["streak"], "name": core.PET_NAME,
                    "quests": [{"icon": q["icon"], "name": q["name"], "count": q.get("progress", 0), "goal": q["goal"],
                                "done": q["done"]} for q in ps["quests"]],
                    "story": f'{ps["story"]["emoji"]} Ch.{ps["story"]["number"]} {ps["story"]["place_name"]}',
                    "mood": "focus" if self.focusing else ("dance" if self.music else "happy")}
            blob = json.dumps(data, ensure_ascii=False)
            if blob != getattr(self, "_panel_blob", None):
                self._panel_blob = blob
                tmp = os.path.join(core.HOME, ".panel.tmp")
                with open(tmp, "w") as f:
                    f.write(blob)
                os.replace(tmp, os.path.join(core.HOME, "panel.json"))
        except Exception as e:  # the top bar is a nice-to-have
            print("panel:", e, flush=True)
        return True

    def ask_journal(self, force=False):
        today = datetime.date.today().isoformat()
        if getattr(self, "journal_win", None):
            return self.journal_win.present()
        if force:
            self.brain_tried.pop(f"journal-{today}", None)

        def show(q):
            self.journal_win = JournalWindow(self, q)
            self.journal_win.connect("destroy", lambda *_: setattr(self, "journal_win", None))
            self.do_trick("jump")
            self.say("📝 I have a question for you tonight!", 6)
        self._think(f"journal-{today}", lambda: brain.journal_question(self.activity), show)

    def tidy_all(self):
        todo = sorter.plan(new_only=False)
        if not todo:
            return self.say("Downloads is already tidy! ✨", 4)
        counts = {}
        for _, f in todo:
            counts[f] = counts.get(f, 0) + 1
        d = Gtk.MessageDialog(modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                              text=f"Tidy {len(todo)} files in Downloads?")
        d.format_secondary_text("They'll move into folders inside Downloads:\n" + sorter.describe(counts) +
                                "\n\nNothing is deleted. Changed your mind? Run  fun tidy undo  to put them all back.")
        if d.run() == Gtk.ResponseType.YES:
            c = sorter.tidy(new_only=False)
            self.do_trick("dance")
            self.say(f"🧹 All tidy! Moved {sum(c.values())} files.", 6)
        d.destroy()

    def open_chat(self):
        if not brain.connected():
            return connect_brain_dialog(self)
        if self.chat_win:
            self.chat_win.present()
            return
        self.chat_win = ChatWindow(self)
        self.chat_win.connect("destroy", lambda *_: setattr(self, "chat_win", None))

    def diary_now(self):
        self.brain_tried.pop(f"diary-{datetime.date.today().isoformat()}", None)
        self.say("Writing my diary... ✍️", 5)
        self._think(f"diary-{datetime.date.today().isoformat()}", lambda: brain.write_diary(self.activity),
                    lambda e: (self.do_trick("dance"),
                               self.say("Gemini is busy, so I wrote a short page for now. I'll rewrite it when "
                                        "Gemini is back 📔" if e.get("offline") else f"Done! 📔 “{e['title']}”", 8),
                               self.open_diary()))

    def open_diary(self):
        subprocess.Popen([os.path.expanduser("~/.local/bin/fun-play"), "diary"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def disconnect_brain(self):
        brain.forget()
        self.say("Brain disconnected. I'm still me though! 💙", 5)

    MOVES = {  # move: how much energy the song needs for it
        "bounce": 0.0, "sway": 0.0, "shimmy": 0.25, "sidestep": 0.3, "robot": 0.35, "jump": 0.5, "spin": 0.6}

    def dance_pose(self):
        """Ricky's pose for this instant, locked to the song's beat."""
        b = self.beats
        n, p = b.beat()
        e = b.energy
        amp = 0.45 + 0.9 * e
        bar = n // 8  # a new move every two bars
        if bar != self.dance_bar:
            self.dance_bar = bar
            ok = [m for m, need in self.MOVES.items() if e >= need and m != self.dance_move] or ["sway"]
            self.dance_move = random.choice(ok)
            if self.dance_move in ("spin", "jump") and random.random() < 0.3:
                self.particles.append(Particle(W / 2, FOOT_Y - 60, "star"))
        m = self.dance_move
        hit = (1 - p) ** 3  # strongest right on the beat
        bob = squash = rot = lift = dx = 0.0
        if m == "bounce":
            bob = abs(math.sin(math.pi * p)) * 16 * amp
            squash = 0.13 * hit * amp
        elif m == "sway":
            rot = 0.3 * amp * math.sin(math.pi * (n + p))
            bob = abs(math.sin(math.pi * p)) * 7
        elif m == "shimmy":
            rot = 0.13 * amp * math.sin(p * 2 * math.pi * 4)
            bob = hit * 9
            squash = 0.06 * math.sin(p * 2 * math.pi * 2)
        elif m == "sidestep":
            dx = 16 * amp * math.sin(math.pi * (n + p))
            bob = abs(math.sin(math.pi * p)) * 10
            rot = 0.12 * math.sin(math.pi * (n + p))
        elif m == "robot":
            side = 1 if n % 4 < 2 else -1
            rot = 0.26 * amp * side * min(1.0, p / 0.12)
            bob = 6 if n % 2 else 0
        elif m == "jump":
            if n % 2 == 0:
                lift = math.sin(math.pi * p) * 42 * amp
                squash = -0.1 * math.sin(math.pi * p)
            else:
                squash = 0.14 * hit
        elif m == "spin":
            k = ((n % 4) + p) / 4
            if n % 8 < 4:
                rot = k * 2 * math.pi
                lift = math.sin(k * math.pi) * 20
            else:
                bob = abs(math.sin(math.pi * p)) * 14 * amp
        squash += 0.08 * b.hit  # a little squish on every kick drum
        return bob, squash, rot, lift, dx

    def do_trick(self, kind=None):
        self.trick = kind or random.choice(["spin", "flip", "dance", "jump"])
        self.trick_start = self.t
        for _ in range(14):
            self.particles.append(Particle(W / 2, FOOT_Y - 50, "star"))

    def confetti(self):
        for _ in range(60):
            self.particles.append(Particle(W / 2, FOOT_Y - 60, "confetti"))

    # ---------- mouse
    def on_press(self, _w, ev):
        if ev.button == 3:
            self.show_menu(ev)
            return True
        if ev.button == 1:
            self.press = (ev.x_root, ev.y_root, self.x, self.y)
            self.dragging = False
        return True

    def on_motion(self, _w, ev):
        if self.press and ev.state & Gdk.ModifierType.BUTTON1_MASK:
            dx, dy = ev.x_root - self.press[0], ev.y_root - self.press[1]
            if abs(dx) + abs(dy) > 6:
                self.dragging = True
                self.mode = "drag"
                self.x, self.y = self.press[2] + dx, self.press[3] + dy
        return True

    def on_release(self, _w, ev):
        if ev.button != 1 or not self.press:
            return True
        self.press = None
        if self.dragging:
            self.dragging = False
            if self.y < self.ground - 5:
                # perch where dropped (e.g. on a window edge), hop down later
                self.mode, self.mode_until = "sit", time.time() + random.uniform(25, 60)
                self.say("Nice view from up here! 😄", 3)
            else:
                self.mode, self.mode_until = "idle", time.time() + 3
            return True
        if self.mode == "sleep":
            self.mode = "idle"
            self.say("Huh?! I'm awake! 😳", 3)
        self.do_trick()
        self.say(random.choice(LINES["pet"]), 3)
        msgs = core.on_pet()
        if msgs:
            self.confetti()
            self.say(msgs[0], 5)
        return True

    def show_menu(self, ev):
        menu = Gtk.Menu()

        def item(label, cb):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda *_: cb())
            menu.append(mi)

        if brain.connected():
            item("💬  Chat with Ricky", self.open_chat)
        else:
            item("🧠  Connect Gemini brain (chat, smart quests, diary)", lambda: connect_brain_dialog(self))
        item("🍪  Feed Ricky (I took a break)", self.feed)
        for q in self.public.get("quests", []):
            if q.get("manual") and not q["done"]:
                item(f"{q['icon']}  {q['name']} ({q['progress']}/{q['goal']})",
                     lambda qid=q["id"]: self.manual(qid))
        menu.append(Gtk.SeparatorMenuItem())
        item("📊  My level", self.show_level)
        item("🗺️  Today's quests", self.show_quests)
        item("👾  Battery boss", self.show_boss)
        item("🎪  Do a trick!", lambda: (self.do_trick(), self.say("Ta-daa! ✨", 2)))
        menu.append(Gtk.SeparatorMenuItem())
        item("🕹️  Play Star Catcher", self.launch_arcade)
        item("🌈  Open start page", lambda: subprocess.Popen(["xdg-open", f"http://127.0.0.1:{PORT}"]))
        item("🚶  Start walking" if self.stay else "🛑  Stay here", self.toggle_stay)
        snd = core.settings().get("sounds", True)
        item("🔇  Mute fun sounds" if snd else "🔊  Turn sounds on",
             lambda: (core.set_setting("sounds", not snd), self.say("Shhh 🤫" if snd else "Boop! 🔊", 2),
                      core.sound("pop")))
        item("📔  Ricky's diary", self.open_diary)
        item("📝  Tonight's question", lambda: self.ask_journal(force=True))
        item("🧹  Tidy my Downloads", self.tidy_all)
        if brain.connected():
            item("✍️  Write today's diary now", self.diary_now)
            item("🧠  Disconnect Gemini brain", self.disconnect_brain)
        item("👋  Bye Ricky (quit)", Gtk.main_quit)
        menu.show_all()
        menu.popup_at_pointer(ev)

    # ---------- menu actions
    def feed(self):
        if time.time() - self.last_break < 20 * 60:
            self.say(random.choice(LINES["full"]), 3)
            return
        msgs = core.on_break()
        self.last_break = time.time()
        self.mode, self.mode_until = "eat", time.time() + 2.5
        self.say(random.choice(LINES["fed"]) + "\n" + msgs[0], 4)

    def manual(self, qid):
        msgs = core.manual_quest(qid)
        self.public = core.public_state()
        q = next((q for q in self.public["quests"] if q["id"] == qid), None)
        if msgs:
            self.confetti()
            self.say(msgs[0], 5)
        elif q:
            self.say(f"{q['icon']} {q['progress']}/{q['goal']}! Keep going!", 3)

    def show_level(self):
        p = self.public = core.public_state()
        nxt = f"\nNext: {p['next_unlock']['label']} @ Lv {p['next_unlock']['level']}" if p["next_unlock"] else ""
        self.say(f"Lv {p['level']} {p['rank']} ⭐\n{p['into']}/{p['need']} XP  🔥{p['streak']}{nxt}", 6)

    def show_quests(self):
        p = self.public = core.public_state()
        lines = [f"{'✅' if q['done'] else q['icon']} {q['name']} {q['progress']}/{q['goal']}" for q in p["quests"]]
        self.say("\n".join(lines), 7)

    def show_boss(self):
        b = core.battery()
        if not b:
            self.say("No battery boss here... peaceful! 🕊️", 3)
        elif b["status"] in ("Charging", "Full"):
            self.say(f"👾 Drainzilla HP {b['hp']}%\nYou're charging: we're winning! ⚡", 5)
        else:
            self.say(f"👾 Drainzilla HP {b['hp']}%\nIt's draining us! Find a charger!", 5)

    def launch_arcade(self):
        cmd = [sys.executable, os.path.join(HERE, "arcade.py")]
        for term in (["gnome-terminal", "--"], ["x-terminal-emulator", "-e"], ["kgx", "--"]):
            if shutil.which(term[0]):
                subprocess.Popen(term + cmd)
                self.say("Good luck! Catch those stars! ⭐", 3)
                return
        self.say("Run `fun arcade` in a terminal!", 4)

    def toggle_stay(self):
        self.stay = not self.stay
        self.mode = "idle" if self.stay else "walk"
        self.mode_until = time.time() + (10 ** 9 if self.stay else 5)
        self.say("Okay, I'll stay right here! 🧘" if self.stay else "Adventure time! 🚶", 3)

    # ---------- timers
    def slow_tick(self):
        now = time.time()
        if self.idle_proxy:
            try:
                self.idle_ms = self.idle_proxy.call_sync("GetIdletime", None, 0, 500, None).unpack()[0]
            except GLib.Error:
                pass
        idle = self.idle_ms / 1000
        self.idle_peak = max(self.idle_peak, idle)

        status, title = music_status()
        playing = status == "Playing"
        if playing and not self.music:
            self.say(f"🎶 Ooh, {title[:40]}! Dance break!" if title else "🎶 Music! Dance time!", 4)
        if playing and title != self.music_title and self.music:
            self.say(f"🎶 Next up: {title[:40]}", 3)
        self.music, self.music_title = playing, title or ""
        if idle >= SLEEP_AFTER and not self.music and self.mode not in ("sleep", "drag", "hop"):
            self.mode = "sleep"
            self.bubble = None
        elif idle < 3 and self.mode == "sleep":
            self.mode, self.mode_until = "idle", now + 4
            self.do_trick("jump")
            self.say(random.choice(LINES["wake"]), 4)

        if idle < 3 and self.idle_peak >= BREAK_AFTER:
            # you just came back from a real break
            msgs = core.on_break()
            self.last_break = now
            self.say(f"Welcome back! {msgs[0]}", 5)
        if idle < 3:
            self.idle_peak = 0

        if idle < 60:
            self.active_secs += 2
            if self.active_secs >= 3600:
                self.active_secs = 0
                msgs = core.on_focus_hour()
                self.do_trick("spin")
                self.say("An hour of focus! 🎯 " + msgs[0], 5)

        if self.hungry() and now - self.last_hungry_nag > 600:
            self.last_hungry_nag = now
            self.say(random.choice(LINES["hungry"]), 6)

        # celebrate anything that happened elsewhere (terminal, start page, arcade)
        st = core.read_state()
        self.last_break = max(self.last_break, st.get("last_break", 0))
        new_level = core.level_info(st["xp"])["level"]
        for ev in st.get("inbox", []):
            if ev["t"] > self.seen_inbox:
                self.seen_inbox = ev["t"]
                core.sound({"levelup": "levelup", "quest": "chime", "loot": "loot", "boss": "levelup",
                            "scene": "chime", "story": "levelup"}.get(ev["kind"], "tick") if ev["kind"] != "xp" else "tick")
                if ev["kind"] in ("levelup", "quest", "loot", "boss", "scene", "story"):
                    self.confetti()
                    self.do_trick("spin")
                    if self.mode == "sleep":
                        self.mode = "idle"
                self.say(ev["text"], 5 if ev["kind"] != "xp" else 3)
        if new_level != self.level:
            self.level = new_level
        return True

    def battery_tick(self):
        b = core.battery()
        old, self.batt = self.batt, b
        if not b or not old:
            return True
        charging = b["status"] in ("Charging", "Full")
        was = old["status"] in ("Charging", "Full")
        if charging and not was:
            core.sound("plug")
            self.batt_warned.clear()
            line = f"⚡ CHARGER ATTACK! Drainzilla is at {b['hp']}% and fleeing!"
            if time.time() - self.last_charge_xp > 2 * 3600:
                self.last_charge_xp = time.time()
                line += "\n" + core.award(5, "plugged in vs Drainzilla")[0]
            self.do_trick("dance")
            self.say(line, 5)
        elif not charging and was:
            self.say("👾 Uh oh, Drainzilla is awake! Battery mode!", 4)
        elif not charging:
            for lvl, msg in ((50, "👾 Drainzilla has taken half our battery!"),
                             (20, "👾 Drainzilla is winning! 20% left! Plug in! 🔌"),
                             (10, "🆘 10%!! CHARGER! NOW! 😱")):
                if b["hp"] <= lvl and lvl not in self.batt_warned:
                    self.batt_warned.add(lvl)
                    if lvl <= 20:
                        core.notify("👾 Drainzilla attack!", msg)
                    self.say(msg, 6)
                    self.do_trick("jump")
        return True

    def friends_check(self):
        """Listen for friends' visits only while friends mode is on."""
        on = friends.enabled() and friends.code()
        srv = getattr(self, "friend_srv", None)
        if on and not srv:
            try:
                self.friend_srv = friends.serve(lambda v: GLib.idle_add(self.friend_visit, v))
            except OSError as e:
                print("friends:", e, flush=True)
        elif not on and srv:
            threading.Thread(target=srv.shutdown, daemon=True).start()
            self.friend_srv = None
        return True

    def announce(self, text, trick="jump", notify=False):
        """Say something with a little trick (and optionally a desktop/phone notification)."""
        core.sound("chime")
        if trick:
            self.do_trick(trick)
        self.say(text, 7)
        if notify:
            core.notify("💙 Ricky", text)
        return False

    def claude_event(self, ev):
        kind = ev.get("kind")
        what = str(ev.get("text", ""))[:60]
        if kind == "done":
            mins = int(ev.get("secs", 0) // 60)
            self.announce(f"✅ Claude finished{f' ({mins} min)' if mins else ''}:\n{what}" if what else "✅ Claude finished!", "dance")
        elif kind == "needs_you":
            self.announce(f"👋 Claude needs you!\n{what}" if what else "👋 Claude needs you!", "jump", notify=True)
        return False

    def friend_visit(self, v):
        core.sound("chime")
        self.do_trick("jump")
        self.say(f"👋 {v['name']}'s Ricky came to visit!", 6)
        core.notify("👋 A friend is visiting!", f"{v['name']} (Lv {v['level']}): {v['msg'] or 'Hi!'}")
        return False

    def world_tick(self):
        self.friends_check()
        now = time.time()
        w = read_live("weather", max_age=3 * 3600)
        rain = bool(w and w.get("kind") in ("rain", "storm"))
        if rain and not (self.weather and self.weather.get("kind") in ("rain", "storm")):
            self.say(f"It's raining in {w.get('place', 'town')}! ☔ Good thing I brought my umbrella.", 5)
        self.weather = w
        foc = read_live("focus")
        focusing = bool(foc and foc.get("phase") == "focus" and foc.get("until", 0) > now and not foc.get("paused"))
        if focusing and not self.focusing:
            self.say("Focus mode! 🛡️ I'll guard the door. No distractions!", 5)
            self.mode = "idle"
        self.focusing = focusing
        # stroll over to the photo gallery now and then
        g = read_live("gallery_now", max_age=600)
        if (g and now > self.next_visit and not self.visit and not self.focusing and not self.music
                and not self.stay and self.mode in ("walk", "idle") and not self.hidden):
            self.next_visit = now + random.uniform(600, 1200)
            fr = self.focus_rect
            gx, gy, gw, gh = g["x"], g["y"], g["w"], g["h"]
            covered = fr and not (fr[0] + fr[2] < gx or gx + gw < fr[0] or fr[1] + fr[3] < gy or gy + gh < fr[1])
            if not covered:
                self.visit = {"until": now + 14}
                self.surface = "gallery"
                self.ground = gy - FOOT_Y + 6
                self.min_x = self.max_x = gx + gw * random.uniform(0.25, 0.75) - W / 2
                self.start_hop()
                GLib.timeout_add(1500, lambda: self.say(self.photo_line(g), 6) and False)
        return True

    def photo_line(self, g):
        cap = (g.get("caption") or "").split("  ", 1)[-1]
        if g.get("dated"):
            return random.choice([f"Aww, {cap} was a good day! 📸", f"Remember {cap}? 🥹 So cute!",
                                  f"Ooh, a memory from {cap}! ✨"])
        return random.choice([f"Ooh, “{cap}”! I like this one 😍", "Ooh, look at this picture! 🖼️",
                              f"“{cap}”... very artsy 🎨", "Can I be in the next photo? 📸💙"])

    def chatter_tick(self):
        if self.focusing:
            return True
        if self.mode in ("walk", "idle") and not self.bubble and random.random() < 0.18:
            if random.random() < 0.45:  # talk about where we are on the journey
                try:
                    self.say(random.choice(core.story_info()["lines"]), 5)
                    return True
                except Exception:
                    pass
            self.say(random.choice(LINES["idle"]), 4)
        return True

    def tick(self):
        self.t += 0.033
        now = time.time()
        if self.bubble and now > self.bubble_until:
            self.bubble = None
        if self.trick and self.t - self.trick_start > 1.3:
            self.trick = None

        if self.mode == "hop":
            h = self.hop
            k = min(1.0, (self.t - h["start"]) / h["dur"])
            e = k * k * (3 - 2 * k)  # smooth start/stop
            self.x = h["x0"] + (h["x1"] - h["x0"]) * e
            self.y = h["y0"] + (self.ground - h["y0"]) * e - math.sin(math.pi * k) * h["height"]
            if k >= 1:
                self.x, self.y = h["x1"], self.ground
                self.mode, self.mode_until = "idle", now + random.uniform(1.5, 4)
                self.do_trick("jump")
                if random.random() < 0.15 and not self.bubble:
                    self.say(random.choice(["Found you! 👋", "Boing! 🐸", "What are we doing here? 👀",
                                            "I'm coming with you!"]), 2.5)
        if self.music and self.mode in ("walk", "idle", "sleep") and not self.focusing:
            self.mode = "dance"
            self.beats.start()
        elif self.mode == "dance" and (not self.music or self.focusing):
            self.mode, self.mode_until = "idle", now + 2
            self.beats.stop()
        if self.mode == "walk" and not self.trick:
            self.x += self.dir * 1.6
            if self.x < self.min_x or self.x > self.max_x:
                self.dir *= -1
                self.x = max(self.min_x, min(self.max_x, self.x))
        if self.mode in ("walk", "idle", "eat") and now > self.mode_until and not self.stay:
            self.mode = random.choice(["walk", "walk", "idle"])
            self.mode_until = now + random.uniform(3, 10)
            if random.random() < 0.3:
                self.dir *= -1
        if self.mode == "sit" and now > self.mode_until:
            self.mode = "fall"
            self.say("Wheeeee! 🪂", 2)
        if self.mode == "fall":
            self.vy += 0.8
            self.y += self.vy
            if self.y >= self.ground:
                self.y, self.vy = self.ground, 0
                self.mode, self.mode_until = "idle", now + 2
                self.do_trick("jump")
        if self.mode not in ("drag", "sit", "fall", "hop"):
            self.y = self.ground

        self.particles = [p for p in self.particles if p.step()]
        self.move(int(self.x), int(self.y))
        self.queue_draw()
        return True

    # ---------- drawing
    def on_draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        unlocked = core.unlocked(self.level)
        t = self.t

        # pose
        bob, squash, rot, lift, dx = 0.0, 0.0, 0.0, 0.0, 0.0
        if self.mode == "walk":
            bob = abs(math.sin(t * 8)) * 6
            squash = math.sin(t * 16) * 0.04
        elif self.mode == "sleep":
            squash = math.sin(t * 1.5) * 0.05 + 0.08
        elif self.mode == "eat":
            squash = math.sin(t * 20) * 0.08
        elif self.mode == "hop":
            squash = -0.12  # stretched mid-jump
        elif self.mode == "dance" and self.beats.alive():
            bob, squash, rot, lift, dx = self.dance_pose()
        elif self.mode == "dance":
            beat = t * 2 * math.pi * 1.9  # ~114 bpm bounce (until we can hear the song)
            bob = abs(math.sin(beat / 2)) * 14
            rot = math.sin(beat / 2) * 0.28
            squash = math.cos(beat) * 0.07
        else:
            squash = math.sin(t * 2.5) * 0.03
        if self.trick:
            k = (t - self.trick_start) / 1.3
            if self.trick in ("spin", "flip"):
                lift = math.sin(k * math.pi) * 45
                rot = k * 2 * math.pi * (1 if self.trick == "spin" else -1)
            elif self.trick == "jump":
                lift = math.sin(k * math.pi) * 35
                squash = -0.12 * math.sin(k * math.pi)
            elif self.trick == "dance":
                rot = math.sin(k * math.pi * 6) * 0.35
                bob = abs(math.sin(k * math.pi * 6)) * 12

        cx, cy = W / 2 + dx, FOOT_Y - BODY_R - bob - lift

        if "sparkles" in unlocked:
            for i in range(5):
                a = t * 1.5 + i * 2 * math.pi / 5
                self._star(cr, cx + math.cos(a) * 58, cy + math.sin(a) * 22 - 10, 5,
                           hsv((i / 5 + t * 0.1) % 1, 0.5), 0.9)

        # shadow
        cr.save()
        cr.translate(cx, FOOT_Y + 2)
        cr.scale(1, 0.25)
        cr.arc(0, 0, BODY_R * (1 - lift / 120), 0, 2 * math.pi)
        cr.set_source_rgba(0, 0, 0, 0.18)
        cr.fill()
        cr.restore()

        cr.save()
        cr.translate(cx, cy)
        cr.rotate(rot)
        if self.dir < 0:
            cr.scale(-1, 1)
        self._draw_body(cr, squash, unlocked)
        cr.restore()

        if self.mode == "sleep":
            for i in range(3):
                ph = (t * 0.6 + i / 3) % 1
                self._text(cr, "z" if i < 2 else "Z", cx + 30 + ph * 30, cy - 40 - ph * 50,
                           f"Sans Bold {10 + i * 4}", (0.4, 0.4, 0.9, 1 - ph))
        if self.mode == "eat":
            self._text(cr, "🍪", cx + 28, cy - 5, "Sans 18", (0, 0, 0, 1))
        if self.mode == "dance":
            n_, p_ = self.beats.beat() if self.beats.alive() else (0, t * 0.9)
            for i in range(3):
                ph = (((n_ + p_) * 0.5) + i / 3) % 1 if self.beats.alive() else (t * 0.45 + i / 3) % 1
                side = 1 if i % 2 else -1
                self._text(cr, "♪♫♬"[i], cx + side * (40 + ph * 20), cy - 30 - ph * 60,
                           "Sans Bold 16", (*hsv((i / 3 + t * 0.2) % 1, 0.7, 0.9), 1 - ph))
        if self.weather and self.weather.get("kind") in ("rain", "storm") and self.mode not in ("sleep",):
            self._umbrella(cr, cx, cy - BODY_R - 34 - (8 if self.outfit or self._has_hat(unlocked) else 0))
        if self.focusing:
            self._round_rect(cr, cx + 30, cy - 18, 58, 26, 8)
            cr.set_source_rgb(1, 0.95, 0.75)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            self._text(cr, "🤫 Focus", cx + 35, cy - 14, "Sans Bold 8.5", (*OUTLINE, 1))

        for p in self.particles:
            if p.kind == "star":
                self._star(cr, p.x, p.y, 6, (1, 0.85, 0.2), p.life)
            else:
                cr.save()
                cr.translate(p.x, p.y)
                cr.rotate(p.rot)
                cr.rectangle(-4, -2, 8, 4)
                cr.set_source_rgba(*p.color, p.life)
                cr.fill()
                cr.restore()

        if self.hovered and not self.bubble:
            self._hud(cr)
        if self.bubble:
            self._bubble(cr, self.bubble, cx, cy - BODY_R - (22 if self._has_hat(unlocked) else 6))

    def _helmet_brows(self, cr):
        # serious guard eyebrows
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        for side in (-1, 1):
            cr.move_to(side * 5, -15)
            cr.line_to(side * 19, -19)
            cr.stroke()

    def _umbrella(self, cr, cx, top):
        cr.save()
        cr.translate(cx + 6, top)
        cr.rotate(math.sin(self.t * 1.5) * 0.08)
        cr.move_to(0, -6)
        cr.line_to(0, 46)
        cr.curve_to(0, 54, -8, 54, -8, 47)
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()
        cr.move_to(-52, 4)
        cr.curve_to(-48, -40, 48, -40, 52, 4)
        for k in range(4):  # scalloped edge
            x0 = 52 - k * 26
            cr.curve_to(x0 - 6, -6, x0 - 20, -6, x0 - 26, 4)
        cr.close_path()
        cr.set_source_rgb(1, 0.37, 0.64)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()
        for x in (-26, 0, 26):
            cr.move_to(0, -28)
            cr.curve_to(x * 0.5, -20, x * 0.9, -8, x, 4)
        cr.set_line_width(2)
        cr.stroke()
        cr.arc(0, -30, 3.5, 0, 2 * math.pi)
        cr.set_source_rgb(1, 0.85, 0.2)
        cr.fill()
        # raindrops bouncing off
        for i in range(3):
            ph = (self.t * 1.4 + i / 3) % 1
            cr.arc(-60 + i * 60 + ph * 10, 10 + ph * 30, 2.5, 0, 2 * math.pi)
            cr.set_source_rgba(0.35, 0.6, 1, 1 - ph)
            cr.fill()
        cr.restore()

    def _outfit(self, cr, top):
        o = self.outfit
        cr.set_line_width(2.5)
        if o == "santa":
            cr.save()
            cr.translate(4, top + 4)
            cr.move_to(-26, 0)
            cr.curve_to(-20, -34, 10, -44, 30, -28)
            cr.line_to(22, -20)
            cr.curve_to(10, -22, 20, -6, 26, 0)
            cr.close_path()
            cr.set_source_rgb(0.9, 0.15, 0.2)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            self._round_rect(cr, -30, -6, 60, 12, 6)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.arc(32, -28, 7, 0, 2 * math.pi)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.restore()
        elif o == "straw":
            cr.save()
            cr.translate(0, top + 6)
            cr.scale(1, 0.32)
            cr.arc(0, 0, 44, 0, 2 * math.pi)
            cr.restore()
            cr.set_source_rgb(0.98, 0.82, 0.38)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.move_to(-20, top + 4)
            cr.curve_to(-20, top - 24, 20, top - 24, 20, top + 4)
            cr.set_source_rgb(0.98, 0.82, 0.38)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.rectangle(-20, top - 4, 40, 6)
            cr.set_source_rgb(0.15, 0.6, 0.3)
            cr.fill()
        elif o == "flag":
            cr.move_to(30, 20)
            cr.line_to(42, -46)
            cr.set_source_rgb(0.45, 0.3, 0.2)
            cr.set_line_width(3.5)
            cr.stroke()
            wave_ = math.sin(self.t * 5) * 3
            cols = [(0.81, 0.07, 0.15), (0.99, 0.82, 0.09), (0, 0.42, 0.25)]
            for i, c in enumerate(cols):
                cr.move_to(42, -46 + i * 9)
                cr.curve_to(54, -48 + i * 9 + wave_, 64, -44 + i * 9 - wave_, 76, -46 + i * 9)
                cr.line_to(76, -37 + i * 9)
                cr.curve_to(64, -35 + i * 9 - wave_, 54, -39 + i * 9 + wave_, 42, -37 + i * 9)
                cr.close_path()
                cr.set_source_rgb(*c)
                cr.fill()
            self._star(cr, 59, -32, 4, (0, 0, 0), 1)
            self._outfit_party(cr, top, (0.99, 0.82, 0.09))
        elif o == "newyear":
            self._outfit_party(cr, top, (0.75, 0.55, 1))
        elif o == "hearts":
            for side in (-1, 1):
                x, y = side * 12, -8
                cr.move_to(x, y + 7)
                cr.curve_to(x - 13, y - 2, x - 5, y - 12, x, y - 4)
                cr.curve_to(x + 5, y - 12, x + 13, y - 2, x, y + 7)
                cr.set_source_rgb(1, 0.3, 0.5)
                cr.fill_preserve()
                cr.set_source_rgb(*OUTLINE)
                cr.set_line_width(2)
                cr.stroke()
        elif o == "witch":
            cr.move_to(-30, top + 6)
            cr.line_to(30, top + 6)
            cr.line_to(14, top + 2)
            cr.line_to(10, top - 40)
            cr.line_to(-14, top + 2)
            cr.close_path()
            cr.set_source_rgb(0.35, 0.2, 0.55)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.rectangle(-13, top - 6, 26, 6)
            cr.set_source_rgb(1, 0.6, 0.15)
            cr.fill()

    def _outfit_party(self, cr, top, col):
        cr.save()
        cr.translate(-10, top + 2)
        cr.rotate(-0.3)
        cr.move_to(-12, 0)
        cr.line_to(0, -32)
        cr.line_to(12, 0)
        cr.close_path()
        cr.set_source_rgb(*col)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(2.5)
        cr.stroke()
        cr.arc(0, -33, 4, 0, 2 * math.pi)
        cr.set_source_rgb(1, 0.4, 0.6)
        cr.fill()
        cr.restore()

    def _has_hat(self, unlocked):
        return bool(self.outfit) or any(k in unlocked for k in ("party_hat", "crown", "wizard"))

    def _draw_body(self, cr, squash, unlocked):
        r, g, b = self.skin()
        sad = self.hungry()
        sleeping = self.mode == "sleep"
        t = self.t
        walk = self.mode == "walk" and not self.trick

        # feet
        for side in (-1, 1):
            step = math.sin(t * 8 + (0 if side < 0 else math.pi)) * 5 if walk else 0
            cr.save()
            cr.translate(side * 16 + step, BODY_R - 2)
            cr.scale(1, 0.6)
            cr.arc(0, 0, 10, 0, 2 * math.pi)
            cr.restore()
            cr.set_source_rgb(r * 0.75, g * 0.75, b * 0.75)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()

        # antenna
        wob = math.sin(t * 4) * 6
        cr.move_to(0, -BODY_R * (1 - squash) + 2)
        cr.curve_to(0, -BODY_R - 14, wob, -BODY_R - 18, wob * 1.4, -BODY_R - 26)
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()
        cr.arc(wob * 1.4, -BODY_R - 28, 6, 0, 2 * math.pi)
        cr.set_source_rgb(1, 0.85, 0.2)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(2.5)
        cr.stroke()

        # body
        cr.save()
        cr.scale(1 + squash, 1 - squash)
        cr.move_to(-BODY_R, 8)
        cr.curve_to(-BODY_R, -BODY_R * 1.25, BODY_R, -BODY_R * 1.25, BODY_R, 8)
        cr.curve_to(BODY_R, BODY_R * 1.0, -BODY_R, BODY_R * 1.0, -BODY_R, 8)
        cr.close_path()
        cr.restore()
        grad = cairo.LinearGradient(0, -BODY_R, 0, BODY_R)
        grad.add_color_stop_rgb(0, min(1, r + 0.15), min(1, g + 0.15), min(1, b + 0.15))
        grad.add_color_stop_rgb(1, r * 0.85, g * 0.85, b * 0.85)
        cr.set_source(grad)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()

        # shine
        cr.save()
        cr.translate(-14, -18)
        cr.rotate(-0.5)
        cr.scale(1, 0.55)
        cr.arc(0, 0, 9, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(1, 1, 1, 0.7)
        cr.fill()

        # cheeks
        for side in (-1, 1):
            cr.arc(side * 22, 6, 6, 0, 2 * math.pi)
            cr.set_source_rgba(1, 0.4, 0.55, 0.45)
            cr.fill()

        # eyes
        blinking = time.time() > self.blink_at
        if time.time() > self.blink_at + 0.15:
            self.blink_at = time.time() + random.uniform(2.5, 5)
        cr.set_source_rgb(*OUTLINE)
        if sleeping or blinking or self.mode == "eat":
            cr.set_line_width(3)
            for side in (-1, 1):
                cr.arc(side * 12, -6, 6, 0.2, math.pi - 0.2)
                cr.stroke()
        elif self.trick:
            cr.set_line_width(3)
            for side in (-1, 1):  # happy ^ ^ eyes
                cr.move_to(side * 12 - 6, -4)
                cr.line_to(side * 12, -10)
                cr.line_to(side * 12 + 6, -4)
                cr.stroke()
        else:
            for side in (-1, 1):
                cr.save()
                cr.translate(side * 12, -6)
                cr.scale(1, 1.25)
                cr.arc(0, 0, 7, 0, 2 * math.pi)
                cr.restore()
                cr.set_source_rgb(1, 1, 1)
                cr.fill_preserve()
                cr.set_source_rgb(*OUTLINE)
                cr.set_line_width(2)
                cr.stroke()
                cr.arc(side * 12 + 2.5, -5, 4, 0, 2 * math.pi)
                cr.fill()
                cr.arc(side * 12 + 4, -7, 1.4, 0, 2 * math.pi)
                cr.set_source_rgb(1, 1, 1)
                cr.fill()
                cr.set_source_rgb(*OUTLINE)
            if sad:
                cr.set_line_width(2.5)
                for side in (-1, 1):
                    cr.move_to(side * 6, -17)
                    cr.line_to(side * 18, -14)
                    cr.stroke()

        # mouth
        cr.set_line_width(2.5)
        cr.set_source_rgb(*OUTLINE)
        if self.trick or self.mode == "eat":
            cr.arc(0, 8, 7, 0, math.pi)
            cr.close_path()
            cr.fill_preserve()
            cr.stroke()
            cr.arc(0, 12, 3.5, 0, math.pi)
            cr.set_source_rgb(1, 0.45, 0.55)
            cr.fill()
        elif sleeping:
            cr.arc(0, 11, 3, 0, 2 * math.pi)
            cr.stroke()
        elif sad:
            cr.move_to(-7, 14)
            cr.curve_to(-3, 8, 3, 8, 7, 14)
            cr.stroke()
        else:
            cr.arc(0, 6, 6, 0.3, math.pi - 0.3)
            cr.stroke()

        # accessories
        if "shades" in unlocked and not sleeping:
            cr.set_source_rgba(0.08, 0.08, 0.12, 0.92)
            for side in (-1, 1):
                cr.rectangle(side * 12 - 9, -12, 18, 11)
            cr.fill()
            cr.move_to(-3, -8)
            cr.line_to(3, -8)
            cr.set_line_width(2)
            cr.stroke()
            cr.set_source_rgba(1, 1, 1, 0.6)
            cr.move_to(-18, -10)
            cr.line_to(-13, -10)
            cr.move_to(6, -10)
            cr.line_to(11, -10)
            cr.stroke()
        top = -BODY_R * 1.05
        if self.outfit:
            self._outfit(cr, top)
            if self.focusing:
                self._helmet_brows(cr)
            return
        if self.focusing:
            self._helmet_brows(cr)
        if "wizard" in unlocked:
            cr.move_to(-26, top + 6)
            cr.line_to(8, top - 42)
            cr.line_to(24, top + 6)
            cr.close_path()
            cr.set_source_rgb(0.45, 0.25, 0.85)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            self._star(cr, 2, top - 14, 6, (1, 0.9, 0.3), 1)
        elif "crown" in unlocked:
            cr.move_to(-18, top + 4)
            for px, py in ((-18, top - 14), (-9, top - 4), (0, top - 18), (9, top - 4), (18, top - 14), (18, top + 4)):
                cr.line_to(px, py)
            cr.close_path()
            cr.set_source_rgb(1, 0.8, 0.15)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            for px in (-9, 0, 9):
                cr.arc(px, top - 1, 2.5, 0, 2 * math.pi)
                cr.set_source_rgb(0.95, 0.2, 0.4)
                cr.fill()
        elif "party_hat" in unlocked:
            cr.save()
            cr.translate(12, top + 2)
            cr.rotate(0.35)
            cr.move_to(-12, 0)
            cr.line_to(0, -30)
            cr.line_to(12, 0)
            cr.close_path()
            cr.set_source_rgb(1, 0.35, 0.6)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            cr.arc(0, -31, 4, 0, 2 * math.pi)
            cr.set_source_rgb(1, 0.9, 0.2)
            cr.fill()
            cr.restore()

    def _star(self, cr, x, y, r, rgb, alpha):
        cr.save()
        cr.translate(x, y)
        cr.rotate(self.t)
        for i in range(10):
            rr = r if i % 2 == 0 else r * 0.45
            a = i * math.pi / 5 - math.pi / 2
            (cr.move_to if i == 0 else cr.line_to)(math.cos(a) * rr, math.sin(a) * rr)
        cr.close_path()
        cr.set_source_rgba(*rgb, alpha)
        cr.fill()
        cr.restore()

    def _layout(self, cr, text, font, width=None):
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription(font))
        if width:
            layout.set_width(width * Pango.SCALE)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_text(text, -1)
        return layout

    def _text(self, cr, text, x, y, font, rgba):
        layout = self._layout(cr, text, font)
        cr.move_to(x, y)
        cr.set_source_rgba(*rgba)
        PangoCairo.show_layout(cr, layout)

    def _round_rect(self, cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()

    def _bubble(self, cr, text, cx, bottom):
        layout = self._layout(cr, text, "Sans Bold 9.5", width=W - 36)
        _ink, logical = layout.get_pixel_extents()
        tw, th, tx = logical.width, logical.height, logical.x
        bw, bh = tw + 22, th + 16
        bx = max(2, min(W - bw - 2, cx - bw / 2))
        by = max(2, bottom - bh - 12)
        self._round_rect(cr, bx, by, bw, bh, 12)
        cr.move_to(cx - 8, by + bh - 1)
        cr.line_to(cx + 2, by + bh + 11)
        cr.line_to(cx + 9, by + bh - 1)
        cr.set_source_rgb(1, 1, 1)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(2.5)
        cr.stroke()
        self._round_rect(cr, bx + 2, by + 2, bw - 4, bh - 3, 10)  # hide the tail seam
        cr.set_source_rgb(1, 1, 1)
        cr.fill()
        cr.move_to(bx + (bw - tw) / 2 - tx, by + 8)
        cr.set_source_rgb(*OUTLINE)
        PangoCairo.show_layout(cr, layout)

    def _hud(self, cr):
        p = self.public
        bx, by, bw = 30, 8, W - 60
        self._round_rect(cr, bx, by, bw, 46, 10)
        cr.set_source_rgba(0.17, 0.13, 0.25, 0.88)
        cr.fill()
        self._text(cr, f"⭐ Lv {p['level']} {p['rank']}", bx + 10, by + 4, "Sans Bold 9", (1, 1, 1, 1))
        # xp bar
        self._round_rect(cr, bx + 10, by + 22, bw - 20, 7, 3.5)
        cr.set_source_rgba(1, 1, 1, 0.2)
        cr.fill()
        if p["pct"] > 0:
            grad = cairo.LinearGradient(bx + 10, 0, bx + bw - 10, 0)
            for i in range(6):
                grad.add_color_stop_rgb(i / 5, *hsv(i / 6, 0.6))
            self._round_rect(cr, bx + 10, by + 22, max(7, (bw - 20) * p["pct"] / 100), 7, 3.5)
            cr.set_source(grad)
            cr.fill()
        b = p.get("battery")
        if b:
            col = (0.4, 1, 0.5) if b["hp"] > 50 else (1, 0.8, 0.2) if b["hp"] > 20 else (1, 0.3, 0.3)
            self._text(cr, f"👾 HP {b['hp']}%", bx + 10, by + 30, "Sans Bold 7.5", (*col, 1))


def main():
    os.makedirs(core.HOME, exist_ok=True)
    lock = open(os.path.join(core.HOME, ".pet.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Ricky is already running! 💙")
        return
    start_server()
    global PET
    win = Bloop()
    PET = win
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
