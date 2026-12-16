"""The base class for every desktop card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import math

from wibblet.widgets.draw import CREAM, GREEN, INK, PINK, PURPLE, SHADOW, YELLOW, rrect, stroke, text


# ---------------------------------------------------------------- widgets
class Widget:
    id = "widget"
    title = ""
    color = PINK
    w, h = 300, 200
    header = 40
    animated = False  # redrawn every frame (otherwise on tick)

    def __init__(self, app):
        self.app = app
        self.x = self.y = 0
        self.hidden = False
        self.mouse = None

    def rect(self):
        return (int(self.x) - 4, int(self.y) - 4, self.w + 16, self.h + 16)

    def contains(self, px, py):
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h

    def frame(self, cr, dots=True):
        # chunky card with a coloured title bar
        rrect(cr, 9, 10, self.w - 4, self.h - 4, 24)
        cr.set_source_rgba(*SHADOW, 0.9)
        cr.fill()
        rrect(cr, 2, 2, self.w - 4, self.h - 4, 24)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        cr.save()
        cr.clip()
        cr.rectangle(0, 0, self.w, self.header)
        cr.set_source_rgb(*self.color)
        cr.fill()
        cr.move_to(0, self.header)
        cr.line_to(self.w, self.header)
        stroke(cr, 3.5)
        cr.restore()
        rrect(cr, 2, 2, self.w - 4, self.h - 4, 24)
        stroke(cr, 4)
        text(cr, self.title, 18, 9, "Sans Bold 12.5", (1, 1, 1, 1) if self.color in (PINK, PURPLE) else INK)
        # three cute dots
        for i, c in enumerate((PINK, YELLOW, GREEN) if dots else ()):
            cr.arc(self.w - 24 - i * 18, self.header / 2 + 1, 5.5, 0, 2 * math.pi)
            cr.set_source_rgb(*c)
            cr.fill_preserve()
            stroke(cr, 2.5)

    def draw(self, cr, t):
        self.frame(cr)

    def tick(self):
        """Refresh data. Return True if a redraw is needed."""
        return False

    def click(self, lx, ly, button=1):
        return False
