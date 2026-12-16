"""The 25-minute focus timer."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import json
import os
import time
from gi.repository import GLib

from wibblet import core


# ---------------------------------------------------------------- focus (pomodoro)
FOCUS_FILE = os.path.join(core.HOME, "focus.json")


FOCUS_MIN, BREAK_MIN = 25, 5


class Focus:
    """25 min focus, then a 5 min break. Turns notification banners off while focusing."""

    def __init__(self, mgr):
        self.mgr = mgr
        self.phase, self.until, self.paused_left, self.prev_banners = None, 0, None, None
        try:
            with open(FOCUS_FILE) as f:
                s = json.load(f)
            self.phase, self.until = s.get("phase"), s.get("until", 0)
            self.paused_left, self.prev_banners = s.get("paused_left"), s.get("prev_banners")
        except (OSError, ValueError):
            pass
        if self.phase and not self.paused_left and self.until < time.time():
            self.finish_phase(quiet=True)  # it ended while we weren't running
        GLib.timeout_add_seconds(1, self.tick)

    def notif(self):
        """GNOME's notification settings, or None on desktops without them (then focus just doesn't mute)."""
        from wibblet.pet.sensors import gnome_setting
        return gnome_setting("org.gnome.desktop.notifications")

    def save(self):
        with open(FOCUS_FILE, "w") as f:
            json.dump({"phase": self.phase, "until": self.until, "paused": self.paused_left is not None,
                       "paused_left": self.paused_left, "prev_banners": self.prev_banners}, f)

    def left(self):
        if self.paused_left is not None:
            return self.paused_left
        return max(0, self.until - time.time())

    def start(self):
        self.phase, self.until, self.paused_left = "focus", time.time() + FOCUS_MIN * 60, None
        try:
            n = self.notif()
            if self.prev_banners is None:
                self.prev_banners = n.get_boolean("show-banners")
            n.set_boolean("show-banners", False)
        except Exception:
            pass
        self.save()
        core.sound("chime")

    def toggle_pause(self):
        if self.paused_left is None:
            self.paused_left = self.left()
        else:
            self.until, self.paused_left = time.time() + self.paused_left, None
        self.save()

    def restore_banners(self):
        if self.prev_banners is not None:
            try:
                self.notif().set_boolean("show-banners", self.prev_banners)
            except Exception:
                pass
            self.prev_banners = None

    def stop(self):
        self.restore_banners()
        self.phase, self.until, self.paused_left = None, 0, None
        self.save()

    def finish_phase(self, quiet=False):
        if self.phase == "focus":
            self.restore_banners()
            msgs = core.on_focus_session(FOCUS_MIN)
            if not quiet:
                core.sound("done")
                self.mgr.toast("🍅 Focus done! " + (msgs[0] if msgs else "") + "  ☕ 5 min break")
                core.notify("🍅 Focus done!", "Take a 5 min break: stand up, stretch, drink water 💧", phone=True)
            self.phase, self.until, self.paused_left = "break", time.time() + BREAK_MIN * 60, None
        else:
            if not quiet:
                core.sound("chime")
                self.mgr.toast("Break's over! Ready for another 🍅?")
                core.notify("☕ Break's over", "Ready for another focus round? 🍅", phone=True)
            self.phase, self.until, self.paused_left = None, 0, None
        self.save()

    def tick(self):
        if self.phase and self.paused_left is None and time.time() >= self.until:
            self.finish_phase()
        return True
