"""How Ricky looks: body, outfits, dance poses, speech bubbles, particles and the HUD."""
import wibblet.pet  # noqa: F401  (GTK setup)
import math
import random
import time

import cairo
from gi.repository import Pango, PangoCairo

from wibblet import core

from wibblet.pet.config import BODY_R, FOOT_Y, OUTLINE, W, hsv


# ---------------------------------------------------------------- the pet
class Particle:
    def __init__(self, x, y, kind):
        self.x, self.y, self.kind = x, y, kind
        a = random.uniform(-math.pi, 0)
        sp = random.uniform(2, 6)
        self.vx, self.vy = math.cos(a) * sp, math.sin(a) * sp - 2
        self.life = 1.0
        self.color = hsv(random.random(), 0.7)
        self.rot = random.uniform(0, 6)

    def step(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.25
        self.rot += 0.2
        self.life -= 0.02
        return self.life > 0


class LookMixin:
    """How Ricky looks: body, outfits, dance poses, speech bubbles and the HUD."""

    MOVES = {  # move: how much energy the song needs for it
        "bounce": 0.0, "sway": 0.0, "shimmy": 0.25, "sidestep": 0.3, "robot": 0.35, "jump": 0.5, "spin": 0.6}

    def dance_pose(self):
        """Ricky's pose for this instant, locked to the song's beat."""
        b = self.beats
        n, p = b.beat()
        e = b.energy
        amp = 0.45 + 0.9 * e
        bar = n // 8  # a new move every two bars
        if bar != self.dance_bar:
            self.dance_bar = bar
            ok = [m for m, need in self.MOVES.items() if e >= need and m != self.dance_move] or ["sway"]
            self.dance_move = random.choice(ok)
            if self.dance_move in ("spin", "jump") and random.random() < 0.3:
                self.particles.append(Particle(W / 2, FOOT_Y - 60, "star"))
        m = self.dance_move
        hit = (1 - p) ** 3  # strongest right on the beat
        bob = squash = rot = lift = dx = 0.0
        if m == "bounce":
            bob = abs(math.sin(math.pi * p)) * 16 * amp
            squash = 0.13 * hit * amp
        elif m == "sway":
            rot = 0.3 * amp * math.sin(math.pi * (n + p))
            bob = abs(math.sin(math.pi * p)) * 7
        elif m == "shimmy":
            rot = 0.13 * amp * math.sin(p * 2 * math.pi * 4)
            bob = hit * 9
            squash = 0.06 * math.sin(p * 2 * math.pi * 2)
        elif m == "sidestep":
            dx = 16 * amp * math.sin(math.pi * (n + p))
            bob = abs(math.sin(math.pi * p)) * 10
            rot = 0.12 * math.sin(math.pi * (n + p))
        elif m == "robot":
            side = 1 if n % 4 < 2 else -1
            rot = 0.26 * amp * side * min(1.0, p / 0.12)
            bob = 6 if n % 2 else 0
        elif m == "jump":
            if n % 2 == 0:
                lift = math.sin(math.pi * p) * 42 * amp
                squash = -0.1 * math.sin(math.pi * p)
            else:
                squash = 0.14 * hit
        elif m == "spin":
            k = ((n % 4) + p) / 4
            if n % 8 < 4:
                rot = k * 2 * math.pi
                lift = math.sin(k * math.pi) * 20
            else:
                bob = abs(math.sin(math.pi * p)) * 14 * amp
        squash += 0.08 * b.hit  # a little squish on every kick drum
        return bob, squash, rot, lift, dx

    # ---------- drawing
    def on_draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        unlocked = core.unlocked(self.level)
        t = self.t

        # pose
        bob, squash, rot, lift, dx = 0.0, 0.0, 0.0, 0.0, 0.0
        if self.mode == "walk":
            bob = abs(math.sin(t * 8)) * 6
            squash = math.sin(t * 16) * 0.04
        elif self.mode == "sleep":
            squash = math.sin(t * 1.5) * 0.05 + 0.08
        elif self.mode == "eat":
            squash = math.sin(t * 20) * 0.08
        elif self.mode == "hop":
            squash = -0.12  # stretched mid-jump
        elif self.mode == "dance" and self.beats.alive():
            bob, squash, rot, lift, dx = self.dance_pose()
        elif self.mode == "dance":
            beat = t * 2 * math.pi * 1.9  # ~114 bpm bounce (until we can hear the song)
            bob = abs(math.sin(beat / 2)) * 14
            rot = math.sin(beat / 2) * 0.28
            squash = math.cos(beat) * 0.07
        else:
            squash = math.sin(t * 2.5) * 0.03
        if self.trick:
            k = (t - self.trick_start) / 1.3
            if self.trick in ("spin", "flip"):
                lift = math.sin(k * math.pi) * 45
                rot = k * 2 * math.pi * (1 if self.trick == "spin" else -1)
            elif self.trick == "jump":
                lift = math.sin(k * math.pi) * 35
                squash = -0.12 * math.sin(k * math.pi)
            elif self.trick == "dance":
                rot = math.sin(k * math.pi * 6) * 0.35
                bob = abs(math.sin(k * math.pi * 6)) * 12

        cx, cy = W / 2 + dx, FOOT_Y - BODY_R - bob - lift

        if "sparkles" in unlocked:
            for i in range(5):
                a = t * 1.5 + i * 2 * math.pi / 5
                self._star(cr, cx + math.cos(a) * 58, cy + math.sin(a) * 22 - 10, 5,
                           hsv((i / 5 + t * 0.1) % 1, 0.5), 0.9)

        # shadow
        cr.save()
        cr.translate(cx, FOOT_Y + 2)
        cr.scale(1, 0.25)
        cr.arc(0, 0, BODY_R * (1 - lift / 120), 0, 2 * math.pi)
        cr.set_source_rgba(0, 0, 0, 0.18)
        cr.fill()
        cr.restore()

        cr.save()
        cr.translate(cx, cy)
        cr.rotate(rot)
        if self.dir < 0:
            cr.scale(-1, 1)
        self._draw_body(cr, squash, unlocked)
        cr.restore()

        if self.mode == "sleep":
            for i in range(3):
                ph = (t * 0.6 + i / 3) % 1
                self._text(cr, "z" if i < 2 else "Z", cx + 30 + ph * 30, cy - 40 - ph * 50,
                           f"Sans Bold {10 + i * 4}", (0.4, 0.4, 0.9, 1 - ph))
        if self.mode == "eat":
            self._text(cr, "🍪", cx + 28, cy - 5, "Sans 18", (0, 0, 0, 1))
        if self.mode == "dance":
            n_, p_ = self.beats.beat() if self.beats.alive() else (0, t * 0.9)
            for i in range(3):
                ph = (((n_ + p_) * 0.5) + i / 3) % 1 if self.beats.alive() else (t * 0.45 + i / 3) % 1
                side = 1 if i % 2 else -1
                self._text(cr, "♪♫♬"[i], cx + side * (40 + ph * 20), cy - 30 - ph * 60,
                           "Sans Bold 16", (*hsv((i / 3 + t * 0.2) % 1, 0.7, 0.9), 1 - ph))
        if self.weather and self.weather.get("kind") in ("rain", "storm") and self.mode not in ("sleep",):
            self._umbrella(cr, cx, cy - BODY_R - 34 - (8 if self.outfit or self._has_hat(unlocked) else 0))
        if self.focusing:
            self._round_rect(cr, cx + 30, cy - 18, 58, 26, 8)
            cr.set_source_rgb(1, 0.95, 0.75)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            self._text(cr, "🤫 Focus", cx + 35, cy - 14, "Sans Bold 8.5", (*OUTLINE, 1))

        for p in self.particles:
            if p.kind == "star":
                self._star(cr, p.x, p.y, 6, (1, 0.85, 0.2), p.life)
            else:
                cr.save()
                cr.translate(p.x, p.y)
                cr.rotate(p.rot)
                cr.rectangle(-4, -2, 8, 4)
                cr.set_source_rgba(*p.color, p.life)
                cr.fill()
                cr.restore()

        if self.hovered and not self.bubble:
            self._hud(cr)
        if self.bubble:
            self._bubble(cr, self.bubble, cx, cy - BODY_R - (22 if self._has_hat(unlocked) else 6))

    def _helmet_brows(self, cr):
        # serious guard eyebrows
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        for side in (-1, 1):
            cr.move_to(side * 5, -15)
            cr.line_to(side * 19, -19)
            cr.stroke()

    def _umbrella(self, cr, cx, top):
        cr.save()
        cr.translate(cx + 6, top)
        cr.rotate(math.sin(self.t * 1.5) * 0.08)
        cr.move_to(0, -6)
        cr.line_to(0, 46)
        cr.curve_to(0, 54, -8, 54, -8, 47)
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()
        cr.move_to(-52, 4)
        cr.curve_to(-48, -40, 48, -40, 52, 4)
        for k in range(4):  # scalloped edge
            x0 = 52 - k * 26
            cr.curve_to(x0 - 6, -6, x0 - 20, -6, x0 - 26, 4)
        cr.close_path()
        cr.set_source_rgb(1, 0.37, 0.64)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()
        for x in (-26, 0, 26):
            cr.move_to(0, -28)
            cr.curve_to(x * 0.5, -20, x * 0.9, -8, x, 4)
        cr.set_line_width(2)
        cr.stroke()
        cr.arc(0, -30, 3.5, 0, 2 * math.pi)
        cr.set_source_rgb(1, 0.85, 0.2)
        cr.fill()
        # raindrops bouncing off
        for i in range(3):
            ph = (self.t * 1.4 + i / 3) % 1
            cr.arc(-60 + i * 60 + ph * 10, 10 + ph * 30, 2.5, 0, 2 * math.pi)
            cr.set_source_rgba(0.35, 0.6, 1, 1 - ph)
            cr.fill()
        cr.restore()

    def _outfit(self, cr, top):
        o = self.outfit
        cr.set_line_width(2.5)
        if o == "santa":
            cr.save()
            cr.translate(4, top + 4)
            cr.move_to(-26, 0)
            cr.curve_to(-20, -34, 10, -44, 30, -28)
            cr.line_to(22, -20)
            cr.curve_to(10, -22, 20, -6, 26, 0)
            cr.close_path()
            cr.set_source_rgb(0.9, 0.15, 0.2)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            self._round_rect(cr, -30, -6, 60, 12, 6)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.arc(32, -28, 7, 0, 2 * math.pi)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.restore()
        elif o == "straw":
            cr.save()
            cr.translate(0, top + 6)
            cr.scale(1, 0.32)
            cr.arc(0, 0, 44, 0, 2 * math.pi)
            cr.restore()
            cr.set_source_rgb(0.98, 0.82, 0.38)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.move_to(-20, top + 4)
            cr.curve_to(-20, top - 24, 20, top - 24, 20, top + 4)
            cr.set_source_rgb(0.98, 0.82, 0.38)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.rectangle(-20, top - 4, 40, 6)
            cr.set_source_rgb(0.15, 0.6, 0.3)
            cr.fill()
        elif o == "flag":
            cr.move_to(30, 20)
            cr.line_to(42, -46)
            cr.set_source_rgb(0.45, 0.3, 0.2)
            cr.set_line_width(3.5)
            cr.stroke()
            wave_ = math.sin(self.t * 5) * 3
            cols = [(0.81, 0.07, 0.15), (0.99, 0.82, 0.09), (0, 0.42, 0.25)]
            for i, c in enumerate(cols):
                cr.move_to(42, -46 + i * 9)
                cr.curve_to(54, -48 + i * 9 + wave_, 64, -44 + i * 9 - wave_, 76, -46 + i * 9)
                cr.line_to(76, -37 + i * 9)
                cr.curve_to(64, -35 + i * 9 - wave_, 54, -39 + i * 9 + wave_, 42, -37 + i * 9)
                cr.close_path()
                cr.set_source_rgb(*c)
                cr.fill()
            self._star(cr, 59, -32, 4, (0, 0, 0), 1)
            self._outfit_party(cr, top, (0.99, 0.82, 0.09))
        elif o == "newyear":
            self._outfit_party(cr, top, (0.75, 0.55, 1))
        elif o == "hearts":
            for side in (-1, 1):
                x, y = side * 12, -8
                cr.move_to(x, y + 7)
                cr.curve_to(x - 13, y - 2, x - 5, y - 12, x, y - 4)
                cr.curve_to(x + 5, y - 12, x + 13, y - 2, x, y + 7)
                cr.set_source_rgb(1, 0.3, 0.5)
                cr.fill_preserve()
                cr.set_source_rgb(*OUTLINE)
                cr.set_line_width(2)
                cr.stroke()
        elif o == "witch":
            cr.move_to(-30, top + 6)
            cr.line_to(30, top + 6)
            cr.line_to(14, top + 2)
            cr.line_to(10, top - 40)
            cr.line_to(-14, top + 2)
            cr.close_path()
            cr.set_source_rgb(0.35, 0.2, 0.55)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.stroke()
            cr.rectangle(-13, top - 6, 26, 6)
            cr.set_source_rgb(1, 0.6, 0.15)
            cr.fill()

    def _outfit_party(self, cr, top, col):
        cr.save()
        cr.translate(-10, top + 2)
        cr.rotate(-0.3)
        cr.move_to(-12, 0)
        cr.line_to(0, -32)
        cr.line_to(12, 0)
        cr.close_path()
        cr.set_source_rgb(*col)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(2.5)
        cr.stroke()
        cr.arc(0, -33, 4, 0, 2 * math.pi)
        cr.set_source_rgb(1, 0.4, 0.6)
        cr.fill()
        cr.restore()

    def _has_hat(self, unlocked):
        return bool(self.outfit) or any(k in unlocked for k in ("party_hat", "crown", "wizard"))

    def _draw_body(self, cr, squash, unlocked):
        r, g, b = self.skin()
        sad = self.hungry()
        sleeping = self.mode == "sleep"
        t = self.t
        walk = self.mode == "walk" and not self.trick

        # feet
        for side in (-1, 1):
            step = math.sin(t * 8 + (0 if side < 0 else math.pi)) * 5 if walk else 0
            cr.save()
            cr.translate(side * 16 + step, BODY_R - 2)
            cr.scale(1, 0.6)
            cr.arc(0, 0, 10, 0, 2 * math.pi)
            cr.restore()
            cr.set_source_rgb(r * 0.75, g * 0.75, b * 0.75)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()

        ch = self.character()
        sx, sy, eye_dy = ch["sx"], ch["sy"], ch["eye_y"] + 6
        self._creature_back(cr, ch["head"], (r, g, b), squash, t)

        # antenna
        wob = math.sin(t * 4) * 6
        if ch["head"] == "antenna":
            cr.move_to(0, -BODY_R * (1 - squash) + 2)
            cr.curve_to(0, -BODY_R - 14, wob, -BODY_R - 18, wob * 1.4, -BODY_R - 26)
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(3)
            cr.stroke()
            cr.arc(wob * 1.4, -BODY_R - 28, 6, 0, 2 * math.pi)
            cr.set_source_rgb(1, 0.85, 0.2)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()

        # body
        cr.save()
        cr.scale((1 + squash) * sx, (1 - squash) * sy)
        cr.move_to(-BODY_R, 8)
        cr.curve_to(-BODY_R, -BODY_R * 1.25, BODY_R, -BODY_R * 1.25, BODY_R, 8)
        cr.curve_to(BODY_R, BODY_R * 1.0, -BODY_R, BODY_R * 1.0, -BODY_R, 8)
        cr.close_path()
        cr.restore()
        grad = cairo.LinearGradient(0, -BODY_R, 0, BODY_R)
        grad.add_color_stop_rgb(0, min(1, r + 0.15), min(1, g + 0.15), min(1, b + 0.15))
        grad.add_color_stop_rgb(1, r * 0.85, g * 0.85, b * 0.85)
        cr.set_source(grad)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()

        # shine
        cr.save()
        cr.translate(-14, -18)
        cr.rotate(-0.5)
        cr.scale(1, 0.55)
        cr.arc(0, 0, 9, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(1, 1, 1, 0.7)
        cr.fill()

        if ch["head"] == "sprout":
            self._sprout(cr, squash, sy, t)

        # cheeks
        for side in (-1, 1):
            cr.arc(side * 22 * sx, 6, 6, 0, 2 * math.pi)
            cr.set_source_rgba(1, 0.4, 0.55, 0.45)
            cr.fill()
        self._creature_face(cr, ch["head"])

        cr.save()
        cr.translate(0, eye_dy)  # eyes (and shades) sit higher on some creatures

        # eyes
        blinking = time.time() > self.blink_at
        if time.time() > self.blink_at + 0.15:
            self.blink_at = time.time() + random.uniform(2.5, 5)
        cr.set_source_rgb(*OUTLINE)
        if sleeping or blinking or self.mode == "eat":
            cr.set_line_width(3)
            for side in (-1, 1):
                cr.arc(side * 12, -6, 6, 0.2, math.pi - 0.2)
                cr.stroke()
        elif self.trick:
            cr.set_line_width(3)
            for side in (-1, 1):  # happy ^ ^ eyes
                cr.move_to(side * 12 - 6, -4)
                cr.line_to(side * 12, -10)
                cr.line_to(side * 12 + 6, -4)
                cr.stroke()
        else:
            for side in (-1, 1):
                cr.save()
                cr.translate(side * 12, -6)
                cr.scale(1, 1.25)
                cr.arc(0, 0, 7, 0, 2 * math.pi)
                cr.restore()
                cr.set_source_rgb(1, 1, 1)
                cr.fill_preserve()
                cr.set_source_rgb(*OUTLINE)
                cr.set_line_width(2)
                cr.stroke()
                cr.arc(side * 12 + 2.5, -5, 4, 0, 2 * math.pi)
                cr.fill()
                cr.arc(side * 12 + 4, -7, 1.4, 0, 2 * math.pi)
                cr.set_source_rgb(1, 1, 1)
                cr.fill()
                cr.set_source_rgb(*OUTLINE)
            if sad:
                cr.set_line_width(2.5)
                for side in (-1, 1):
                    cr.move_to(side * 6, -17)
                    cr.line_to(side * 18, -14)
                    cr.stroke()
        if "shades" in unlocked and not sleeping:
            self._shades(cr)
        cr.restore()

        # mouth
        cr.save()
        if ch["head"] == "frog":
            cr.scale(1.7, 1)
        cr.set_line_width(2.5)
        cr.set_source_rgb(*OUTLINE)
        if self.trick or self.mode == "eat":
            cr.arc(0, 8, 7, 0, math.pi)
            cr.close_path()
            cr.fill_preserve()
            cr.stroke()
            cr.arc(0, 12, 3.5, 0, math.pi)
            cr.set_source_rgb(1, 0.45, 0.55)
            cr.fill()
        elif sleeping:
            cr.arc(0, 11, 3, 0, 2 * math.pi)
            cr.stroke()
        elif sad:
            cr.move_to(-7, 14)
            cr.curve_to(-3, 8, 3, 8, 7, 14)
            cr.stroke()
        else:
            cr.arc(0, 6, 6, 0.3, math.pi - 0.3)
            cr.stroke()
        cr.restore()

        top = -BODY_R * 1.05 * sy - (16 if ch["head"] == "frog" else 0)
        if self.outfit:
            self._outfit(cr, top)
            if self.focusing:
                self._helmet_brows(cr)
            return
        if self.focusing:
            self._helmet_brows(cr)
        self._hat(cr, top, unlocked)

    def _shades(self, cr):
        cr.set_source_rgba(0.08, 0.08, 0.12, 0.92)
        for side in (-1, 1):
            cr.rectangle(side * 12 - 9, -12, 18, 11)
        cr.fill()
        cr.move_to(-3, -8)
        cr.line_to(3, -8)
        cr.set_line_width(2)
        cr.stroke()
        cr.set_source_rgba(1, 1, 1, 0.6)
        cr.move_to(-18, -10)
        cr.line_to(-13, -10)
        cr.move_to(6, -10)
        cr.line_to(11, -10)
        cr.stroke()

    def _hat(self, cr, top, unlocked):
        if "wizard" in unlocked:
            cr.move_to(-26, top + 6)
            cr.line_to(8, top - 42)
            cr.line_to(24, top + 6)
            cr.close_path()
            cr.set_source_rgb(0.45, 0.25, 0.85)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            self._star(cr, 2, top - 14, 6, (1, 0.9, 0.3), 1)
        elif "crown" in unlocked:
            cr.move_to(-18, top + 4)
            for px, py in ((-18, top - 14), (-9, top - 4), (0, top - 18), (9, top - 4), (18, top - 14), (18, top + 4)):
                cr.line_to(px, py)
            cr.close_path()
            cr.set_source_rgb(1, 0.8, 0.15)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            for px in (-9, 0, 9):
                cr.arc(px, top - 1, 2.5, 0, 2 * math.pi)
                cr.set_source_rgb(0.95, 0.2, 0.4)
                cr.fill()
        elif "party_hat" in unlocked:
            cr.save()
            cr.translate(12, top + 2)
            cr.rotate(0.35)
            cr.move_to(-12, 0)
            cr.line_to(0, -30)
            cr.line_to(12, 0)
            cr.close_path()
            cr.set_source_rgb(1, 0.35, 0.6)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(2.5)
            cr.stroke()
            cr.arc(0, -31, 4, 0, 2 * math.pi)
            cr.set_source_rgb(1, 0.9, 0.2)
            cr.fill()
            cr.restore()

    # ---------------------------------------------------------------- creatures (characters.py)
    def _outlined(self, cr, rgb, lw=2.5):
        cr.set_source_rgb(*rgb)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(lw)
        cr.stroke()

    def _creature_back(self, cr, head, rgb, squash, t):
        """What sits behind the body: ears, a tail, eye bumps."""
        r, g, b = rgb
        dark = (r * 0.85, g * 0.85, b * 0.85)
        top = -BODY_R * (1 - squash)
        if head == "cat":
            twitch = max(0.0, math.sin(t * 0.9)) ** 30 * 0.25  # a flick every few seconds
            for side in (-1, 1):
                cr.save()
                cr.translate(side * 17, top + 12)
                cr.rotate(side * (0.25 + (twitch if side > 0 else 0)))
                cr.move_to(-11, 4)
                cr.line_to(0, -24)
                cr.line_to(11, 4)
                cr.close_path()
                self._outlined(cr, rgb)
                cr.move_to(-5, 0)
                cr.line_to(0, -14)
                cr.line_to(5, 0)
                cr.close_path()
                cr.set_source_rgba(1, 0.55, 0.65, 0.8)
                cr.fill()
                cr.restore()
            sway = math.sin(t * 2) * 5
            cr.move_to(-24, 22)
            cr.curve_to(-50, 26, -56, 4 + sway, -44, -10 + sway)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(12)
            cr.stroke_preserve()
            cr.set_source_rgb(*dark)
            cr.set_line_width(7)
            cr.stroke()
            cr.set_line_cap(cairo.LINE_CAP_BUTT)
        elif head == "bunny":
            flop = math.sin(t * 1.7) * 0.06
            for side in (-1, 1):
                cr.save()
                cr.translate(side * 12, top + 6)
                cr.rotate(side * (0.18 + (0.35 if side > 0 else 0) + flop))  # one ear flops a bit
                cr.save()
                cr.scale(0.36, 1)
                cr.arc(0, -22, 24, 0, 2 * math.pi)
                cr.restore()
                self._outlined(cr, rgb)
                cr.save()
                cr.scale(0.18, 1)
                cr.arc(0, -20, 18, 0, 2 * math.pi)
                cr.restore()
                cr.set_source_rgba(1, 0.6, 0.72, 0.8)
                cr.fill()
                cr.restore()
        elif head == "frog":
            for side in (-1, 1):
                cr.arc(side * 13, -27, 14, 0, 2 * math.pi)
                self._outlined(cr, (min(1, r + 0.08), min(1, g + 0.08), min(1, b + 0.08)), 3)

    def _sprout(self, cr, squash, sy, t):
        sway = math.sin(t * 2.2) * 0.18
        base = -BODY_R * (1 - squash) * sy * 0.97
        cr.save()
        cr.translate(0, base)
        cr.rotate(sway)
        cr.move_to(0, 2)
        cr.curve_to(1, -6, -1, -10, 0, -16)
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(3)
        cr.stroke()
        for side in (-1, 1):
            cr.save()
            cr.translate(0, -16)
            cr.rotate(side * 0.6)
            cr.move_to(0, 0)
            cr.curve_to(side * 6, -12, side * 18, -12, side * 22, -2)
            cr.curve_to(side * 14, 4, side * 6, 4, 0, 0)
            cr.close_path()
            self._outlined(cr, (0.35, 0.8, 0.4))
            cr.move_to(side * 3, -1)
            cr.line_to(side * 15, -3)
            cr.set_source_rgba(1, 1, 1, 0.5)
            cr.set_line_width(1.5)
            cr.stroke()
            cr.restore()
        cr.restore()

    def _creature_face(self, cr, head):
        """Little face extras: a cat's nose and whiskers, a bunny's nose."""
        if head in ("cat", "bunny"):
            cr.move_to(-3.5, 0)
            cr.line_to(3.5, 0)
            cr.line_to(0, 3.5)
            cr.close_path()
            cr.set_source_rgb(1, 0.5, 0.62)
            cr.fill_preserve()
            cr.set_source_rgb(*OUTLINE)
            cr.set_line_width(1.5)
            cr.stroke()
        if head == "cat":
            cr.set_source_rgba(*OUTLINE, 0.8)
            cr.set_line_width(1.6)
            for side in (-1, 1):
                for k in (-1, 1):
                    cr.move_to(side * 26, 4 + k * 2)
                    cr.line_to(side * 44, 1 + k * 6)
            cr.stroke()

    def _star(self, cr, x, y, r, rgb, alpha):
        cr.save()
        cr.translate(x, y)
        cr.rotate(self.t)
        for i in range(10):
            rr = r if i % 2 == 0 else r * 0.45
            a = i * math.pi / 5 - math.pi / 2
            (cr.move_to if i == 0 else cr.line_to)(math.cos(a) * rr, math.sin(a) * rr)
        cr.close_path()
        cr.set_source_rgba(*rgb, alpha)
        cr.fill()
        cr.restore()

    def _layout(self, cr, text, font, width=None):
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription(font))
        if width:
            layout.set_width(width * Pango.SCALE)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_text(text, -1)
        return layout

    def _text(self, cr, text, x, y, font, rgba):
        layout = self._layout(cr, text, font)
        cr.move_to(x, y)
        cr.set_source_rgba(*rgba)
        PangoCairo.show_layout(cr, layout)

    def _round_rect(self, cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()

    def _bubble(self, cr, text, cx, bottom):
        layout = self._layout(cr, text, "Sans Bold 9.5", width=W - 36)
        _ink, logical = layout.get_pixel_extents()
        tw, th, tx = logical.width, logical.height, logical.x
        bw, bh = tw + 22, th + 16
        bx = max(2, min(W - bw - 2, cx - bw / 2))
        by = max(2, bottom - bh - 12)
        self._round_rect(cr, bx, by, bw, bh, 12)
        cr.move_to(cx - 8, by + bh - 1)
        cr.line_to(cx + 2, by + bh + 11)
        cr.line_to(cx + 9, by + bh - 1)
        cr.set_source_rgb(1, 1, 1)
        cr.fill_preserve()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(2.5)
        cr.stroke()
        self._round_rect(cr, bx + 2, by + 2, bw - 4, bh - 3, 10)  # hide the tail seam
        cr.set_source_rgb(1, 1, 1)
        cr.fill()
        cr.move_to(bx + (bw - tw) / 2 - tx, by + 8)
        cr.set_source_rgb(*OUTLINE)
        PangoCairo.show_layout(cr, layout)

    def _hud(self, cr):
        p = self.public
        bx, by, bw = 30, 8, W - 60
        self._round_rect(cr, bx, by, bw, 46, 10)
        cr.set_source_rgba(0.17, 0.13, 0.25, 0.88)
        cr.fill()
        self._text(cr, f"⭐ Lv {p['level']} {p['rank']}", bx + 10, by + 4, "Sans Bold 9", (1, 1, 1, 1))
        # xp bar
        self._round_rect(cr, bx + 10, by + 22, bw - 20, 7, 3.5)
        cr.set_source_rgba(1, 1, 1, 0.2)
        cr.fill()
        if p["pct"] > 0:
            grad = cairo.LinearGradient(bx + 10, 0, bx + bw - 10, 0)
            for i in range(6):
                grad.add_color_stop_rgb(i / 5, *hsv(i / 6, 0.6))
            self._round_rect(cr, bx + 10, by + 22, max(7, (bw - 20) * p["pct"] / 100), 7, 3.5)
            cr.set_source(grad)
            cr.fill()
        b = p.get("battery")
        if b:
            col = (0.4, 1, 0.5) if b["hp"] > 50 else (1, 0.8, 0.2) if b["hp"] > 20 else (1, 0.3, 0.3)
            self._text(cr, f"👾 HP {b['hp']}%", bx + 10, by + 30, "Sans Bold 7.5", (*col, 1))
