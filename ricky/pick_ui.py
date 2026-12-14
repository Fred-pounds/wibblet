"""Choose your pet: a window with every creature drawn live, a name box and a colour."""
import ricky  # noqa: F401  (GTK setup)
import time

from gi.repository import GLib, Gtk

import characters
import core
from ricky.config import BODY_R, SKINS, hsv
from ricky.look import LookMixin


class Preview(LookMixin):
    """Just enough of a pet to draw one creature with the real drawing code."""

    def __init__(self, kind, level=1):
        self.kind, self.level, self.skin_id = kind, level, "natural"
        self.mode, self.trick, self.outfit, self.focusing = "idle", None, None, False
        self.t, self.dir, self.blink_at = 0.0, 1, time.time() + 2

    def character(self):
        ch = dict(characters.CHARACTERS[self.kind], id=self.kind)
        ch["skin"] = self.skin_id
        return ch

    def skin(self):
        if self.skin_id == "rainbow":
            return hsv((self.t * 0.08) % 1, 0.55)
        if self.skin_id == "bubblegum":
            return SKINS["bubblegum"]
        return characters.CHARACTERS[self.kind]["color"]

    def hungry(self):
        return False

    def draw(self, cr, w, h, unlocked=()):
        import math
        squash = math.sin(self.t * 2.5) * 0.03
        cr.save()
        cr.translate(w / 2, h - BODY_R - 14)
        self._draw_body(cr, squash, list(unlocked))
        cr.restore()


def open_picker(pet=None, on_change=None):
    cur = characters.current()
    level = getattr(pet, "level", None) or core.level_info(core.read_state()["xp"])["level"]
    win = Gtk.Window(title="Choose your pet 🐾")
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_keep_above(True)
    win.set_resizable(False)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    for side in ("start", "end", "top", "bottom"):
        getattr(outer, f"set_margin_{side}")(20)
    win.add(outer)
    head = Gtk.Label(xalign=0, wrap=True)
    head.set_max_width_chars(60)
    head.set_markup("<span size='large' weight='bold'>Who lives on your desktop?</span>\n"
                    "<small>Same buddy inside: quests, chats, to-dos and your XP stay exactly as they are.</small>")
    outer.add(head)

    previews = {k: Preview(k, level) for k in characters.ORDER}
    picked = {"kind": cur["id"]}
    row = Gtk.Box(spacing=8, homogeneous=True)
    outer.add(row)
    buttons = {}
    group = None
    name = Gtk.Entry(max_length=20, hexpand=True)

    for k in characters.ORDER:
        ch = characters.CHARACTERS[k]
        rb = Gtk.RadioButton.new_from_widget(group)
        rb.set_mode(False)  # a toggle-button card, not a dot
        group = group or rb
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        area = Gtk.DrawingArea()
        area.set_size_request(118, 128)
        area.connect("draw", lambda a, cr, p=previews[k]: p.draw(cr, a.get_allocated_width(),
                                                                  a.get_allocated_height()) or False)
        box.add(area)
        lbl = Gtk.Label()
        lbl.set_markup(f"<b>{ch['label']}</b>\n<small>{GLib.markup_escape_text(ch['name'])}</small>")
        lbl.set_justify(Gtk.Justification.CENTER)
        box.add(lbl)
        rb.add(box)
        rb.set_active(k == cur["id"])
        buttons[k] = (rb, area)
        row.pack_start(rb, True, True, 0)

        def toggled(btn, kind=k):
            if not btn.get_active():
                return
            old_default = characters.CHARACTERS[picked["kind"]]["name"]
            picked["kind"] = kind
            if name.get_text().strip() in ("", old_default):  # a name you typed yourself stays
                name.set_text(characters.CHARACTERS[kind]["name"])
        rb.connect("toggled", toggled)

    grid = Gtk.Grid(column_spacing=12, row_spacing=8)
    outer.add(grid)
    name.set_text(cur["name"])
    lbl = Gtk.Label(label="Name", xalign=1)
    lbl.get_style_context().add_class("dim-label")
    grid.attach(lbl, 0, 0, 1, 1)
    grid.attach(name, 1, 0, 1, 1)
    skin = Gtk.ComboBoxText()
    for s in characters.skins_for(level):
        skin.append(s, characters.SKINS[s])
    for lv, key, _ in core.UNLOCKS:
        if key in characters.SKINS and key not in characters.skins_for(level):
            skin.append(f"locked-{key}", f"{characters.SKINS[key]} (level {lv})")
    want = cur["skin"]
    if want == "auto":
        unl = characters.skins_for(level)
        want = unl[-1]
    skin.set_active_id(want if want in characters.skins_for(level) else "natural")
    lbl = Gtk.Label(label="Colour", xalign=1)
    lbl.get_style_context().add_class("dim-label")
    grid.attach(lbl, 0, 1, 1, 1)
    grid.attach(skin, 1, 1, 1, 1)

    def skin_changed(*_):
        sid = skin.get_active_id() or "natural"
        if sid.startswith("locked-"):
            skin.set_active_id("natural")
            return
        for p in previews.values():
            p.skin_id = sid
    skin.connect("changed", skin_changed)
    skin_changed()

    status = Gtk.Label(xalign=0)
    outer.add(status)
    bar = Gtk.Box(spacing=10, halign=Gtk.Align.END)
    close = Gtk.Button(label="Cancel")
    save = Gtk.Button(label="This one! ✨")
    save.get_style_context().add_class("suggested-action")
    bar.add(close)
    bar.add(save)
    outer.add(bar)

    def tick():
        if not win.get_visible():
            return False
        for k, p in previews.items():
            p.t += 1 / 30
            selected = buttons[k][0].get_active()
            p.mode = "idle"
            p.trick = "dance" if selected and int(p.t) % 6 == 0 else None
            if p.trick:
                p.trick_start = p.t - (p.t % 1)
            buttons[k][1].queue_draw()
        return True
    GLib.timeout_add(33, tick)

    def on_save(*_):
        try:
            ch = characters.choose(kind=picked["kind"], name=name.get_text(), skin=skin.get_active_id() or "natural")
        except ValueError as e:
            status.set_markup(f"<span foreground='#e0405a'>{GLib.markup_escape_text(str(e))}</span>")
            return
        win.destroy()
        if pet is not None:
            pet._char_at = 0
            pet.do_trick("spin")
            pet.confetti()
            pet.say(f"Ta-daa! I'm {ch['name']} now {ch['emoji']}", 6)
        if on_change:
            on_change()

    close.connect("clicked", lambda *_: win.destroy())
    save.connect("clicked", on_save)
    name.connect("activate", on_save)
    win.show_all()
    win.present()
    return win
