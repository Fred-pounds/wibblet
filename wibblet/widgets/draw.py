"""Colours and cartoon drawing helpers, including the smart dark-mode filter."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import math
import re

import cairo
from gi.repository import Pango, PangoCairo

from wibblet import core


INK = (0.17, 0.13, 0.25)


CREAM = (1.0, 0.99, 0.97)


DARK = bool(core.settings().get("dark", True))


# In dark mode the cards are drawn light and then flipped, so the soft grey labels are swapped
# for deeper shades here: after the flip they come out as bright, easy-to-read lavender.
DARK_SWAP = {"7a6a99": "2e2448", "9a8ab9": "3d3260", "5a9a6a": "1f5a2c", "6a5a8a": "2e2448"}


def hexc(h, a=None):
    h = h.lstrip("#")
    if DARK:
        h = DARK_SWAP.get(h.lower(), h)
    c = tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return c if a is None else c + (a,)


PINK, YELLOW, BLUE, GREEN, PURPLE, ORANGE = (hexc(c) for c in
                                             ("ff5fa2", "ffd23f", "3ec5ff", "5ee27a", "a06bff", "ff9a3c"))


def rrect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


# ---------------------------------------------------------------- dark mode ("smart dark")
# Cards are drawn as usual, then their lightness is flipped while keeping each colour's hue:
# cream -> deep purple, ink text -> soft light text, pink stays pink. Emoji and photos are
# repainted afterwards in their real colours.
_KEEP = None  # while a card is being drawn in dark mode: [(matrix, redraw_fn)]


EMOJI_RE = re.compile("[\u2190-\u21ff\u2300-\u23ff\u2460-\u27bf\u2900-\u2bff\U0001F000-\U0001FAFF]")


SHADOW = (0.93, 0.92, 0.98) if DARK else INK  # flipped by the filter, so it still lands dark


def keep_colour(cr, fn):
    """Draw now; in dark mode also repaint it on top after the filter (photos, app icons)."""
    fn()
    if _KEEP is not None:
        _KEEP.append((cr.get_matrix(), fn))


def dark_paint(cr, fn, lift=(0.12, 0.085, 0.21)):
    """Run fn() (which draws a card), through the smart-dark filter when dark mode is on."""
    global _KEEP
    if not DARK:
        return fn()
    _KEEP = keep = []
    try:
        cr.push_group()
        fn()
        art = cr.pop_group()
    finally:
        _KEEP = None
    cr.push_group()
    cr.set_source(art)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_DIFFERENCE)  # flip lightness...
    cr.set_source_rgb(1, 1, 1)
    cr.mask(art)
    cr.set_operator(cairo.OPERATOR_HSL_COLOR)  # ...but keep the original hue and saturation
    cr.set_source(art)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_LIGHTEN)  # lift pure black to a cosy purple (light colours untouched)
    cr.set_source_rgb(*lift)
    cr.mask(art)
    cr.set_operator(cairo.OPERATOR_OVER)
    cr.set_source(cr.pop_group())
    cr.paint()
    saved = cr.get_matrix()
    for m, redraw in keep:  # emoji + photos in their true colours
        cr.save()
        cr.set_matrix(m)
        redraw()
        cr.restore()
    cr.set_matrix(saved)


def text(cr, s, x, y, font="Sans Bold 11", rgba=INK, align="left", width=None, wrap=False):
    if "Ricky" in s:  # your wibblet goes by the name you gave it
        from wibblet import characters
        s = characters.named(s)
    if _KEEP is not None:
        # inside the dark filter: ink text -> almost black (comes out almost white), and white text
        # on a coloured header -> ink (comes out light on the darkened header)
        a = rgba[3] if len(rgba) == 4 else 1
        if tuple(rgba[:3]) == INK:
            rgba = (0.05, 0.03, 0.09, a)
        elif tuple(rgba[:3]) == (1, 1, 1) and a > 0:
            rgba = (0.05, 0.03, 0.09, a)
    if _KEEP is not None and EMOJI_RE.search(s) and (len(rgba) < 4 or rgba[3] > 0):
        _KEEP.append((cr.get_matrix(), lambda x=x: text(cr, s, x, y, font, (0, 0, 0, 0), align, width, wrap)))
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription(font))
    if width:
        layout.set_width(int(width * Pango.SCALE))
        if wrap:
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_spacing(int(3 * Pango.SCALE))
        else:
            layout.set_ellipsize(Pango.EllipsizeMode.END)
    layout.set_text(s, -1)
    _ink, log = layout.get_pixel_extents()
    if align == "center":
        x -= log.width / 2
    elif align == "right":
        x -= log.width
    cr.move_to(x - log.x, y)
    cr.set_source_rgba(*(rgba if len(rgba) == 4 else (*rgba, 1)))
    PangoCairo.show_layout(cr, layout)
    cr.new_path()  # don't let the next shape connect to the text position
    return log.width, log.height


def stroke(cr, w=3.5):
    cr.set_source_rgb(*INK)
    cr.set_line_width(w)
    cr.stroke()


def star(cr, x, y, r, rot=0.0):
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = rot + i * math.pi / 5 - math.pi / 2
        (cr.move_to if i == 0 else cr.line_to)(x + math.cos(a) * rr, y + math.sin(a) * rr)
    cr.close_path()


def hsv_rgb(h, s=0.7, v=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]
