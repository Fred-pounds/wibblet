"""The full-screen sky layer: weather, critters, doodles and Ricky's Journey life."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import json
import math
import os
import random
import time

import cairo
from gi.repository import GLib, Gdk, Gtk

from wibblet import core
from wibblet import friends
from wibblet import world

from wibblet.widgets.draw import CREAM, INK, PINK, YELLOW, hexc, hsv_rgb, rrect, star, stroke, text
from wibblet.widgets.weather import read_weather


# ---------------------------------------------------------------- the sky layer
class SkyLayer(Gtk.Window):
    """A full-screen, click-through layer between the desktop icons and the widgets:
    rain and clouds from the real weather, battery gloom, meadow critters, and doodles."""
    COLORS = ["ff5fa2", "ff9a3c", "ffd23f", "5ee27a", "3ec5ff", "a06bff", "ffffff", "2b2340", "rainbow"]
    SIZES = [6, 12, 22]

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr
        wa = mgr.wa
        self.W, self.H = wa.width, wa.height
        self.set_wmclass("wibblet-widget", "Wibblet-widget")
        self.set_title("Wibblet layer")
        self.set_decorated(False)
        self.set_app_paintable(True)
        self.set_resizable(False)
        self.set_keep_below(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_default_size(self.W, self.H)
        self.set_size_request(self.W, self.H)
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                             | Gdk.EventMask.POINTER_MOTION_MASK)
        self.area.connect("draw", self.on_draw)
        self.area.connect("button-press-event", self.on_press)
        self.area.connect("button-release-event", self.on_release)
        self.area.connect("motion-notify-event", self.on_motion)
        self.add(self.area)
        self.connect("realize", lambda *_: self.set_input(False))
        self.connect("delete-event", lambda *_: True)

        self.weather = read_weather()
        self.batt = core.battery()
        self.drops, self.splashes, self.clouds, self.critters, self.burst = [], [], [], [], []
        self.flash = 0.0
        self.t = 0.0
        self.next_critters = time.time() + random.uniform(40, 120)
        self.next_bolt = 0
        self.timer = None
        # doodles
        self.doodle_file = os.path.join(core.HOME, "doodles.png")
        self.ink = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.W, self.H)
        try:
            img = cairo.ImageSurface.create_from_png(self.doodle_file)
            c = cairo.Context(self.ink)
            c.set_source_surface(img, 0, 0)
            c.paint()
            self.has_ink = True
        except Exception:
            self.has_ink = False
        self.doodling = False
        self.color, self.size, self.eraser = 0, 1, False
        self.last_pt = None
        self.stroke_len = 0.0
        self.tool_hits = []
        self.life = world.Life(self.W, self.H, mgr.wa.y, text)
        self.story = None
        self.refresh_world()
        GLib.timeout_add_seconds(20, self.refresh_world)
        self.visit_seen = self._visit_mtime()
        GLib.timeout_add_seconds(3, self.check_visit)

    # ---- world state
    def refresh_world(self):
        w = read_weather()
        b = core.battery()
        was_charging = bool(self.batt and self.batt["status"] in ("Charging", "Full"))
        charging = bool(b and b["status"] in ("Charging", "Full"))
        if charging and not was_charging and self.batt:
            self.burst = [[random.uniform(0, self.W), random.uniform(0, self.H * 0.6), random.random(),
                           random.uniform(0, 6.28)] for _ in range(60)]
            self.burst_until = time.time() + 4
        self.weather, self.batt = w, b
        # Ricky's Journey: which place is on the wallpaper, and how far along the road he is
        try:
            with open(os.path.join(core.HOME, "place.json")) as f:
                place = json.load(f)["place"]
        except (OSError, ValueError, KeyError):
            place = "meadow"
        self.life.set_place(place)
        try:
            story = core.story_info()
        except Exception:
            story = None
        if story != self.story:
            self.story = story
            self.area.queue_draw()
        now = time.time()
        if place in world.CAST and not self.life.actors and now > self.life.next_episode:
            self.life.update(0.0, now)
        kind = w["kind"] if w else "clear"
        target = {"clear": 0, "cloudy": 4, "rain": 6, "storm": 7}[kind] + int(round(4 * self.gloom()))
        while len(self.clouds) < target:
            self.clouds.append({"x": random.uniform(-300, self.W), "y": random.uniform(20, self.H * 0.32),
                                "s": random.uniform(0.7, 1.4), "v": random.uniform(6, 16), "a": 0.0, "go": True})
        for i, c in enumerate(self.clouds):
            c["go"] = i < target
        self.ensure_timer()
        return True

    @staticmethod
    def _visit_mtime():
        try:
            return os.path.getmtime(os.path.join(core.HOME, "visit.json"))
        except OSError:
            return 0

    def check_visit(self):
        """A friend's Ricky arrived (written by Ricky's friends listener)."""
        m = self._visit_mtime()
        if m and m != self.visit_seen:
            self.visit_seen = m
            try:
                with open(os.path.join(core.HOME, "visit.json")) as f:
                    v = json.load(f)
                self.life.visit(v["name"], v["level"], v["msg"], friends.COLOURS[v["col"] % len(friends.COLOURS)])
                self.ensure_timer()
            except (OSError, ValueError, KeyError) as e:
                print("visit:", e, flush=True)
        return True

    def gloom(self):
        b = self.batt
        if not b or b["status"] in ("Charging", "Full") or b["hp"] >= 60:
            return 0.0
        return max(0.0, min(1.0, (60 - b["hp"]) / 50))

    def raining(self):
        return bool(self.weather and self.weather["kind"] in ("rain", "storm"))

    def busy(self):
        return (self.raining() or self.critters or self.flash > 0 or self.burst or self.life.active() or
                any(abs(c["a"] - (1 if c["go"] else 0)) > 0.01 for c in self.clouds))

    def ensure_timer(self):
        if self.timer is None and (self.busy() or self.clouds or self.sparkly()):
            self.timer = GLib.timeout_add(40 if self.busy() else 110, self.frame)

    def sparkly(self):
        w = self.weather
        return bool(w and w["kind"] == "clear" and w.get("is_day") and not self.gloom())

    # ---- animation
    def frame(self):
        self.timer = None
        dt = 0.04 if self.busy() else 0.11
        self.t += dt
        now = time.time()
        if self.raining():
            want = 260 if self.weather["kind"] == "storm" else 170
            while len(self.drops) < want:
                self.drops.append([random.uniform(-100, self.W), random.uniform(-self.H, 0),
                                   random.uniform(14, 26), random.uniform(900, 1300)])
            for d in self.drops:
                d[1] += d[3] * dt
                d[0] += d[3] * dt * 0.18
                if d[1] > self.H - random.uniform(0, 160):
                    if random.random() < 0.3:
                        self.splashes.append([d[0], d[1], 0.0])
                    d[0], d[1] = random.uniform(-100, self.W), random.uniform(-80, 0)
            if self.weather["kind"] == "storm" and now > self.next_bolt:
                self.next_bolt = now + random.uniform(6, 18)
                self.flash = 1.0
        else:
            self.drops = []
        self.splashes = [s for s in self.splashes if s[2] < 1]
        for s in self.splashes:
            s[2] += dt * 3
        self.flash = max(0.0, self.flash - dt * 2.5)
        for c in self.clouds:
            c["x"] += c["v"] * dt
            if c["x"] > self.W + 250:
                c["x"] = -300
            c["a"] += ((1 if c["go"] else 0) - c["a"]) * min(1, dt * 0.8)
        self.clouds = [c for c in self.clouds if c["go"] or c["a"] > 0.02]
        if self.burst and now > getattr(self, "burst_until", 0):
            self.burst = []
        self.life.update(dt, now)
        # meadow critters (Wibblet Land only; the journey places have their own life)
        if now > self.next_critters and not self.critters and self.life.place in (None, "meadow"):
            self.next_critters = now + random.uniform(180, 420)
            self.spawn_critters()
        for c in self.critters:
            if c["pause"] > 0:
                c["pause"] -= dt
            else:
                c["x"] += c["dir"] * c["v"] * dt
                c["ph"] += dt * 9
            if not c["greeted"] and len(self.critters) > 1 and c is self.critters[0]:
                other = self.critters[1]
                if abs(other["x"] - c["x"]) < 90:
                    for x in self.critters:
                        x["pause"], x["greeted"] = 2.6, True
                        x["say"] = random.choice(["hi!", "hey!", "hi Ricky!", "👋", "yo!", "hehe"])
            if c["pause"] <= 0:
                c["say"] = None
        self.critters = [c for c in self.critters if -120 < c["x"] < self.W + 120]
        self.area.queue_draw()
        self.ensure_timer()
        return False

    def spawn_critters(self):
        cols = ["ff7ac8", "ffd84d", "a07bff", "5bc8ff", "7ae08a"]
        n = random.choice([1, 2, 2])
        base = self.H - random.uniform(70, 130)
        for i in range(n):
            d = 1 if i == 0 else -1
            self.critters.append({"x": -80 if d > 0 else self.W + 80, "y": base + random.uniform(-10, 10),
                                  "dir": d, "v": random.uniform(60, 95), "ph": random.random() * 6,
                                  "col": hexc(random.choice(cols)), "s": random.uniform(0.8, 1.1),
                                  "pause": 0, "greeted": False, "say": None})
        self.ensure_timer()

    # ---- drawing
    def on_draw(self, _a, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        g = self.gloom()
        if g:
            grad = cairo.LinearGradient(0, 0, 0, self.H * 0.6)
            grad.add_color_stop_rgba(0, 0.25, 0.25, 0.35, 0.32 * g)
            grad.add_color_stop_rgba(1, 0.25, 0.25, 0.35, 0)
            cr.set_source(grad)
            cr.paint()
        if self.has_ink:
            cr.set_source_surface(self.ink, 0, 0)
            cr.paint()
        dark = 0.55 if self.raining() else 0.0
        dark = max(dark, 0.6 * g)
        for c in self.clouds:
            self.draw_cloud(cr, c, dark)
        if self.sparkly():
            for i in range(16):
                rnd = random.Random(i * 7)
                x, y = rnd.uniform(0, self.W), rnd.uniform(10, self.H * 0.4)
                a = max(0.0, math.sin(self.t * 1.7 + i * 1.3))
                star(cr, x, y, 5 + 4 * a, self.t * 0.5 + i)
                cr.set_source_rgba(1, 1, 0.85, 0.75 * a)
                cr.fill()
        if self.drops:
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_width(2.2)
            cr.set_source_rgba(0.62, 0.8, 1, 0.55)
            for x, y, ln, _v in self.drops:
                cr.move_to(x, y)
                cr.line_to(x + ln * 0.18, y + ln)
            cr.stroke()
            cr.set_line_width(1.6)
            for x, y, k in self.splashes:
                cr.save()
                cr.translate(x, y)
                cr.scale(1, 0.35)
                cr.arc(0, 0, 4 + k * 12, math.pi, 2 * math.pi)
                cr.restore()
                cr.set_source_rgba(0.75, 0.88, 1, 0.6 * (1 - k))
                cr.stroke()
        if self.flash > 0:
            cr.set_source_rgba(1, 1, 0.95, 0.35 * self.flash)
            cr.paint()
        for x, y, hue, rot in self.burst:
            star(cr, x, y, 8, rot + self.t)
            cr.set_source_rgba(*hsv_rgb((hue + self.t * 0.3) % 1), 0.9)
            cr.fill()
        for c in self.critters:
            self.draw_critter(cr, c)
        self.life.draw(cr, self.t)
        self.life.draw_journey(cr, self.story, self.t, self.life.active())
        if self.doodling:
            self.draw_toolbar(cr)
        return False

    def draw_cloud(self, cr, c, dark):
        a = c["a"]
        if a <= 0.01:
            return
        s = c["s"]
        x, y = c["x"], c["y"]
        puffs = ((0, 0, 46), (52, -18, 56), (110, 0, 44), (30, 22, 40), (84, 24, 42))
        cr.save()
        cr.translate(x, y)
        cr.scale(s, s)
        cr.push_group()
        for px, py, r in puffs:
            cr.arc(px, py, r + 5, 0, 2 * math.pi)
            cr.new_sub_path()
        cr.set_source_rgb(*INK)
        cr.fill()
        for px, py, r in puffs:
            cr.arc(px, py, r, 0, 2 * math.pi)
            cr.new_sub_path()
        v = 1 - 0.45 * dark
        cr.set_source_rgb(v, v, min(1, v + 0.06))
        cr.fill()
        cr.arc(20, -14, 14, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.5 * (1 - dark))
        cr.fill()
        cr.pop_group_to_source()
        cr.paint_with_alpha(0.92 * a)
        cr.restore()

    def draw_critter(self, cr, c):
        hop = abs(math.sin(c["ph"])) * 10 if c["pause"] <= 0 else 0
        cr.save()
        cr.translate(c["x"], c["y"] - hop)
        cr.scale(c["s"] * (1 if c["dir"] > 0 else -1), c["s"])
        cr.save()
        cr.translate(0, 26 + hop)
        cr.scale(1, 0.25)
        cr.arc(0, 0, 26, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(0, 0, 0, 0.15)
        cr.fill()
        cr.move_to(0, -24)
        cr.curve_to(0, -40, 8, -44, 10, -50)
        stroke(cr, 3)
        cr.arc(10, -52, 6, 0, 2 * math.pi)
        cr.set_source_rgb(*YELLOW)
        cr.fill_preserve()
        stroke(cr, 2.5)
        cr.move_to(-30, 20)
        cr.curve_to(-32, -34, 32, -34, 30, 20)
        cr.close_path()
        cr.set_source_rgb(*c["col"])
        cr.fill_preserve()
        stroke(cr, 3)
        for side in (-1, 1):
            cr.arc(side * 10 + 4, -2, 6, 0, 2 * math.pi)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            cr.arc(side * 10 + 6, -1, 3, 0, 2 * math.pi)
            cr.set_source_rgb(*INK)
            cr.fill()
        cr.arc(4, 8, 5, 0.3, math.pi - 0.3)
        stroke(cr, 2.5)
        cr.restore()
        if c.get("say"):
            bx, by = c["x"] - 30, c["y"] - 92
            rrect(cr, bx, by, 60, 28, 12)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, c["say"], c["x"], by + 5, "Sans Bold 10", INK, "center")

    # ---- doodle mode
    def set_input(self, full):
        r = cairo.Region(cairo.RectangleInt(0, 0, self.W, self.H)) if full else cairo.Region()
        self.input_shape_combine_region(r)

    def toggle_doodle(self):
        self.doodling = not self.doodling
        self.set_input(self.doodling)
        if not self.doodling:
            self.save_ink()
            self.mgr.toast("Doodles saved! ✏️ Press Super+Alt+D to draw again")
        else:
            self.mgr.toast("🎨 Doodle mode! Draw on your wallpaper. ✅ when done")
        core.sound("pop")
        self.area.queue_draw()
        return True

    def save_ink(self):
        if self.has_ink:
            self.ink.write_to_png(self.doodle_file)
        elif os.path.exists(self.doodle_file):
            os.remove(self.doodle_file)

    def draw_toolbar(self, cr):
        cr.set_source_rgba(*PINK, 0.9)  # dashed border so you know you're drawing
        cr.set_line_width(6)
        cr.set_dash([18, 12])
        cr.rectangle(3, 3, self.W - 6, self.H - 6)
        cr.stroke()
        cr.set_dash([])
        n = len(self.COLORS)
        bw = 46 * n + 46 * 3 + 56 * 3 + 60
        x0, y0 = (self.W - bw) / 2, self.H - 150
        rrect(cr, x0 + 4, y0 + 6, bw, 64, 24)
        cr.set_source_rgb(*INK)
        cr.fill()
        rrect(cr, x0, y0, bw, 64, 24)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        stroke(cr, 4)
        self.tool_hits = []
        x = x0 + 26
        for i, col in enumerate(self.COLORS):
            cr.arc(x + 14, y0 + 32, 15, 0, 2 * math.pi)
            if col == "rainbow":
                g = cairo.LinearGradient(x, y0, x + 28, y0 + 60)
                for k in range(6):
                    g.add_color_stop_rgb(k / 5, *hsv_rgb(k / 6))
                cr.set_source(g)
            else:
                cr.set_source_rgb(*hexc(col))
            cr.fill_preserve()
            stroke(cr, 4.5 if (i == self.color and not self.eraser) else 2)
            self.tool_hits.append((x, y0 + 10, 32, 44, ("color", i)))
            x += 46
        x += 10
        for i, sz in enumerate(self.SIZES):
            cr.arc(x + 14, y0 + 32, sz / 2 + 2, 0, 2 * math.pi)
            cr.set_source_rgb(*INK)
            cr.fill()
            if i == self.size:
                cr.arc(x + 14, y0 + 32, 19, 0, 2 * math.pi)
                stroke(cr, 2.5)
            self.tool_hits.append((x - 4, y0 + 10, 38, 44, ("size", i)))
            x += 46
        for label, act in (("🧽", "eraser"), ("🗑️", "wipe"), ("✅", "done")):
            rrect(cr, x, y0 + 12, 46, 40, 14)
            cr.set_source_rgb(*(YELLOW if (act == "eraser" and self.eraser) else (1, 1, 1)))
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, label, x + 23, y0 + 19, "Sans 15", INK, "center")
            self.tool_hits.append((x, y0 + 12, 46, 40, (act, None)))
            x += 56

    def on_press(self, _a, ev):
        if not self.doodling or ev.button != 1:
            return False
        for x, y, w, h, (act, arg) in self.tool_hits:
            if x <= ev.x <= x + w and y <= ev.y <= y + h:
                if act == "color":
                    self.color, self.eraser = arg, False
                elif act == "size":
                    self.size = arg
                elif act == "eraser":
                    self.eraser = not self.eraser
                elif act == "wipe":
                    c = cairo.Context(self.ink)
                    c.set_operator(cairo.OPERATOR_CLEAR)
                    c.paint()
                    self.has_ink = False
                elif act == "done":
                    self.toggle_doodle()
                core.sound("tick")
                self.area.queue_draw()
                return True
        self.last_pt = (ev.x, ev.y)
        self.paint_segment(ev.x, ev.y, ev.x + 0.1, ev.y + 0.1)
        return True

    def on_motion(self, _a, ev):
        if self.doodling and self.last_pt and ev.state & Gdk.ModifierType.BUTTON1_MASK:
            x0, y0 = self.last_pt
            self.paint_segment(x0, y0, ev.x, ev.y)
            self.last_pt = (ev.x, ev.y)
        return True

    def on_release(self, _a, ev):
        self.last_pt = None
        return True

    def paint_segment(self, x0, y0, x1, y1):
        c = cairo.Context(self.ink)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        w = self.SIZES[self.size] * (2.2 if self.eraser else 1)
        c.set_line_width(w)
        if self.eraser:
            c.set_operator(cairo.OPERATOR_CLEAR)
        else:
            col = self.COLORS[self.color]
            self.stroke_len += math.hypot(x1 - x0, y1 - y0)
            c.set_source_rgb(*(hsv_rgb((self.stroke_len / 600) % 1) if col == "rainbow" else hexc(col)))
        c.move_to(x0, y0)
        c.line_to(x1, y1)
        c.stroke()
        self.has_ink = True
        pad = w + 4
        self.area.queue_draw_area(int(min(x0, x1) - pad), int(min(y0, y1) - pad),
                                  int(abs(x1 - x0) + 2 * pad), int(abs(y1 - y0) + 2 * pad))
