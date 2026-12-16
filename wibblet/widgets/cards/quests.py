"""The quests card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import json
import time

import cairo

from wibblet import core

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import BLUE, GREEN, INK, ORANGE, PINK, PURPLE, YELLOW, hexc, rrect, stroke, text


class QuestWidget(Widget):
    id, title, color = "quests", "🗺️  Today's quests", PINK
    w, h = 380, 300

    def __init__(self, app):
        super().__init__(app)
        self.state = core.public_state()
        self.rows = []
        self.next = 0

    def tick(self):
        if time.time() < self.next:
            return False
        self.next = time.time() + 4
        new = core.public_state()
        changed = json.dumps(new, sort_keys=True, default=str) != json.dumps(self.state, sort_keys=True, default=str)
        self.state = new
        return changed

    def draw(self, cr, t):
        self.frame(cr)
        s = self.state
        text(cr, f"⭐ Lv {s['level']} {s['rank']}", 18, 52, "Sans Bold 13")
        text(cr, f"🔥 {s['streak']}", self.w - 18, 52, "Sans Bold 12", hexc("ff9a3c"), "right")
        bx, by, bw = 18, 80, self.w - 36
        rrect(cr, bx, by, bw, 16, 8)
        cr.set_source_rgb(0.93, 0.91, 0.96)
        cr.fill_preserve()
        stroke(cr, 2.5)
        if s["pct"] > 0:
            g = cairo.LinearGradient(bx, 0, bx + bw, 0)
            for i, c in enumerate((PINK, ORANGE, YELLOW, GREEN, BLUE, PURPLE)):
                g.add_color_stop_rgb(i / 5, *c)
            rrect(cr, bx + 2, by + 2, max(12, (bw - 4) * s["pct"] / 100), 12, 6)
            cr.set_source(g)
            cr.fill()
        text(cr, f"{s['into']} / {s['need']} XP", self.w / 2, by + 19, "Sans Bold 8", hexc("7a6a99"), "center")
        self.rows = []
        y = 120
        for q in s["quests"]:
            done = q["done"]
            rrect(cr, 16, y, self.w - 32, 36, 12)
            cr.set_source_rgb(*((0.88, 1, 0.9) if done else (1, 1, 1)))
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, q["icon"], 26, y + 6, "Sans 14")
            text(cr, q["name"], 58, y + 9, "Sans Bold 10", INK if not done else hexc("5a9a6a"), width=self.w - 180)
            if done:
                text(cr, "✅", self.w - 28, y + 6, "Sans 14", INK, "right")
            else:
                text(cr, f"{q['progress']}/{q['goal']}", self.w - 76, y + 10, "Sans Bold 9", hexc("7a6a99"), "right")
                if q.get("manual"):
                    bx2 = self.w - 64
                    rrect(cr, bx2, y + 6, 40, 24, 10)
                    cr.set_source_rgb(*YELLOW)
                    cr.fill_preserve()
                    stroke(cr, 2.5)
                    text(cr, "+1", bx2 + 20, y + 9, "Sans Bold 10", INK, "center")
                    self.rows.append((bx2, y + 6, 40, 24, q["id"]))
                else:
                    text(cr, "auto", self.w - 28, y + 11, "Sans 8", hexc("9a8ab9"), "right")
            y += 42

    def click(self, lx, ly, button=1):
        for x, y, w, h, qid in self.rows:
            if x <= lx <= x + w and y <= ly <= y + h:
                msgs = core.manual_quest(qid)
                self.next = 0
                self.app.cheer(msgs[0] if msgs else "Nice! Keep going 💪", big=bool(msgs))
                return True
        return False
