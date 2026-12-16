#!/usr/bin/env python3
"""Render the Wibblet launch commercial: real pet art (wibblet/pet/look.py), real screenshots, original music.

    python3 docs/promo/make_promo.py              # both cuts: vertical 1080x1920 and landscape 1920x1080
    python3 docs/promo/make_promo.py --vertical   # just one
    python3 docs/promo/make_promo.py --frame 12.3 # write one still (for checking a moment)

Everything here is made by this script: no stock footage, no samples, no third-party music.
Output: docs/promo/out/
"""
import math
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "out")
sys.path.insert(0, ROOT)

# Fredoka (bundled with the start page) without installing it anywhere
_conf = os.path.join(tempfile.gettempdir(), "wibblet-promo-fonts.conf")
with open(_conf, "w") as f:
    f.write(f'<?xml version="1.0"?><fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
            f'<dir>{ROOT}/wibblet/startpage/fonts</dir></fontconfig>')
os.environ["FONTCONFIG_FILE"] = _conf

import wibblet.pet  # noqa: E402,F401  (sets up gi versions)
import cairo  # noqa: E402
import gi  # noqa: E402
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402
from wibblet.pet.look import BODY_R  # noqa: E402
from wibblet.pet.pick_ui import Preview  # noqa: E402

FPS = 30
DUR = 32.0
BPM = 120
BEAT = 60 / BPM

INK = (0.13, 0.09, 0.22)
WHITE = (1, 1, 1)
PINK = (1.0, 0.42, 0.72)
CYAN = (0.36, 0.84, 1.0)
YELLOW = (1.0, 0.85, 0.3)
GREEN = (0.45, 0.9, 0.55)
PURPLE = (0.62, 0.45, 1.0)


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, start, length):
    return clamp((t - start) / length)


def out_cubic(x):
    return 1 - (1 - x) ** 3


def out_back(x, s=1.9):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def in_out(x):
    return x * x * (3 - 2 * x)


def window(t, a, b, fade=0.25):
    """1 inside [a, b], fading in and out at the edges."""
    return clamp((t - a) / fade) * clamp((b - t) / fade)


# ---------------------------------------------------------------- drawing helpers
def text(cr, s, x, y, size, color=WHITE, weight="Bold", align="center", alpha=1.0, scale=1.0,
         width=None, shadow=True, family="Fredoka"):
    if alpha <= 0.01 or scale <= 0.01:
        return 0
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription(f"{family} {weight} {size}"))
    layout.set_markup(s, -1)
    if width:
        layout.set_width(int(width * Pango.SCALE))
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
    layout.set_alignment({"center": Pango.Alignment.CENTER, "left": Pango.Alignment.LEFT,
                          "right": Pango.Alignment.RIGHT}[align])
    ink, log = layout.get_pixel_extents()
    w, h = log.width, log.height
    ox = {"center": -w / 2, "left": 0, "right": -w}[align]
    if width and align == "center":
        ox = -width / 2
    cr.save()
    cr.translate(x, y)
    cr.scale(scale, scale)
    if shadow:
        cr.move_to(ox + size * 0.06, -h / 2 + size * 0.1)
        cr.set_source_rgba(0.05, 0.02, 0.12, 0.55 * alpha)
        PangoCairo.show_layout(cr, layout)
    cr.move_to(ox, -h / 2)
    cr.set_source_rgba(*color, alpha)
    PangoCairo.show_layout(cr, layout)
    cr.restore()
    return w


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def pill(cr, cx, cy, w, h, fill, alpha=1.0, outline=INK, lw=5):
    rrect(cr, cx - w / 2, cy - h / 2, w, h, h / 2)
    cr.set_source_rgba(*fill, alpha)
    cr.fill_preserve()
    cr.set_line_width(lw)
    cr.set_source_rgba(*outline, alpha)
    cr.stroke()


def measure(cr, s, size, weight="SemiBold", family="Fredoka"):
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription(f"{family} {weight} {size}"))
    layout.set_markup(s, -1)
    return layout.get_pixel_extents()[1].width


def tag(cr, msg, x, y, size, col, alpha=1.0, pop=1.0, pad=None):
    """A pill that fits its text."""
    if alpha <= 0.01:
        return
    pad = pad or size * 1.1
    w = measure(cr, msg, size) + pad * 2
    h = size * 2.4
    cr.save()
    cr.translate(x, y)
    cr.scale(pop, pop)
    pill(cr, 0, 0, w, h, col, alpha)
    text(cr, msg, 0, 0, size, INK, "SemiBold", alpha=alpha, shadow=False)
    cr.restore()


def bubble(cr, cx, cy, w, h, msg, size, alpha=1.0, scale=1.0, tail=(0, 1)):
    if alpha <= 0.01:
        return
    cr.save()
    cr.translate(cx, cy)
    cr.scale(scale, scale)
    cr.push_group()
    rrect(cr, -w / 2, -h / 2, w, h, 34)
    tx = tail[0] * w * 0.3
    cr.move_to(tx - 26, h / 2 - 2)
    cr.line_to(tx + 6, h / 2 + 46)
    cr.line_to(tx + 26, h / 2 - 2)
    cr.close_path()
    cr.set_source_rgb(1, 1, 1)
    cr.fill_preserve()
    cr.set_line_width(6)
    cr.set_source_rgb(*INK)
    cr.stroke()
    text(cr, msg, 0, 0, size, INK, "SemiBold", width=w - 60, shadow=False)
    cr.pop_group_to_source()
    cr.paint_with_alpha(alpha)
    cr.restore()


_img_cache = {}


def image(path):
    if path not in _img_cache:
        if path.endswith(".png"):
            _img_cache[path] = cairo.ImageSurface.create_from_png(path)
        else:
            from PIL import Image
            tmp = os.path.join(tempfile.gettempdir(), "wibblet-promo-" + os.path.basename(path) + ".png")
            Image.open(path).convert("RGB").save(tmp)
            _img_cache[path] = cairo.ImageSurface.create_from_png(tmp)
    return _img_cache[path]


def card(cr, path, cx, cy, w, alpha=1.0, crop=None, zoom=1.0, pan=(0.5, 0.5), radius=36, tilt=0.0):
    """A screenshot on a rounded card with a shadow. crop=(x, y, w, h) in image pixels."""
    if alpha <= 0.01:
        return 0
    img = image(path)
    cx0, cy0, cw, ch = crop or (0, 0, img.get_width(), img.get_height())
    h = w * ch / cw
    cr.save()
    cr.translate(cx, cy)
    cr.rotate(tilt)
    cr.push_group()
    rrect(cr, -w / 2 + 14, -h / 2 + 26, w, h, radius)
    cr.set_source_rgba(0.02, 0, 0.08, 0.5)
    cr.fill()
    rrect(cr, -w / 2, -h / 2, w, h, radius)
    cr.save()
    cr.clip()
    s = w / cw * zoom
    vis_w, vis_h = cw / zoom, ch / zoom
    sx = cx0 + (cw - vis_w) * pan[0]
    sy = cy0 + (ch - vis_h) * pan[1]
    cr.translate(-w / 2, -h / 2)
    cr.scale(s, s)
    cr.set_source_surface(img, -sx, -sy)
    cr.get_source().set_filter(cairo.FILTER_BEST)
    cr.paint()
    cr.restore()
    rrect(cr, -w / 2, -h / 2, w, h, radius)
    cr.set_line_width(7)
    cr.set_source_rgb(*INK)
    cr.stroke()
    cr.pop_group_to_source()
    cr.paint_with_alpha(alpha)
    cr.restore()
    return h


PETS = {}


def pet(cr, kind, x, y, s, t, mode="idle", happy=False, squash=0.0, hop=0.0, rot=0.0, alpha=1.0,
        unlocked=(), shades=False):
    """Draw a real wibblet with its feet at (x, y)."""
    if alpha <= 0.01 or s <= 0.01:
        return
    p = PETS.setdefault(kind, Preview(kind, level=9))
    p.mode = mode
    p.trick = "dance" if happy else None
    p.t = t
    p.blink_at = 1e18
    if shades:
        p.outfit = None
    cr.save()
    cr.translate(x, y - hop)
    cr.rotate(rot)
    cr.scale(s * (1 + squash), s * (1 - squash))
    cr.translate(0, -BODY_R - 6)
    cr.push_group()
    # soft shadow on the ground
    cr.save()
    cr.translate(0, BODY_R + 6 + hop / max(s, 0.01))
    cr.scale(1, 0.22)
    cr.arc(0, 0, BODY_R * clamp(1 - hop / 900, 0.4, 1), 0, 2 * math.pi)
    cr.restore()
    cr.set_source_rgba(0, 0, 0, 0.25)
    cr.fill()
    p._draw_body(cr, math.sin(t * 2.5) * 0.03, list(unlocked))
    cr.pop_group_to_source()
    cr.paint_with_alpha(alpha)
    cr.restore()


def bounce(t, period=BEAT, height=1.0):
    """A hop on every beat: (lift, squash)."""
    ph = (t % period) / period
    lift = math.sin(ph * math.pi) * height
    squash = 0.12 * math.cos(ph * math.pi * 2) * (1 if ph < 0.15 or ph > 0.85 else 0.3)
    return lift, squash


# ---------------------------------------------------------------- background
random.seed(7)
STARS = [(random.random(), random.random(), random.uniform(1.2, 3.6), random.uniform(0, 6.28)) for _ in range(170)]
GLOWS = [(random.random(), random.random(), random.uniform(0.1, 0.25), random.choice([PINK, CYAN, PURPLE]),
          random.uniform(0, 6.28)) for _ in range(7)]


def background(cr, W, H, t, hue=0.0):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.09 + hue * 0.05, 0.05, 0.2 + hue * 0.05)
    g.add_color_stop_rgb(0.6, 0.2, 0.1, 0.36)
    g.add_color_stop_rgb(1, 0.34, 0.14, 0.42)
    cr.set_source(g)
    cr.paint()
    for gx, gy, gr, col, ph in GLOWS:
        x = gx * W + math.sin(t * 0.3 + ph) * 60
        y = gy * H + math.cos(t * 0.25 + ph) * 60
        r = gr * max(W, H)
        rg = cairo.RadialGradient(x, y, 0, x, y, r)
        rg.add_color_stop_rgba(0, *col, 0.16)
        rg.add_color_stop_rgba(1, *col, 0)
        cr.set_source(rg)
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.fill()
    for sx, sy, sr, ph in STARS:
        a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 2.2 + ph))
        cr.set_source_rgba(1, 1, 0.92, a * 0.85)
        cr.arc(sx * W, (sy * H + t * 6 * sr) % H, sr, 0, 2 * math.pi)
        cr.fill()
    # rolling hills at the bottom
    for i, (col, base, amp, sp) in enumerate([((0.25, 0.13, 0.42), 0.88, 26, 0.2), ((0.16, 0.36, 0.42), 0.93, 20, -0.3)]):
        cr.move_to(0, H)
        for k in range(0, 41):
            x = W * k / 40
            cr.line_to(x, H * base + math.sin(k * 0.6 + t * sp + i) * amp)
        cr.line_to(W, H)
        cr.close_path()
        cr.set_source_rgb(*col)
        cr.fill()


def sparkle(cr, x, y, r, a, col=YELLOW):
    if a <= 0.01:
        return
    cr.save()
    cr.translate(x, y)
    cr.new_path()
    for k in range(8):
        ang = k * math.pi / 4 - math.pi / 2
        rr = r if k % 2 == 0 else r * 0.28
        cr.line_to(rr * math.cos(ang), rr * math.sin(ang))
    cr.close_path()
    cr.set_source_rgba(*col, a)
    cr.fill()
    cr.restore()


random.seed(3)
CONFETTI = [(random.uniform(-1, 1), random.uniform(0.4, 1.3), random.uniform(0, 6.28),
             random.choice([PINK, CYAN, YELLOW, GREEN, PURPLE]), random.uniform(10, 22)) for _ in range(140)]


def confetti(cr, cx, cy, age, W):
    if age < 0 or age > 3:
        return
    for dx, sp, ph, col, size in CONFETTI:
        vx = dx * W * 0.55
        vy = -sp * W * 0.9
        x = cx + vx * age
        y = cy + vy * age + 0.5 * 1500 * age * age
        a = clamp(1 - (age - 1.8) / 1.2)
        cr.save()
        cr.translate(x, y)
        cr.rotate(ph + age * 8 * dx)
        cr.rectangle(-size / 2, -size / 4, size, size / 2)
        cr.set_source_rgba(*col, a)
        cr.fill()
        cr.restore()


# ---------------------------------------------------------------- the story (times in seconds)
# 0     "Meet your new desktop pet." a blob drops in
# 3     pick one, name it "Mochi"
# 6.5   ask it for anything: it finds and opens your file
# 11.5  it tidies up: asks first, undo anything
# 16    it remembers: "Hey Mochi, remind me…", even on your phone
# 20    it plans your exam week
# 23.5  works with your AI agents
# 27.5  end card: your personal desktop pet that gets things done
CUTS = [0, 3.0, 6.5, 11.5, 16.0, 20.0, 23.5, 27.5]
KINDS = ["ricky", "cat", "bunny", "frog", "sprout"]
PANEL = (0.17, 0.12, 0.28)


def icon(cr, x, y, size, emoji, label, alpha=1.0, scale=1.0, hl=0.0):
    """A file icon: a rounded tile with an emoji and its name under it."""
    if alpha <= 0.01 or scale <= 0.01:
        return
    cr.save()
    cr.translate(x, y)
    cr.scale(scale, scale)
    if hl > 0:
        g = cairo.RadialGradient(0, 0, 0, 0, 0, size)
        g.add_color_stop_rgba(0, *PINK, 0.7 * hl * alpha)
        g.add_color_stop_rgba(1, *PINK, 0)
        cr.set_source(g)
        cr.arc(0, 0, size, 0, 2 * math.pi)
        cr.fill()
    rrect(cr, -size / 2, -size / 2, size, size, size * 0.22)
    cr.set_source_rgba(1, 1, 1, alpha)
    cr.fill_preserve()
    cr.set_line_width(size * 0.045)
    cr.set_source_rgba(*(PINK if hl > 0.5 else INK), alpha)
    cr.stroke()
    text(cr, emoji, 0, 0, size * 0.42, alpha=alpha, shadow=False)
    if label:
        text(cr, label, 0, size * 0.78, size * 0.16, WHITE, "SemiBold", alpha=alpha)
    cr.restore()


def panel(cr, x, y, w, h, title, col, alpha=1.0, scale=1.0, size=34):
    """A dark card like the app's widgets, with a coloured title bar. Returns the content's top y (relative)."""
    if alpha <= 0.01 or scale <= 0.01:
        return
    cr.save()
    cr.translate(x, y)
    cr.scale(scale, scale)
    cr.push_group()
    rrect(cr, -w / 2 + 12, -h / 2 + 22, w, h, 36)
    cr.set_source_rgba(0.02, 0, 0.08, 0.45)
    cr.fill()
    rrect(cr, -w / 2, -h / 2, w, h, 36)
    cr.set_source_rgb(*PANEL)
    cr.fill_preserve()
    cr.save()
    cr.clip()
    cr.rectangle(-w / 2, -h / 2, w, size * 2.3)
    cr.set_source_rgb(*col)
    cr.fill()
    cr.restore()
    rrect(cr, -w / 2, -h / 2, w, h, 36)
    cr.set_line_width(7)
    cr.set_source_rgb(*INK)
    cr.stroke()
    text(cr, title, -w / 2 + size * 0.9, -h / 2 + size * 1.15, size, WHITE, "Bold", align="left")
    cr.pop_group_to_source()
    cr.paint_with_alpha(alpha)
    cr.restore()


def click(cr, x, y, age, U):
    """A cursor tap: a ring that grows and fades."""
    if age < 0 or age > 0.6:
        return
    cr.set_line_width(6 * U)
    cr.set_source_rgba(1, 1, 1, 1 - age / 0.6)
    cr.arc(x, y, (20 + age * 120) * U, 0, 2 * math.pi)
    cr.stroke()
    text(cr, "👆", x + 30 * U, y + 50 * U, 60 * U, alpha=clamp(1 - (age - 0.4) / 0.2), shadow=False)


def dots(cr, x, y, t, U, alpha=1.0):
    """Thinking dots."""
    for k in range(3):
        lift = max(0, math.sin(t * 9 - k * 0.8)) * 14 * U
        cr.arc(x + (k - 1) * 34 * U, y - lift, 11 * U, 0, 2 * math.pi)
        cr.set_source_rgba(*INK, alpha)
        cr.fill()


def phone(cr, x, y, h, alpha, notif_a, notif_pop, name="Mochi"):
    if alpha <= 0.01:
        return
    w = h * 0.5
    cr.save()
    cr.translate(x, y)
    cr.push_group()
    rrect(cr, -w / 2, -h / 2, w, h, w * 0.16)
    cr.set_source_rgb(0.08, 0.06, 0.14)
    cr.fill_preserve()
    cr.set_line_width(h * 0.012)
    cr.set_source_rgb(*INK)
    cr.stroke()
    rrect(cr, -w / 2 + h * 0.02, -h / 2 + h * 0.02, w - h * 0.04, h - h * 0.04, w * 0.13)
    g = cairo.LinearGradient(0, -h / 2, 0, h / 2)
    g.add_color_stop_rgb(0, 0.25, 0.15, 0.45)
    g.add_color_stop_rgb(1, 0.5, 0.2, 0.5)
    cr.set_source(g)
    cr.fill()
    text(cr, "4:59", 0, -h * 0.3, h * 0.11, WHITE, "SemiBold")
    if notif_a > 0:
        cr.save()
        cr.translate(0, -h * 0.08)
        cr.scale(notif_pop, notif_pop)
        nw, nh = w * 0.88, h * 0.17
        rrect(cr, -nw / 2, -nh / 2, nw, nh, nh * 0.25)
        cr.set_source_rgba(1, 1, 1, 0.95 * notif_a)
        cr.fill()
        text(cr, f"💙 {name}", -nw / 2 + nw * 0.07, -nh * 0.2, h * 0.032, INK, "Bold", align="left", alpha=notif_a,
             shadow=False)
        text(cr, "Submit at 5! ⏰", -nw / 2 + nw * 0.07, nh * 0.2, h * 0.03, INK, "Medium", align="left",
             alpha=notif_a, shadow=False)
        cr.restore()
    cr.pop_group_to_source()
    cr.paint_with_alpha(alpha)
    cr.restore()


FILES = [("📄", "notes.txt"), ("🖼️", "IMG_2041.jpg"), ("📊", "budget.xlsx"),
         ("📕", "database_assignment.pdf"), ("🎵", "song.mp3"), ("📦", "setup.zip")]
MESS = ["📕", "🖼️", "🎵", "📄", "🖼️", "📕", "🎵", "🖼️", "📕"]
FOLDERS = [("📚", "School", ("📕", "📄")), ("🖼️", "Photos", ("🖼️",)), ("🎵", "Music", ("🎵",))]
STUDY = [("Mon", "Graphs", CYAN), ("Tue", "Sorting", PINK), ("Wed", "Dynamic programming", GREEN),
         ("Thu", "Practice paper", YELLOW), ("Fri", "Your weak spots", PURPLE), ("Sat", "Light review 🌿", CYAN)]


def frame(cr, W, H, t):
    V = H > W  # vertical cut
    U = min(W, H) / 1080  # unit scale
    cx = W / 2
    background(cr, W, H, t)

    def big(s):
        return s * U

    def title(lt, s, y, size, start=0.0):
        p = prog(lt, start, 0.4)
        if V and measure(cr, s, big(size), "Bold") > W * 0.9:
            size = size * W * 0.9 / measure(cr, s, big(size), "Bold")
        text(cr, s, cx, y, big(size), WHITE, alpha=a * p, scale=out_back(p))

    # ---------- 1. meet your new desktop pet
    a = window(t, -1, CUTS[1], 0.2)
    if a > 0:
        p1 = prog(t, 0.15, 0.35)
        p2 = prog(t, 0.6, 0.35)
        y0 = H * (0.27 if V else 0.22)
        text(cr, "Meet your new", cx, y0, big(74), WHITE, alpha=a * p1, scale=out_back(p1))
        text(cr, "<span foreground='#ff6bb8'>desktop pet.</span>", cx, y0 + big(120), big(104), WHITE,
             alpha=a * p2, scale=out_back(p2))
        fall = prog(t, 1.4, 0.4)
        ground = H * (0.74 if V else 0.86)
        y = ground - (1 - fall ** 2) * H * 0.7
        land = t - 1.8
        sq = 0.25 * math.exp(-land * 7) * math.cos(land * 22) if land > 0 else -0.08
        pet(cr, "ricky", cx, y, big(3.0), t, squash=sq, alpha=a * (1 if t > 1.4 else 0))
        if land > 0:
            for k in range(6):
                ang = k * math.pi / 3 + 0.3
                d = big(150) + land * big(380)
                sparkle(cr, cx + math.cos(ang) * d * 1.3, ground - big(150) + math.sin(ang) * d * 0.7,
                        big(26), a * clamp(1 - land * 1.6))
        pb = prog(t, 2.05, 0.25)
        bubble(cr, cx + big(250), ground - big(540), big(380), big(120), "hi! I'm yours 💙", big(40),
               a * pb, out_back(pb), tail=(-1, 1))

    # ---------- 2. pick one, name it
    a = window(t, CUTS[1], CUTS[2], 0.2)
    if a > 0:
        lt = t - CUTS[1]
        title(lt, "Pick one. Name it.", H * (0.13 if V else 0.12), 88 if V else 80)
        chosen = 1
        sel = prog(lt, 1.3, 0.35)
        if V:
            positions = [(W * (0.2 + 0.3 * (i % 3)) + (W * 0.15 if i >= 3 else 0), H * (0.36 if i < 3 else 0.52))
                         for i in range(5)]
        else:
            positions = [(W * (0.14 + 0.18 * i), H * 0.62) for i in range(5)]
        ps = big(2.0 if V else 1.9)
        for i, kind in enumerate(KINDS):
            pi_ = prog(lt, 0.15 + i * 0.1, 0.35)
            x, y = positions[i]
            if i == chosen:
                tx, ty = cx, H * (0.58 if V else 0.66)
                x, y = x + (tx - x) * in_out(sel), y + (ty - y) * in_out(sel)
                s = ps * out_back(pi_) * (1 + 0.5 * in_out(sel))
                fade = 1
            else:
                s = ps * out_back(pi_) * (1 - 0.3 * sel)
                fade = 1 - sel
            lift, sq = bounce(lt + i * 0.13, BEAT, big(30))
            pet(cr, kind, x, y - big(20), s, t + i, happy=i == chosen and lt > 1.6, hop=lift, squash=sq,
                alpha=a * fade * clamp(pi_ * 3))
        ny = H * (0.74 if V else 0.31)
        p5 = prog(lt, 1.6, 0.3)
        if p5 > 0:
            typed = "Mochi"[: int(clamp((lt - 1.8) / 0.8) * 5 + 0.0001)]
            pw = big(520)
            pill(cr, cx, ny, pw * out_back(p5), big(120), WHITE, a * p5)
            cur = "|" if int(lt * 3) % 2 == 0 and len(typed) < 5 else ""
            text(cr, typed + cur, cx, ny, big(66), INK, "SemiBold", alpha=a * p5, shadow=False)
            done = prog(lt, 2.7, 0.3)
            text(cr, "💖", cx + pw / 2 - big(10), ny - big(50), big(56), alpha=a * done, scale=out_back(done), shadow=False)
        if V:
            pn = prog(lt, 2.8, 0.3)
            text(cr, "Mochi is yours now.", cx, ny + big(130), big(44), (0.9, 0.86, 1), "Medium", alpha=a * pn)

    # ---------- 3. ask it for anything: find + open a file
    a = window(t, CUTS[2], CUTS[3], 0.2)
    if a > 0:
        lt = t - CUTS[2]
        title(lt, "Ask it for anything.", H * (0.1 if V else 0.1), 80 if V else 72)
        req = "Find my database assignment and open it"
        n = int(clamp((lt - 0.35) / 1.0) * len(req))
        pr = prog(lt, 0.3, 0.3)
        ry = H * (0.2 if V else 0.22)
        if pr > 0:
            shown = req[:n] + ("|" if n < len(req) else "")
            if V:
                cut = len("Find my database ")
                l1, l2 = shown[:cut].strip(), shown[cut:]
                tag(cr, "💬 " + l1, cx, ry, big(44), CYAN, a * pr, out_back(pr))
                if l2:
                    tag(cr, l2.strip(), cx, ry + big(118), big(44), CYAN, a * pr)
            else:
                tag(cr, "💬 " + shown, cx, ry, big(42), CYAN, a * pr, out_back(pr))
        # the file grid, searched
        gy = H * (0.47 if V else 0.5)
        cols = 3
        gap = big(270 if V else 300)
        isz = big(150 if V else 140)
        found = prog(lt, 2.7, 0.3)
        opened = prog(lt, 3.15, 0.4)
        for i, (em, label) in enumerate(FILES):
            r_, c_ = divmod(i, cols)
            x = cx + (c_ - (cols - 1) / 2) * gap
            y = gy + r_ * big(270) - big(135)
            pi_ = prog(lt, 1.3 + i * 0.07, 0.3)
            is_it = em == "📕"
            al = a * clamp(pi_ * 3) * (1 if is_it else 1 - opened)
            if is_it and opened > 0:
                x, y = x + (cx - x) * in_out(opened), y + (gy + big(40) - y) * in_out(opened)
            icon(cr, x, y, isz * (1 + 0.5 * in_out(opened) if is_it else 1), em, label if not (is_it and opened > 0.3) else "",
                 al, out_back(pi_), hl=found if is_it else 0)
        # magnifying glass sweeping
        sw = window(lt, 1.6, 2.9, 0.15)
        if sw > 0:
            k = clamp((lt - 1.6) / 1.1)
            path = [(i % cols, i // cols) for i in range(len(FILES))]
            idx = min(int(k * len(path)), 3)
            px = cx + (path[idx][0] - (cols - 1) / 2) * gap
            py = gy + path[idx][1] * big(270) - big(135)
            text(cr, "🔍", px + big(60), py - big(60), big(90), alpha=a * sw, shadow=False)
        if opened > 0:
            tag(cr, "✅ Opened database_assignment.pdf", cx, gy + big(260), big(36), GREEN, a * opened, out_back(opened))
        # the pet, thinking then happy
        px = W * (0.5 if V else 0.85)
        py = H * (0.93 if V else 0.95)
        lift, sq = bounce(lt, BEAT, big(40 if lt > 2.7 else 10))
        pet(cr, "cat", px, py, big(1.8 if V else 1.6), t, happy=lt > 2.7, hop=lift, squash=sq, alpha=a)
        th = window(lt, 1.3, 2.7, 0.15)
        if th > 0:
            bubble(cr, px, py - big(390 if V else 350), big(200), big(100), "", big(30), a * th, 1.0)
            dots(cr, px, py - big(390 if V else 350), lt, U, a * th)
        pm = prog(lt, 3.6, 0.3)
        if V:
            text(cr, "finds files · opens apps · runs your tests", cx, H * 0.78, big(36), (0.9, 0.86, 1), "Medium",
                 alpha=a * pm)
        else:
            text(cr, "finds files · opens apps · runs your tests", cx, H * 0.88, big(36), (0.9, 0.86, 1), "Medium",
                 alpha=a * pm)

    # ---------- 4. tidies up: asks first, undo anything
    a = window(t, CUTS[3], CUTS[4], 0.2)
    if a > 0:
        lt = t - CUTS[3]
        title(lt, "It tidies up for you.", H * (0.1 if V else 0.1), 80 if V else 72)
        # messy Downloads
        dx, dy = (cx, H * 0.3) if V else (W * 0.27, H * 0.42)
        pd = prog(lt, 0.2, 0.3)
        tag(cr, "📥 Downloads", dx, dy - big(170), big(36), PURPLE, a * pd, out_back(pd))
        fly = prog(lt, 2.0, 1.1)
        fpos = {}
        if V:
            fy = H * 0.73
            for j, f in enumerate(FOLDERS):
                fpos[f[1]] = (W * (0.2 + 0.3 * j), fy)
        else:
            for j, f in enumerate(FOLDERS):
                fpos[f[1]] = (W * 0.55 + j * big(270), H * 0.7)
        for i, em in enumerate(MESS):
            ox = (i % 3 - 1) * big(130) + math.sin(i * 7.1) * big(30)
            oy = (i // 3 - 1) * big(110) + math.cos(i * 3.3) * big(25)
            x, y = dx + ox, dy + oy + big(60)
            dest = next(f[1] for f in FOLDERS if em in f[2])
            k = clamp((fly - i * 0.05) / 0.6)
            if k > 0:
                tx, ty = fpos[dest]
                x = x + (tx - x) * in_out(k)
                y = y + (ty - y) * in_out(k) - math.sin(k * math.pi) * big(200)
            jit = math.sin(lt * 20 + i) * big(4) if fly == 0 else 0
            icon(cr, x + jit, y, big(100) * (1 - 0.6 * k), em, "", a * prog(lt, 0.25 + i * 0.03, 0.2) * (1 - k ** 4),
                 1.0, 0)
        for j, (em, label, _) in enumerate(FOLDERS):
            x, y = fpos[label]
            pf = prog(lt, 1.9 + j * 0.08, 0.3)
            got = clamp((fly - 0.3) / 0.7)
            icon(cr, x, y, big(150), "📁", "", a * pf, out_back(pf) * (1 + 0.08 * math.sin(got * math.pi * 3)))
            text(cr, em, x + big(45), y + big(35), big(44), alpha=a * pf, shadow=False)
            text(cr, label, x, y + big(120), big(34), WHITE, "SemiBold", alpha=a * pf)
        # the ask-first card
        ca = prog(lt, 0.7, 0.3) * (1 - prog(lt, 1.95, 0.25))
        if ca > 0:
            px_, py_ = (cx, H * 0.52) if V else (W * 0.66, H * 0.42)
            pw_, ph_ = big(760 if V else 700), big(300)
            panel(cr, px_, py_, pw_, ph_, "🐾 Mochi wants to", PINK, a * ca, out_back(min(1, ca)) if ca < 1 else 1)
            text(cr, "Move 23 files into folders?", px_, py_ - big(10), big(40), WHITE, "SemiBold", alpha=a * ca)
            pill(cr, px_ - big(150), py_ + big(85), big(230), big(80), GREEN, a * ca)
            text(cr, "Do it", px_ - big(150), py_ + big(85), big(36), INK, "Bold", alpha=a * ca, shadow=False)
            pill(cr, px_ + big(150), py_ + big(85), big(230), big(80), (0.85, 0.82, 0.95), a * ca)
            text(cr, "Skip this", px_ + big(150), py_ + big(85), big(36), INK, "SemiBold", alpha=a * ca, shadow=False)
            click(cr, px_ - big(150), py_ + big(85), lt - 1.55, U)
        for i, (msg, col, at) in enumerate([("✋ Asks before it changes anything", YELLOW, 3.1),
                                            ("↩️ Undo anything, any time", CYAN, 3.5)]):
            pr = prog(lt, at, 0.3)
            if V:
                tag(cr, msg, cx, H * (0.5 + 0.07 * i), big(38), col, a * pr, out_back(pr))
            else:
                tag(cr, msg, W * 0.27, H * (0.74 + 0.1 * i), big(36), col, a * pr, out_back(pr))
        if not V:
            lift, sq = bounce(lt, BEAT, big(30))
            pet(cr, "cat", W * 0.92, H * 0.97, big(1.4), t, happy=fly > 0.5, hop=lift, squash=sq, alpha=a)

    # ---------- 5. remembers: voice reminder, on your phone too
    a = window(t, CUTS[4], CUTS[5], 0.2)
    if a > 0:
        lt = t - CUTS[4]
        title(lt, "It remembers for you.", H * (0.1 if V else 0.1), 80 if V else 72)
        ps_ = prog(lt, 0.3, 0.3)
        say_x = cx if V else W * 0.36
        say_y = H * (0.22 if V else 0.3)
        if V:
            tag(cr, "🎤 “Hey Mochi,", say_x, say_y, big(44), CYAN, a * ps_, out_back(ps_))
            tag(cr, "remind me to submit at 5”", say_x, say_y + big(118), big(44), CYAN, a * ps_, out_back(ps_))
        else:
            tag(cr, "🎤 “Hey Mochi, remind me to submit at 5”", say_x, say_y, big(40), CYAN, a * ps_, out_back(ps_))
        wv = window(lt, 0.4, 1.6, 0.2)
        if wv > 0:
            n = 22
            bw_ = big(20)
            total = n * bw_ * 1.6
            wy = say_y + big(270 if V else 120)
            for i in range(n):
                hh = big(18) + big(90) * abs(math.sin(lt * 11 + i * 0.7) * math.sin(i * 0.37 + lt * 3))
                x = say_x - total / 2 + i * bw_ * 1.6
                rrect(cr, x, wy - hh / 2, bw_, hh, bw_ / 2)
                cr.set_source_rgba(*PINK, a * wv)
                cr.fill()
        # the pet answers
        px = W * (0.3 if V else 0.36)
        py = H * (0.9 if V else 0.93)
        lift, sq = bounce(lt, BEAT, big(25))
        pet(cr, "cat", px, py, big(1.9 if V else 1.8), t, happy=lt > 1.6, hop=lift, squash=sq, alpha=a)
        pr = prog(lt, 1.6, 0.3)
        bubble(cr, px + big(40), py - big(400 if V else 380), big(480), big(120), "Got it! ⏰ 5:00", big(40), a * pr,
               out_back(pr))
        # the phone buzzes
        pp = prog(lt, 1.9, 0.45)
        phx, phy = (W * 0.72, H * 0.62) if V else (W * 0.76, H * 0.56)
        buzz = math.sin(lt * 70) * big(5) * window(lt, 2.4, 2.9, 0.05)
        phone(cr, phx + buzz, phy + (1 - out_cubic(pp)) * H * 0.5, big(640 if V else 700), a * clamp(pp * 2),
              a * prog(lt, 2.4, 0.2), out_back(prog(lt, 2.4, 0.3)))
        pt = prog(lt, 2.8, 0.3)
        tag(cr, "📱 even on your phone", phx, phy + big(400 if V else 410), big(34), YELLOW, a * pt, out_back(pt))

    # ---------- 6. plans your exam week
    a = window(t, CUTS[5], CUTS[6], 0.2)
    if a > 0:
        lt = t - CUTS[5]
        title(lt, "It plans your exam week.", H * (0.1 if V else 0.1), 76 if V else 72)
        pw_, ph_ = (W * 0.86, big(980)) if V else (big(1000), big(720))
        px_, py_ = (cx, H * 0.47) if V else (W * 0.42, H * 0.56)
        pc = prog(lt, 0.2, 0.35)
        panel(cr, px_, py_, pw_, ph_, "📚 Algorithms exam · in 6 days", PURPLE, a * pc, out_back(pc), size=36)
        top = py_ - ph_ / 2 + big(150)
        step = (ph_ - big(190)) / len(STUDY)
        for i, (day, topic, col) in enumerate(STUDY):
            pr = prog(lt, 0.6 + i * 0.17, 0.3)
            y = top + i * step + step / 2 - big(20)
            text(cr, day, px_ - pw_ / 2 + big(60), y, big(36), (0.8, 0.76, 0.95), "SemiBold", align="left", alpha=a * pr)
            w = measure(cr, topic, big(36)) + big(70)
            x0 = px_ - pw_ / 2 + big(170)
            cr.save()
            cr.translate(x0 + w / 2 + (1 - out_cubic(pr)) * big(200), y)
            pill(cr, 0, 0, w, big(78), col, a * pr)
            text(cr, topic, 0, 0, big(36), INK, "SemiBold", alpha=a * pr, shadow=False)
            cr.restore()
        pm = prog(lt, 1.9, 0.3)
        if V:
            tag(cr, "🔔 a gentle nudge each day", cx, H * 0.79, big(38), YELLOW, a * pm, out_back(pm))
            lift, sq = bounce(lt, BEAT, big(30))
            pet(cr, "cat", cx, H * 0.95, big(1.5), t, happy=True, hop=lift, squash=sq, alpha=a)
        else:
            tag(cr, "🔔 a gentle nudge each day", W * 0.83, H * 0.38, big(36), YELLOW, a * pm, out_back(pm))
            lift, sq = bounce(lt, BEAT, big(30))
            pet(cr, "cat", W * 0.8, H * 0.86, big(1.9), t, happy=True, hop=lift, squash=sq, alpha=a)

    # ---------- 7. works with your AI agents
    a = window(t, CUTS[6], CUTS[7], 0.2)
    if a > 0:
        lt = t - CUTS[6]
        title(lt, "Works with your AI agents.", H * (0.1 if V else 0.1), 76 if V else 72)
        pb = prog(lt, 0.3, 0.45)
        bw = W * (0.88 if V else 0.42)
        bx = cx if V else W * 0.3
        by = H * (0.37 if V else 0.5)
        card(cr, os.path.join(ROOT, "docs/agent-board.png"), bx, by, bw * out_back(pb), a * pb, crop=(0, 30, 330, 190),
             radius=40, tilt=0.02 * math.sin(lt * 2))
        for i, (name, col) in enumerate([("Claude", (0.85, 0.47, 0.34)), ("Codex", (0.9, 0.9, 0.95)),
                                         ("Gemini", (0.4, 0.6, 1.0))]):
            pr = prog(lt, 0.8 + i * 0.15, 0.3)
            x, y = (W * (0.2 + 0.3 * i), H * 0.56) if V else (W * 0.3 + (i - 1) * big(230), H * 0.83)
            tag(cr, name, x, y, big(36), col, a * pr, out_back(pr))
        px = cx if V else W * 0.74
        py = H * (0.93 if V else 0.88)
        lift, sq = bounce(lt, BEAT, big(25))
        pet(cr, "cat", px, py, big(2.0), t, happy=lt > 1.5, hop=lift, squash=sq, alpha=a)
        pr = prog(lt, 1.5, 0.3)
        bubble(cr, px, py - big(410), big(640), big(150), "Codex needs you 👋\nto run npm test", big(36),
               a * pr, out_back(pr))
        pm = prog(lt, 2.3, 0.3)
        msg = "they put their plans on your to-do list"
        if V:
            text(cr, msg, cx, H * 0.63, big(36), (0.9, 0.86, 1), "Medium", alpha=a * pm)
        else:
            text(cr, msg, W * 0.3, H * 0.93, big(34), (0.9, 0.86, 1), "Medium", alpha=a * pm)

    # ---------- 8. end card
    a = window(t, CUTS[7], DUR + 1, 0.25)
    if a > 0:
        lt = t - CUTS[7]
        p = prog(lt, 0, 0.5)
        ly = H * (0.17 if V else 0.17)
        glow = cairo.RadialGradient(cx, ly, 0, cx, ly, big(600))
        glow.add_color_stop_rgba(0, *PINK, 0.4 * a * p)
        glow.add_color_stop_rgba(1, *PINK, 0)
        cr.set_source(glow)
        cr.paint()
        text(cr, "Wibblet", cx, ly, big(200 if V else 170), WHITE, alpha=a * p, scale=out_back(p) * (1 + 0.025 * math.sin(lt * math.pi / BEAT)))
        p2 = prog(lt, 0.4, 0.4)
        text(cr, "Your personal desktop pet\nthat <span foreground='#ff6bb8'>gets things done.</span>", cx,
             ly + big(190 if V else 200), big(50 if V else 44), WHITE, "SemiBold", alpha=a * p2, scale=out_back(p2))
        gy = H * (0.58 if V else 0.66)
        span = W * (0.84 if V else 0.6)
        for i, kind in enumerate(KINDS):
            pr = prog(lt, 0.6 + i * 0.1, 0.35)
            x = cx - span / 2 + span * i / 4
            lift, sq = bounce(lt + (i % 2) * BEAT / 2, BEAT, big(45))
            pet(cr, kind, x, gy, big(1.5) * out_back(pr), t + i, happy=True, hop=lift, squash=sq, alpha=a * clamp(pr * 3))
        tags = [("Free", CYAN), ("Open source", PINK), ("Private", GREEN), ("Works offline", YELLOW)]
        ty = gy + big(105 if V else 85)
        sizes = [measure(cr, s, big(32)) + big(70) for s, _ in tags]
        gap = big(20)
        x = cx - (sum(sizes) + gap * 3) / 2
        for i, ((tg, col), w) in enumerate(zip(tags, sizes)):
            pr = prog(lt, 1.0 + i * 0.12, 0.3)
            tag(cr, tg, x + w / 2, ty, big(32), col, a * pr, out_back(pr), pad=big(35))
            x += w + gap
        pr = prog(lt, 1.7, 0.4)
        text(cr, "github.com/Fred-pounds/wibblet", cx, ty + big(140 if V else 100), big(46), WHITE, "SemiBold", alpha=a * pr)
        pr2 = prog(lt, 2.2, 0.4)
        text(cr, "Name yours. 🫧", cx, ty + big(260 if V else 195), big(76 if V else 60), PINK, alpha=a * pr2,
             scale=out_back(pr2))

    edge = max(clamp(1 - t / 0.25), clamp((t - (DUR - 0.6)) / 0.6))
    if edge > 0:
        cr.set_source_rgba(0, 0, 0, edge)
        cr.paint()


# ---------------------------------------------------------------- music (original, synthesized here)
RATE = 44100


def music(path):
    import array
    import wave
    n = int(DUR * RATE)
    mix = array.array("f", bytes(4 * n))

    def add(start, samples, gain=1.0):
        i0 = int(start * RATE)
        for k, v in enumerate(samples):
            j = i0 + k
            if 0 <= j < n:
                mix[j] += v * gain

    def note_hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    def tone(freq, dur, kind="tri", attack=0.005, decay=0.25, sustain=0.0, vib=0.0):
        m = int(dur * RATE)
        out = []
        ph = 0.0
        for k in range(m):
            tt = k / RATE
            f = freq * (1 + vib * math.sin(tt * 2 * math.pi * 5.5))
            ph += f / RATE
            x = ph % 1.0
            if kind == "tri":
                v = 4 * abs(x - 0.5) - 1
            elif kind == "sq":
                v = 0.6 if x < 0.5 else -0.6
            elif kind == "saw":
                v = 2 * x - 1
            else:
                v = math.sin(2 * math.pi * x)
            env = min(1.0, tt / attack) if tt < attack else (sustain + (1 - sustain) * math.exp(-(tt - attack) / decay))
            rel = min(1.0, (dur - tt) / 0.02)
            out.append(v * env * rel)
        return out

    def kick():
        out = []
        ph = 0.0
        for k in range(int(0.32 * RATE)):
            tt = k / RATE
            f = 45 + 120 * math.exp(-tt * 28)
            ph += f / RATE
            out.append(math.sin(2 * math.pi * ph) * math.exp(-tt * 9))
        return out

    rnd = random.Random(11)

    def noise(dur, decay, hp=True):
        out = []
        prev = 0.0
        for k in range(int(dur * RATE)):
            tt = k / RATE
            w = rnd.uniform(-1, 1)
            v = w - prev if hp else w
            prev = w
            out.append(v * math.exp(-tt / decay))
        return out

    KICK, SNARE, HAT = kick(), noise(0.2, 0.06), noise(0.05, 0.012)
    CLAP = [v * 0.8 for v in noise(0.18, 0.05, hp=False)]
    bar = BEAT * 4
    # I - vi - IV - V in C, one chord per bar
    prog_ = [(48, [60, 64, 67]), (45, [57, 60, 64]), (41, [57, 60, 65]), (43, [59, 62, 67])]
    melody = [  # (beat offset in an 8-bar phrase, midi, beats)
        (0, 72, 0.5), (0.5, 76, 0.5), (1, 79, 1), (2, 76, 0.5), (2.5, 74, 0.5), (3, 72, 1),
        (4, 69, 0.5), (4.5, 72, 0.5), (5, 76, 1), (6, 74, 1), (7, 72, 1),
        (8, 77, 0.5), (8.5, 76, 0.5), (9, 74, 1), (10, 72, 0.5), (10.5, 74, 0.5), (11, 76, 1),
        (12, 74, 0.5), (12.5, 76, 0.5), (13, 79, 1.5), (14.5, 81, 0.5), (15, 79, 1),
    ]
    bars = int(DUR / bar) + 1
    for b in range(bars):
        t0 = b * bar
        root, chord = prog_[b % 4]
        # pad
        for m in chord:
            add(t0, tone(note_hz(m), bar, "tri", attack=0.08, decay=1.2, sustain=0.5), 0.045)
        if t0 < 2.0 - 1e-6:
            # intro: soft bells only
            for k, m in enumerate([72, 76, 79, 84]):
                add(t0 + k * BEAT * 0.5 + 0.1, tone(note_hz(m), 0.6, "sine", decay=0.3), 0.1)
            continue
        final = t0 >= DUR - bar
        for beat in range(4):
            bt = t0 + beat * BEAT
            if final and beat > 0:
                break
            add(bt, KICK, 0.55)
            if beat % 2 == 1:
                add(bt, SNARE, 0.22)
                add(bt + 0.01, CLAP, 0.12)
            for e in range(2):
                add(bt + e * BEAT / 2, HAT, 0.09 if e else 0.05)
            # bouncy bass on 8ths
            for e in range(2):
                m = root if e == 0 else root + 12
                add(bt + e * BEAT / 2, tone(note_hz(m), BEAT / 2 * 0.9, "sq", decay=0.12, sustain=0.3), 0.075)
            # offbeat chord stabs
            for m in chord:
                add(bt + BEAT / 2, tone(note_hz(m + 12), 0.14, "sq", decay=0.06), 0.022)
        # melody (8-bar phrase = 16 beats here at 4 beats per bar -> repeats every 4 bars)
        for off, m, ln in melody:
            phrase_bar = (b - 1) % 4
            if phrase_bar * 4 <= off < phrase_bar * 4 + 4 and not final:
                st = t0 + (off - phrase_bar * 4) * BEAT
                add(st, tone(note_hz(m), ln * BEAT * 0.95, "tri", decay=0.35, sustain=0.25, vib=0.004), 0.11)
                add(st, tone(note_hz(m + 12), ln * BEAT * 0.6, "sine", decay=0.12), 0.03)
    # final chord ring
    for m in [60, 64, 67, 72, 76]:
        add(DUR - bar, tone(note_hz(m), bar, "tri", attack=0.01, decay=0.9), 0.07)

    # sound effects, on cue with the picture
    def pop(t, base=600):
        out = []
        ph = 0.0
        for k in range(int(0.12 * RATE)):
            tt = k / RATE
            ph += (base + 1400 * tt * 8) / RATE
            out.append(math.sin(2 * math.pi * ph) * math.exp(-tt * 35))
        add(t, out, 0.22)

    def whoosh(t):
        w = noise(0.35, 0.2, hp=False)
        out = [v * math.sin(math.pi * k / len(w)) for k, v in enumerate(w)]
        add(t - 0.2, out, 0.06)

    def chime(t, notes=(84, 88, 91, 96)):
        for k, m in enumerate(notes):
            add(t + k * 0.06, tone(note_hz(m), 0.6, "sine", decay=0.25), 0.1)

    def boing(t):
        out = []
        ph = 0.0
        for k in range(int(0.35 * RATE)):
            tt = k / RATE
            f = 180 + 260 * math.exp(-tt * 10) + 25 * math.sin(tt * 60)
            ph += f / RATE
            out.append(math.sin(2 * math.pi * ph) * math.exp(-tt * 8))
        add(t, out, 0.3)

    def keys(t, count, every):
        for k in range(count):
            add(t + k * every, noise(0.03, 0.006), 0.1)

    def buzz(t, dur=0.45):
        add(t, [v * (0.5 + 0.5 * math.sin(k / RATE * 2 * math.pi * 30))
                for k, v in enumerate(tone(150, dur, "sq", decay=1, sustain=1))], 0.08)

    C = CUTS
    pop(0.15, 500)
    pop(0.6, 700)
    boing(1.8)
    pop(2.05, 900)
    for c in C[1:]:
        whoosh(c)
    for i in range(5):  # creatures pop in
        pop(C[1] + 0.15 + i * 0.1, 600 + 90 * i)
    keys(C[1] + 1.8, 5, 0.16)  # "Mochi"
    chime(C[1] + 2.7)
    keys(C[2] + 0.35, 14, 0.07)  # the request
    for i in range(6):
        pop(C[2] + 1.3 + i * 0.07, 700 + 60 * i)
    chime(C[2] + 2.7, (79, 84, 88))  # found it
    pop(C[2] + 3.15, 1000)
    pop(C[3] + 0.7, 800)  # the ask-first card
    pop(C[3] + 1.55, 1200)  # click "Do it"
    for i in range(9):
        pop(C[3] + 2.0 + i * 0.05 + 0.3, 900 + 40 * i)
    pop(C[3] + 3.1, 700)
    pop(C[3] + 3.5, 800)
    chime(C[4] + 1.6, (76, 81, 88))  # "got it"
    buzz(C[4] + 2.4)  # the phone
    chime(C[4] + 2.45, (88, 93))
    for i in range(6):
        pop(C[5] + 0.6 + i * 0.17, 650 + 70 * i)
    chime(C[5] + 1.9, (84, 88))
    for i in range(3):
        pop(C[6] + 0.8 + i * 0.15, 700 + i * 100)
    chime(C[6] + 1.5, (91, 88))  # "needs your OK"
    chime(C[7] + 2.2, (84, 91, 96, 100))

    # master: soft clip, normalise, fade
    peak = max(abs(v) for v in mix) or 1
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        buf = array.array("h")
        for k, v in enumerate(mix):
            v = math.tanh(v / peak * 1.4) / math.tanh(1.4)
            fade = min(1.0, (n - k) / (0.6 * RATE))
            buf.append(int(v * fade * 0.89 * 32767))
        w.writeframes(buf.tobytes())


# ---------------------------------------------------------------- output
def render(W, H, name, audio):
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, name)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-i", audio, "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    total = int(DUR * FPS)
    for i in range(total):
        cr = cairo.Context(surf)
        frame(cr, W, H, i / FPS)
        surf.flush()
        ff.stdin.write(bytes(surf.get_data()))
        if i % 60 == 0:
            print(f"  {name}: {i * 100 // total}%", flush=True)
    ff.stdin.close()
    ff.wait()
    print("wrote", out)


def still(t, W=1080, H=1920, path=None):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    frame(cairo.Context(surf), W, H, t)
    path = path or os.path.join(OUT, f"still-{W}x{H}-{t:.1f}.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    surf.write_to_png(path)
    print("wrote", path)


def main():
    args = sys.argv[1:]
    if "--frame" in args:
        t = float(args[args.index("--frame") + 1])
        land = "--landscape" in args
        return still(t, *((1920, 1080) if land else (1080, 1920)))
    audio = os.path.join(OUT, "wibblet-theme.wav")
    os.makedirs(OUT, exist_ok=True)
    if not os.path.exists(audio) or "--music" in args:
        print("composing music…", flush=True)
        music(audio)
    if "--landscape" not in args:
        render(1080, 1920, "wibblet-vertical.mp4", audio)
    if "--vertical" not in args:
        render(1920, 1080, "wibblet-landscape.mp4", audio)


if __name__ == "__main__":
    main()
