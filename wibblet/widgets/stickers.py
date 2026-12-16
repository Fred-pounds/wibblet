"""Stickers you peel from the album and place on the desktop."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import json
import math
import os
import subprocess

import cairo
from gi.repository import GLib, Gdk, Gtk

from wibblet import core

from wibblet.widgets.draw import INK, stroke, text


def open_album():
    subprocess.Popen([os.path.expanduser("~/.local/bin/fun-play"), "album"], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- stickers stuck on the desktop
STICKERS_FILE = os.path.join(core.HOME, "stickers.json")


def load_placed():
    try:
        with open(STICKERS_FILE) as f:
            return json.load(f).get("placed", [])
    except (OSError, ValueError):
        return []


def save_placed(items):
    with open(STICKERS_FILE, "w") as f:
        json.dump({"placed": items}, f)


class StickerWindow(Gtk.Window):
    S = 124

    def __init__(self, mgr, item):
        super().__init__()
        self.mgr, self.item = mgr, item
        self.set_wmclass("wibblet-widget", "Wibblet-widget")
        self.set_title("Wibblet sticker")
        self.set_decorated(False)
        self.set_app_paintable(True)
        self.set_resizable(False)
        self.set_keep_below(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_size_request(self.S, self.S)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_press)
        self.connect("configure-event", self.on_configure)
        self.connect("realize", lambda *_: self.input_shape_combine_region(
            cairo.Region(cairo.RectangleInt(14, 14, self.S - 28, self.S - 28))))
        self.move(mgr.wa.x + int(item["x"]), mgr.wa.y + int(item["y"]))

    def on_draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        meta = core.STICKERS_BY_ID.get(self.item["id"], ("?", "❓", "?", "common"))
        c = self.S / 2
        cr.translate(c, c)
        cr.rotate(math.radians(self.item.get("rot", 0)))
        rare = {"common": (1, 1, 1), "rare": (0.75, 0.92, 1), "epic": (0.9, 0.8, 1), "legendary": (1, 0.93, 0.6)}[meta[3]]
        cr.arc(3, 5, 44, 0, 2 * math.pi)
        cr.set_source_rgba(*INK, 0.85)
        cr.fill()
        cr.arc(0, 0, 44, 0, 2 * math.pi)
        cr.set_source_rgb(*rare)
        cr.fill_preserve()
        stroke(cr, 3)
        text(cr, meta[1], 0, -30, "Noto Color Emoji 34", INK, "center")
        cr.arc(-22, -24, 7, 0, 2 * math.pi)  # glossy sticker shine
        cr.set_source_rgba(1, 1, 1, 0.6)
        cr.fill()
        return False

    def on_press(self, _w, ev):
        if ev.button == 1:
            self.begin_move_drag(ev.button, int(ev.x_root), int(ev.y_root), ev.time)
        elif ev.button == 3:
            m = Gtk.Menu()
            for label, cb in (("🫳  Peel off", self.peel), ("📒  Open sticker album", open_album)):
                mi = Gtk.MenuItem(label=label)
                mi.connect("activate", lambda *_, f=cb: f())
                m.append(mi)
            m.show_all()
            m.popup_at_pointer(ev)
        return True

    def peel(self):
        save_placed([p for p in load_placed() if p.get("key") != self.item.get("key")])
        core.sound("pop")
        self.mgr.sync_stickers(force=True)

    def on_configure(self, _w, ev):
        x, y = ev.x - self.mgr.wa.x, ev.y - self.mgr.wa.y
        if (x, y) != (self.item["x"], self.item["y"]) and self.get_visible():
            self.item["x"], self.item["y"] = x, y
            GLib.timeout_add(600, self.persist)
        return False

    def persist(self):
        items = load_placed()
        for p in items:
            if p.get("key") == self.item.get("key"):
                p["x"], p["y"] = self.item["x"], self.item["y"]
        save_placed(items)
        return False
