"""The note card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
from gi.repository import GLib, Gtk

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import INK, ORANGE, SHADOW, rrect, stroke, text
from wibblet.widgets.paths import NOTE_FILE


class NoteWidget(Widget):
    id, title, color = "note", "📌  Sticky note", ORANGE
    w, h = 290, 290

    def __init__(self, app):
        super().__init__(app)
        self.view = Gtk.TextView()
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.view.get_style_context().add_class("funnote")
        self.view.set_left_margin(4)
        self.view.set_right_margin(4)
        buf = self.view.get_buffer()
        try:
            with open(NOTE_FILE) as f:
                buf.set_text(f.read())
        except OSError:
            buf.set_text("✏️ Click here and write anything!\n\n• Finish the hackathon demo\n• Drink water 💧")
        self.save_id = None
        buf.connect("changed", self._changed)

    def _changed(self, buf):
        if self.save_id:
            GLib.source_remove(self.save_id)
        self.save_id = GLib.timeout_add(800, self._save)

    def _save(self):
        buf = self.view.get_buffer()
        with open(NOTE_FILE, "w") as f:
            f.write(buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True))
        self.save_id = None
        return False

    def draw(self, cr, t):
        # a paper note instead of the standard card
        rrect(cr, 9, 12, self.w - 6, self.h - 6, 10)
        cr.set_source_rgba(*SHADOW, 0.9)
        cr.fill()
        rrect(cr, 2, 4, self.w - 6, self.h - 6, 10)
        cr.set_source_rgb(1, 0.93, 0.55)
        cr.fill_preserve()
        stroke(cr, 4)
        for i in range(7):  # ruled lines
            y = 74 + i * 25
            if y > self.h - 16:
                break
            cr.move_to(14, y)
            cr.line_to(self.w - 18, y)
            cr.set_source_rgba(0.9, 0.6, 0.3, 0.35)
            cr.set_line_width(1.5)
            cr.stroke()
        # tape
        cr.save()
        cr.translate(self.w / 2, 6)
        cr.rotate(-0.06)
        cr.rectangle(-46, -10, 92, 24)
        cr.set_source_rgba(1, 0.6, 0.8, 0.85)
        cr.fill_preserve()
        cr.set_source_rgba(*INK, 0.6)
        cr.set_line_width(2)
        cr.stroke()
        cr.restore()
        text(cr, "📌 Notes", 18, 22, "Sans Bold 13")
