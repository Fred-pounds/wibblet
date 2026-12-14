"""The places on Ricky's Journey, painted on top of wallpaper.Painter.

Each painter draws the whole picture for one place at one time of day and fills
p.anchors with spots the living desktop layer uses (smoke, lamps), in 0..1 fractions.
Lanes where people, cars and animals move are fixed per place (see LANES; world.py has
the same numbers).
"""
import math
import random

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")

# where things walk / drive / sail, as fractions of the screen height (feet / wheels / hull line)
LANES = {
    "village": {"walk": [0.905], "animal": [0.93, 0.955]},
    "forest": {"walk": [0.905], "animal": [0.93]},
    "city": {"walk": [0.832], "car": [0.875, 0.935]},
    "harbour": {"walk": [0.885], "animal": [0.945], "boat": [0.625, 0.72]},
    "mountains": {"walk": [0.915], "animal": [0.94]},
    "space": {"walk": [0.905], "animal": [0.945]},
}


def hexc(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def shade(col, k):
    r, g, b, a = hexc(col) if isinstance(col, str) else col
    return (min(1, r * k), min(1, g * k), min(1, b * k), a)


class Kit:
    """Small drawing helpers shared by the places."""

    def __init__(self, p):
        self.p, self.cr, self.k = p, p.cr, p.k
        self.W, self.H = p.W, p.H
        self.night = p.name == "night"
        self.dusk = p.name in ("night", "sunset")
        # how bright the land is at this time of day
        self.lum = {"morning": 1.0, "day": 1.0, "sunset": 0.85, "night": 0.6}[p.name]

    def col(self, c, extra=1.0):
        return shade(c, self.lum * extra)

    def fillc(self, c, extra=1.0, preserve=True):
        self.cr.set_source_rgba(*self.col(c, extra))
        (self.cr.fill_preserve if preserve else self.cr.fill)()

    def line(self, w=5):
        self.p.outline(w)

    def rect(self, x, y, w, h, c, lw=4.5, r=0):
        cr = self.cr
        if r:
            r = min(r, w / 2, h / 2)
            cr.new_sub_path()
            cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
            cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
            cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
            cr.close_path()
        else:
            cr.rectangle(x, y, w, h)
        self.fillc(c)
        if lw:
            self.line(lw)
        else:
            cr.new_path()

    def band(self, y0, y1, c, wob=0.0, freq=160, phase=0.0, lw=5):
        """A filled band from a wobbly top edge at y0 down to y1 (fractions)."""
        cr, W, H, k = self.cr, self.W, self.H, self.k
        cr.move_to(-20, y1 * H)
        x = -20
        while x <= W + 20:
            cr.line_to(x, y0 * H + wob * k * math.sin(x / (freq * k) + phase))
            x += 8
        cr.line_to(W + 20, y1 * H)
        cr.close_path()
        g = cairo.LinearGradient(0, y0 * H, 0, y1 * H)
        a, b = self.col(c, 1.08), self.col(c, 0.85)
        g.add_color_stop_rgba(0, *a)
        g.add_color_stop_rgba(1, *b)
        cr.set_source(g)
        cr.fill_preserve()
        self.line(lw)

    def glow(self, x, y, r, rgb=(1, 0.85, 0.4), a=0.55):
        g = cairo.RadialGradient(x, y, 0, x, y, r)
        g.add_color_stop_rgba(0, *rgb, a)
        g.add_color_stop_rgba(1, *rgb, 0)
        self.cr.set_source(g)
        self.cr.arc(x, y, r, 0, 2 * math.pi)
        self.cr.fill()

    # ---- shared props
    def palm(self, x, y, s, lean=1):
        cr, k = self.cr, self.k * s
        pts = []
        for i in range(7):
            t = i / 6
            pts.append((x + lean * 40 * k * t * t, y - 190 * k * t))
        for i in range(len(pts) - 1):  # trunk segments
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            w = (16 - i * 1.3) * k
            cr.move_to(x0 - w, y0)
            cr.line_to(x1 - w * 0.9, y1)
            cr.line_to(x1 + w * 0.9, y1)
            cr.line_to(x0 + w, y0)
            cr.close_path()
            self.fillc("#b07a45")
            self.line(3.5)
        tx, ty = pts[-1]
        for ang in (-2.6, -2.0, -1.3, -0.5, 0.15, 0.7):
            ex, ey = tx + math.cos(ang) * 110 * k, ty + math.sin(ang) * 60 * k + 40 * k
            cr.move_to(tx, ty)
            cr.curve_to(tx + math.cos(ang) * 50 * k, ty - 40 * k, ex, ey - 30 * k, ex, ey)
            cr.curve_to(ex - math.cos(ang) * 30 * k, ey - 2 * k, tx + math.cos(ang) * 40 * k, ty + 2 * k, tx, ty)
            self.fillc("#3fbd57")
            self.line(3.5)
        for dx in (-10, 8):
            self.p.circle(tx + dx * k, ty + 10 * k, 9 * k)
            self.fillc("#7a4a24")
            self.line(3)

    def pine(self, x, y, s, col="#2f9e6a", snow=False):
        cr, k = self.cr, self.k * s
        cr.rectangle(x - 8 * k, y - 26 * k, 16 * k, 28 * k)
        self.fillc("#8a5a33")
        self.line(3.5)
        for i, (w, h) in enumerate(((62, 60), (50, 54), (36, 48))):
            by = y - 20 * k - i * 38 * k
            cr.move_to(x - w * k, by)
            cr.line_to(x, by - h * k * 1.25)
            cr.line_to(x + w * k, by)
            cr.close_path()
            self.fillc(col, 1 + i * 0.05)
            self.line(4)
            if snow:
                cr.move_to(x - w * 0.42 * k, by - h * k * 0.72)
                cr.line_to(x, by - h * k * 1.25)
                cr.line_to(x + w * 0.42 * k, by - h * k * 0.72)
                cr.curve_to(x + 10 * k, by - h * k * 0.6, x - 10 * k, by - h * k * 0.8, x - w * 0.42 * k, by - h * k * 0.72)
                self.fillc("#ffffff")
                self.line(3)

    def window(self, x, y, w, h, lit, frame="#ffffff"):
        if lit:
            self.glow(x + w / 2, y + h / 2, max(w, h) * 1.4, a=0.35)
        self.rect(x, y, w, h, "#ffe27a" if lit else "#8fd3ff", lw=3, r=3 * self.k)
        if not lit:  # glass shine
            self.cr.move_to(x + w * 0.25, y + h * 0.8)
            self.cr.line_to(x + w * 0.65, y + h * 0.2)
            self.cr.set_source_rgba(1, 1, 1, 0.55)
            self.cr.set_line_width(2.5 * self.k)
            self.cr.stroke()


# ---------------------------------------------------------------- common sky
def sky(p, clouds=True, rainbow=False, balloon=False):
    p.sky()
    p.stars()
    if rainbow:
        p.rainbow()
    p.sun()
    if clouds:
        for cx, cy, sc in ((0.10, 0.10, 0.9), (0.44, 0.08, 0.75), (0.66, 0.22, 1.0), (0.93, 0.33, 0.65)):
            p.cloud(cx * p.W, cy * p.H, sc)
    if balloon and p.name != "night":
        p.balloon(0.34 * p.W, 0.2 * p.H, 0.7)


# ---------------------------------------------------------------- 🛖 village
def hut(K, x, y, s, wall="#d98c4f", lit=False):
    cr, k = K.cr, K.k * s
    w, h = 78 * k, 70 * k
    cr.move_to(x - w, y - h)
    cr.line_to(x - w, y - 6 * k)
    cr.curve_to(x - w, y + 4 * k, x + w, y + 4 * k, x + w, y - 6 * k)
    cr.line_to(x + w, y - h)
    cr.close_path()
    K.fillc(wall)
    K.line(4.5)
    # painted zigzag band
    cr.move_to(x - w, y - h * 0.55)
    for i in range(13):
        cr.line_to(x - w + (i + 0.5) * w * 2 / 13, y - h * (0.42 if i % 2 == 0 else 0.62))
    cr.line_to(x + w, y - h * 0.55)
    cr.set_source_rgba(*K.col("#fff1d6"))
    cr.set_line_width(5 * k)
    cr.stroke()
    # door
    cr.move_to(x - 20 * k, y)
    cr.line_to(x - 20 * k, y - 38 * k)
    cr.curve_to(x - 20 * k, y - 60 * k, x + 20 * k, y - 60 * k, x + 20 * k, y - 38 * k)
    cr.line_to(x + 20 * k, y)
    cr.close_path()
    K.fillc("#ffcf66" if lit else "#6b3a22", 1.25 if lit else 1)
    K.line(4)
    if lit:
        K.glow(x, y - 30 * k, 60 * k, a=0.45)
    # thatched cone roof
    cr.move_to(x - w - 26 * k, y - h + 8 * k)
    cr.curve_to(x - w * 0.5, y - h - 60 * k, x - 12 * k, y - h - 92 * k, x, y - h - 100 * k)
    cr.curve_to(x + 12 * k, y - h - 92 * k, x + w * 0.5, y - h - 60 * k, x + w + 26 * k, y - h + 8 * k)
    cr.curve_to(x + w * 0.4, y - h + 22 * k, x - w * 0.4, y - h + 22 * k, x - w - 26 * k, y - h + 8 * k)
    K.fillc("#f0c35c")
    K.line(4.5)
    for i in range(-3, 4):  # straw lines
        cr.move_to(x + i * 4 * k, y - h - 94 * k)
        cr.line_to(x + i * 30 * k, y - h + 12 * k)
    cr.set_source_rgba(*K.col("#c9932f"))
    cr.set_line_width(3 * k)
    cr.stroke()
    cr.move_to(x, y - h - 100 * k)
    cr.line_to(x, y - h - 122 * k)
    K.line(4)


def baobab(K, x, y, s):
    cr, k = K.cr, K.k * s
    cr.move_to(x - 46 * k, y)
    cr.curve_to(x - 40 * k, y - 80 * k, x - 50 * k, y - 140 * k, x - 30 * k, y - 170 * k)
    for bx, by in ((-70, -230), (-20, -205), (25, -240), (70, -215)):
        cr.line_to(x + bx * k, y + by * k)
        cr.line_to(x + bx * k * 0.6 + 8 * k, y - 175 * k)
    cr.line_to(x + 34 * k, y - 170 * k)
    cr.curve_to(x + 50 * k, y - 140 * k, x + 42 * k, y - 80 * k, x + 48 * k, y)
    cr.close_path()
    K.fillc("#a87454")
    K.line(5)
    for bx, by, r in ((-70, -238, 42), (-20, -215, 46), (25, -250, 48), (70, -225, 40)):
        K.p.circle(x + bx * k, y + by * k, r * k)
        K.fillc("#5fc06a")
        K.line(4.5)


def cooking_fire(K, x, y, s):
    cr, k = K.cr, K.k * s
    for dx in (-26, 0, 26):
        K.p.circle(x + dx * k, y - 6 * k, 11 * k)
        K.fillc("#9a8fa8")
        K.line(3)
    cr.move_to(x - 34 * k, y - 22 * k)
    cr.curve_to(x - 38 * k, y - 70 * k, x + 38 * k, y - 70 * k, x + 34 * k, y - 22 * k)
    cr.close_path()
    K.fillc("#3d3550")
    K.line(4)
    for i, c in enumerate(("#ff6a3d", "#ffb13d", "#ffe066")):
        cr.move_to(x - (18 - i * 5) * k, y - 12 * k)
        cr.curve_to(x - 10 * k, y - (34 - i * 4) * k, x - 2 * k, y - (30 - i * 6) * k, x, y - (40 - i * 8) * k)
        cr.curve_to(x + 4 * k, y - (28 - i * 6) * k, x + 12 * k, y - (30 - i * 4) * k, x + (18 - i * 5) * k, y - 12 * k)
        cr.close_path()
        K.fillc(c, 1.2)
        cr.new_path()
    if K.dusk:
        K.glow(x, y - 20 * k, 110 * k, (1, 0.6, 0.25), 0.45)


def kente_line(K, x0, x1, y):
    cr, k = K.cr, K.k
    cr.move_to(x0, y)
    cr.curve_to(x0 + (x1 - x0) * 0.3, y + 26 * k, x0 + (x1 - x0) * 0.7, y + 26 * k, x1, y)
    cr.set_source_rgba(*K.ink(), 1) if hasattr(K, "ink") else cr.set_source_rgba(0.16, 0.12, 0.26, 1)
    cr.set_line_width(3 * k)
    cr.stroke()
    cols = ["#ffcf33", "#2fae5e", "#e8443a", "#3a6fd8"]
    n = 4
    for i in range(n):
        t = (i + 0.7) / (n + 0.4)
        cx = x0 + (x1 - x0) * t
        cy = y + 26 * k * 0.75 * (1 - (2 * t - 1) ** 2) + 4 * k
        cr.rectangle(cx - 20 * k, cy, 40 * k, 52 * k)
        K.fillc(cols[i % 4])
        K.line(3)
        for j in range(3):  # kente-style stripes
            cr.rectangle(cx - 20 * k, cy + (10 + j * 14) * k, 40 * k, 5 * k)
            K.fillc(cols[(i + j + 1) % 4], 1, False)


def village(p):
    K = Kit(p)
    sky(p, rainbow=True, balloon=True)
    H, W, k = p.H, p.W, p.k
    far = ("#b9a6ff", "#a48cf0") if not K.dusk else ("#7a5bb8", "#5d4497")
    K.band(0.6, 1.0, far[0], wob=26, freq=170, phase=0.4)
    for x in (0.06, 0.16, 0.62, 0.9):  # distant palms
        K.palm(x * W, (0.6 + 0.02 * math.sin(x * 9)) * H + 18 * k, 0.55, lean=1 if x < 0.5 else -1)
    K.band(0.7, 1.0, "#8fd36e", wob=22, freq=140, phase=2.0)
    baobab(K, 0.52 * W, 0.715 * H, 0.75)
    hut(K, 0.08 * W, 0.735 * H, 0.75, "#d4844a", lit=K.dusk)
    hut(K, 0.30 * W, 0.725 * H, 0.65, "#e0a160", lit=K.night)
    hut(K, 0.73 * W, 0.725 * H, 0.7, "#c97a45", lit=K.dusk)
    # kente cloth drying on a line between two poles
    for x in (0.39, 0.47):
        p.cr.rectangle(x * W - 4 * k, 0.665 * H, 8 * k, 0.07 * H)
        K.fillc("#8a5a33")
        K.line(3)
    kente_line(K, 0.39 * W, 0.47 * W, 0.668 * H)
    K.band(0.8, 1.0, "#6fcf63", wob=16, freq=120, phase=4.0)
    hut(K, 0.16 * W, 0.835 * H, 1.0, "#d98c4f", lit=K.dusk)
    hut(K, 0.86 * W, 0.83 * H, 0.95, "#e39a58", lit=K.dusk)
    cooking_fire(K, 0.33 * W, 0.84 * H, 0.95)
    p.anchors["smoke"] = [(0.33, 0.795)]
    # well
    x, y = 0.62 * W, 0.84 * H
    K.rect(x - 40 * k, y - 50 * k, 80 * k, 50 * k, "#b7aec8", r=8 * k)
    for dx in (-34, 34):
        p.cr.rectangle(x + dx * k - 4 * k, y - 110 * k, 8 * k, 62 * k)
        K.fillc("#8a5a33")
        K.line(3)
    p.cr.move_to(x - 52 * k, y - 104 * k)
    p.cr.line_to(x, y - 140 * k)
    p.cr.line_to(x + 52 * k, y - 104 * k)
    p.cr.close_path()
    K.fillc("#e8443a")
    K.line(4)
    K.palm(0.97 * W, 0.86 * H, 0.95, lean=-1)
    K.palm(0.5 * W, 0.85 * H, 0.8, lean=1)
    # the red-earth road everyone walks along
    K.band(0.87, 1.0, "#e2995a", wob=3, freq=300, phase=1)
    rng = random.Random(3)
    for _ in range(70):
        p.circle(rng.random() * W, (0.88 + rng.random() * 0.05) * H, (2 + rng.random() * 4) * k)
        K.fillc("#b86f3a", 1, False)
    K.band(0.945, 1.0, "#5fbf5a", wob=5, freq=90, phase=0)
    p.flowers(0.95, 5, 90, 0, 40, 11)


# ---------------------------------------------------------------- 🌲 forest
def toadstool(K, x, y, s, cap="#ff5c6c"):
    cr, k = K.cr, K.k * s
    K.rect(x - 9 * k, y - 34 * k, 18 * k, 34 * k, "#fff3df", lw=3.5, r=6 * k)
    cr.move_to(x - 34 * k, y - 30 * k)
    cr.curve_to(x - 34 * k, y - 70 * k, x + 34 * k, y - 70 * k, x + 34 * k, y - 30 * k)
    cr.close_path()
    K.fillc(cap)
    K.line(4)
    for dx, dy, r in ((-14, -48, 6), (10, -54, 5), (20, -38, 4)):
        K.p.circle(x + dx * k, y + dy * k, r * k)
        K.fillc("#ffffff", 1, False)


def treehouse(K, x, y, s, lit):
    cr, k = K.cr, K.k * s
    cr.move_to(x - 40 * k, y)
    cr.curve_to(x - 30 * k, y - 120 * k, x - 36 * k, y - 220 * k, x - 24 * k, y - 300 * k)
    cr.line_to(x + 24 * k, y - 300 * k)
    cr.curve_to(x + 36 * k, y - 220 * k, x + 30 * k, y - 120 * k, x + 44 * k, y)
    cr.close_path()
    K.fillc("#9a6a43")
    K.line(5)
    for dx, dy, r in ((-90, -330, 80), (0, -380, 95), (95, -330, 80), (-40, -300, 70), (50, -295, 70)):
        K.p.circle(x + dx * k, y + dy * k, r * k)
        K.fillc("#46b86a")
        K.line(5)
    K.rect(x - 60 * k, y - 250 * k, 120 * k, 80 * k, "#e8a868", r=6 * k)
    cr.move_to(x - 76 * k, y - 248 * k)
    cr.line_to(x, y - 300 * k)
    cr.line_to(x + 76 * k, y - 248 * k)
    cr.close_path()
    K.fillc("#e8443a")
    K.line(4.5)
    K.window(x - 40 * k, y - 232 * k, 30 * k, 26 * k, lit)
    K.rect(x + 12 * k, y - 230 * k, 28 * k, 60 * k, "#6b3a22", lw=3.5, r=4 * k)
    for i in range(6):  # rope ladder
        yy = y - (165 - i * 26) * k
        cr.move_to(x + 14 * k, yy)
        cr.line_to(x + 38 * k, yy)
    cr.move_to(x + 14 * k, y - 170 * k)
    cr.line_to(x + 14 * k, y - 20 * k)
    cr.move_to(x + 38 * k, y - 170 * k)
    cr.line_to(x + 38 * k, y - 20 * k)
    K.line(3)


def forest(p):
    K = Kit(p)
    sky(p, rainbow=False)
    W, H, k = p.W, p.H, p.k
    K.band(0.5, 1.0, "#4f9e7a", wob=20, freq=110, phase=1.2)
    rng = random.Random(5)
    for i in range(26):  # far pines
        x = (i + rng.random() * 0.6) / 26 * W
        K.pine(x, (0.53 + rng.random() * 0.03) * H, 0.75 + rng.random() * 0.3, "#2f7f62")
    K.band(0.66, 1.0, "#5cbf6a", wob=24, freq=130, phase=3.0)
    cols = ["#3fae64", "#2f9e6a", "#58c070", "#ff8fb8"]
    for i in range(16):
        x = (i + rng.random() * 0.7) / 16 * W
        y = (0.69 + rng.random() * 0.03) * H
        if rng.random() < 0.5:
            K.pine(x, y, 0.95 + rng.random() * 0.4, cols[i % 3])
        else:
            p.tree(x, y, 0.8 + rng.random() * 0.3, "#%02x%02x%02x" % tuple(int(v * 255) for v in K.col(cols[i % 4])[:3]))
    treehouse(K, 0.8 * W, 0.86 * H, 1.0, K.dusk)
    K.band(0.8, 1.0, "#49b062", wob=12, freq=100, phase=0.6)
    for x, s, c in ((0.08, 1.0, "#ff5c6c"), (0.12, 0.7, "#ffb13d"), (0.41, 0.85, "#a06bff"), (0.6, 1.0, "#ff5c6c"),
                    (0.63, 0.6, "#3ec5ff"), (0.95, 0.8, "#ffb13d")):
        toadstool(K, x * W, 0.85 * H, s, c)
    # a stream with a log bridge
    cr = p.cr
    cr.move_to(0.25 * W, 0.80 * H)
    cr.curve_to(0.22 * W, 0.86 * H, 0.31 * W, 0.92 * H, 0.27 * W, 1.0 * H)
    cr.line_to(0.35 * W, 1.0 * H)
    cr.curve_to(0.39 * W, 0.92 * H, 0.30 * W, 0.86 * H, 0.31 * W, 0.80 * H)
    cr.close_path()
    K.fillc("#5bc8ff")
    K.line(4.5)
    K.band(0.875, 1.0, "#c99a63", wob=3, freq=260, phase=2)
    K.rect(0.245 * W, 0.868 * H, 0.12 * W, 0.022 * H, "#9a6a43", r=10 * k)
    K.band(0.94, 1.0, "#3fa35a", wob=5, freq=80, phase=1)
    p.flowers(0.945, 5, 80, 1, 30, 21)
    p.anchors["fireflies"] = True


# ---------------------------------------------------------------- 🏙️ city
def city(p):
    K = Kit(p)
    sky(p, clouds=True)
    W, H, k = p.W, p.H, p.k
    cr = p.cr
    rng = random.Random(8)
    # far skyline
    x = -20
    while x < W:
        w = (60 + rng.random() * 90) * k
        h = (0.18 + rng.random() * 0.22) * H
        K.rect(x, 0.62 * H - h, w, h + 0.2 * H, "#b4a3f2" if not K.dusk else "#4b3c8f", lw=3)
        for wy in range(int(h / (26 * k))):
            for wx in range(int(w / (22 * k))):
                if rng.random() < (0.5 if K.dusk else 0.25):
                    cr.rectangle(x + (8 + wx * 22) * k, 0.62 * H - h + (12 + wy * 26) * k, 9 * k, 12 * k)
                    cr.set_source_rgba(*((1, 0.9, 0.5, 0.8) if K.dusk else (1, 1, 1, 0.5)))
                    cr.fill()
        x += w + 6 * k
    # front buildings
    palette = ["#ff8fb8", "#7fd6ff", "#ffd166", "#b39dff", "#7ee0a8", "#ff9f68"]
    x = -30
    i = 0
    while x < W:
        w = (150 + rng.random() * 110) * k
        h = (0.24 + rng.random() * 0.2) * H
        top = 0.8 * H - h
        K.rect(x, top, w, h, palette[i % 6], lw=5)
        cols, rows = int((w - 24 * k) / (34 * k)), int((h - 50 * k) / (44 * k))
        for r in range(rows):
            for c in range(cols):
                lit = K.dusk and rng.random() < 0.65
                K.window(x + 16 * k + c * 34 * k, top + 20 * k + r * 44 * k, 22 * k, 28 * k, lit)
        roof = rng.random()
        if roof < 0.35:  # water tank
            K.rect(x + w * 0.6, top - 46 * k, 40 * k, 40 * k, "#c99a63", lw=3.5, r=8 * k)
        elif roof < 0.6:  # antenna
            cr.move_to(x + w * 0.3, top)
            cr.line_to(x + w * 0.3, top - 70 * k)
            K.line(4)
            p.circle(x + w * 0.3, top - 72 * k, 6 * k)
            K.fillc("#ff5c6c", 1.3)
            K.line(3)
        i += 1
        x += w + 18 * k
    # the billboard with the story clue
    bx, by = 0.43 * W, 0.2 * H
    K.rect(bx, by, 0.2 * W, 0.11 * H, "#2b2340", lw=5, r=10 * k)
    K.rect(bx + 10 * k, by + 10 * k, 0.2 * W - 20 * k, 0.11 * H - 20 * k, "#ffe066", lw=3, r=8 * k)
    p.cr.move_to(bx + 0.06 * W, by + 0.11 * H)
    p.cr.line_to(bx + 0.06 * W, 0.42 * H)
    p.cr.move_to(bx + 0.14 * W, by + 0.11 * H)
    p.cr.line_to(bx + 0.14 * W, 0.42 * H)
    K.line(6)
    from gi.repository import Pango, PangoCairo
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(Pango.FontDescription(f"Sans Heavy {int(15 * k)}"))
    lay.set_alignment(Pango.Alignment.CENTER)
    lay.set_width(int(0.18 * W * Pango.SCALE))
    lay.set_text("⭐ THE STAR SEED SAILS FROM SUNNY HARBOUR ⛵", -1)
    cr.move_to(bx + 0.01 * W, by + 0.018 * H)
    cr.set_source_rgba(0.16, 0.12, 0.26, 1)
    PangoCairo.show_layout(cr, lay)
    if K.dusk:
        K.glow(bx + 0.1 * W, by + 0.055 * H, 0.16 * W, (1, 0.95, 0.5), 0.3)
    # sidewalk, road, sidewalk
    K.band(0.8, 1.0, "#d9d2e6", wob=0, lw=5)
    for i in range(14):  # street lamps + little trees
        x = (i + 0.5) / 14 * W
        if i % 2:
            cr.move_to(x, 0.835 * H)
            cr.line_to(x, 0.74 * H)
            cr.curve_to(x, 0.725 * H, x + 26 * k, 0.725 * H, x + 26 * k, 0.74 * H)
            K.line(5)
            p.circle(x + 26 * k, 0.745 * H, 9 * k)
            K.fillc("#fff3a8", 1.2)
            K.line(3)
            if K.dusk:
                K.glow(x + 26 * k, 0.75 * H, 90 * k, (1, 0.9, 0.55), 0.5)
        else:
            K.rect(x - 18 * k, 0.81 * H, 36 * k, 22 * k, "#c99a63", lw=3.5, r=4 * k)
            p.circle(x, 0.79 * H, 26 * k)
            K.fillc("#5fc06a")
            K.line(4)
    K.band(0.845, 1.0, "#4a4560", wob=0, lw=5)
    for i in range(30):  # lane dashes
        cr.rectangle(i * W / 30 + 10 * k, 0.903 * H, W / 60, 5 * k)
        K.fillc("#ffffff", 1, False)
    for i in range(7):  # crosswalk
        cr.rectangle(0.47 * W + i * 26 * k, 0.852 * H, 14 * k, 0.1 * H)
        K.fillc("#ffffff", 0.95, False)
    K.band(0.962, 1.0, "#d9d2e6", wob=0, lw=5)
    p.anchors["night_lights"] = K.dusk


# ---------------------------------------------------------------- ⛵ harbour
def lighthouse(K, x, y, s):
    cr, k = K.cr, K.k * s
    for i in range(5):
        y0 = y - i * 50 * k
        w0, w1 = (38 - i * 4) * k, (34 - i * 4) * k
        cr.move_to(x - w0, y0)
        cr.line_to(x - w1, y0 - 50 * k)
        cr.line_to(x + w1, y0 - 50 * k)
        cr.line_to(x + w0, y0)
        cr.close_path()
        K.fillc("#ff5c6c" if i % 2 == 0 else "#ffffff")
        K.line(4)
    top = y - 250 * k
    K.rect(x - 22 * k, top - 40 * k, 44 * k, 40 * k, "#ffe066", lw=4, r=4 * k)
    cr.move_to(x - 30 * k, top - 40 * k)
    cr.line_to(x, top - 70 * k)
    cr.line_to(x + 30 * k, top - 40 * k)
    cr.close_path()
    K.fillc("#3a6fd8")
    K.line(4)
    if K.dusk:  # light beam
        cr.move_to(x, top - 20 * k)
        cr.line_to(x - 520 * k, top - 120 * k)
        cr.line_to(x - 520 * k, top + 60 * k)
        cr.close_path()
        g = cairo.LinearGradient(x, 0, x - 520 * k, 0)
        g.add_color_stop_rgba(0, 1, 0.95, 0.6, 0.55)
        g.add_color_stop_rgba(1, 1, 0.95, 0.6, 0)
        cr.set_source(g)
        cr.fill()
        K.glow(x, top - 20 * k, 90 * k, (1, 0.95, 0.6), 0.6)


def umbrella(K, x, y, s, c1, c2):
    cr, k = K.cr, K.k * s
    cr.move_to(x, y)
    cr.line_to(x - 8 * k, y - 110 * k)
    K.line(5)
    cx, cy = x - 8 * k, y - 110 * k
    for i in range(6):
        a0, a1 = math.pi + i * math.pi / 6, math.pi + (i + 1) * math.pi / 6
        cr.move_to(cx, cy)
        cr.arc(cx, cy + 10 * k, 80 * k, a0, a1)
        cr.close_path()
        K.fillc(c1 if i % 2 else c2)
        K.line(3.5)


def harbour(p):
    K = Kit(p)
    sky(p, rainbow=False)
    W, H, k = p.W, p.H, p.k
    cr = p.cr
    # far island
    cr.move_to(0.05 * W, 0.53 * H)
    cr.curve_to(0.12 * W, 0.45 * H, 0.26 * W, 0.45 * H, 0.33 * W, 0.53 * H)
    cr.close_path()
    K.fillc("#8fcf8a")
    K.line(4)
    K.palm(0.18 * W, 0.49 * H, 0.45, 1)
    # the sea
    sea0, sea1 = ("#4fc3ff", "#1f86d8") if not K.dusk else (("#6a5bc4", "#2a2a7a") if p.name == "sunset" else ("#26246a", "#141245"))
    cr.rectangle(-10, 0.52 * H, W + 20, 0.35 * H)
    g = cairo.LinearGradient(0, 0.52 * H, 0, 0.87 * H)
    g.add_color_stop_rgba(0, *hexc(sea0))
    g.add_color_stop_rgba(1, *hexc(sea1))
    cr.set_source(g)
    cr.fill_preserve()
    K.line(5)
    rng = random.Random(4)
    for _ in range(60):  # little wave smiles
        x, y = rng.random() * W, (0.55 + rng.random() * 0.28) * H
        cr.arc(x, y, (10 + rng.random() * 12) * k, 0.2, math.pi - 0.2)
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.set_line_width(3 * k)
        cr.stroke()
    if p.name in ("night", "sunset"):  # moon/sun reflection
        bx = p.s["body_pos"][0] * W
        for i in range(10):
            cr.rectangle(bx - (60 - i * 4) * k, (0.56 + i * 0.025) * H, (120 - i * 8) * k, 5 * k)
            cr.set_source_rgba(1, 0.95, 0.7, 0.5)
            cr.fill()
    # lighthouse on its rock
    cr.move_to(0.8 * W, 0.8 * H)
    cr.curve_to(0.82 * W, 0.68 * H, 0.96 * W, 0.66 * H, 1.01 * W, 0.72 * H)
    cr.line_to(1.01 * W, 0.8 * H)
    cr.close_path()
    K.fillc("#9a8fa8")
    K.line(5)
    lighthouse(K, 0.9 * W, 0.7 * H, 1.0)
    # pier
    K.rect(-10, 0.74 * H, 0.3 * W, 22 * k, "#b07a45", r=4 * k)
    for i in range(7):
        K.rect(i * 0.045 * W, 0.74 * H, 14 * k, 0.1 * H, "#8a5a33", lw=3.5)
    # beach
    cr.move_to(-20, 1.02 * H)
    x = -20
    while x <= W + 20:
        cr.line_to(x, 0.85 * H + 8 * k * math.sin(x / (90 * k)))
        x += 8
    cr.line_to(W + 20, 1.02 * H)
    cr.close_path()
    K.fillc("#ffe0a3")
    K.line(5)
    for _ in range(40):
        x, y = rng.random() * W, (0.88 + rng.random() * 0.1) * H
        p.circle(x, y, (2 + rng.random() * 3) * k)
        K.fillc("#e8b96a", 1, False)
    umbrella(K, 0.42 * W, 0.955 * H, 0.9, "#ff5c6c", "#ffffff")
    umbrella(K, 0.66 * W, 0.965 * H, 0.8, "#3ec5ff", "#ffe066")
    K.palm(0.03 * W, 0.97 * H, 1.1, 1)
    K.palm(0.75 * W, 0.93 * H, 0.95, -1)
    # sandcastle
    x, y = 0.55 * W, 0.98 * H
    K.rect(x - 50 * k, y - 50 * k, 100 * k, 50 * k, "#f3c77a", lw=4)
    for dx in (-50, -14, 22):
        K.rect(x + dx * k, y - 80 * k, 28 * k, 32 * k, "#f3c77a", lw=4)
    cr.move_to(x + 36 * k, y - 80 * k)
    cr.line_to(x + 36 * k, y - 110 * k)
    K.line(3)
    cr.move_to(x + 36 * k, y - 110 * k)
    cr.line_to(x + 56 * k, y - 102 * k)
    cr.line_to(x + 36 * k, y - 94 * k)
    cr.close_path()
    K.fillc("#ff5c6c")
    K.line(2.5)


# ---------------------------------------------------------------- 🏔️ mountains
def cabin(K, x, y, s, lit):
    cr, k = K.cr, K.k * s
    K.rect(x - 80 * k, y - 80 * k, 160 * k, 80 * k, "#a8673d", lw=5)
    for i in range(1, 4):
        cr.move_to(x - 80 * k, y - i * 20 * k)
        cr.line_to(x + 80 * k, y - i * 20 * k)
    K.line(2.5)
    K.rect(x + 34 * k, y - 140 * k, 26 * k, 50 * k, "#9a8fa8", lw=4)  # chimney
    cr.move_to(x - 100 * k, y - 74 * k)
    cr.line_to(x, y - 140 * k)
    cr.line_to(x + 100 * k, y - 74 * k)
    cr.close_path()
    K.fillc("#ffffff")
    K.line(5)
    K.window(x - 56 * k, y - 60 * k, 34 * k, 30 * k, lit)
    K.rect(x + 8 * k, y - 58 * k, 34 * k, 58 * k, "#6b3a22", lw=4, r=4 * k)


def mountains(p):
    K = Kit(p)
    sky(p, rainbow=False)
    W, H, k = p.W, p.H, p.k
    cr = p.cr
    peaks = [(0.08, 0.28, 0.2), (0.3, 0.18, 0.22), (0.55, 0.24, 0.2), (0.78, 0.14, 0.24), (0.98, 0.3, 0.18)]
    for i, (px, py, half) in enumerate(peaks):
        x, y, hw, base = px * W, py * H, half * W, 0.72 * H
        cr.move_to(x - hw, base)
        cr.line_to(x - hw * 0.15, y + 10 * k)
        cr.curve_to(x - hw * 0.05, y, x + hw * 0.05, y, x + hw * 0.15, y + 10 * k)
        cr.line_to(x + hw, base)
        cr.close_path()
        K.fillc(p.s["mount"][i % 2])
        K.line(5)
        cap = (base - y) * 0.32
        cr.move_to(x - hw * 0.15 - cap * 0.55, y + cap)
        cr.line_to(x - hw * 0.15, y + 10 * k)
        cr.curve_to(x - hw * 0.05, y, x + hw * 0.05, y, x + hw * 0.15, y + 10 * k)
        cr.line_to(x + hw * 0.15 + cap * 0.55, y + cap)
        for j in range(5):
            cr.line_to(x + hw * 0.15 + cap * 0.55 - (j + 0.5) * (hw * 0.3 + cap * 1.1) / 5,
                       y + cap * (1.25 if j % 2 == 0 else 0.85))
        cr.close_path()
        K.fillc("#ffffff")
        K.line(4)
    if p.name == "day" or p.name == "morning":  # a tiny flag on the highest peak: the Star Seed spot
        x, y = 0.78 * W, 0.14 * H
        cr.move_to(x, y)
        cr.line_to(x, y - 50 * k)
        K.line(3.5)
        p.star(x + 4 * k, y - 60 * k, 16 * k, (1, 0.88, 0.25, 1))
    K.band(0.66, 1.0, "#e2ebff", wob=24, freq=150, phase=1.0)
    rng = random.Random(9)
    for i in range(12):
        x = (i + rng.random()) / 12 * W
        K.pine(x, (0.69 + rng.random() * 0.02) * H, 0.7 + rng.random() * 0.3, "#2f8a6a", snow=True)
    K.band(0.78, 1.0, "#f3f7ff", wob=18, freq=120, phase=3.4)
    cabin(K, 0.3 * W, 0.845 * H, 1.0, K.dusk)
    p.anchors["smoke"] = [(0.3 + 47 / 1920, 0.845 - 145 / 1080)]
    for x in (0.06, 0.13, 0.5, 0.58, 0.88, 0.95):
        K.pine(x * W, (0.85 + 0.01 * math.sin(x * 20)) * H, 1.0 + 0.2 * math.sin(x * 13), "#3fa36a", snow=True)
    # a friendly snowman
    x, y = 0.7 * W, 0.87 * H
    for r, dy in ((40, 0), (30, -62), (22, -108)):
        p.circle(x, y + dy * k, r * k)
        K.fillc("#ffffff")
        K.line(4)
    cr.move_to(x, y - 108 * k)
    cr.line_to(x + 30 * k, y - 104 * k)
    cr.line_to(x, y - 100 * k)
    cr.close_path()
    K.fillc("#ff9a3c")
    K.line(2.5)
    for dx in (-8, 8):
        p.circle(x + dx * k, y - 116 * k, 3.5 * k)
        K.fillc("#2b2340", 1, False)
    K.band(0.9, 1.0, "#dbe7ff", wob=4, freq=200, phase=0.4)
    for i in range(2):  # ski tracks
        cr.move_to(-20, (0.93 + i * 0.012) * H)
        cr.curve_to(0.3 * W, (0.92 + i * 0.012) * H, 0.6 * W, (0.95 + i * 0.012) * H, W + 20, (0.93 + i * 0.012) * H)
        cr.set_source_rgba(0.6, 0.7, 0.95, 0.6)
        cr.set_line_width(3 * k)
        cr.stroke()


# ---------------------------------------------------------------- 🚀 space
def planet(K, x, y, r, c1, c2, ring=False, face=False):
    cr, k = K.cr, K.k
    if ring:
        cr.save()
        cr.translate(x, y)
        cr.rotate(-0.35)
        cr.scale(1, 0.28)
        cr.arc(0, 0, r * 1.9, math.pi, 2 * math.pi)
        cr.restore()
        K.cr.set_source_rgba(*hexc("#ffd6a0"))
        cr.set_line_width(14 * k)
        cr.stroke_preserve()
        K.line(3)
    p = K.p
    p.circle(x, y, r)
    g = cairo.LinearGradient(x - r, y - r, x + r, y + r)
    g.add_color_stop_rgba(0, *hexc(c1))
    g.add_color_stop_rgba(1, *hexc(c2))
    cr.set_source(g)
    cr.fill_preserve()
    K.line(5)
    p.circle(x - r * 0.35, y - r * 0.35, r * 0.22)
    p.fill((1, 1, 1, 0.35), False)
    if ring:
        cr.save()
        cr.translate(x, y)
        cr.rotate(-0.35)
        cr.scale(1, 0.28)
        cr.arc(0, 0, r * 1.9, 0, math.pi)
        cr.restore()
        K.cr.set_source_rgba(*hexc("#ffd6a0"))
        cr.set_line_width(14 * k)
        cr.stroke_preserve()
        K.line(3)
    if face:
        for dx in (-r * 0.28, r * 0.28):
            p.circle(x + dx, y - r * 0.05, r * 0.08)
            p.fill((0.16, 0.12, 0.26, 1), False)
        cr.arc(x, y + r * 0.12, r * 0.22, 0.3, math.pi - 0.3)
        K.line(3)


def space(p):
    K = Kit(p)
    W, H, k = p.W, p.H, p.k
    cr = p.cr
    g = cairo.LinearGradient(0, 0, 0, H)
    top = {"morning": "#2a1660", "day": "#1d1258", "sunset": "#2a0f4f", "night": "#0b0630"}[p.name]
    for i, c in enumerate((top, "#3a1f7a", "#5a2d8c")):
        g.add_color_stop_rgba(i / 2, *hexc(c))
    cr.set_source(g)
    cr.paint()
    rng = random.Random(12)
    for _ in range(320):
        p.circle(rng.random() * W, rng.random() * H * 0.8, (0.8 + rng.random() * 2) * k)
        p.fill((1, 1, 1, 0.4 + rng.random() * 0.6), False)
    for cx, cy, r, c in ((0.3, 0.3, 380, (1, 0.4, 0.8)), (0.75, 0.42, 320, (0.3, 0.7, 1))):  # nebulae
        K.glow(cx * W, cy * H, r * k, c, 0.18)
    planet(K, 0.13 * W, 0.24 * H, 90 * k, "#ffb35c", "#ff6a8a", ring=True)
    planet(K, 0.9 * W, 0.12 * H, 55 * k, "#5bc8ff", "#3fbd57", face=True)
    planet(K, 0.35 * W, 0.1 * H, 28 * k, "#d7a8ff", "#8f6bff")
    # YOUR star, planted by Ricky
    x, y = 0.62 * W, 0.2 * H
    K.glow(x, y, 160 * k, (1, 0.9, 0.4), 0.55)
    p.star(x, y, 62 * k, (1, 0.86, 0.25, 1))
    cr.new_path()
    for dx in (-14, 14):
        p.circle(x + dx * k, y - 4 * k, 5 * k)
        p.fill((0.16, 0.12, 0.26, 1), False)
    cr.arc(x, y + 8 * k, 10 * k, 0.3, math.pi - 0.3)
    K.line(3)
    # moon ground
    K.band(0.72, 1.0, "#a89bc8", wob=26, freq=160, phase=0.8)
    K.band(0.84, 1.0, "#c9bfe0", wob=14, freq=120, phase=2.5)
    for _ in range(26):
        x, y = rng.random() * W, (0.74 + rng.random() * 0.24) * H
        r = (8 + rng.random() * 22) * k
        cr.save()
        cr.translate(x, y)
        cr.scale(1, 0.4)
        cr.arc(0, 0, r, 0, 2 * math.pi)
        cr.restore()
        K.fillc("#8f83b0")
        K.line(2.5)
    # moon base domes
    for x, r in ((0.26, 70), (0.34, 46)):
        cr.arc(x * W, 0.82 * H, r * k, math.pi, 2 * math.pi)
        cr.close_path()
        cr.set_source_rgba(0.7, 0.9, 1, 0.75)
        cr.fill_preserve()
        K.line(4.5)
        K.window(x * W - 12 * k, 0.82 * H - r * 0.5 * k, 24 * k, 20 * k, True)
    # rocket on its pad
    x, y = 0.84 * W, 0.86 * H
    K.rect(x - 70 * k, y - 10 * k, 140 * k, 16 * k, "#9a8fa8", r=4 * k)
    cr.move_to(x - 34 * k, y - 10 * k)
    cr.curve_to(x - 40 * k, y - 120 * k, x - 20 * k, y - 190 * k, x, y - 220 * k)
    cr.curve_to(x + 20 * k, y - 190 * k, x + 40 * k, y - 120 * k, x + 34 * k, y - 10 * k)
    cr.close_path()
    K.fillc("#ffffff")
    K.line(5)
    for side in (-1, 1):
        cr.move_to(x + side * 34 * k, y - 70 * k)
        cr.line_to(x + side * 64 * k, y - 10 * k)
        cr.line_to(x + side * 34 * k, y - 10 * k)
        cr.close_path()
        K.fillc("#ff5c6c")
        K.line(4)
    p.circle(x, y - 130 * k, 20 * k)
    K.fillc("#5bc8ff")
    K.line(4)
    # flag with an R for Ricky
    fx, fy = 0.08 * W, 0.9 * H
    cr.move_to(fx, fy)
    cr.line_to(fx, fy - 120 * k)
    K.line(4)
    K.rect(fx, fy - 120 * k, 80 * k, 50 * k, "#ff5fa2", lw=4)
    lay_text(cr, "R", fx + 40 * k, fy - 118 * k, int(26 * k))


def lay_text(cr, s, x, y, size):
    from gi.repository import Pango, PangoCairo
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(Pango.FontDescription(f"Sans Heavy {size}"))
    lay.set_text(s, -1)
    w, _h = lay.get_pixel_size()
    cr.move_to(x - w / 2, y)
    cr.set_source_rgba(1, 1, 1, 1)
    PangoCairo.show_layout(cr, lay)


PAINTERS = {"village": village, "forest": forest, "city": city, "harbour": harbour, "mountains": mountains,
            "space": space}


def paint(p, place):
    PAINTERS[place](p)
    if place != "space":
        p.dim()
    if p.name in ("night", "sunset") and place in ("forest", "village"):
        p.fireflies()
