"""The arcade card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import math
import os
import subprocess
from gi.repository import GLib

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import CREAM, INK, hexc, rrect, stroke, text


class ArcadeWidget(Widget):
    id, title, color = "arcade", "🕹️  Arcade", hexc("2ee6c8")
    w, h = 600, 176
    GAMES = [("bubble", "🫧", "Bubbles", "4fc3ff"), ("hop", "🐸", "Hop", "5ee27a"),
             ("memory", "🧠", "Memory", "ff5fa2"), ("blaster", "🚀", "Blaster", "7b5cff"),
             ("doodle", "🎨", "Doodle", "ffd23f"), ("wheel", "🎡", "Wheel", "3ec5ff"),
             ("fortune", "🥠", "Fortune", "ff9a3c"), ("stars", "⭐", "Stars", "c056e8")]

    def __init__(self, app):
        super().__init__(app)
        self.hit = []
        self.pressed = None

    def draw(self, cr, t):
        self.frame(cr, dots=False)
        self.hit = []
        # "all games" pill in the header
        rrect(cr, self.w - 128, 8, 112, 26, 13)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, "All games ›", self.w - 72, 12, "Sans Bold 9.5", INK, "center")
        self.hit.append((self.w - 128, 6, 112, 30, "index"))
        n = len(self.GAMES)
        gap = (self.w - 40) / n
        for i, (gid, emo, name, col) in enumerate(self.GAMES):
            cx, cy = 20 + gap * i + gap / 2, 92
            hov = self.mouse and abs(self.mouse[0] - cx) < 30 and abs(self.mouse[1] - cy) < 34
            bob = -6 if hov else 0
            down = 3 if self.pressed == gid else 0
            r = 28
            cr.arc(cx + 3, cy + bob + 5, r, 0, 2 * math.pi)
            cr.set_source_rgb(*INK)
            cr.fill()
            cr.arc(cx, cy + bob + down, r, 0, 2 * math.pi)
            cr.set_source_rgb(*hexc(col))
            cr.fill_preserve()
            stroke(cr, 3)
            cr.arc(cx - 10, cy + bob + down - 11, 6, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.55)
            cr.fill()
            text(cr, emo, cx, cy + bob + down - 17, "Sans 23", INK, "center")
            text(cr, name, cx, 132, "Sans Bold 9.5", INK, "center")
            self.hit.append((cx - 32, cy - 34, 64, 80, gid))

    def click(self, lx, ly, button=1):
        for x, y, w, h, gid in self.hit:
            if x <= lx <= x + w and y <= ly <= y + h:
                self.pressed = gid
                GLib.timeout_add(160, lambda: setattr(self, "pressed", None) or self.app.redraw(self) or False)
                if gid == "stars":
                    from wibblet.pet.sensors import terminal
                    cmd = terminal(["python3", os.path.join(wibblet.APP_DIR, "bin", "arcade.py")]) or ["false"]
                else:
                    cmd = [os.path.expanduser("~/.local/bin/fun-play"), gid]
                try:
                    subprocess.Popen(cmd, start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    self.app.cheer("Game on! 🎮" if gid != "index" else "Opening the Fun Zone ✨")
                except OSError as e:
                    self.app.cheer(f"Oops: {e}")
                return True
        return False
