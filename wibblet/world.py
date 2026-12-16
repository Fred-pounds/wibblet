"""Life on Ricky's Journey: the people, animals and vehicles that pass through each place,
chimney smoke, and the little road at the bottom of the screen showing how far Ricky has
travelled towards the next chapter. Drawn by the widgets' full-screen sky layer."""
import json
import math
import os
import random
import time

from wibblet import core

import cairo

INK = (0.17, 0.13, 0.25)

# same lanes as desktop/places.py (fractions of the screen height)
LANES = {
    "village": {"walk": [0.905], "animal": [0.93, 0.955]},
    "forest": {"walk": [0.905], "animal": [0.93]},
    "city": {"walk": [0.832], "car": [0.875, 0.935]},
    "harbour": {"walk": [0.885], "animal": [0.945], "boat": [0.625, 0.72]},
    "mountains": {"walk": [0.915], "animal": [0.94]},
    "space": {"walk": [0.905], "animal": [0.945]},
}

# who might show up, and how often (weights)
CAST = {
    "village": [("person", 5), ("basket", 4), ("kid", 3), ("chicken", 5), ("goat", 3)],
    "forest": [("deer", 3), ("rabbit", 4), ("butterfly", 4), ("hiker", 3), ("fox", 2)],
    "city": [("car", 6), ("taxi", 3), ("bus", 2), ("person", 4), ("kid", 2), ("plane", 1)],
    "harbour": [("boat", 5), ("gull", 4), ("crab", 3), ("person", 3), ("kid", 2)],
    "mountains": [("skier", 4), ("yeti", 2), ("goat", 3), ("eagle", 3), ("hiker", 2)],
    "space": [("astronaut", 4), ("rover", 3), ("ufo", 3), ("comet", 2), ("alien", 3)],
}

LINES = {
    "village": ["Akwaaba!", "Maakye!", "Ɛte sɛn?", "Hi Ricky!", "Chale!", "Fresh bread! 🍞", "Medaase!"],
    "forest": ["*rustle*", "Hello, traveller!", "Shhh 🤫", "Nice day for a walk!", "Hi Ricky!"],
    "city": ["Beep beep!", "Taxi! 🚕", "Running late!", "Hi Ricky!", "Nice shoes!", "Coffee? ☕"],
    "harbour": ["Ahoy!", "Fresh fish! 🐟", "Hi Ricky!", "What a breeze!", "Squawk!"],
    "mountains": ["Brrr! ❄️", "Wheee!", "Hi Ricky!", "Almost at the top!", "*hug*"],
    "space": ["Bleep bloop!", "Greetings, Earthling 👽", "Hi Ricky!", "Zero gravity! 🌌", "*wave*"],
}

SKIN = [(0.55, 0.34, 0.2), (0.42, 0.25, 0.15), (0.68, 0.45, 0.28), (0.36, 0.22, 0.13), (0.78, 0.58, 0.42)]
CLOTH = [(1, 0.37, 0.64), (1, 0.82, 0.25), (0.24, 0.77, 1), (0.37, 0.89, 0.48), (0.63, 0.42, 1), (1, 0.6, 0.24),
         (0.9, 0.27, 0.23)]
CARS = [(1, 0.37, 0.42), (0.24, 0.62, 1), (0.37, 0.89, 0.48), (0.63, 0.42, 1), (1, 0.6, 0.24), (0.95, 0.95, 0.98)]


def stroke(cr, w=3):
    cr.set_source_rgb(*INK)
    cr.set_line_width(w)
    cr.stroke()


def fill_stroke(cr, col, w=3):
    cr.set_source_rgb(*col)
    cr.fill_preserve()
    stroke(cr, w)


def circle(cr, x, y, r):
    cr.new_sub_path()
    cr.arc(x, y, r, 0, 2 * math.pi)


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


class Life:
    def __init__(self, W, H, oy, text_fn):
        self.W, self.H, self.oy = W, H, oy  # layer size and how far the layer starts below the screen top
        self.text = text_fn
        self.place = None
        self.actors, self.smoke, self.anchors = [], [], {}
        self.next_episode = time.time() + random.uniform(6, 15)
        self.story = None
        self.t = 0.0

    def y(self, frac):
        return frac * (self.H + self.oy) - self.oy

    def set_place(self, place):
        if place == self.place:
            return
        self.place, self.actors, self.smoke = place, [], []
        self.anchors = {}
        try:
            with open(os.path.join(core.HOME, "place.json")) as f:
                theme = json.load(f).get("theme", "classic")
            with open(os.path.join(core.HOME, "desktop", "scenes", f"{place}-{theme}", "anchors.json")) as f:
                self.anchors = json.load(f)
        except (OSError, ValueError):
            pass
        self.next_episode = time.time() + 4

    def active(self):
        return bool(self.actors or (self.place in CAST and self.smoke))

    # ---- spawning
    def spawn_episode(self):
        cast = CAST.get(self.place)
        if not cast:
            return
        kinds, weights = zip(*cast)
        n = random.choice([1, 2, 2, 3])
        d0 = random.choice([1, -1])
        for i in range(n):
            kind = random.choices(kinds, weights)[0]
            d = d0 if i == 0 or random.random() < 0.5 else -d0
            self.actors.append(self.make(kind, d, delay=i * random.uniform(1.5, 5)))

    def make(self, kind, d, delay=0.0):
        lanes = LANES[self.place]
        a = {"kind": kind, "dir": d, "ph": random.random() * 6, "s": 1.0, "pause": 0.0, "say": None,
             "said": False, "col": random.choice(CLOTH), "skin": random.choice(SKIN), "delay": delay,
             "bob": 0.0}
        sky_y = self.y(random.uniform(0.12, 0.4))
        if kind in ("person", "basket", "kid", "hiker", "skier", "astronaut", "alien", "yeti"):
            a["y"] = self.y(random.choice(lanes["walk"])) + random.uniform(-4, 6)
            a["v"] = {"skier": 190, "astronaut": 45, "yeti": 50}.get(kind, random.uniform(45, 70))
            a["s"] = 0.72 if kind == "kid" else 1.25 if kind == "yeti" else 1.0
        elif kind in ("car", "taxi", "bus"):
            lane = lanes["car"][0 if d < 0 else 1]
            a["y"], a["v"] = self.y(lane), random.uniform(150, 230) if kind != "bus" else 110
            a["col"] = random.choice(CARS) if kind == "car" else (1, 0.82, 0.25) if kind == "taxi" else (0.37, 0.89, 0.48)
        elif kind == "boat":
            a["y"], a["v"] = self.y(random.choice(lanes["boat"])), random.uniform(35, 60)
        elif kind in ("gull", "eagle", "plane", "ufo", "butterfly", "comet"):
            a["y"], a["v"] = (self.y(random.uniform(0.72, 0.86)) if kind == "butterfly" else sky_y), \
                {"gull": 110, "eagle": 80, "plane": 150, "ufo": 220, "butterfly": 55, "comet": 600}[kind]
            if kind == "comet":
                a["y"] = self.y(random.uniform(0.03, 0.2))
        else:  # animals on the ground
            a["y"] = self.y(random.choice(lanes.get("animal", lanes["walk"]))) + random.uniform(-3, 3)
            a["v"] = {"chicken": 50, "goat": 45, "deer": 85, "rabbit": 95, "fox": 90, "crab": 40, "rover": 55}.get(kind, 50)
        a["x"] = -140 if d > 0 else self.W + 140
        return a

    def visit(self, name, level, msg, col):
        """A friend's Ricky walks onto the desktop, says hi, and walks off."""
        lanes = LANES.get(self.place, {"walk": [0.9]})
        a = self.make("person", 1)
        a.update({"kind": "visitor", "v": 70, "s": 1.0, "col": col, "name": name[:20], "level": level,
                  "msg": msg[:70] or "Hi from my desktop! 💙", "y": self.y(lanes["walk"][0]) + 2})
        self.actors.append(a)

    # ---- update
    def update(self, dt, now):
        self.t += dt
        if self.place in CAST and now > self.next_episode and len(self.actors) < 3:
            self.next_episode = now + random.uniform(25, 70)
            self.spawn_episode()
        for a in self.actors:
            if a["delay"] > 0:
                a["delay"] -= dt
                continue
            a["ph"] += dt
            if a["pause"] > 0:
                a["pause"] -= dt
                if a["pause"] <= 0:
                    a["say"] = None
                continue
            a["x"] += a["dir"] * a["v"] * dt
            k = a["kind"]
            if k in ("chicken", "goat") and random.random() < dt * 0.25:  # stop to peck / munch
                a["pause"] = random.uniform(1, 2.5)
            if k == "visitor" and not a["said"] and a["x"] > 0.42 * self.W:
                a["said"], a["pause"], a["say"] = True, 10.0, a["msg"]
            if (not a["said"] and k in ("person", "basket", "kid", "hiker", "yeti", "alien", "astronaut")
                    and 0.25 * self.W < a["x"] < 0.75 * self.W and random.random() < dt * 0.4):
                a["said"], a["pause"] = True, 2.6
                a["say"] = random.choice(LINES.get(self.place, ["Hi!"]))
        self.actors = [a for a in self.actors if a["delay"] > 0 or -200 < a["x"] < self.W + 200]
        # smoke from chimneys and cooking fires (only while the layer is awake)
        for sx, sy in self.anchors.get("smoke", []):
            if random.random() < dt * 2.2:
                self.smoke.append([sx * self.W + random.uniform(-4, 4), self.y(sy), 0.0, random.uniform(-6, 6)])
        for s in self.smoke:
            s[2] += dt / 4.5
            s[1] -= dt * 22
            s[0] += dt * (8 + s[3])
        self.smoke = [s for s in self.smoke if s[2] < 1]

    # ---- drawing
    def draw(self, cr, t):
        for x, y, k, _ in self.smoke:
            circle(cr, x, y, 6 + 18 * k)
            cr.set_source_rgba(0.92, 0.9, 0.96, 0.5 * (1 - k))
            cr.fill()
        for a in self.actors:
            if a["delay"] > 0:
                continue
            cr.save()
            cr.translate(a["x"], a["y"])
            cr.scale(a["s"] * a["dir"], a["s"])
            getattr(self, "d_" + a["kind"], self.d_person)(cr, a, t)
            cr.restore()
            if a["kind"] == "visitor":  # name tag, always readable
                tag = f'{a["name"]} · Lv {a["level"]}'
                w = 16 + 7.5 * len(tag)
                rrect(cr, a["x"] - w / 2, a["y"] + 6, w, 22, 10)
                fill_stroke(cr, (1, 0.85, 0.3), 2)
                self.text(cr, tag, a["x"], a["y"] + 9, "Sans Bold 9", INK, "center")
            if a["say"]:
                self.bubble(cr, a["x"], a["y"] - 100 * a["s"] - (40 if a["kind"] == "yeti" else 0), a["say"])

    def bubble(self, cr, x, y, msg):
        w = 18 + 8.5 * len(msg)
        rrect(cr, x - w / 2, y - 30, w, 30, 13)
        fill_stroke(cr, (1, 1, 1), 2.5)
        cr.move_to(x - 6, y)
        cr.line_to(x, y + 9)
        cr.line_to(x + 6, y)
        fill_stroke(cr, (1, 1, 1), 2.5)
        self.text(cr, msg, x, y - 25, "Sans Bold 10", INK, "center")

    def label(self, cr, a, msg, x, y, font):
        """Text on a vehicle, kept readable when it drives to the left."""
        cr.save()
        cr.scale(a["dir"], 1)
        self.text(cr, msg, x * a["dir"], y, font, INK, "center")
        cr.restore()

    @staticmethod
    def walk(a):
        return 0.0 if a["pause"] > 0 else math.sin(a["ph"] * 9)

    def d_person(self, cr, a, t, basket=False, hiker=False):
        sw = self.walk(a)
        for side in (-1, 1):  # legs
            cr.move_to(side * 6, -26)
            cr.line_to(side * 6 + sw * side * 7, 0)
            stroke(cr, 5)
        cr.move_to(-16, -24)  # dress / shirt
        cr.curve_to(-14, -52, -11, -62, 0, -64)
        cr.curve_to(11, -62, 14, -52, 16, -24)
        cr.close_path()
        fill_stroke(cr, a["col"], 3)
        for i in range(2):  # pattern stripes
            cr.move_to(-14, -34 - i * 10)
            cr.line_to(14, -34 - i * 10)
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.set_line_width(3)
        cr.stroke()
        cr.move_to(10, -56)  # arm swinging
        cr.line_to(14 + sw * 6, -36)
        stroke(cr, 5)
        circle(cr, 0, -76, 13)
        fill_stroke(cr, a["skin"], 3)
        circle(cr, 6, -78, 2.2)
        cr.set_source_rgb(*INK)
        cr.fill()
        cr.arc(5, -72, 4, 0.2, math.pi - 0.6)
        stroke(cr, 2)
        if basket:  # a basket of fruit on the head
            cr.move_to(-18, -90)
            cr.line_to(18, -90)
            cr.line_to(13, -104)
            cr.line_to(-13, -104)
            cr.close_path()
            fill_stroke(cr, (0.85, 0.6, 0.3), 3)
            for dx, c in ((-8, (1, 0.6, 0.2)), (0, (1, 0.85, 0.2)), (8, (0.4, 0.85, 0.3))):
                circle(cr, dx, -108, 6)
                fill_stroke(cr, c, 2)
        elif hiker:  # backpack + hat
            rrect(cr, -24, -62, 12, 26, 4)
            fill_stroke(cr, (0.9, 0.4, 0.3), 2.5)
            cr.move_to(-16, -86)
            cr.line_to(16, -86)
            stroke(cr, 4)
            cr.arc(0, -86, 11, math.pi, 2 * math.pi)
            fill_stroke(cr, (0.37, 0.7, 0.4), 2.5)

    def d_visitor(self, cr, a, t):
        """A friend's Ricky, in their colour."""
        hop = abs(math.sin(a["ph"] * 6)) * 6 if a["pause"] <= 0 else 0
        cr.translate(0, -hop)
        r = 30
        cr.move_to(0.05 * r, -1.8 * r)
        cr.curve_to(0.05 * r, -2.2 * r, 0.3 * r, -2.25 * r, 0.35 * r, -2.4 * r)
        stroke(cr, 3)
        circle(cr, 0.36 * r, -2.48 * r, 5)
        fill_stroke(cr, (1, 0.84, 0.25), 2.5)
        cr.move_to(-r, 0)
        cr.curve_to(-r * 1.08, -r * 1.3, -r * 0.62, -r * 1.95, 0, -r * 1.95)
        cr.curve_to(r * 0.62, -r * 1.95, r * 1.08, -r * 1.3, r, 0)
        cr.curve_to(r * 0.5, r * 0.16, -r * 0.5, r * 0.16, -r, 0)
        cr.close_path()
        fill_stroke(cr, a["col"], 3)
        circle(cr, -r * 0.42, -r * 1.45, 5)
        cr.set_source_rgba(1, 1, 1, 0.7)
        cr.fill()
        for sx in (-1, 1):
            circle(cr, sx * 9 + 6, -r * 1.05, 5.5)
            fill_stroke(cr, (1, 1, 1), 2)
            circle(cr, sx * 9 + 8, -r * 1.03, 2.8)
            cr.set_source_rgb(*INK)
            cr.fill()
        cr.arc(6, -r * 0.62, 6, 0.25, math.pi - 0.25)
        stroke(cr, 2.5)
        # waving arm
        cr.save()
        cr.translate(r * 0.85, -r * 0.9)
        cr.rotate(-0.6 + math.sin(t * 8) * 0.5)
        cr.move_to(0, 0)
        cr.line_to(14, -16)
        cr.set_line_width(7)
        cr.set_source_rgb(*INK)
        cr.stroke_preserve()
        cr.set_line_width(4)
        cr.set_source_rgb(*a["col"])
        cr.stroke()
        cr.restore()

    def d_basket(self, cr, a, t):
        self.d_person(cr, a, t, basket=True)

    def d_kid(self, cr, a, t):
        self.d_person(cr, a, t)

    def d_hiker(self, cr, a, t):
        self.d_person(cr, a, t, hiker=True)

    def d_skier(self, cr, a, t):
        cr.move_to(-30, 2)
        cr.line_to(32, 2)
        cr.curve_to(38, 2, 40, -2, 40, -6)
        stroke(cr, 4)
        cr.save()
        cr.rotate(0.25)
        self.d_person(cr, {**a, "pause": 1}, t)
        cr.restore()
        cr.move_to(-8, -60)  # scarf flying
        cr.curve_to(-30, -64, -38, -56, -50 + math.sin(t * 12) * 4, -60)
        cr.set_source_rgb(1, 0.37, 0.42)
        cr.set_line_width(6)
        cr.stroke()

    def d_yeti(self, cr, a, t):
        sw = self.walk(a)
        for side in (-1, 1):
            rrect(cr, side * 14 - 9, -22 + abs(sw) * 3 * side, 18, 22, 8)
            fill_stroke(cr, (0.97, 0.97, 1), 3)
        cr.move_to(-34, -16)
        cr.curve_to(-40, -90, 40, -90, 34, -16)
        cr.close_path()
        fill_stroke(cr, (0.97, 0.97, 1), 3.5)
        for i in range(7):  # fluff
            circle(cr, -30 + i * 10, -18, 6)
        cr.set_source_rgb(0.97, 0.97, 1)
        cr.fill()
        circle(cr, 4, -52, 16)
        fill_stroke(cr, (0.62, 0.8, 1), 2.5)
        for dx in (-2, 10):
            circle(cr, dx, -55, 2.6)
            cr.set_source_rgb(*INK)
            cr.fill()
        cr.arc(4, -48, 5, 0.3, math.pi - 0.3)
        stroke(cr, 2)
        cr.move_to(28, -46)  # waving arm
        cr.line_to(46, -70 + math.sin(t * 6) * 8)
        stroke(cr, 9)
        cr.move_to(28, -46)
        cr.line_to(46, -70 + math.sin(t * 6) * 8)
        cr.set_source_rgb(0.97, 0.97, 1)
        cr.set_line_width(5)
        cr.stroke()

    def d_astronaut(self, cr, a, t):
        hop = abs(math.sin(a["ph"] * 2.2)) * 26 if a["pause"] <= 0 else 0
        cr.translate(0, -hop)
        self.d_person(cr, {**a, "col": (0.96, 0.96, 1), "skin": (0.96, 0.96, 1)}, t)
        circle(cr, 2, -76, 17)
        cr.set_source_rgba(0.55, 0.8, 1, 0.55)
        cr.fill_preserve()
        stroke(cr, 3)
        rrect(cr, -26, -62, 12, 28, 4)
        fill_stroke(cr, (0.75, 0.75, 0.85), 2.5)

    def d_alien(self, cr, a, t):
        sw = self.walk(a)
        hop = abs(sw) * 4
        cr.move_to(-22, -hop)
        cr.curve_to(-24, -50 - hop, 24, -50 - hop, 22, -hop)
        cr.close_path()
        fill_stroke(cr, (0.5, 0.92, 0.5), 3)
        for dx in (-8, 8):
            cr.move_to(dx, -40 - hop)
            cr.line_to(dx * 1.6, -58 - hop)
            stroke(cr, 2.5)
            circle(cr, dx * 1.6, -60 - hop, 4)
            fill_stroke(cr, (1, 0.37, 0.64), 2)
        circle(cr, 4, -26 - hop, 9)
        fill_stroke(cr, (1, 1, 1), 2.5)
        circle(cr, 6, -26 - hop, 4)
        cr.set_source_rgb(*INK)
        cr.fill()

    def d_chicken(self, cr, a, t):
        peck = 0.5 if a["pause"] > 0 and math.sin(t * 14) > 0 else 0
        cr.save()
        cr.rotate(peck)
        cr.move_to(-16, -10)
        cr.curve_to(-18, -34, 14, -40, 16, -18)
        cr.curve_to(14, -4, -10, -2, -16, -10)
        fill_stroke(cr, a.setdefault("hen", random.choice([(1, 1, 1), (0.85, 0.55, 0.3), (1, 0.93, 0.8)])), 2.5)
        cr.move_to(-16, -18)  # tail
        cr.line_to(-26, -30)
        cr.line_to(-20, -14)
        fill_stroke(cr, a["hen"], 2)
        circle(cr, 10, -34, 4)
        fill_stroke(cr, (1, 0.3, 0.3), 2)
        circle(cr, 10, -24, 1.8)
        cr.set_source_rgb(*INK)
        cr.fill()
        cr.move_to(15, -24)
        cr.line_to(22, -21)
        cr.line_to(15, -19)
        fill_stroke(cr, (1, 0.7, 0.2), 1.5)
        cr.restore()
        sw = self.walk(a)
        for side in (-1, 1):
            cr.move_to(side * 4, -6)
            cr.line_to(side * 4 + sw * 3, 0)
        stroke(cr, 2.5)

    def d_goat(self, cr, a, t):
        sw = self.walk(a)
        for dx in (-20, -12, 14, 22):
            cr.move_to(dx, -18)
            cr.line_to(dx + sw * (3 if dx > 0 else -3), 0)
        stroke(cr, 4.5)
        rrect(cr, -28, -42, 56, 26, 13)
        fill_stroke(cr, a.setdefault("fur", random.choice([(0.95, 0.95, 0.95), (0.6, 0.45, 0.35), (0.3, 0.27, 0.3)])), 3)
        cr.move_to(22, -36)
        cr.line_to(38, -56)
        cr.line_to(46, -44)
        cr.line_to(30, -30)
        fill_stroke(cr, a["fur"], 3)
        cr.move_to(36, -56)
        cr.curve_to(30, -70, 22, -68, 24, -60)
        stroke(cr, 3.5)
        circle(cr, 39, -50, 2)
        cr.set_source_rgb(*INK)
        cr.fill()
        cr.move_to(42, -42)
        cr.line_to(42, -34)
        stroke(cr, 3)

    def d_deer(self, cr, a, t):
        sw = self.walk(a)
        for dx in (-18, -10, 12, 20):
            cr.move_to(dx, -26)
            cr.line_to(dx + sw * 5 * (1 if dx > 0 else -1), 0)
        stroke(cr, 4)
        rrect(cr, -26, -48, 54, 26, 13)
        fill_stroke(cr, (0.8, 0.52, 0.3), 3)
        for dx, dy in ((-14, -40), (-2, -36), (10, -42)):
            circle(cr, dx, dy, 3)
            cr.set_source_rgb(1, 0.95, 0.85)
            cr.fill()
        cr.move_to(22, -42)
        cr.line_to(32, -70)
        cr.line_to(44, -64)
        cr.line_to(30, -36)
        fill_stroke(cr, (0.8, 0.52, 0.3), 3)
        for dx in (-4, 6):  # antlers
            cr.move_to(36 + dx * 0.3, -70)
            cr.line_to(32 + dx, -90)
            cr.move_to(33 + dx * 0.7, -80)
            cr.line_to(26 + dx, -84)
        stroke(cr, 3)
        circle(cr, 38, -64, 2)
        cr.set_source_rgb(*INK)
        cr.fill()

    def d_fox(self, cr, a, t):
        sw = self.walk(a)
        for dx in (-14, 12):
            cr.move_to(dx, -14)
            cr.line_to(dx + sw * 5, 0)
        stroke(cr, 4)
        cr.move_to(-20, -24)
        cr.curve_to(-48, -40, -54, -16, -38, -10)
        cr.curve_to(-30, -12, -24, -16, -20, -18)
        fill_stroke(cr, (1, 0.55, 0.2), 3)
        rrect(cr, -22, -32, 42, 20, 10)
        fill_stroke(cr, (1, 0.55, 0.2), 3)
        cr.move_to(14, -30)
        cr.line_to(18, -48)
        cr.line_to(26, -38)
        cr.line_to(36, -26)
        cr.line_to(16, -18)
        fill_stroke(cr, (1, 0.55, 0.2), 3)
        circle(cr, 24, -32, 2)
        cr.set_source_rgb(*INK)
        cr.fill()

    def d_rabbit(self, cr, a, t):
        hop = abs(math.sin(a["ph"] * 7)) * 18
        cr.translate(0, -hop)
        circle(cr, 0, -14, 14)
        fill_stroke(cr, (0.97, 0.95, 0.95), 2.5)
        circle(cr, 14, -26, 9)
        fill_stroke(cr, (0.97, 0.95, 0.95), 2.5)
        for dx in (10, 18):
            cr.save()
            cr.translate(dx, -40)
            cr.scale(0.35, 1)
            circle(cr, 0, -6, 11)
            cr.restore()
            fill_stroke(cr, (0.97, 0.95, 0.95), 2)
        circle(cr, 17, -27, 1.8)
        cr.set_source_rgb(*INK)
        cr.fill()
        circle(cr, -14, -16, 5)
        fill_stroke(cr, (1, 1, 1), 2)

    def d_butterfly(self, cr, a, t):
        cr.translate(0, math.sin(a["ph"] * 3) * 18)
        flap = abs(math.sin(a["ph"] * 14))
        for side in (-1, 1):
            cr.save()
            cr.scale(1, 0.3 + 0.7 * flap)
            circle(cr, 0, side * 12, 11)
            cr.restore()
            fill_stroke(cr, a["col"], 2)
        rrect(cr, -10, -2.5, 20, 5, 2.5)
        cr.set_source_rgb(*INK)
        cr.fill()

    def d_crab(self, cr, a, t):
        sw = self.walk(a)
        for side in (-1, 1):
            for i in range(3):
                cr.move_to(side * 10, -8)
                cr.line_to(side * (20 + i * 4), -2 + sw * 2 * (1 if i % 2 else -1))
            stroke(cr, 2.5)
            cr.move_to(side * 12, -16)
            cr.line_to(side * 22, -28)
            stroke(cr, 3)
            circle(cr, side * 24, -32, 7)
            fill_stroke(cr, (1, 0.35, 0.3), 2.5)
        cr.save()
        cr.scale(1, 0.6)
        circle(cr, 0, -22, 17)
        cr.restore()
        fill_stroke(cr, (1, 0.35, 0.3), 3)
        for dx in (-6, 6):
            cr.move_to(dx, -20)
            cr.line_to(dx, -28)
            stroke(cr, 2.5)
            circle(cr, dx, -30, 3.5)
            fill_stroke(cr, (1, 1, 1), 1.5)

    def d_car(self, cr, a, t, taxi=False):
        cr.move_to(-46, -14)
        cr.line_to(-46, -30)
        cr.curve_to(-46, -34, -40, -36, -34, -36)
        cr.line_to(-22, -36)
        cr.line_to(-12, -54)
        cr.line_to(18, -54)
        cr.line_to(30, -36)
        cr.line_to(42, -34)
        cr.curve_to(48, -32, 50, -26, 50, -20)
        cr.line_to(50, -14)
        cr.close_path()
        fill_stroke(cr, a["col"], 3.5)
        for x0, x1 in ((-16, 0), (4, 22)):
            cr.move_to(x0, -38)
            cr.line_to(x0 + 6, -50)
            cr.line_to(x1 - 4, -50)
            cr.line_to(x1 + 4, -38)
            cr.close_path()
            fill_stroke(cr, (0.75, 0.92, 1), 2.5)
        circle(cr, 46, -26, 4)
        fill_stroke(cr, (1, 0.95, 0.6), 2)
        if taxi:
            rrect(cr, -12, -66, 26, 12, 3)
            fill_stroke(cr, (1, 1, 1), 2)
            self.label(cr, a, "TAXI", 1, -66, "Sans Bold 6")
        for wx in (-28, 30):
            circle(cr, wx, -12, 11)
            fill_stroke(cr, (0.25, 0.22, 0.3), 3)
            circle(cr, wx, -12, 4.5)
            cr.set_source_rgb(0.85, 0.85, 0.9)
            cr.fill()
            ang = a["ph"] * 12
            cr.move_to(wx + math.cos(ang) * 4.5, -12 + math.sin(ang) * 4.5)
            cr.line_to(wx - math.cos(ang) * 4.5, -12 - math.sin(ang) * 4.5)
            stroke(cr, 1.5)

    def d_taxi(self, cr, a, t):
        self.d_car(cr, a, t, taxi=True)

    def d_bus(self, cr, a, t):
        rrect(cr, -90, -76, 180, 62, 12)
        fill_stroke(cr, a["col"], 3.5)
        for i in range(5):
            rrect(cr, -78 + i * 32, -66, 24, 22, 4)
            fill_stroke(cr, (0.75, 0.92, 1), 2.5)
        rrect(cr, 74, -66, 12, 40, 3)
        fill_stroke(cr, (0.75, 0.92, 1), 2.5)
        self.label(cr, a, "🎶 TRO TRO", -10, -40, "Sans Bold 9")
        for wx in (-56, 56):
            circle(cr, wx, -12, 13)
            fill_stroke(cr, (0.25, 0.22, 0.3), 3)
        for i in range(2):  # music notes floating out
            ph = (t * 0.6 + i * 0.5) % 1
            self.text(cr, "♪♫"[i], -60 + i * 40, -96 - ph * 30, "Sans Bold 14", (*INK, 1 - ph))

    def d_plane(self, cr, a, t):
        rrect(cr, -50, -10, 100, 20, 10)
        fill_stroke(cr, (1, 1, 1), 3)
        cr.move_to(-10, 0)
        cr.line_to(-24, 30)
        cr.line_to(0, 30)
        cr.line_to(14, 0)
        fill_stroke(cr, (1, 0.37, 0.42), 3)
        cr.move_to(-46, -4)
        cr.line_to(-58, -26)
        cr.line_to(-44, -26)
        cr.line_to(-34, -6)
        fill_stroke(cr, (1, 0.37, 0.42), 3)
        for i in range(4):
            circle(cr, -20 + i * 14, -2, 3.2)
            cr.set_source_rgb(0.4, 0.7, 1)
            cr.fill()

    def d_boat(self, cr, a, t):
        cr.translate(0, math.sin(a["ph"] * 2) * 4)
        cr.rotate(math.sin(a["ph"] * 1.6) * 0.05)
        cr.move_to(-60, -24)
        cr.line_to(64, -24)
        cr.line_to(48, 0)
        cr.line_to(-48, 0)
        cr.close_path()
        fill_stroke(cr, a.setdefault("hull", random.choice(CARS[:5])), 3.5)
        cr.move_to(-52, -12)
        cr.line_to(56, -12)
        cr.set_source_rgba(1, 1, 1, 0.7)
        cr.set_line_width(4)
        cr.stroke()
        cr.move_to(0, -24)
        cr.line_to(0, -110)
        stroke(cr, 4)
        cr.move_to(4, -104)
        cr.curve_to(40, -80, 50, -50, 52, -30)
        cr.line_to(4, -30)
        cr.close_path()
        fill_stroke(cr, a["col"], 3)
        cr.move_to(-4, -96)
        cr.line_to(-40, -32)
        cr.line_to(-4, -32)
        cr.close_path()
        fill_stroke(cr, (1, 1, 1), 3)
        for i in range(3):  # wake
            cr.arc(-70 - i * 18, -2, 8, math.pi * 0.1, math.pi * 0.9)
        cr.set_source_rgba(1, 1, 1, 0.8)
        cr.set_line_width(3)
        cr.stroke()

    def d_gull(self, cr, a, t, big=False):
        f = math.sin(a["ph"] * (7 if not big else 3.5)) * (12 if not big else 8)
        s = 1.6 if big else 1
        cr.translate(0, math.sin(a["ph"] * 1.3) * 10)
        cr.scale(s, s)
        cr.move_to(-24, -f)
        cr.curve_to(-14, -10 - f * 0.5, -6, -6, 0, 0)
        cr.curve_to(6, -6, 14, -10 - f * 0.5, 24, -f)
        stroke(cr, 3.5)
        circle(cr, 0, 2, 4.5)
        fill_stroke(cr, (0.55, 0.35, 0.25) if big else (1, 1, 1), 2)

    def d_eagle(self, cr, a, t):
        self.d_gull(cr, a, t, big=True)

    def d_ufo(self, cr, a, t):
        cr.translate(0, math.sin(a["ph"] * 3) * 16)
        cr.arc(0, -14, 18, math.pi, 2 * math.pi)
        cr.close_path()
        cr.set_source_rgba(0.6, 0.9, 1, 0.8)
        cr.fill_preserve()
        stroke(cr, 3)
        circle(cr, 0, -18, 7)
        fill_stroke(cr, (0.5, 0.92, 0.5), 2)
        cr.save()
        cr.scale(1, 0.35)
        circle(cr, 0, -20, 46)
        cr.restore()
        fill_stroke(cr, (0.75, 0.7, 0.9), 3)
        for i in range(5):
            circle(cr, -32 + i * 16, -7, 3.5)
            cr.set_source_rgb(*((1, 0.85, 0.3) if (i + int(t * 6)) % 2 else (1, 0.37, 0.64)))
            cr.fill()

    def d_comet(self, cr, a, t):
        g = cairo.LinearGradient(-160, 0, 0, 0)
        g.add_color_stop_rgba(0, 1, 1, 1, 0)
        g.add_color_stop_rgba(1, 1, 0.95, 0.6, 0.9)
        cr.move_to(-160, -3)
        cr.line_to(0, -8)
        cr.line_to(0, 8)
        cr.line_to(-160, 3)
        cr.close_path()
        cr.set_source(g)
        cr.fill()
        circle(cr, 0, 0, 9)
        fill_stroke(cr, (1, 0.93, 0.6), 2.5)

    def d_rover(self, cr, a, t):
        rrect(cr, -36, -40, 72, 24, 6)
        fill_stroke(cr, (0.95, 0.95, 1), 3)
        cr.move_to(20, -40)
        cr.line_to(26, -66)
        stroke(cr, 3)
        circle(cr, 26, -70, 7)
        fill_stroke(cr, (1, 0.37, 0.42), 2.5)
        rrect(cr, -30, -56, 30, 16, 3)
        fill_stroke(cr, (0.24, 0.62, 1), 2.5)
        for wx in (-26, 0, 26):
            circle(cr, wx, -10, 9)
            fill_stroke(cr, (0.35, 0.32, 0.42), 3)

    # ---- the journey road along the bottom
    def draw_journey(self, cr, info, t, moving):
        if not info:
            return
        y = self.H - 14
        label = f"{info['next_emoji']} {info['next_name']}"
        w = 16 + 7.2 * len(label)
        x0, x1 = 34, self.W - 60 - w
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        n = int((x1 - x0) / 22)
        for i in range(n + 1):  # dotted trail; the part already travelled is golden
            x = x0 + i * (x1 - x0) / n
            done = (x - x0) / (x1 - x0) <= info["frac"]
            circle(cr, x, y, 3.4 if done else 2.6)
            cr.set_source_rgba(*((1, 0.82, 0.25, 0.95) if done else (1, 1, 1, 0.75)))
            cr.fill()
        # start flag (this chapter's place) and signpost (the next one)
        self.text(cr, info["emoji"], x0 - 2, y - 24, "Sans 13", INK, "center")
        sx = x1 + 26
        cr.move_to(sx, y + 6)
        cr.line_to(sx, y - 34)
        cr.set_source_rgb(0.55, 0.36, 0.2)
        cr.set_line_width(5)
        cr.stroke()
        cr.move_to(sx - 8, y - 50)
        cr.line_to(sx - 8 + w, y - 50)
        cr.line_to(sx + 4 + w, y - 40)
        cr.line_to(sx - 8 + w, y - 30)
        cr.line_to(sx - 8, y - 30)
        cr.close_path()
        fill_stroke(cr, (1, 0.93, 0.7), 2.5)
        self.text(cr, label, sx, y - 48, "Sans Bold 9", INK)
        # mini Ricky walking along it
        rx = x0 + (x1 - x0) * info["frac"]
        bob = abs(math.sin(t * 6)) * 3 if moving else 0
        ry = y - 4 - bob
        cr.move_to(rx, ry - 20)
        cr.curve_to(rx, ry - 28, rx + 4, ry - 30, rx + 6, ry - 33)
        stroke(cr, 2)
        circle(cr, rx + 6, ry - 34, 3.5)
        fill_stroke(cr, (1, 0.82, 0.25), 1.5)
        cr.move_to(rx - 15, ry + 4)
        cr.curve_to(rx - 16, ry - 26, rx + 16, ry - 26, rx + 15, ry + 4)
        cr.close_path()
        fill_stroke(cr, (0.36, 0.78, 1), 2.5)
        for dx in (-4, 6):
            circle(cr, rx + dx, ry - 9, 2)
            cr.set_source_rgb(*INK)
            cr.fill()
        cr.arc(rx + 1, ry - 4, 3.5, 0.3, math.pi - 0.3)
        stroke(cr, 1.8)
        pct = int(info["frac"] * 100)
        tag = f"Ch.{info['number']}  {pct}%"
        rrect(cr, rx - 30, ry - 62, 60, 18, 9)
        fill_stroke(cr, (1, 1, 1), 2)
        self.text(cr, tag, rx, ry - 61, "Sans Bold 7.5", INK, "center")
