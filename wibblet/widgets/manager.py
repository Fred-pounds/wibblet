"""Card windows, layout, and the manager that runs the whole desktop layer."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import fcntl
import json
import math
import os
import signal
import threading
import time

import cairo
from gi.repository import GLib, Gdk, GdkX11, Gio, Gtk

from wibblet import core

from wibblet.widgets.cards.agents import AgentsWidget
from wibblet.widgets.cards.arcade import ArcadeWidget
from wibblet.widgets.cards.clock import ClockWidget
from wibblet.widgets.cards.gallery import GalleryWidget
from wibblet.widgets.cards.health import HealthWidget
from wibblet.widgets.cards.launch import LaunchWidget
from wibblet.widgets.cards.music import MusicWidget
from wibblet.widgets.cards.note import NoteWidget
from wibblet.widgets.cards.quests import QuestWidget
from wibblet.widgets.cards.today import TodayWidget
from wibblet.widgets.draw import DARK, INK, PINK, YELLOW, dark_paint, hexc, rrect, star, stroke, text
from wibblet.widgets.focus import Focus
from wibblet.widgets.paths import LAYOUT_FILE, M
from wibblet.widgets.popups import Splash, StoryCard
from wibblet.widgets.sky import SkyLayer
from wibblet.widgets.stickers import STICKERS_FILE, StickerWindow, load_placed, open_album
from wibblet.widgets.weather import fetch_weather


LAYOUT_VERSION = 5


# A pinboard collage: roughly three columns, but every card is nudged, staggered and tilted
# its own way so nothing lines up too neatly. Sun, rainbow and meadow stay visible.
GRID = {"clock": (44, 28), "quests": (72, 288), "health": (30, 646),
        "launch": (488, 52), "music": (482, 428), "arcade": (512, 650),
        "note": (1126, 34), "gallery": (1104, 396), "today": (1590, 404), "agents": (1500, 40)}


TILT = {"clock": -3.2, "quests": 2.4, "health": -2.6, "launch": 1.5, "music": -2.0, "arcade": 2.2,
        "note": 0.0, "gallery": 3.0, "today": -2.4, "agents": 1.8}


# Little hand-drawn doodles around the cards: (kind, x, y, colour, size) in card coordinates;
# negative / beyond-size values sit just outside the card, in the click-through margin.
DOODLES = {
    "clock": [("sparkle", -18, 30, "ffd23f", 13), ("heart", 404, 196, "ff5fa2", 11)],
    "quests": [("squiggle", -30, 150, "2ee6c8", 12), ("star", 396, 20, "ffd23f", 12)],
    "health": [("flower", 398, 40, "ff8fc4", 12), ("sparkle", 190, 232, "ffffff", 10)],
    "launch": [("star", -24, 300, "ff9a3c", 13), ("sparkle", 624, 40, "ffffff", 12)],
    "music": [("note", 620, 30, "c08bff", 15), ("note", 636, 120, "ff5fa2", 12)],
    "arcade": [("heart", -26, 60, "ff5fa2", 12), ("squiggle", 560, 196, "ffd23f", 12)],
    "note": [("swirl", -26, 250, "ff9a3c", 12), ("sparkle", 310, 300, "ffffff", 11)],
    "gallery": [("heart", -26, 40, "ff5fa2", 13), ("star", 456, 300, "ffd23f", 11),
                ("sparkle", 420, -26, "ffffff", 10)],
    "today": [("sparkle", -22, 200, "ffffff", 11), ("star", 300, 24, "ffd23f", 10)],
}


# How each card is stuck to the desktop: washi tape, a push pin, or a sticker
DECOR = {"clock": ("pin", PINK), "quests": ("tape", hexc("a6e3ff")), "launch": ("tape", hexc("ffd23f")),
         "music": ("pin", hexc("2ee6c8")), "arcade": ("tape", hexc("ff9ac8")), "note": ("tape", hexc("ffb3d9")),
         "health": ("pin", hexc("ffd23f")), "gallery": ("tape", hexc("a6e3ff")), "today": ("pin", hexc("ff5c6c"))}


STICKERS = {"clock": ("⭐", "right", -8), "music": ("🎵", "left", -10), "arcade": ("✨", "right", 6),
            "quests": ("🏆", "left", 8)}


class WidgetWindow(Gtk.Window):
    def __init__(self, mgr, cls):
        super().__init__()
        self.mgr = mgr
        self.card = cls(self)
        w = self.card
        self.set_wmclass("wibblet-widget", "Wibblet-widget")  # the GNOME extension looks for this
        self.set_title(f"Wibblet {w.id}")
        self.set_decorated(False)
        self.set_app_paintable(True)
        self.set_resizable(False)
        self.set_keep_below(True)  # until extension v2 is found; see Manager.join_normal_layer
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(w.id == "note")  # only the note needs the keyboard
        # Not sticky on purpose: GNOME draws "all workspaces" windows above everything during the
        # workspace-switch slide. The Manager moves us to whichever workspace is active instead.
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.tilt = math.radians(TILT.get(w.id, 0))
        self.hover = 0.0  # 0..1, eased
        self.hovering = False
        self.set_default_size(w.w + 2 * M, w.h + 2 * M)
        self.set_size_request(w.w + 2 * M, w.h + 2 * M)

        overlay = Gtk.Overlay()
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                             | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.area.connect("draw", self.on_draw)
        self.area.connect("button-press-event", self.on_press)
        self.area.connect("button-release-event", self.on_release)
        self.area.connect("motion-notify-event", self.on_motion)
        self.area.connect("leave-notify-event", self.on_leave)
        overlay.add(self.area)
        if isinstance(w, NoteWidget):
            v = w.view
            v.set_halign(Gtk.Align.START)
            v.set_valign(Gtk.Align.START)
            v.set_margin_start(M + 18)
            v.set_margin_top(M + 50)
            v.set_size_request(w.w - 40, w.h - 66)
            overlay.add_overlay(v)
        self.add(overlay)
        self.flash = None
        self.pressed = False
        self.connect("configure-event", self.on_configure)
        self.connect("delete-event", lambda *_: True)
        self.connect("realize", self.set_shape)
        self.area.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
        self.area.connect("enter-notify-event", self.on_enter)

    def set_shape(self, *_):
        # only the card itself catches the mouse; the margins pass clicks to the desktop
        w = self.card
        pad = int(abs(math.sin(self.tilt)) * w.w / 2) + 10
        r = cairo.RectangleInt(M - pad, M - pad - 14, w.w + 2 * pad, w.h + 2 * pad + 14)
        self.input_shape_combine_region(cairo.Region(r))

    def local(self, x, y):
        """Window pixel -> unrotated card coordinates."""
        w = self.card
        dx, dy = x - M - w.w / 2, y - M - w.h / 2
        c, s_ = math.cos(-self.tilt), math.sin(-self.tilt)
        return dx * c - dy * s_ + w.w / 2, dx * s_ + dy * c + w.h / 2

    # ---- API the widgets call
    def redraw(self, _w=None):
        if hasattr(self, "area"):
            self.area.queue_draw()

    def refresh(self, w):
        w.next = 0
        if w.tick():
            self.area.queue_draw()

    def cheer(self, msg, big=False):
        self.flash = (msg, time.time() + 3)
        self.area.queue_draw()
        GLib.timeout_add(3100, lambda: self.area.queue_draw() or False)

    # ---- drawing
    def on_draw(self, _a, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        w = self.card
        lift = self.hover
        cr.translate(M + w.w / 2, M + w.h / 2)
        cr.rotate(self.tilt * (1 - 0.6 * lift))  # straightens a bit when you point at it
        sc = 1 + 0.015 * lift
        cr.scale(sc, sc)
        cr.translate(-w.w / 2, -w.h / 2 - 3 * lift)
        self.doodles(cr, self.mgr.t)
        dark_paint(cr, lambda: (w.draw(cr, self.mgr.t), self.decorate(cr)))
        if self.flash and time.time() < self.flash[1]:
            bw = w.w - 40
            rrect(cr, 20, w.h - 52, bw, 34, 17)
            cr.set_source_rgba(*INK, 0.94)
            cr.fill()
            text(cr, self.flash[0], w.w / 2, w.h - 45, "Sans Bold 10", (1, 1, 1, 1), "center", width=bw - 24)
        elif self.flash:
            self.flash = None
        return False


    def doodles(self, cr, t):
        for kind, x, y, col, r in DOODLES.get(self.card.id, ()):
            c = hexc(col)
            wob = math.sin(t * 1.3 + x * 0.05) * 0.12
            cr.save()
            cr.translate(x, y)
            cr.rotate(wob)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            if kind == "star":
                star(cr, 0, 0, r)
                cr.set_source_rgb(*c)
                cr.fill_preserve()
                stroke(cr, 2.5)
            elif kind == "sparkle":
                cr.move_to(0, -r)
                for a in range(4):
                    ang = a * math.pi / 2
                    cr.curve_to(0, 0, 0, 0, r * math.sin(ang + math.pi / 2), -r * math.cos(ang + math.pi / 2))
                cr.close_path()
                cr.set_source_rgb(*c)
                cr.fill_preserve()
                stroke(cr, 2.2)
            elif kind == "heart":
                cr.move_to(0, r * 0.9)
                cr.curve_to(-r * 1.6, -r * 0.2, -r * 0.6, -r * 1.3, 0, -r * 0.4)
                cr.curve_to(r * 0.6, -r * 1.3, r * 1.6, -r * 0.2, 0, r * 0.9)
                cr.set_source_rgb(*c)
                cr.fill_preserve()
                stroke(cr, 2.5)
            elif kind == "flower":
                for k in range(5):
                    a = k * 2 * math.pi / 5
                    cr.arc(math.cos(a) * r * 0.75, math.sin(a) * r * 0.75, r * 0.55, 0, 2 * math.pi)
                    cr.set_source_rgb(*c)
                    cr.fill_preserve()
                    stroke(cr, 2)
                cr.arc(0, 0, r * 0.45, 0, 2 * math.pi)
                cr.set_source_rgb(*YELLOW)
                cr.fill_preserve()
                stroke(cr, 2)
            elif kind == "squiggle":
                cr.move_to(-r * 1.5, 0)
                for k in range(4):
                    cr.rel_curve_to(r * 0.38, -r * 0.8, r * 0.38, r * 0.8, r * 0.75, 0)
                cr.set_source_rgb(*INK)
                cr.set_line_width(7)
                cr.stroke_preserve()
                cr.set_source_rgb(*c)
                cr.set_line_width(3.5)
                cr.stroke()
            elif kind == "swirl":
                cr.move_to(0, 0)
                for k in range(40):
                    a = k * 0.35
                    cr.line_to(math.cos(a) * a * r / 13, math.sin(a) * a * r / 13)
                cr.set_source_rgb(*INK)
                cr.set_line_width(6)
                cr.stroke_preserve()
                cr.set_source_rgb(*c)
                cr.set_line_width(3)
                cr.stroke()
            elif kind == "note":
                text(cr, "♪", 0, -r, f"Sans Bold {r + 6}", (*c, 1), "center")
            cr.restore()

    def decorate(self, cr):
        w = self.card
        kind, col = DECOR.get(w.id, (None, None))
        if kind == "tape":
            cr.save()
            cr.translate(w.w / 2, 2)
            cr.rotate(math.radians(-4 if w.id in ("launch", "note") else 3))
            cr.rectangle(-46, -14, 92, 26)
            cr.set_source_rgba(*col, 0.78)
            cr.fill()
            for k in range(-40, 46, 10):  # little stripes
                cr.move_to(k, -14)
                cr.line_to(k + 6, 12)
            cr.set_source_rgba(1, 1, 1, 0.35)
            cr.set_line_width(3)
            cr.stroke()
            cr.restore()
        elif kind == "pin":
            px, py = w.w / 2, 4
            cr.arc(px + 2, py + 3, 9, 0, 2 * math.pi)
            cr.set_source_rgba(*INK, 0.5)
            cr.fill()
            cr.arc(px, py, 9, 0, 2 * math.pi)
            cr.set_source_rgb(*col)
            cr.fill_preserve()
            stroke(cr, 2.5)
            cr.arc(px - 3, py - 3, 2.8, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.8)
            cr.fill()
        st = STICKERS.get(w.id)
        if st:
            emo, side, dy = st
            x = w.w - 6 if side == "right" else 6
            text(cr, emo, x, w.h - 26 + dy, "Sans 22", INK, "center")

    def on_enter(self, *_):
        self.hovering = True
        self.mgr.animate(self)
        return False

    # ---- mouse
    def on_press(self, _a, ev):
        w = self.card
        if ev.button == 3:
            self.mgr.menu(ev, self)
            return True
        if ev.button != 1:
            return False
        lx, ly = self.local(ev.x, ev.y)
        if ly <= w.header + 8:  # title bar: let GNOME move the window smoothly
            self.begin_move_drag(ev.button, int(ev.x_root), int(ev.y_root), ev.time)
            return True
        self.pressed = True
        return True

    def on_release(self, _a, ev):
        if ev.button == 1 and self.pressed:
            self.pressed = False
            if self.card.click(*self.local(ev.x, ev.y)):
                self.area.queue_draw()
        return True

    def on_motion(self, _a, ev):
        self.card.mouse = self.local(ev.x, ev.y)
        if isinstance(self.card, (LaunchWidget, ArcadeWidget, GalleryWidget)):
            self.area.queue_draw()
        return False

    def on_leave(self, _a, ev):
        if ev.detail == Gdk.NotifyType.INFERIOR:  # moved onto the note's text box: still inside
            return False
        self.card.mouse = None
        self.hovering = False
        self.mgr.animate(self)
        self.area.queue_draw()

    def on_configure(self, _w, ev):
        self.mgr.moved(self, ev.x, ev.y)
        return False


class Manager:
    CLASSES = [ClockWidget, QuestWidget, LaunchWidget, MusicWidget, ArcadeWidget, HealthWidget, NoteWidget,
               GalleryWidget, TodayWidget, AgentsWidget]

    def __init__(self):
        css = Gtk.CssProvider()
        css.load_from_data(b"""
            window { background-color: transparent; }
            textview.funnote, textview.funnote text { background-color: transparent; color: %s;
                font-family: "Ubuntu Sans", sans-serif; font-weight: 700; font-size: 13px; caret-color: #ff5fa2; }
        """ % (b"#f3eeff" if DARK else b"#2b2340"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        self.wa = mon.get_workarea()
        self.t = 0.0
        self.saved = self.load()
        self.save_id = None
        self.focus = Focus(self)
        self.layered = False
        self.extras = []  # sky layer + stickers: not cards, but they live in the same layer
        self.stickers = {}
        self.sticker_mtime = None
        self.windows = []
        try:  # cards from enabled plugins
            from wibblet import plugins
            extra = plugins.cards()
        except Exception:
            extra = []
        for i, cls in enumerate(extra):
            GRID.setdefault(cls.id, (820 + 36 * i, 640 + 30 * i))
        for cls in self.CLASSES + extra:
            try:
                win = WidgetWindow(self, cls)
            except Exception:  # a broken plugin card must not take the desktop down
                if cls in extra:
                    plugins._log(cls.id.split(".")[0], "card failed to start")
                    continue
                raise
            self.windows.append(win)
        for win in self.windows:
            entry = self.saved.get(win.card.id, {})
            x, y = entry.get("pos", GRID[win.card.id])
            self.place(win, x, y)
            if not entry.get("hidden"):
                win.show_all()
                GLib.timeout_add(300, lambda w=win, xx=x, yy=y: self.place(w, xx, yy) or False)
        GLib.timeout_add(40, self.frame_tick)
        GLib.timeout_add(500, self.data_tick)
        GLib.timeout_add(1500, self.join_normal_layer)
        self.desk = None
        GLib.timeout_add(250, self.follow_workspace)
        # created after the cards so the extension stacks it underneath them
        GLib.timeout_add(2500, self.make_layer)
        GLib.timeout_add(3500, lambda: self.sync_stickers() or True)
        GLib.timeout_add_seconds(2, lambda: self.sync_stickers() or True)
        threading.Thread(target=self.weather_loop, daemon=True).start()
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self.toggle_doodle)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, lambda: self.show_splash() or True)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, self.focus_signal)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGWINCH, lambda: self.show_story(force=True) or True)
        GLib.timeout_add_seconds(30, lambda: self.show_story() or True)
        GLib.timeout_add_seconds(20 if os.environ.get("WIBBLET_LOGIN") else 6, self.show_story)
        if os.environ.get("WIBBLET_LOGIN"):
            GLib.timeout_add_seconds(4, self.show_splash)

    def weather_loop(self):
        while True:
            w = fetch_weather()
            if w and getattr(self, "layer", None):
                GLib.idle_add(lambda: self.layer.refresh_world() and False)
            time.sleep(20 * 60)

    def make_layer(self):
        self.layer = SkyLayer(self)
        self.layer.move(self.wa.x, self.wa.y)
        self.adopt(self.layer)
        return False

    def adopt(self, win):
        """Show an extra window in the widget layer (workspace + stacking like the cards)."""
        self.extras.append(win)
        win.show_all()
        if self.layered:
            win.set_keep_below(False)
            GLib.timeout_add(400, self.sink)
        gw = win.get_window()
        if gw and self.desk is not None:
            gw.move_to_desktop(self.desk)

    def sync_stickers(self, force=False):
        try:
            mt = os.path.getmtime(STICKERS_FILE)
        except OSError:
            mt = None
        if mt == self.sticker_mtime and not force:
            return
        self.sticker_mtime = mt
        placed = {p["key"]: p for p in load_placed() if "key" in p}
        for key in list(self.stickers):
            if key not in placed:
                self.stickers.pop(key).destroy()
                self.extras = [w for w in self.extras if w.get_title() != "Wibblet sticker" or w in self.stickers.values()]
        for key, item in placed.items():
            if key not in self.stickers:
                win = StickerWindow(self, item)
                self.stickers[key] = win
                self.adopt(win)
                core.sound("pop")

    def toggle_doodle(self):
        if getattr(self, "layer", None):
            self.layer.toggle_doodle()
        return True

    def focus_signal(self):
        """SIGHUP (from the top bar or `fun focus`): start focus, or stop it if one is running."""
        if self.focus.phase:
            self.focus.stop()
            msg = "Focus stopped. Notifications are back on 🔔"
        else:
            self.focus.start()
            msg = "🍅 25 min focus! Notifications are muted. You got this!"
        if self.windows:
            self.windows[0].cheer(msg)
        for w in self.windows:
            w.queue_draw()
        return True

    def show_splash(self):
        Splash(self)
        return False

    def show_story(self, force=False):
        """Open the storybook when Ricky reaches a new chapter (or when asked)."""
        try:
            info = core.story_info()
        except Exception:
            return False
        if (force or StoryCard.unseen(info)) and not getattr(self, "story_card", None):
            self.story_card = StoryCard(self, info)
            self.story_card.connect("destroy", lambda *_: setattr(self, "story_card", None))
        return False

    def toast(self, msg):
        clock = next((w for w in self.windows if w.card.id == "clock" and w.get_visible()), None)
        if clock:
            clock.cheer(msg)

    def follow_workspace(self):
        try:
            cur = GdkX11.X11Screen.get_current_desktop(Gdk.Screen.get_default())
        except Exception:
            return True
        if cur != self.desk:
            self.desk = cur
            for win in self.windows + self.extras:
                gw = win.get_window()
                if gw and win.get_visible():
                    gw.move_to_desktop(cur)
            GLib.timeout_add(200, self.sink)
        return True

    def tracker(self, method, sig=None):
        return Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
            "org.gnome.Shell", "/org/wibblet/Tracker", "org.wibblet.Tracker", method,
            None, sig, Gio.DBusCallFlags.NONE, 800, None)

    def join_normal_layer(self):
        """The desktop-icons window lives in the normal layer and lowers itself to the bottom, so
        'keep below' windows end up UNDER it and can't be clicked. With the Wibblet extension (v2)
        running, join the normal layer and let the extension pin us right above the icons and
        below every app. Without it, stay below everything (visible but not clickable)."""
        try:
            version = self.tracker("Version", GLib.VariantType("(u)")).unpack()[0]
        except GLib.Error:
            version = 0
        if version < 2:
            # Without the helper the widgets sit under the desktop icons: visible, not clickable.
            # GNOME on Wayland only loads a newly installed helper at the next login, so say so
            # once, then keep checking in case it shows up (an X11 session can reload it live).
            if not getattr(self, "told_no_helper", False):
                self.told_no_helper = True
                print("Wibblet extension v2 not running yet (log out and in once): widgets stay below", flush=True)
                GLib.timeout_add_seconds(4, lambda: self.toast(
                    "Can't click me yet? Log out and back in once to switch on the Wibblet helper 🔑") or False)
            GLib.timeout_add_seconds(30, self.join_normal_layer)
            return False
        self.layered = True
        for win in self.windows + self.extras:
            win.set_keep_below(False)
        GLib.timeout_add(300, self.sink)
        print("joined the normal layer; the extension keeps us between icons and apps", flush=True)
        return False

    def sink(self):
        try:
            self.tracker("Sink")
        except GLib.Error:
            pass
        return False

    # ---- layout
    def load(self):
        try:
            with open(LAYOUT_FILE) as f:
                data = json.load(f)
            return data if data.get("version") == LAYOUT_VERSION else {}
        except (OSError, ValueError):
            return {}

    def place(self, win, x, y):
        x = max(0, min(self.wa.width - 80, x))
        y = max(0, min(self.wa.height - 60, y))
        win.move(self.wa.x + int(x) - M, self.wa.y + int(y) - M)

    def moved(self, win, rx, ry):
        if not win.get_visible():
            return
        self.saved.setdefault(win.card.id, {})["pos"] = [rx - self.wa.x + M, ry - self.wa.y + M]
        if self.save_id:
            GLib.source_remove(self.save_id)
        self.save_id = GLib.timeout_add(700, self.save)

    def save(self):
        self.saved["version"] = LAYOUT_VERSION
        with open(LAYOUT_FILE, "w") as f:
            json.dump(self.saved, f)
        self.save_id = None
        return False

    def animate(self, win):
        """Ease the hover lift in or out."""
        def step():
            target = 1.0 if win.hovering else 0.0
            win.hover += (target - win.hover) * 0.35
            if abs(target - win.hover) < 0.02:
                win.hover = target
            win.area.queue_draw()
            return win.hover != target
        GLib.timeout_add(16, step)

    # ---- timers
    def frame_tick(self):
        self.t += 0.04
        for win in self.windows:
            if win.card.animated and win.get_visible():
                win.area.queue_draw()
        return True

    def data_tick(self):
        for win in self.windows:
            if win.get_visible() and win.card.tick():
                win.area.queue_draw()
        return True

    # ---- menu
    def menu(self, ev, win):
        m = Gtk.Menu()

        def item(label, cb):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda *_: cb())
            m.append(mi)

        item(f"🙈  Hide “{win.card.title.split('  ')[-1]}”", lambda: self.set_hidden(win, True))
        hidden = [w for w in self.windows if not w.get_visible()]
        if hidden:
            item("👀  Show all widgets", lambda: [self.set_hidden(w, False) for w in hidden])
        item("📐  Tidy up (reset layout)", self.reset)
        m.append(Gtk.SeparatorMenuItem())
        item("🎨  Doodle on the desktop  (Super+Alt+D)", self.toggle_doodle)
        item("📒  Sticker album", open_album)
        item("🎬  Show today's splash", self.show_splash)
        item("📖  Ricky's story so far", lambda: self.show_story(force=True))
        snd = core.settings().get("sounds", True)
        item("🔇  Mute fun sounds" if snd else "🔊  Turn fun sounds on",
             lambda: core.set_setting("sounds", not snd) and core.sound("pop"))
        m.append(Gtk.SeparatorMenuItem())
        item("👋  Close widgets", Gtk.main_quit)
        m.show_all()
        m.popup_at_pointer(ev)

    def set_hidden(self, win, hidden):
        self.saved.setdefault(win.card.id, {})["hidden"] = hidden
        if hidden:
            win.hide()
        else:
            x, y = self.saved[win.card.id].get("pos", GRID[win.card.id])
            self.place(win, x, y)
            win.show_all()
        self.save()

    def reset(self):
        self.saved = {"version": LAYOUT_VERSION}
        for win in self.windows:
            x, y = GRID[win.card.id]
            self.place(win, x, y)
            win.show_all()
            self.saved[win.card.id] = {"pos": [x, y]}
        self.save()


def main():
    from wibblet.pet.sensors import need_x11
    need_x11()
    os.makedirs(core.HOME, exist_ok=True)
    lock = open(os.path.join(core.HOME, ".widgets.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Widgets are already running! 🦋")
        return
    Manager()
    Gtk.main()
