"""The clock card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import datetime
import math
import time

import cairo

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import BLUE, CREAM, GREEN, INK, PINK, YELLOW, hexc, rrect, stroke, text
from wibblet.widgets.focus import BREAK_MIN, FOCUS_MIN
from wibblet.widgets.weather import WEATHER_EMOJI, read_weather


class ClockWidget(Widget):
    id, title, color = "clock", "⏰  Right now", YELLOW
    animated = False
    w, h = 380, 210

    def __init__(self, app):
        super().__init__(app)
        self.last = ""
        self.hit = []
        self.weather = None
        self.wnext = 0

    def tick(self):
        now = time.strftime("%H:%M:%S")
        changed = now != self.last
        self.last = now
        if time.time() > self.wnext:
            self.wnext = time.time() + 60
            self.weather = read_weather()
        return changed

    @property
    def focus(self):
        return self.app.mgr.focus

    def draw(self, cr, t):
        self.frame(cr, dots=False)
        self.hit = []
        f = self.focus
        # header pill: start / stop focus
        label = "🍅 Focus" if not f.phase else "✖ Stop"
        rrect(cr, self.w - 112, 8, 98, 26, 13)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, label, self.w - 63, 12, "Sans Bold 9.5", INK, "center")
        self.hit.append((self.w - 112, 6, 98, 30, "stop" if f.phase else "start"))
        if f.phase:
            return self.draw_focus(cr, t)
        now = datetime.datetime.now()
        # analog face
        cx, cy, r = 92, 124, 58
        cr.arc(cx, cy + 4, r, 0, 2 * math.pi)
        cr.set_source_rgb(*INK)
        cr.fill()
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.set_source_rgb(1, 1, 1)
        cr.fill_preserve()
        stroke(cr, 4.5)
        for i in range(12):
            a = i * math.pi / 6
            cr.arc(cx + math.sin(a) * 45, cy - math.cos(a) * 45, 5 if i % 3 == 0 else 3, 0, 2 * math.pi)
            cr.set_source_rgb(*(PINK, YELLOW, BLUE, GREEN)[i % 4])
            cr.fill()
        for side in (-1, 1):  # blushing clock cheeks
            cr.arc(cx + side * 24, cy + 22, 8, 0, 2 * math.pi)
            cr.set_source_rgba(*PINK, 0.35)
            cr.fill()
        h, m, s = now.hour % 12, now.minute, now.second
        for ang, ln, wd, col in (((h + m / 60) * 30, 26, 7, INK), ((m + s / 60) * 6, 38, 5, PINK), (s * 6, 44, 2.5, BLUE)):
            a = math.radians(ang)
            cr.move_to(cx, cy)
            cr.line_to(cx + math.sin(a) * ln, cy - math.cos(a) * ln)
            cr.set_source_rgb(*col)
            cr.set_line_width(wd)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.stroke()
        cr.arc(cx, cy, 6, 0, 2 * math.pi)
        cr.set_source_rgb(*YELLOW)
        cr.fill_preserve()
        stroke(cr, 3)
        # digital + date
        text(cr, now.strftime("%H:%M"), 172, 56, "Sans Bold 38")
        text(cr, now.strftime("%A"), 174, 118, "Sans Bold 14", hexc("ff5fa2"))
        text(cr, now.strftime("%d %B %Y"), 174, 142, "Sans 12")
        hr = now.hour
        greet = ("Night owl mode 🦉" if hr < 5 else "Good morning ☀️" if hr < 12 else
                 "Good afternoon 🌈" if hr < 17 else "Good evening 🌆" if hr < 21 else "Cozy night 🌙")
        text(cr, greet, 174, 166, "Sans Bold 11", hexc("7a6a99"))
        w = self.weather
        if w:
            text(cr, f"{WEATHER_EMOJI[w['kind']]} {w['temp']}°  {w['place']}", 174, 186, "Sans Bold 9.5", hexc("3b82f6"))

    def draw_focus(self, cr, t):
        f = self.focus
        left = f.left()
        total = (FOCUS_MIN if f.phase == "focus" else BREAK_MIN) * 60
        frac = 1 - left / total
        cx, cy, r = 92, 128, 56
        # progress ring
        cr.arc(cx, cy, r + 6, 0, 2 * math.pi)
        cr.set_source_rgb(0.95, 0.92, 1)
        cr.fill()
        cr.arc(cx, cy, r + 6, -math.pi / 2, -math.pi / 2 + 2 * math.pi * frac)
        cr.set_source_rgb(*(PINK if f.phase == "focus" else GREEN))
        cr.set_line_width(9)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.stroke()
        # tomato (or tea cup on break)
        bob = math.sin(t * 2) * 2
        if f.phase == "focus":
            cr.arc(cx, cy + 6 + bob, 34, 0, 2 * math.pi)
            cr.set_source_rgb(*hexc("ff5c4d"))
            cr.fill_preserve()
            stroke(cr, 3.5)
            for k in range(5):
                a = k * 2 * math.pi / 5 - math.pi / 2
                cr.move_to(cx, cy - 26 + bob)
                cr.line_to(cx + math.cos(a) * 14, cy - 26 + bob + math.sin(a) * 9)
            cr.set_source_rgb(*hexc("3fbd57"))
            cr.set_line_width(6)
            cr.stroke()
            cr.arc(cx - 12, cy - 4 + bob, 6, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.5)
            cr.fill()
            for side in (-1, 1):
                cr.arc(cx + side * 10, cy + 8 + bob, 3.2, 0, 2 * math.pi)
                cr.set_source_rgb(*INK)
                cr.fill()
            cr.arc(cx, cy + 16 + bob, 6, 0.3, math.pi - 0.3)
            stroke(cr, 2.5)
        else:
            text(cr, "☕", cx, cy - 30 + bob, "Sans 40", INK, "center")
        mm, ss = divmod(int(left + 0.99), 60)
        text(cr, f"{mm:02d}:{ss:02d}", 172, 56, "Sans Bold 38")
        state = ("Focus time 🍅" if f.phase == "focus" else "Break time ☕") + ("  (paused)" if f.paused_left is not None else "")
        text(cr, state, 174, 118, "Sans Bold 13", hexc("ff5fa2"))
        text(cr, "Ricky is guarding the door 🛡️" if f.phase == "focus" else "Stretch, sip, breathe 🌿",
             174, 142, "Sans 10", hexc("7a6a99"))
        bx = 174
        for lbl, act, col in ((("▶ Resume" if f.paused_left is not None else "⏸ Pause"), "pause", YELLOW),
                              ("⏭ Skip", "skip", (1, 1, 1))):
            rrect(cr, bx + 2, 168 + 3, 86, 28, 11)
            cr.set_source_rgb(*INK)
            cr.fill()
            rrect(cr, bx, 166, 86, 28, 11)
            cr.set_source_rgb(*col)
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, lbl, bx + 43, 171, "Sans Bold 9.5", INK, "center")
            self.hit.append((bx, 166, 86, 30, act))
            bx += 96

    def click(self, lx, ly, button=1):
        f = self.focus
        for x, y, w, h, act in self.hit:
            if x <= lx <= x + w and y <= ly <= y + h:
                if act == "start":
                    f.start()
                    self.app.cheer("🍅 25 min focus! Notifications are muted. You got this!")
                elif act == "stop":
                    f.stop()
                    self.app.cheer("Focus stopped. Notifications are back on 🔔")
                elif act == "pause":
                    f.toggle_pause()
                elif act == "skip":
                    f.finish_phase()
                return True
        return False
