#!/usr/bin/env python3
"""Draws the Wibblet cartoon folder icon theme.

Usage: folders.py THEME_DIR BASE_THEME
Makes an icon theme that only replaces folder icons and inherits everything else from
BASE_THEME, so app icons, symbolic icons and dark mode stay as they are.
"""
import math
import os
import sys

import cairo
import gi

gi.require_foreign("cairo")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

INK = (0.17, 0.13, 0.25)

# icon name: (badge emoji or None for a smiley face, front colour, back colour)
FOLDERS = {
    "folder": (None, "ffd23f", "ff9a3c"),
    "inode-directory": (None, "ffd23f", "ff9a3c"),
    "folder-open": ("✨", "ffe680", "ff9a3c"),
    "user-home": ("🏠", "ff9a3c", "ff5fa2"),
    "user-desktop": ("🖥️", "6fd3ff", "4f7bff"),
    "folder-documents": ("📄", "5ec8ff", "3b82f6"),
    "folder-download": ("📥", "5ee27a", "21b573"),
    "folder-music": ("🎵", "c08bff", "7b5cff"),
    "folder-pictures": ("🖼️", "ff8fc4", "ff5fa2"),
    "folder-videos": ("🎬", "ff7a6b", "e2445c"),
    "folder-templates": ("📐", "4fe0c8", "16a89a"),
    "folder-publicshare": ("🌍", "8fe36b", "3fb8ff"),
    "folder-remote": ("☁️", "a6e3ff", "5ec8ff"),
    "folder-recent": ("🕒", "ffd8a8", "ff9a3c"),
}
SIZES = {32: (8, 40), 64: (41, 96), 256: (97, 512)}  # drawn size: (min, max) it covers


def hexc(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def shade(c, k):
    return tuple(max(0, min(1, v * k)) for v in c)


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def folder(cr, front, back, emoji, small):
    """Draws on a 256x256 canvas (scaled for smaller sizes)."""
    lw = 14 if small else 9
    # shadow
    rrect(cr, 22, 70, 222, 164, 34)
    cr.set_source_rgba(*INK, 1)
    cr.fill()
    # back sheet with the tab
    cr.new_path()
    cr.move_to(16, 74)
    cr.arc(46, 52, 30, math.pi, 1.5 * math.pi)
    cr.line_to(96, 22)
    cr.curve_to(110, 22, 112, 44, 128, 44)
    cr.line_to(210, 44)
    cr.arc(212, 74, 30, 1.5 * math.pi, 2 * math.pi)
    cr.line_to(242, 120)
    cr.line_to(16, 120)
    cr.close_path()
    cr.set_source_rgb(*back)
    cr.fill_preserve()
    cr.set_source_rgb(*INK)
    cr.set_line_width(lw)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.stroke()
    # a peek of paper
    if not small:
        rrect(cr, 40, 56, 176, 60, 12)
        cr.set_source_rgb(1, 0.99, 0.96)
        cr.fill_preserve()
        cr.set_line_width(6)
        cr.set_source_rgb(*INK)
        cr.stroke()
    # front
    rrect(cr, 12, 84, 232, 150, 32)
    g = cairo.LinearGradient(0, 84, 0, 234)
    g.add_color_stop_rgb(0, *shade(front, 1.06))
    g.add_color_stop_rgb(1, *shade(front, 0.88))
    cr.set_source(g)
    cr.fill_preserve()
    cr.set_source_rgb(*INK)
    cr.set_line_width(lw)
    cr.stroke()
    # shine
    if not small:
        cr.save()
        cr.translate(52, 108)
        cr.scale(1, 0.32)
        cr.arc(0, 0, 26, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.fill()
        for x, y, r in ((214, 206, 9), (34, 208, 6), (222, 112, 5)):
            cr.arc(x, y, r, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.3)
            cr.fill()
    if emoji is None:
        # a happy face
        for sx in (-1, 1):
            cr.arc(128 + sx * 30, 150, 11 if small else 9, 0, 2 * math.pi)
            cr.set_source_rgb(*INK)
            cr.fill()
        if not small:
            for sx in (-1, 1):
                cr.arc(128 + sx * 54, 172, 11, 0, 2 * math.pi)
                cr.set_source_rgba(1, 0.4, 0.55, 0.55)
                cr.fill()
        cr.arc(128, 166, 18, 0.2, math.pi - 0.2)
        cr.set_source_rgb(*INK)
        cr.set_line_width(lw if small else 8)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.stroke()
    else:
        # round badge with the emoji
        r = 52 if small else 46
        cr.arc(128 + 3, 160 + 4, r, 0, 2 * math.pi)
        cr.set_source_rgba(*INK, 0.9)
        cr.fill()
        cr.arc(128, 160, r, 0, 2 * math.pi)
        cr.set_source_rgb(1, 0.99, 0.96)
        cr.fill_preserve()
        cr.set_source_rgb(*INK)
        cr.set_line_width(lw * 0.7)
        cr.stroke()
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription(f"Noto Color Emoji {66 if small else 54}"))
        layout.set_text(emoji, -1)
        _ink, log = layout.get_pixel_extents()
        cr.move_to(128 - log.width / 2 - log.x, 160 - log.height / 2 - log.y)
        PangoCairo.show_layout(cr, layout)


def main():
    out, base = sys.argv[1], sys.argv[2]
    dirs = []
    for size, (lo, hi) in SIZES.items():
        d = f"{size}x{size}/places"
        dirs.append((d, size, lo, hi))
        os.makedirs(os.path.join(out, d), exist_ok=True)
        for name, (emoji, f, b) in FOLDERS.items():
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
            cr = cairo.Context(surf)
            cr.scale(size / 256, size / 256)
            folder(cr, hexc(f), hexc(b), emoji, size <= 32)
            surf.write_to_png(os.path.join(out, d, f"{name}.png"))
    with open(os.path.join(out, "index.theme"), "w") as fh:
        fh.write("[Icon Theme]\nName=Wibblet\nComment=Cartoon folders on top of " + base + "\n")
        fh.write(f"Inherits={base},Yaru,hicolor\nDirectories={','.join(d for d, *_ in dirs)}\n")
        for d, size, lo, hi in dirs:
            fh.write(f"\n[{d}]\nSize={size}\nContext=Places\nType=Scalable\nMinSize={lo}\nMaxSize={hi}\n")
    print(f"drew {len(FOLDERS)} folders x {len(SIZES)} sizes")


if __name__ == "__main__":
    main()
