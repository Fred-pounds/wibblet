#!/usr/bin/env python3
"""Draws chunky cartoon app icons (gradient tile + outline + big emoji). Usage: icons.py OUTDIR"""
import math
import os
import sys

import cairo
import gi

gi.require_foreign("cairo")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

ICONS = {
    "funzone": ("🎮", "#ff5fa2", "#a06bff"),
    "bubble": ("🫧", "#4fc3ff", "#a06bff"),
    "hop": ("🐸", "#5ee27a", "#3fb8ff"),
    "memory": ("🧠", "#ff5fa2", "#ffd23f"),
    "blaster": ("🚀", "#7b5cff", "#241a5e"),
    "doodle": ("🎨", "#ffd23f", "#ff5fa2"),
    "wheel": ("🎡", "#3ec5ff", "#5ee27a"),
    "fortune": ("🥠", "#ffe9a8", "#ff9a3c"),
    "stars": ("⭐", "#241a5e", "#c056e8"),
    "quests": ("🗺️", "#5ee27a", "#ffd23f"),
    "album": ("📒", "#ffc4e1", "#a06bff"),
    "diary": ("📔", "#e9e1ff", "#ff8fc4"),
    "write": ("✍️", "#fff1c9", "#ff6bb8"),
    "trophies": ("🏆", "#fff1b8", "#ffb000"),
    "fishing": ("🎣", "#bfe9ff", "#2fb4ff"),
    "sled": ("🛷", "#e6f4ff", "#a06bff"),
}
INK = (0.17, 0.13, 0.25)
S = 256


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def draw(emoji, c1, c2, path):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    cr = cairo.Context(surf)
    # drop shadow
    rrect(cr, 22, 26, 216, 216, 56)
    cr.set_source_rgba(*INK, 1)
    cr.fill()
    # tile
    rrect(cr, 16, 14, 216, 216, 56)
    g = cairo.LinearGradient(16, 14, 232, 230)
    g.add_color_stop_rgb(0, *hexc(c1))
    g.add_color_stop_rgb(1, *hexc(c2))
    cr.set_source(g)
    cr.fill_preserve()
    cr.set_source_rgb(*INK)
    cr.set_line_width(9)
    cr.stroke()
    # polka dots + shine
    for x, y, r in ((52, 186, 10), (196, 60, 8), (200, 190, 12), (48, 58, 6)):
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.22)
        cr.fill()
    cr.save()
    cr.translate(66, 50)
    cr.rotate(-0.6)
    cr.scale(1, 0.45)
    cr.arc(0, 0, 26, 0, 2 * math.pi)
    cr.restore()
    cr.set_source_rgba(1, 1, 1, 0.5)
    cr.fill()
    # emoji
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription("Noto Color Emoji 92"))
    layout.set_text(emoji, -1)
    _ink, log = layout.get_pixel_extents()
    cr.move_to(124 - log.width / 2 - log.x, 122 - log.height / 2 - log.y)
    PangoCairo.show_layout(cr, layout)
    surf.write_to_png(path)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "icons"
    os.makedirs(out, exist_ok=True)
    for name, (e, c1, c2) in ICONS.items():
        draw(e, c1, c2, os.path.join(out, f"{name}.png"))
    print(f"drew {len(ICONS)} icons")


if __name__ == "__main__":
    main()
