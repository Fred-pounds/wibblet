"""The health card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import math
import os
import shutil
import time

import cairo

from wibblet import core

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import GREEN, INK, YELLOW, hexc, text


class HealthWidget(Widget):
    id, title, color = "health", "💓  Laptop health", GREEN
    w, h = 380, 210

    def __init__(self, app):
        super().__init__(app)
        self.prev = None
        self.vals = {"cpu": 0, "ram": 0, "disk": 0, "bat": None}
        self.next = 0
        self.tick()

    def _cpu(self):
        with open("/proc/stat") as f:
            parts = [int(x) for x in f.readline().split()[1:]]
        idle, total = parts[3] + parts[4], sum(parts)
        pct = 0
        if self.prev:
            dt, di = total - self.prev[1], idle - self.prev[0]
            pct = 100 * (1 - di / dt) if dt else 0
        self.prev = (idle, total)
        return pct

    def tick(self):
        if time.time() < self.next:
            return False
        self.next = time.time() + 2
        mem = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":")
                mem[k] = int(v.split()[0])
        du = shutil.disk_usage(os.path.expanduser("~"))
        b = core.battery()
        self.vals = {"cpu": self._cpu(), "ram": 100 * (1 - mem["MemAvailable"] / mem["MemTotal"]),
                     "disk": 100 * du.used / du.total, "bat": b}
        return True

    def draw(self, cr, t):
        self.frame(cr)
        v = self.vals
        b = v["bat"]
        items = [("🧠", "Brain", v["cpu"], False), ("🫙", "Memory", v["ram"], False),
                 ("💾", "Storage", v["disk"], False)]
        if b:
            items.append(("🔋" if b["status"] in ("Charging", "Full") else "👾", "Battery", b["hp"], True))
        n = len(items)
        cw = (self.w - 20) / n
        for i, (emo, name, pct, inverse) in enumerate(items):
            cx, cy, r = 10 + cw * i + cw / 2, 106, 30
            load = (100 - pct) if inverse else pct
            col = GREEN if load < 55 else YELLOW if load < 80 else hexc("ff4d6d")
            cr.arc(cx, cy, r, 0.75 * math.pi, 2.25 * math.pi)
            cr.set_source_rgb(0.92, 0.9, 0.95)
            cr.set_line_width(11)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.stroke()
            cr.arc(cx, cy, r, 0.75 * math.pi, 0.75 * math.pi + 1.5 * math.pi * max(0.02, pct / 100))
            cr.set_source_rgb(*col)
            cr.stroke()
            # wobble when stressed
            wob = math.sin(t * 12 + i) * 2 if load >= 80 else 0
            text(cr, emo, cx + wob, cy - 14, "Sans 17", INK, "center")
            text(cr, f"{pct:.0f}%", cx, cy + 22, "Sans Bold 10", INK, "center")
            mood = "chill 😎" if load < 55 else "busy 😅" if load < 80 else "help 🥵"
            text(cr, name, cx, cy + 46, "Sans Bold 9", INK, "center")
            text(cr, mood, cx, cy + 62, "Sans 8.5", hexc("7a6a99"), "center")
        self.animated = any(((100 - p) if inv else p) >= 80 for _, _, p, inv in items)
