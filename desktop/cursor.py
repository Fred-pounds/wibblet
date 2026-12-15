#!/usr/bin/env python3
"""Draws the Wibblet cartoon cursor theme (needs xcursorgen).

Usage: cursor.py THEME_DIR   -> THEME_DIR/index.theme + THEME_DIR/cursors/*
Only the everyday cursors are replaced (arrow, hand, text, busy); resize and other
special cursors come from Yaru.
"""
import math
import os
import subprocess
import sys
import tempfile

import cairo

INK = (0.17, 0.13, 0.25)
SIZES = (24, 32, 48, 64)
FRAMES = 10


def hexc(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hsv(h, s=0.7, v=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]


def outline(cr, w):
    cr.set_source_rgb(*INK)
    cr.set_line_width(w)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.stroke()


# Every shape is drawn on a 64x64 design grid and scaled.
def arrow(cr, frame=None):
    path = [(6, 4), (6, 46), (17, 36), (25, 54), (33, 50), (25, 33), (40, 33)]
    for dx, dy in ((2.5, 3), (0, 0)):
        cr.move_to(path[0][0] + dx, path[0][1] + dy)
        for x, y in path[1:]:
            cr.line_to(x + dx, y + dy)
        cr.close_path()
        if dx:
            cr.set_source_rgb(*INK)
            cr.fill()
    g = cairo.LinearGradient(6, 4, 30, 50)
    g.add_color_stop_rgb(0, *hexc("ff8fc4"))
    g.add_color_stop_rgb(1, *hexc("ff5fa2"))
    cr.set_source(g)
    cr.fill_preserve()
    outline(cr, 4)
    cr.move_to(11, 14)  # shine
    cr.line_to(11, 28)
    cr.set_source_rgba(1, 1, 1, 0.75)
    cr.set_line_width(3.2)
    cr.stroke()
    if frame is not None:  # busy-in-background: a little spinning donut
        donut(cr, 46, 48, 13, frame)


def donut(cr, cx, cy, r, frame):
    rot = frame / FRAMES * 2 * math.pi
    cr.arc(cx + 1.5, cy + 2, r, 0, 2 * math.pi)
    cr.set_source_rgb(*INK)
    cr.fill()
    n = 6
    for i in range(n):
        a0 = rot + i * 2 * math.pi / n
        cr.move_to(cx, cy)
        cr.arc(cx, cy, r, a0, a0 + 2 * math.pi / n)
        cr.close_path()
        cr.set_source_rgb(*hsv(i / n))
        cr.fill()
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    outline(cr, 3)
    cr.arc(cx, cy, r * 0.38, 0, 2 * math.pi)
    cr.set_source_rgb(1, 1, 1)
    cr.fill_preserve()
    outline(cr, 2.5)


def hand(cr, frame=None):
    # a chubby cartoon glove pointing up; fingertip at (24, 5)
    cr.save()
    for dx, dy, fill in ((2.5, 3, INK), (0, 0, None)):
        cr.new_path()
        cr.translate(dx, dy)
        cr.move_to(18, 30)
        cr.line_to(18, 10)
        cr.curve_to(18, 2, 30, 2, 30, 10)  # index finger
        cr.line_to(30, 26)
        cr.curve_to(30, 20, 40, 20, 40, 27)  # knuckles
        cr.curve_to(40, 21, 49, 22, 49, 29)
        cr.curve_to(50, 24, 58, 26, 57, 33)
        cr.line_to(56, 44)
        cr.curve_to(55, 54, 46, 59, 36, 59)
        cr.line_to(28, 59)
        cr.curve_to(18, 59, 10, 52, 8, 44)
        cr.line_to(5, 36)
        cr.curve_to(3, 30, 12, 26, 18, 34)
        cr.close_path()
        cr.translate(-dx, -dy)
        if fill:
            cr.set_source_rgb(*fill)
            cr.fill()
    cr.set_source_rgb(1, 1, 1)
    cr.fill_preserve()
    outline(cr, 4)
    for x in (30, 40, 49):  # finger creases
        cr.move_to(x, 30)
        cr.line_to(x, 36)
    outline(cr, 2.5)
    cr.restore()
    for i, x in enumerate((24, 37, 50)):  # sparkle on the tip when hovering links
        pass
    cr.arc(23, 11, 2.6, 0, 2 * math.pi)
    cr.set_source_rgba(*hexc("ffd23f"), 1)
    cr.fill()


def ibeam(cr, frame=None):
    for dx, dy in ((2, 2.5), (0, 0)):
        cr.new_path()
        cr.move_to(22 + dx, 6 + dy)
        cr.curve_to(28 + dx, 6 + dy, 32 + dx, 9 + dy, 32 + dx, 14 + dy)
        cr.curve_to(32 + dx, 9 + dy, 36 + dx, 6 + dy, 42 + dx, 6 + dy)
        cr.move_to(32 + dx, 14 + dy)
        cr.line_to(32 + dx, 50 + dy)
        cr.move_to(22 + dx, 58 + dy)
        cr.curve_to(28 + dx, 58 + dy, 32 + dx, 55 + dy, 32 + dx, 50 + dy)
        cr.curve_to(32 + dx, 55 + dy, 36 + dx, 58 + dy, 42 + dx, 58 + dy)
        if dx:
            outline(cr, 8)
        else:
            cr.set_source_rgb(*hexc("ff5fa2"))
            cr.set_line_width(4.5)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.stroke()


def busy(cr, frame=0):
    # Ricky-blue blob bouncing inside a rainbow ring
    donut(cr, 32, 32, 24, frame)
    bob = math.sin(frame / FRAMES * 2 * math.pi) * 3
    cr.arc(32, 32 + bob, 8, 0, 2 * math.pi)
    cr.set_source_rgb(0.36, 0.78, 1)
    cr.fill_preserve()
    outline(cr, 2.5)
    for s in (-1, 1):
        cr.arc(32 + s * 3, 31 + bob, 1.4, 0, 2 * math.pi)
        cr.set_source_rgb(*INK)
        cr.fill()


CURSORS = {
    # name: (drawer, hotspot on 64 grid, animated, aliases)
    "left_ptr": (arrow, (6, 4), False, ["default", "arrow", "top_left_arrow", "left_arrow"]),
    "hand2": (hand, (24, 5), False, ["pointer", "hand1", "hand", "pointing_hand",
                                     "9d800788f1b08800ae810202380a0822", "e29285e634086352946a0e7090d73106"]),
    "xterm": (ibeam, (32, 32), False, ["text", "ibeam"]),
    "watch": (busy, (32, 32), True, ["wait"]),
    "left_ptr_watch": (arrow, (6, 4), True, ["progress", "half-busy", "08e8e1c95fe2fc01f976f1e063a24ccd",
                                             "3ecb610c1bf2410f44200f48c40d3599"]),
}


def main():
    out = sys.argv[1]
    cdir = os.path.join(out, "cursors")
    os.makedirs(cdir, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, (fn, (hx, hy), anim, aliases) in CURSORS.items():
            cfg = []
            frames = range(FRAMES) if anim else [None]
            for size in SIZES:
                for f in frames:
                    png = os.path.join(tmp, f"{name}-{size}-{f}.png")
                    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
                    cr = cairo.Context(s)
                    cr.scale(size / 64, size / 64)
                    fn(cr, f if f is not None else (0 if fn is busy else None))
                    s.write_to_png(png)
                    cfg.append(f"{size} {round(hx * size / 64)} {round(hy * size / 64)} {png}" + (" 70" if anim else ""))
            conf = os.path.join(tmp, f"{name}.cfg")
            with open(conf, "w") as fh:
                fh.write("\n".join(cfg) + "\n")
            subprocess.run(["xcursorgen", conf, os.path.join(cdir, name)], check=True)
            for a in aliases:
                link = os.path.join(cdir, a)
                if os.path.lexists(link):
                    os.remove(link)
                os.symlink(name, link)
    with open(os.path.join(out, "index.theme"), "w") as fh:
        fh.write("[Icon Theme]\nName=Wibblet Cursors\nComment=Cartoon cursors\nInherits=Yaru\n")
    with open(os.path.join(out, "cursor.theme"), "w") as fh:
        fh.write("[Icon Theme]\nInherits=Wibblet-cursors\n")
    print("cursor theme ready:", out)


if __name__ == "__main__":
    main()
