"""Mouse handling and the right-click menu."""
import wibblet.pet  # noqa: F401  (GTK setup)
import os
import random
import subprocess
import sys
import time
from gi.repository import Gdk, Gtk

from wibblet.ai import brain
from wibblet import core

from wibblet.pet.chat import connect_brain_dialog
from wibblet.pet.config import LINES, PORT


class MenuMixin:
    """Mouse handling and the right-click menu."""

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
        if getattr(self, "recording", None):  # 🎤 listening: a click means "I'm done"
            self.recording.stop()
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
            mi = Gtk.MenuItem(label=__import__("wibblet.characters", fromlist=["x"]).named(label))
            mi.connect("activate", lambda *_: cb())
            menu.append(mi)

        if brain.connected():
            item("💬  Chat with Ricky", self.open_chat)
        else:
            item("🧠  Connect a brain (Gemini, Claude, Ollama...)", lambda: connect_brain_dialog(self))
        if brain.connected():
            item("🐾  Do something for me…", lambda: __import__("wibblet.pet.doer_ui", fromlist=["x"]).ask_dialog(self))
        if __import__("wibblet.ai.doer", fromlist=["x"]).undoable():
            item("↩️  Undo my last job", lambda: __import__("wibblet.pet.doer_ui", fromlist=["x"]).undo_last(self))
        item("📜  My week in review", lambda: __import__("wibblet.pet.review_ui", fromlist=["x"]).open_review(self))
        item("📚  Make a study plan…", lambda: __import__("wibblet.pet.study_ui", fromlist=["x"]).open_study(self))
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
        item("✍️  My writing", lambda: subprocess.Popen([os.path.expanduser("~/.local/bin/fun-play"), "write"],
                                                       start_new_session=True, stdout=subprocess.DEVNULL,
                                                       stderr=subprocess.DEVNULL))
        item("📔  Ricky's diary", self.open_diary)
        item("📝  Tonight's question", lambda: self.ask_journal(force=True))
        item("🧹  Tidy my Downloads", self.tidy_all)
        if brain.connected():
            item("✍️  Write today's diary now", self.diary_now)
            item("🧠  Switch brain (Gemini, Claude, Ollama...)", lambda: connect_brain_dialog(self))
            item("🔌  Disconnect brain", self.disconnect_brain)
        from wibblet import voice
        vui = __import__("wibblet.pet.voice_ui", fromlist=["x"])
        item("🎤  Talk to me" + ("   (Super+Alt+R)" if voice.hotkey_on() else ""), lambda: vui.listen(self))
        item("👂  “Hey Ricky”: " + ("on ✓ (turn off)" if voice.config()["wake"] else "off (turn on)"),
             lambda: vui.toggle_wake(self))
        if not voice.hotkey_on():
            item("⌨️  Add a talk shortcut (Super+Alt+R)", lambda: vui.toggle_hotkey(self))
        item("🐾  Choose your pet…", lambda: __import__("wibblet.pet.pick_ui", fromlist=["x"]).open_picker(self))
        item("⚙️  Settings", lambda: __import__("wibblet.pet.setup", fromlist=["open_setup"]).open_setup(self))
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
        cmd = [sys.executable, os.path.join(wibblet.APP_DIR, "bin", "arcade.py")]
        from wibblet.pet.sensors import terminal
        full = terminal(cmd)
        if full:
            subprocess.Popen(full, start_new_session=True)
            self.say("Good luck! Catch those stars! ⭐", 3)
            return
        self.say("Run `fun arcade` in a terminal!", 4)

    def toggle_stay(self):
        self.stay = not self.stay
        self.mode = "idle" if self.stay else "walk"
        self.mode_until = time.time() + (10 ** 9 if self.stay else 5)
        self.say("Okay, I'll stay right here! 🧘" if self.stay else "Adventure time! 🚶", 3)
