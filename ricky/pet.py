"""Ricky himself: the window, movement, moods and timers. Looks, brain and menu come from mixins."""
import ricky  # noqa: F401  (GTK setup)
import datetime
import fcntl
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import threading
import time

import cairo
from gi.repository import GLib, Gdk, Gio, Gtk, Pango, PangoCairo

import brain
import characters
import core
import friends
import sorter

from ricky.chat import ChatWindow, JournalWindow, connect_brain_dialog
from ricky.config import BODY_R, BREAK_AFTER, FOOT_Y, H, HUNGRY_AFTER, LINES, OUTLINE, PORT, SKINS, SLEEP_AFTER, W, holiday, hsv, read_live
from ricky.look import LookMixin, Particle
from ricky.menu import MenuMixin
from ricky.music import BeatListener, music_status
from ricky import server
from ricky.server import start_server
from ricky.smarts import BrainMixin


class Bloop(BrainMixin, MenuMixin, LookMixin, Gtk.Window):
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
        self._char, self._char_at = None, 0.0
        self.recording = None  # a voice.Recording while the mic is on
        from ricky.voice_ui import Wake
        self.wake = Wake(self)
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
        if not core.settings().get("setup_done"):  # first run: say hi and open the setup window
            from ricky.setup import open_setup
            GLib.timeout_add_seconds(4, lambda: open_setup(self, first_run=True) and False)
        if greet:
            GLib.timeout_add_seconds(8, lambda: (self.confetti(), self.do_trick("dance"), self.say(greet, 6))[0] and False)
        core.ensure_since()

        from ricky.sensors import Idle, X11Focus
        self.idle = Idle()           # GNOME, KDE/freedesktop or X11, whichever answers
        self.x11_focus = X11Focus()  # used when the GNOME extension isn't there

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
        core._emit("start")
        self.say(random.choice(["Hi! I'm Ricky! 💙 Right-click me!", "Ricky reporting for duty! 🫡"]), 5)

    # ---------- following the active window
    def _use_floor(self):
        wa = self._workarea()
        self.ground = wa.y + wa.height - H
        self.min_x, self.max_x = wa.x - 40, wa.x + wa.width - W + 40

    def _get_focus(self):
        try:
            res = Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
                "org.gnome.Shell", "/org/wibblet/Tracker", "org.wibblet.Tracker", "GetFocus",
                None, GLib.VariantType.new("(s)"), Gio.DBusCallFlags.NONE, 300, None)
            self.tracker_ok = True
            return json.loads(res.unpack()[0])
        except (GLib.Error, ValueError):
            if self.tracker_ok is None:
                self.tracker_ok = False
        if self.tracker_ok is False:  # no GNOME extension: ask X11 (KDE, XFCE, Cinnamon, MATE...)
            f = self.x11_focus.get()
            return f if self.x11_focus.ok else None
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
        self.bubble, self.bubble_until = characters.named(text), time.time() + secs

    def character(self):
        """The chosen creature, re-read every few seconds (the picker changes it)."""
        if time.time() - self._char_at > 3:
            self._char, self._char_at = characters.current(), time.time()
        return self._char

    def skin(self):
        ch = self.character()
        unlocked = core.unlocked(self.level)
        want = ch["skin"]
        if want == "auto":  # setups from before you could choose: the newest unlocked skin
            want = "rainbow" if "rainbow" in unlocked else "bubblegum" if "bubblegum" in unlocked else "natural"
        if want == "rainbow" and "rainbow" in unlocked:
            return hsv((self.t * 0.08) % 1, 0.55)
        if want == "bubblegum" and "bubblegum" in unlocked:
            return SKINS["bubblegum"]
        return ch["color"]

    def hungry(self):
        return time.time() - self.last_break > HUNGRY_AFTER and self.mode != "sleep"

    def do_trick(self, kind=None):
        self.trick = kind or random.choice(["spin", "flip", "dance", "jump"])
        self.trick_start = self.t
        for _ in range(14):
            self.particles.append(Particle(W / 2, FOOT_Y - 50, "star"))

    def confetti(self):
        for _ in range(60):
            self.particles.append(Particle(W / 2, FOOT_Y - 60, "confetti"))

    # ---------- timers
    def slow_tick(self):
        now = time.time()
        ms = self.idle.ms()
        if ms is not None:
            self.idle_ms = ms
        self.wake.sync()  # "Hey Ricky": runs the wake-word listener only while it's turned on
        if (core.settings().get("phone") or {}).get("on"):  # lets phone reminders wait until you're away
            import phone
            phone.note_presence(self.idle_ms)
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

        if now - getattr(self, "last_writing_check", 0) > 60:  # letters from your past self, the evening nudge
            self.last_writing_check = now
            try:
                import writing
                line = writing.pet_tick(idle)
            except Exception as e:  # never let the diary stop the pet
                print("writing tick:", e, flush=True)
                line = None
            if line:
                self.do_trick("jump")
                self.say(line, 7)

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
            try:
                import plugins
                extra = plugins.lines()
            except Exception:
                extra = []
            self.say(random.choice(LINES["idle"] + extra), 4)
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


def main():
    from ricky.sensors import need_x11
    need_x11()
    os.makedirs(core.HOME, exist_ok=True)
    lock = open(os.path.join(core.HOME, ".pet.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Ricky is already running! 💙")
        return
    start_server()
    win = Bloop()
    server.PET = win
    win.show_all()
    Gtk.main()
