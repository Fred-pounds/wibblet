#!/usr/bin/env python3
"""Paints 'Wibblet Land', a cartoon wallpaper, at four times of day.
Usage: wallpaper.py OUTDIR [WIDTH HEIGHT]"""
import math
import os
import random
import sys

import cairo

INK = (0.16, 0.12, 0.26)


def hexc(h, a=1.0):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


SCENES = {
    "morning": {
        "sky": ["#ff9ec7", "#ffc8a8", "#fff1b8"], "body": "sun", "body_pos": (0.20, 0.30),
        "sun": "#ffd84d", "cloud": "#fff4fa", "mount": ["#d7a8ff", "#c493ff"], "snow": "#fff",
        "hills": ["#a8e88a", "#7fd877", "#59c46b"], "trees": ["#ff7eb6", "#ffb347", "#7fd8ff", "#ffe066"],
        "rainbow": 0.55, "stars": 0, "glow": False, "ink": INK, "dim": 0.0,
    },
    "day": {
        "sky": ["#3fb8ff", "#7fd6ff", "#c9f2ff"], "body": "sun", "body_pos": (0.80, 0.20),
        "sun": "#ffe14d", "cloud": "#ffffff", "mount": ["#b3a1ff", "#9b86ff"], "snow": "#fff",
        "hills": ["#8fe36e", "#62d25f", "#3fbd57"], "trees": ["#ff6fa8", "#ffa53d", "#b78bff", "#ffe04d"],
        "rainbow": 0.8, "stars": 0, "glow": False, "ink": INK, "dim": 0.0,
    },
    "sunset": {
        "sky": ["#5b3cc4", "#d0569b", "#ff8a5c", "#ffc463"], "body": "sun", "body_pos": (0.66, 0.45),
        "sun": "#ff9f3d", "cloud": "#ffc2d6", "mount": ["#8d5bd8", "#7446c2"], "snow": "#ffd9ec",
        "hills": ["#5fae6e", "#3f9a62", "#2c8457"], "trees": ["#ff5c8a", "#ff9433", "#a070ff", "#ffcf40"],
        "rainbow": 0.0, "stars": 25, "glow": True, "ink": (0.13, 0.08, 0.22), "dim": 0.12,
    },
    "night": {
        "sky": ["#0d0a33", "#231a66", "#3d2a8f"], "body": "moon", "body_pos": (0.78, 0.22),
        "sun": "#fff3a8", "cloud": "#5d4ba8", "mount": ["#3a2c7a", "#2f2366"], "snow": "#c9c2ff",
        "hills": ["#2a6b6b", "#1f5a5e", "#164a52"], "trees": ["#b3407a", "#b8702e", "#5f45b8", "#b39a2e"],
        "rainbow": 0.0, "stars": 220, "glow": True, "ink": (0.06, 0.04, 0.14), "dim": 0.35,
    },
}


# Unlockable themes (won by beating weekly bosses): tweaks on top of each time of day.
THEMES = {
    "classic": {},
    "blossom": {"trees": ["#ffb7d5", "#ff8fc4", "#ffd1e6", "#ff9ac1"], "hills_tint": ("#ffe0f0", 0.18),
                "fx": "petals"},
    "snow": {"hills": ["#f3f7ff", "#e2ebff", "#d0defc"], "trees": ["#7ad3a0", "#5cbf8b", "#9fe0c0", "#6cc79a"],
             "snowcaps": True, "fx": "snow"},
    "autumn": {"hills": ["#e3c867", "#d1a94b", "#bf8f3c"], "trees": ["#ff7a3d", "#ff5c4d", "#ffb347", "#e0584f"],
               "fx": "leaves"},
    "candy": {"hills": ["#ffc4e1", "#b8f2e6", "#d7c4ff"], "trees": ["#ff6fa8", "#7fe0ff", "#ffe066", "#b78bff"],
              "fx": "sprinkles"},
    "aurora": {"hills": ["#6fd6c0", "#4fbfb0", "#38a39c"], "trees": ["#8f7bff", "#5ad1ff", "#ff8fd8", "#7ae0a8"],
               "aurora": True, "fx": "glitter"},
}


def _darken(h, k):
    r, g, b, _ = hexc(h)
    return "#%02x%02x%02x" % (int(r * k * 255), int(g * k * 255), int(b * k * 255))


class Painter:
    def __init__(self, w, h, scene, theme="classic", place="meadow"):
        self.place = place
        self.anchors = {}
        self.theme = THEMES.get(theme, {})
        base = dict(SCENES[scene])
        night = scene in ("night", "sunset")
        for key in ("hills", "trees"):
            if key in self.theme:
                cols = self.theme[key]
                base[key] = [_darken(c, 0.55 if scene == "night" else 0.8 if night else 1.0) for c in cols]
        self.W, self.H, self.s = w, h, base
        self.name = scene
        self.k = w / 1920  # scale factor
        self.surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
        self.cr = cairo.Context(self.surf)
        self.cr.set_line_join(cairo.LINE_JOIN_ROUND)
        self.cr.set_line_cap(cairo.LINE_CAP_ROUND)
        self.rng = random.Random(42)  # same layout at every time of day

    # -------- primitives
    def outline(self, width=5):
        self.cr.set_source_rgba(*self.s["ink"])
        self.cr.set_line_width(width * self.k)
        self.cr.stroke()

    def fill(self, col, preserve=True):
        self.cr.set_source_rgba(*(hexc(col) if isinstance(col, str) else col))
        (self.cr.fill_preserve if preserve else self.cr.fill)()

    def circle(self, x, y, r):
        self.cr.new_sub_path()
        self.cr.arc(x, y, r, 0, 2 * math.pi)

    def hill_y(self, x, base, amp, freq, phase):
        k = self.k
        return base * self.H + amp * k * math.sin(x / (freq * k) + phase) + amp * 0.45 * k * math.sin(x / (freq * 0.43 * k) + phase * 2.1)

    # -------- scene parts
    def sky(self):
        g = cairo.LinearGradient(0, 0, 0, self.H * 0.8)
        cols = self.s["sky"]
        for i, c in enumerate(cols):
            g.add_color_stop_rgb(i / (len(cols) - 1), *hexc(c)[:3])
        self.cr.set_source(g)
        self.cr.paint()

    def stars(self):
        rng = random.Random(7)
        n = self.s["stars"]
        for i in range(n):
            x, y = rng.random() * self.W, rng.random() * self.H * (0.55 if self.name == "night" else 0.25)
            big = rng.random() < 0.12
            a = 0.5 + rng.random() * 0.5
            if self.name == "sunset":
                a *= 0.6
            if big:
                self.star(x, y, (6 + rng.random() * 6) * self.k, hexc("#fff6b3", a), rot=rng.random())
            else:
                self.circle(x, y, (1 + rng.random() * 2) * self.k)
                self.fill((1, 1, 1, a), False)
        if self.name == "night":  # a shooting star
            k = self.k
            g = cairo.LinearGradient(1250 * k, 120 * k, 1500 * k, 40 * k)
            g.add_color_stop_rgba(0, 1, 1, 1, 0)
            g.add_color_stop_rgba(1, 1, 1, 0.8, 0.9)
            self.cr.move_to(1250 * k, 120 * k)
            self.cr.line_to(1500 * k, 40 * k)
            self.cr.set_source(g)
            self.cr.set_line_width(4 * k)
            self.cr.stroke()
            self.star(1500 * k, 40 * k, 12 * k, hexc("#fff6b3"))

    def star(self, x, y, r, rgba, rot=0.0):
        cr = self.cr
        cr.save()
        cr.translate(x, y)
        cr.rotate(rot)
        for i in range(10):
            rr = r if i % 2 == 0 else r * 0.45
            a = i * math.pi / 5 - math.pi / 2
            (cr.move_to if i == 0 else cr.line_to)(math.cos(a) * rr, math.sin(a) * rr)
        cr.close_path()
        cr.set_source_rgba(*rgba)
        cr.fill()
        cr.restore()

    def rainbow(self):
        a = self.s["rainbow"]
        if not a:
            return
        cr, k = self.cr, self.k
        cx, cy, r0 = 0.47 * self.W, 0.78 * self.H, 520 * k
        bands = ["#ff5f6d", "#ff9f43", "#ffd93d", "#6bdc7b", "#4fc3ff", "#9b7bff"]
        bw = 26 * k
        for i, c in enumerate(bands):
            cr.new_path()
            cr.arc(cx, cy, r0 - i * bw, math.pi, 2 * math.pi)
            cr.set_source_rgba(*hexc(c, a))
            cr.set_line_width(bw + 1)
            cr.set_line_cap(cairo.LINE_CAP_BUTT)
            cr.stroke()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)

    def sun(self):
        cr, k = self.cr, self.k
        x, y = self.s["body_pos"][0] * self.W, self.s["body_pos"][1] * self.H
        r = 95 * k
        col = self.s["sun"]
        # glow
        g = cairo.RadialGradient(x, y, r * 0.8, x, y, r * 3.2)
        g.add_color_stop_rgba(0, *hexc(col, 0.55)[:3], 0.55)
        g.add_color_stop_rgba(1, *hexc(col)[:3], 0)
        cr.set_source(g)
        cr.paint()
        if self.s["body"] == "sun":
            for i in range(14):  # chunky rays
                a = i * 2 * math.pi / 14
                cr.move_to(x + math.cos(a - 0.12) * (r + 14 * k), y + math.sin(a - 0.12) * (r + 14 * k))
                cr.line_to(x + math.cos(a) * (r + 62 * k), y + math.sin(a) * (r + 62 * k))
                cr.line_to(x + math.cos(a + 0.12) * (r + 14 * k), y + math.sin(a + 0.12) * (r + 14 * k))
                cr.close_path()
                self.fill(col)
                self.outline(4.5)
        self.circle(x, y, r)
        self.fill(col)
        self.outline(6)
        self.circle(x - 30 * k, y - 34 * k, 20 * k)  # shine
        self.fill((1, 1, 1, 0.55), False)
        ink = self.s["ink"]
        if self.s["body"] == "moon":
            for cx_, cy_, cr_ in ((28, -30, 14), (40, 30, 10), (-40, 40, 8)):
                self.circle(x + cx_ * k, y + cy_ * k, cr_ * k)
                self.fill(hexc("#e8d98a"), False)
            cr.set_source_rgba(*ink)
            cr.set_line_width(5 * k)
            for sx in (-28, 28):  # sleepy eyes
                cr.new_path()
                cr.arc(x + sx * k, y - 4 * k, 13 * k, 0.25, math.pi - 0.25)
                cr.stroke()
            cr.new_path()
            cr.arc(x, y + 26 * k, 9 * k, 0, 2 * math.pi)
            cr.stroke()
            for i, (zx, zy, zs) in enumerate(((120, -90, 26), (160, -140, 36), (210, -200, 48))):
                cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(zs * k)
                cr.move_to(x + zx * k, y + zy * k)
                cr.text_path("z" if i < 2 else "Z")
                self.fill(hexc("#fff6b3", 0.9))
                cr.set_source_rgba(*ink)
                cr.set_line_width(2.5 * k)
                cr.stroke()
        else:
            happy = self.name != "sunset"
            cr.set_source_rgba(*ink)
            for sx in (-30, 30):
                if happy:
                    cr.new_path()
                    cr.arc(x + sx * k, y - 8 * k, 13 * k, math.pi + 0.3, 2 * math.pi - 0.3)
                    cr.set_line_width(6 * k)
                    cr.stroke()
                else:
                    self.circle(x + sx * k, y - 8 * k, 9 * k)
                    cr.fill()
            for sx in (-52, 52):
                self.circle(x + sx * k, y + 20 * k, 15 * k)
                self.fill(hexc("#ff5f8f", 0.45), False)
            cr.new_path()
            cr.arc(x, y + 14 * k, 26 * k, 0.15, math.pi - 0.15)
            cr.set_source_rgba(*ink)
            cr.set_line_width(6 * k)
            cr.stroke()

    def cloud(self, x, y, s):
        k, cr = self.k, self.cr
        blobs = [(-70, 10, 42), (-25, -18, 55), (35, -10, 50), (80, 14, 38), (5, 22, 46), (-50, 30, 30), (55, 32, 30)]
        for bx, by, br in blobs:
            self.circle(x + bx * s * k, y + by * s * k, br * s * k)
        cr.set_source_rgba(*self.s["ink"])
        cr.set_line_width(10 * k)
        cr.stroke()
        for bx, by, br in blobs:
            self.circle(x + bx * s * k, y + by * s * k, br * s * k)
        self.fill(self.s["cloud"], False)
        for bx, by, br in blobs[:3]:
            self.circle(x + (bx - 10) * s * k, y + (by - 12) * s * k, br * 0.35 * s * k)
        self.fill((1, 1, 1, 0.35 if self.name != "night" else 0.08), False)

    def mountains(self):
        cr, k = self.cr, self.k
        peaks = [(0.02, 0.50, 0.17), (0.20, 0.42, 0.16), (0.36, 0.47, 0.15), (0.55, 0.40, 0.18),
                 (0.74, 0.46, 0.16), (0.92, 0.41, 0.17)]
        for i, (px, py, half) in enumerate(peaks):
            col = self.s["mount"][i % 2]
            x, y, hw = px * self.W, py * self.H, half * self.W
            base = 0.72 * self.H
            cr.move_to(x - hw, base)
            cr.curve_to(x - hw * 0.5, base - (base - y) * 0.6, x - hw * 0.25, y, x, y)
            cr.curve_to(x + hw * 0.25, y, x + hw * 0.5, base - (base - y) * 0.6, x + hw, base)
            cr.close_path()
            self.fill(col)
            self.outline(5)
            # snow cap
            cr.move_to(x - hw * 0.22, y + (base - y) * 0.2)
            cr.curve_to(x - hw * 0.15, y + 4 * k, x - hw * 0.05, y, x, y)
            cr.curve_to(x + hw * 0.05, y, x + hw * 0.15, y + 4 * k, x + hw * 0.22, y + (base - y) * 0.2)
            for j in range(4):
                xx = x + hw * 0.22 - (j + 0.5) * hw * 0.11
                cr.line_to(xx, y + (base - y) * (0.26 if j % 2 == 0 else 0.18))
            cr.close_path()
            self.fill(self.s["snow"])
            self.outline(4)

    def hill(self, base, amp, freq, phase, col):
        cr = self.cr
        cr.move_to(-30, self.H + 30)
        x = -30
        while x <= self.W + 30:
            cr.line_to(x, self.hill_y(x, base, amp, freq, phase))
            x += 6
        cr.line_to(self.W + 30, self.H + 30)
        cr.close_path()
        g = cairo.LinearGradient(0, base * self.H - 60 * self.k, 0, self.H)
        c = hexc(col)
        g.add_color_stop_rgb(0, *(min(1, v * 1.12) for v in c[:3]))
        g.add_color_stop_rgb(1, *(v * 0.78 for v in c[:3]))
        cr.set_source(g)
        cr.fill_preserve()
        self.outline(6)

    def dots(self, base, amp, freq, phase, col, n, seed):
        rng = random.Random(seed)
        for _ in range(n):
            x = rng.random() * self.W
            top = self.hill_y(x, base, amp, freq, phase)
            y = top + 30 * self.k + rng.random() * (self.H - top)
            self.circle(x, y, (5 + rng.random() * 9) * self.k)
            self.fill(hexc(col, 0.25), False)

    def tree(self, x, y, size, col):
        cr, k = self.cr, self.k
        s = size * k
        cr.rectangle(x - 9 * s, y - 70 * s, 18 * s, 75 * s)
        self.fill("#a0673d")
        self.outline(4.5)
        self.circle(x, y - 105 * s, 52 * s)
        self.fill(col)
        self.outline(5.5)
        cr.new_path()
        cr.arc(x, y - 105 * s, 30 * s, 0.4, 2.0)  # swirl
        cr.set_source_rgba(1, 1, 1, 0.35)
        cr.set_line_width(7 * s)
        cr.stroke()
        self.circle(x - 20 * s, y - 128 * s, 11 * s)
        self.fill((1, 1, 1, 0.55), False)

    def mushroom_house(self, x, y, size):
        cr, k = self.cr, self.k
        s = size * k
        night = self.name in ("night", "sunset")
        # stem
        cr.move_to(x - 48 * s, y)
        cr.curve_to(x - 52 * s, y - 60 * s, x - 44 * s, y - 95 * s, x - 40 * s, y - 100 * s)
        cr.line_to(x + 40 * s, y - 100 * s)
        cr.curve_to(x + 44 * s, y - 95 * s, x + 52 * s, y - 60 * s, x + 48 * s, y)
        cr.close_path()
        self.fill("#fff3dc")
        self.outline(5)
        # door
        cr.move_to(x - 16 * s, y)
        cr.line_to(x - 16 * s, y - 36 * s)
        cr.arc(x, y - 36 * s, 16 * s, math.pi, 2 * math.pi)
        cr.line_to(x + 16 * s, y)
        cr.close_path()
        self.fill("#ff7eb6")
        self.outline(4)
        # window with light
        if night:
            g = cairo.RadialGradient(x + 28 * s, y - 70 * s, 0, x + 28 * s, y - 70 * s, 90 * s)
            g.add_color_stop_rgba(0, 1, 0.9, 0.4, 0.55)
            g.add_color_stop_rgba(1, 1, 0.9, 0.4, 0)
            cr.set_source(g)
            self.circle(x + 28 * s, y - 70 * s, 90 * s)
            cr.fill()
        self.circle(x + 28 * s, y - 68 * s, 12 * s)
        self.fill("#ffe066" if night else "#9fe3ff")
        self.outline(4)
        # cap
        cr.move_to(x - 105 * s, y - 92 * s)
        cr.curve_to(x - 100 * s, y - 210 * s, x + 100 * s, y - 210 * s, x + 105 * s, y - 92 * s)
        cr.curve_to(x + 40 * s, y - 80 * s, x - 40 * s, y - 80 * s, x - 105 * s, y - 92 * s)
        cr.close_path()
        self.fill("#ff4f6d")
        self.outline(6)
        for dx, dy, r in ((-55, -125, 16), (0, -160, 20), (55, -125, 15), (-20, -110, 9), (30, -100, 8)):
            self.circle(x + dx * s, y + dy * s, r * s)
            self.fill("#fff")
            self.outline(3)
        # chimney smoke puffs (day) / tiny flag
        for i in range(3):
            self.circle(x + (70 + i * 22) * s, y - (200 + i * 34) * s, (10 + i * 5) * s)
            self.fill(hexc("#ffffff", 0.55 if not night else 0.18), False)

    def buddy(self, x, y, size, col, flip=False):
        """A little jelly buddy (Ricky's friends)."""
        cr, k = self.cr, self.k
        s = size * k
        sleeping = self.name == "night"
        cr.save()
        cr.translate(x, y)
        if flip:
            cr.scale(-1, 1)
        # antenna
        cr.move_to(0, -62 * s)
        cr.curve_to(0, -80 * s, 10 * s, -86 * s, 14 * s, -96 * s)
        self.outline(4)
        self.circle(14 * s, -99 * s, 8 * s)
        self.fill("#ffd84d")
        self.outline(3.5)
        # body
        cr.move_to(-46 * s, -20 * s)
        cr.curve_to(-46 * s, -80 * s, 46 * s, -80 * s, 46 * s, -20 * s)
        cr.curve_to(46 * s, 6 * s, -46 * s, 6 * s, -46 * s, -20 * s)
        cr.close_path()
        c = hexc(col)
        g = cairo.LinearGradient(0, -70 * s, 0, 0)
        g.add_color_stop_rgb(0, *(min(1, v * 1.15) for v in c[:3]))
        g.add_color_stop_rgb(1, *(v * 0.85 for v in c[:3]))
        cr.set_source(g)
        cr.fill_preserve()
        self.outline(5)
        self.circle(-18 * s, -50 * s, 9 * s)
        self.fill((1, 1, 1, 0.6), False)
        ink = self.s["ink"]
        cr.set_source_rgba(*ink)
        if sleeping:
            cr.set_line_width(4 * s * 1.0)
            for ex in (-15, 15):
                cr.new_path()
                cr.arc(ex * s, -32 * s, 7 * s, 0.2, math.pi - 0.2)
                cr.stroke()
        else:
            for ex in (-15, 15):
                cr.save()
                cr.translate(ex * s, -32 * s)
                cr.scale(1, 1.25)
                self.circle(0, 0, 8 * s)
                cr.restore()
                self.fill("#ffffff")
                self.outline(3)
                self.circle(ex * s + 3 * s, -31 * s, 4.5 * s)
                self.fill(ink, False)
                self.circle(ex * s + 4.5 * s, -33.5 * s, 1.6 * s)
                self.fill("#ffffff", False)
        for ex in (-28, 28):
            self.circle(ex * s, -20 * s, 7 * s)
            self.fill(hexc("#ff5f8f", 0.45), False)
        cr.new_path()
        cr.arc(0, -22 * s, 7 * s, 0.3, math.pi - 0.3)
        cr.set_source_rgba(*ink)
        cr.set_line_width(4 * s)
        cr.stroke()
        cr.restore()

    def balloon(self, x, y, size):
        cr, k = self.cr, self.k
        s = size * k
        cr.move_to(x - 30 * s, y + 70 * s)
        cr.line_to(x - 16 * s, y + 110 * s)
        cr.move_to(x + 30 * s, y + 70 * s)
        cr.line_to(x + 16 * s, y + 110 * s)
        self.outline(3)
        cr.rectangle(x - 20 * s, y + 108 * s, 40 * s, 30 * s)
        self.fill("#c98a52")
        self.outline(4)
        self.circle(x, y, 75 * s)
        self.fill("#ffd84d")
        self.outline(5)
        for i, col in enumerate(("#ff5f8f", "#4fc3ff")):
            cr.save()
            cr.translate(x, y)
            cr.scale(0.28 + i * 0.32, 1)
            self.circle(0, 0, 75 * s)
            cr.restore()
            self.fill(col)
            self.outline(4)
        self.circle(x - 28 * s, y - 35 * s, 12 * s)
        self.fill((1, 1, 1, 0.5), False)

    def flowers(self, base, amp, freq, phase, n, seed):
        rng = random.Random(seed)
        cols = ["#ff6fa8", "#ffd84d", "#ffffff", "#b78bff", "#ff9f43"]
        for _ in range(n):
            x = rng.random() * self.W
            y = self.hill_y(x, base, amp, freq, phase) + (12 + rng.random() * 90) * self.k
            r = (6 + rng.random() * 5) * self.k
            col = rng.choice(cols)
            for i in range(5):
                a = i * 2 * math.pi / 5
                self.circle(x + math.cos(a) * r, y + math.sin(a) * r, r * 0.75)
            self.fill(col)
            self.outline(2.5)
            self.circle(x, y, r * 0.6)
            self.fill("#ffb31a")
            self.outline(2)

    def fireflies(self):
        rng = random.Random(11)
        for _ in range(45 if self.name == "night" else 15):
            x, y = rng.random() * self.W, self.H * (0.62 + rng.random() * 0.33)
            r = (14 + rng.random() * 16) * self.k
            g = cairo.RadialGradient(x, y, 0, x, y, r)
            g.add_color_stop_rgba(0, 1, 1, 0.6, 0.95)
            g.add_color_stop_rgba(0.25, 0.9, 1, 0.4, 0.5)
            g.add_color_stop_rgba(1, 0.8, 1, 0.3, 0)
            self.cr.set_source(g)
            self.circle(x, y, r)
            self.cr.fill()

    def dim(self):
        if self.s["dim"]:
            g = cairo.LinearGradient(0, 0.30 * self.H, 0, 0.62 * self.H)  # shade the land, not the sky
            g.add_color_stop_rgba(0, 0.05, 0.03, 0.25, 0)
            g.add_color_stop_rgba(1, 0.05, 0.03, 0.25, self.s["dim"])
            self.cr.set_source(g)
            self.cr.paint()

    # -------- compose
    def paint(self):
        if self.place != "meadow":
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import places
            places.paint(self, self.place)
            if self.theme.get("fx"):
                self.effects(self.theme["fx"])
            return self.surf
        k = self.k
        self.sky()
        self.stars()
        if self.theme.get("aurora") and self.name in ("night", "sunset"):
            self.aurora()
        self.rainbow()
        self.sun()
        for cx, cy, sc in ((0.10, 0.12, 1.0), (0.42, 0.09, 0.8), (0.62, 0.24, 1.15), (0.93, 0.36, 0.7), (0.30, 0.33, 0.6)):
            self.cloud(cx * self.W, cy * self.H, sc)
        if self.name != "night":
            self.balloon(0.36 * self.W, 0.22 * self.H, 0.75)
        self.mountains()

        h1 = (0.66, 40, 150, 0.3)
        h2 = (0.76, 34, 120, 2.0)
        h3 = (0.88, 28, 100, 4.2)
        self.hill(*h1, self.s["hills"][0])
        self.dots(*h1, "#ffffff", 30, 1)
        for x, sz, c in ((0.08, 0.9, 0), (0.15, 0.7, 1), (0.53, 0.75, 2), (0.70, 0.95, 3), (0.86, 0.7, 0)):
            self.tree(x * self.W, self.hill_y(x * self.W, *h1) + 8 * k, sz, self.s["trees"][c])
        self.hill(*h2, self.s["hills"][1])
        self.dots(*h2, "#ffffff", 30, 2)
        hx = 0.24 * self.W
        self.mushroom_house(hx, self.hill_y(hx, *h2) + 10 * k, 1.0)
        for x, sz, c in ((0.40, 1.1, 1), (0.95, 1.0, 2)):
            self.tree(x * self.W, self.hill_y(x * self.W, *h2) + 8 * k, sz, self.s["trees"][c])
        for x, sz, col, fl in ((0.46, 0.9, "#5bc8ff", False), (0.51, 0.7, "#ff7ac8", True), (0.78, 0.85, "#ffd84d", True)):
            self.buddy(x * self.W, self.hill_y(x * self.W, *h2) + 14 * k, sz, col, fl)
        self.hill(*h3, self.s["hills"][2])
        self.dots(*h3, "#ffffff", 25, 3)
        self.flowers(*h3, 70, 5)
        self.buddy(0.64 * self.W, self.hill_y(0.64 * self.W, *h3) + 16 * k, 1.1, "#a07bff")
        self.dim()
        if self.s["glow"]:
            self.fireflies()
        if self.theme.get("fx"):
            self.effects(self.theme["fx"])
        return self.surf

    def aurora(self):
        cr = self.cr
        for i, col in enumerate(("#5dffb0", "#5ad1ff", "#c77dff")):
            g = cairo.LinearGradient(0, 0.05 * self.H, 0, 0.45 * self.H)
            r, gg, b, _ = hexc(col)
            g.add_color_stop_rgba(0, r, gg, b, 0)
            g.add_color_stop_rgba(0.5, r, gg, b, 0.32)
            g.add_color_stop_rgba(1, r, gg, b, 0)
            cr.new_path()
            y0 = (0.12 + i * 0.07) * self.H
            cr.move_to(0, y0)
            for x in range(0, self.W + 40, 40):
                cr.line_to(x, y0 + math.sin(x / self.W * 6 + i * 1.7) * 60 * self.k)
            for x in range(self.W, -40, -40):
                cr.line_to(x, y0 + 140 * self.k + math.sin(x / self.W * 5 + i) * 50 * self.k)
            cr.close_path()
            cr.set_source(g)
            cr.fill()

    def effects(self, fx):
        rng = random.Random(77)
        cr, k = self.cr, self.k
        for _ in range(140 if fx in ("snow", "glitter") else 90):
            x, y = rng.random() * self.W, rng.random() * self.H
            r = (4 + rng.random() * 6) * k
            cr.save()
            cr.translate(x, y)
            cr.rotate(rng.random() * math.pi)
            if fx == "snow":
                self.circle(0, 0, r * 0.8)
                self.fill((1, 1, 1, 0.9), False)
            elif fx == "petals":
                cr.scale(1, 0.55)
                self.circle(0, 0, r * 1.2)
                self.fill(hexc(rng.choice(["#ffc1dc", "#ff9ac1", "#ffe3ef"]), 0.95))
                cr.set_line_width(2)
                cr.set_source_rgba(*self.s["ink"][:3], 0.6)
                cr.stroke()
            elif fx == "leaves":
                cr.move_to(-r * 1.4, 0)
                cr.curve_to(-r * 0.4, -r, r * 0.4, -r, r * 1.4, 0)
                cr.curve_to(r * 0.4, r, -r * 0.4, r, -r * 1.4, 0)
                self.fill(hexc(rng.choice(["#ff7a3d", "#ffb347", "#e0584f", "#ffd84d"]), 0.95))
                cr.set_line_width(2)
                cr.set_source_rgba(*self.s["ink"][:3], 0.7)
                cr.stroke()
            elif fx == "sprinkles":
                cr.rectangle(-r, -r * 0.3, r * 2, r * 0.6)
                self.fill(hexc(rng.choice(["#ff6fa8", "#7fe0ff", "#ffe066", "#b78bff", "#ffffff"]), 0.9), False)
            else:  # glitter
                self.star(0, 0, r * 0.9, (1, 1, 1, 0.75))
            cr.restore()


def apply_scene(place=None):
    """Paint the current place of Ricky's Journey (+ unlocked colour theme) and make it the timed wallpaper."""
    import json
    import re
    import subprocess
    home = os.path.expanduser("~/.wibblet")
    try:
        with open(os.path.join(home, "settings.json")) as f:
            st = json.load(f)
    except (OSError, ValueError):
        st = {}
    theme = st.get("scene", "classic")
    dark = st.get("dark", True)  # dark mode: the cosy night scene all day (easy on the eyes)
    if place is None:
        sys.path.insert(0, os.path.join(home, "app"))
        from wibblet import core
        place = core.current_place()
    d = os.path.join(home, "desktop")
    if theme == "classic" and place == "meadow":
        xml = os.path.join(d, "bloopland.xml")
    else:
        tag = theme if place == "meadow" else f"{place}-{theme}"
        out = os.path.join(d, "scenes", tag)
        os.makedirs(out, exist_ok=True)
        anchors = {}
        for name in SCENES:
            png = os.path.join(out, f"{name}.png")
            if not os.path.exists(png):
                pt = Painter(1920, 1080, name, theme, place)
                pt.paint().write_to_png(png)
                anchors.update(pt.anchors)
        if anchors:
            with open(os.path.join(out, "anchors.json"), "w") as f:
                json.dump(anchors, f)
        with open(os.path.join(d, "bloopland.xml")) as f:
            xml_text = f.read()
        for name in SCENES:
            xml_text = xml_text.replace(os.path.join(d, f"bloopland-{name}.png"), os.path.join(out, f"{name}.png"))
        xml = os.path.join(d, f"bloopland-{tag}.xml")
        with open(xml, "w") as f:
            f.write(xml_text)
    if dark:
        with open(xml) as f:
            xml_text = f.read()
        # find this scene's night picture, then use it for every time of day
        paths = set(re.findall(r"<(?:file|from|to)>([^<]*)</(?:file|from|to)>", xml_text))
        night = next((p for p in paths if p.endswith("night.png")), None)
        if night:
            for path in paths:
                xml_text = xml_text.replace(path, night)
            xml = xml[:-4] + "-dark.xml"
            with open(xml, "w") as f:
                f.write(xml_text)
    snap = os.path.join(os.path.expanduser("~/.wibblet/app"), "bin", "snapshot.py")
    if os.path.exists(snap):  # remember the wallpaper before Wibblet (first time only)
        subprocess.run([sys.executable, snap, "save"], capture_output=True)
    for key in ("picture-uri", "picture-uri-dark"):
        subprocess.run(["gsettings", "set", "org.gnome.desktop.background", key, "file://" + xml])
    with open(os.path.join(home, "place.json"), "w") as f:
        json.dump({"place": place, "theme": theme}, f)
    print("wallpaper:", place, theme)


def main():
    place = sys.argv[sys.argv.index("--place") + 1] if "--place" in sys.argv else None
    if "--apply" in sys.argv:
        return apply_scene(place)
    if "--preview" in sys.argv:  # wallpaper.py --preview THEME OUT.png [time] [--place P]
        i = sys.argv.index("--preview")
        tod = sys.argv[i + 3] if len(sys.argv) > i + 3 and not sys.argv[i + 3].startswith("--") else "day"
        Painter(1920, 1080, tod, sys.argv[i + 1], place or "meadow").paint().write_to_png(sys.argv[i + 2])
        return
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    w = int(sys.argv[2]) if len(sys.argv) > 2 else 1920
    h = int(sys.argv[3]) if len(sys.argv) > 3 else 1080
    os.makedirs(out, exist_ok=True)
    for name in SCENES:
        Painter(w, h, name).paint().write_to_png(os.path.join(out, f"bloopland-{name}.png"))
        print("painted", name)


if __name__ == "__main__":
    main()
