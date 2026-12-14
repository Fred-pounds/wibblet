#!/usr/bin/env python3
"""Ricky as pictures: icons for the top bar, VS Code and Chrome, the lock-screen wave,
boot-animation frames and the login-screen background.

Usage: ricky_art.py OUTDIR   (writes everything into OUTDIR)
"""
import math
import os
import sys

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

INK = (0.17, 0.13, 0.25)
BLUE = (0.36, 0.78, 1.0)
YELLOW = (1.0, 0.82, 0.25)
PINK = (1.0, 0.45, 0.65)


def ricky(cr, cx, cy, r, mood="happy", wave=None, squash=0.0, lw=None, shadow=True):
    """Ricky centred at (cx, cy) with body radius r. wave: arm angle in radians (None = no arm)."""
    lw = lw or max(1.6, r * 0.09)
    cr.save()
    cr.translate(cx, cy)
    cr.scale(1 + squash, 1 - squash)
    if shadow:
        cr.save()
        cr.translate(0, r * 1.02)
        cr.scale(1, 0.22)
        cr.arc(0, 0, r * 0.95, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(0, 0, 0, 0.16)
        cr.fill()
    # antenna
    cr.move_to(r * 0.05, -r * 0.88)
    cr.curve_to(r * 0.05, -r * 1.25, r * 0.3, -r * 1.3, r * 0.35, -r * 1.48)
    cr.set_source_rgb(*INK)
    cr.set_line_width(lw * 0.9)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.stroke()
    cr.arc(r * 0.36, -r * 1.55, r * 0.17, 0, 2 * math.pi)
    cr.set_source_rgb(*YELLOW)
    cr.fill_preserve()
    cr.set_source_rgb(*INK)
    cr.set_line_width(lw * 0.75)
    cr.stroke()
    # waving arm (behind the body edge)
    if wave is not None:
        cr.save()
        cr.translate(r * 0.78, -r * 0.1)
        cr.rotate(-wave)
        cr.move_to(0, 0)
        cr.curve_to(r * 0.2, -r * 0.25, r * 0.35, -r * 0.5, r * 0.38, -r * 0.72)
        cr.set_source_rgb(*INK)
        cr.set_line_width(lw * 3.2)
        cr.stroke_preserve()
        cr.set_source_rgb(*BLUE)
        cr.set_line_width(lw * 1.6)
        cr.stroke()
        cr.restore()
    # body: a soft dome
    cr.move_to(-r, r * 0.9)
    cr.curve_to(-r * 1.08, -r * 0.35, -r * 0.62, -r * 0.98, 0, -r * 0.98)
    cr.curve_to(r * 0.62, -r * 0.98, r * 1.08, -r * 0.35, r, r * 0.9)
    cr.curve_to(r * 0.5, r * 1.06, -r * 0.5, r * 1.06, -r, r * 0.9)
    cr.close_path()
    g = cairo.LinearGradient(0, -r, 0, r)
    g.add_color_stop_rgb(0, 0.55, 0.88, 1)
    g.add_color_stop_rgb(1, *BLUE)
    cr.set_source(g)
    cr.fill_preserve()
    cr.set_source_rgb(*INK)
    cr.set_line_width(lw)
    cr.stroke()
    # shine
    cr.arc(-r * 0.45, -r * 0.5, r * 0.16, 0, 2 * math.pi)
    cr.set_source_rgba(1, 1, 1, 0.75)
    cr.fill()
    # face
    ey = -r * 0.08
    if mood == "sleep":
        for s in (-1, 1):
            cr.arc(s * r * 0.3, ey, r * 0.14, 0.2, math.pi - 0.2)
            cr.set_source_rgb(*INK)
            cr.set_line_width(lw * 0.8)
            cr.stroke()
    else:
        for s in (-1, 1):
            er = r * (0.2 if mood == "wow" else 0.16)
            cr.arc(s * r * 0.3, ey, er, 0, 2 * math.pi)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            cr.set_source_rgb(*INK)
            cr.set_line_width(lw * 0.7)
            cr.stroke()
            cr.arc(s * r * 0.3 + r * 0.04, ey + r * 0.03, er * 0.55, 0, 2 * math.pi)
            cr.fill()
            cr.arc(s * r * 0.3 + r * 0.08, ey - r * 0.03, er * 0.2, 0, 2 * math.pi)
            cr.set_source_rgb(1, 1, 1)
            cr.fill()
    for s in (-1, 1):  # blush
        cr.save()
        cr.translate(s * r * 0.58, r * 0.2)
        cr.scale(1, 0.6)
        cr.arc(0, 0, r * 0.14, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(*PINK, 0.55)
        cr.fill()
    cr.set_source_rgb(*INK)
    cr.set_line_width(lw * 0.8)
    if mood == "wow":
        cr.arc(0, r * 0.3, r * 0.12, 0, 2 * math.pi)
        cr.fill()
    else:
        cr.arc(0, r * 0.16, r * 0.2, 0.25, math.pi - 0.25)
        cr.stroke()
    cr.restore()


def text(cr, s, x, y, font, rgba, align="center"):
    lay = PangoCairo.create_layout(cr)
    lay.set_font_description(Pango.FontDescription(font))
    lay.set_text(s, -1)
    w, h = lay.get_pixel_size()
    cr.move_to(x - (w / 2 if align == "center" else 0), y)
    PangoCairo.layout_path(cr, lay)
    cr.set_source_rgba(*INK, 1)
    cr.set_line_width(6)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.stroke_preserve()
    cr.set_source_rgba(*rgba)
    cr.fill()


def png(path, size, draw):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(s)
    draw(cr, size)
    s.write_to_png(path)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    # icons (top bar, VS Code, Chrome)
    for size, name in ((64, "ricky-panel.png"), (128, "ricky-128.png"), (48, "ricky-48.png"), (16, "ricky-16.png"),
                       (32, "ricky-32.png")):
        png(os.path.join(out, name), size,
            lambda cr, s: ricky(cr, s / 2, s * 0.6, s * 0.3, lw=max(1.2, s * 0.035), shadow=False))
    png(os.path.join(out, "ricky-panel-focus.png"), 64,
        lambda cr, s: ricky(cr, 32, 38, 19, mood="wow", lw=2.2, shadow=False))
    # lock screen: Ricky with his arm out (the extension wiggles it)
    png(os.path.join(out, "ricky-wave.png"), 256, lambda cr, s: ricky(cr, 118, 150, 70, wave=0.35))
    # boot animation frames: a bouncy, squashy Ricky
    frames = os.path.join(out, "boot")
    os.makedirs(frames, exist_ok=True)
    n = 30
    for i in range(n):
        ph = i / n
        h = abs(math.sin(ph * math.pi))
        squash = 0.12 * (1 - h) ** 6 - 0.06 * h

        def draw(cr, s, h=h, squash=squash):
            ricky(cr, s / 2, s * 0.62 - h * s * 0.22, s * 0.2, squash=squash, lw=s * 0.022)
        png(os.path.join(frames, f"ricky-{i}.png"), 240, draw)
    for name, msg in (("text-boot.png", "Waking up Ricky..."), ("text-bye.png", "Bye bye! 💙")):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 520, 60)
        text(cairo.Context(s), msg, 260, 8, "Ubuntu Sans Heavy 26", (1, 0.85, 0.3, 1))
        s.write_to_png(os.path.join(frames, name))
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16, 16)  # password dot
    cr = cairo.Context(s)
    cr.arc(8, 8, 6, 0, 2 * math.pi)
    cr.set_source_rgb(1, 0.48, 0.72)
    cr.fill()
    s.write_to_png(os.path.join(frames, "dot.png"))
    # login background: Rickyland + a big waving Ricky
    bg = sys.argv[2] if len(sys.argv) > 2 else None
    if bg and os.path.exists(bg):
        img = cairo.ImageSurface.create_from_png(bg)
        W, H = img.get_width(), img.get_height()
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        cr = cairo.Context(s)
        cr.set_source_surface(img, 0, 0)
        cr.paint()
        cr.set_source_rgba(0.05, 0.03, 0.15, 0.25)
        cr.paint()
        ricky(cr, W * 0.82, H * 0.74, H * 0.11, wave=0.5)
        text(cr, "Welcome back! 💙", W * 0.82, H * 0.5, f"Sans Heavy {int(H * 0.03)}", (1, 1, 1, 1))
        s.write_to_png(os.path.join(out, "login-bg.png"))
    print("ricky art ready:", out)


if __name__ == "__main__":
    main()
