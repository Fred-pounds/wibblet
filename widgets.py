#!/usr/bin/env python3
"""Funbox desktop widgets: a cartoon layer that sits on the wallpaper, under your windows.
Clock, quick launch, quests, laptop health, now playing, sticky note, and butterflies.
Drag a widget by its title bar. Right-click any widget for options."""
import os

os.environ.setdefault("GDK_BACKEND", "x11")
os.environ["LC_TIME"] = "en_GB.UTF-8"  # English day/month names (calendar too)

import datetime  # noqa: E402
import fcntl  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import signal  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_foreign("cairo")
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import GdkX11
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import core  # noqa: E402
import friends  # noqa: E402
import world  # noqa: E402

INK = (0.17, 0.13, 0.25)
CREAM = (1.0, 0.99, 0.97)
LAYOUT_FILE = os.path.join(core.HOME, "widgets.json")
NOTE_FILE = os.path.join(core.HOME, "note.txt")
PORT = 7777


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

# ---------------------------------------------------------------- drawing helpers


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


class ClockWidget(Widget):
    id, title, color = "clock", "⏰  Right now", YELLOW
    animated = False
    w, h = 380, 210

    def __init__(self, app):
        super().__init__(app)
        self.last = ""
        self.hit = []
        self.weather = None
        self.wnext = 0

    def tick(self):
        now = time.strftime("%H:%M:%S")
        changed = now != self.last
        self.last = now
        if time.time() > self.wnext:
            self.wnext = time.time() + 60
            self.weather = read_weather()
        return changed

    @property
    def focus(self):
        return self.app.mgr.focus

    def draw(self, cr, t):
        self.frame(cr, dots=False)
        self.hit = []
        f = self.focus
        # header pill: start / stop focus
        label = "🍅 Focus" if not f.phase else "✖ Stop"
        rrect(cr, self.w - 112, 8, 98, 26, 13)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, label, self.w - 63, 12, "Sans Bold 9.5", INK, "center")
        self.hit.append((self.w - 112, 6, 98, 30, "stop" if f.phase else "start"))
        if f.phase:
            return self.draw_focus(cr, t)
        now = datetime.datetime.now()
        # analog face
        cx, cy, r = 92, 124, 58
        cr.arc(cx, cy + 4, r, 0, 2 * math.pi)
        cr.set_source_rgb(*INK)
        cr.fill()
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.set_source_rgb(1, 1, 1)
        cr.fill_preserve()
        stroke(cr, 4.5)
        for i in range(12):
            a = i * math.pi / 6
            cr.arc(cx + math.sin(a) * 45, cy - math.cos(a) * 45, 5 if i % 3 == 0 else 3, 0, 2 * math.pi)
            cr.set_source_rgb(*(PINK, YELLOW, BLUE, GREEN)[i % 4])
            cr.fill()
        for side in (-1, 1):  # blushing clock cheeks
            cr.arc(cx + side * 24, cy + 22, 8, 0, 2 * math.pi)
            cr.set_source_rgba(*PINK, 0.35)
            cr.fill()
        h, m, s = now.hour % 12, now.minute, now.second
        for ang, ln, wd, col in (((h + m / 60) * 30, 26, 7, INK), ((m + s / 60) * 6, 38, 5, PINK), (s * 6, 44, 2.5, BLUE)):
            a = math.radians(ang)
            cr.move_to(cx, cy)
            cr.line_to(cx + math.sin(a) * ln, cy - math.cos(a) * ln)
            cr.set_source_rgb(*col)
            cr.set_line_width(wd)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.stroke()
        cr.arc(cx, cy, 6, 0, 2 * math.pi)
        cr.set_source_rgb(*YELLOW)
        cr.fill_preserve()
        stroke(cr, 3)
        # digital + date
        text(cr, now.strftime("%H:%M"), 172, 56, "Sans Bold 38")
        text(cr, now.strftime("%A"), 174, 118, "Sans Bold 14", hexc("ff5fa2"))
        text(cr, now.strftime("%d %B %Y"), 174, 142, "Sans 12")
        hr = now.hour
        greet = ("Night owl mode 🦉" if hr < 5 else "Good morning ☀️" if hr < 12 else
                 "Good afternoon 🌈" if hr < 17 else "Good evening 🌆" if hr < 21 else "Cozy night 🌙")
        text(cr, greet, 174, 166, "Sans Bold 11", hexc("7a6a99"))
        w = self.weather
        if w:
            text(cr, f"{WEATHER_EMOJI[w['kind']]} {w['temp']}°  {w['place']}", 174, 186, "Sans Bold 9.5", hexc("3b82f6"))

    def draw_focus(self, cr, t):
        f = self.focus
        left = f.left()
        total = (FOCUS_MIN if f.phase == "focus" else BREAK_MIN) * 60
        frac = 1 - left / total
        cx, cy, r = 92, 128, 56
        # progress ring
        cr.arc(cx, cy, r + 6, 0, 2 * math.pi)
        cr.set_source_rgb(0.95, 0.92, 1)
        cr.fill()
        cr.arc(cx, cy, r + 6, -math.pi / 2, -math.pi / 2 + 2 * math.pi * frac)
        cr.set_source_rgb(*(PINK if f.phase == "focus" else GREEN))
        cr.set_line_width(9)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.stroke()
        # tomato (or tea cup on break)
        bob = math.sin(t * 2) * 2
        if f.phase == "focus":
            cr.arc(cx, cy + 6 + bob, 34, 0, 2 * math.pi)
            cr.set_source_rgb(*hexc("ff5c4d"))
            cr.fill_preserve()
            stroke(cr, 3.5)
            for k in range(5):
                a = k * 2 * math.pi / 5 - math.pi / 2
                cr.move_to(cx, cy - 26 + bob)
                cr.line_to(cx + math.cos(a) * 14, cy - 26 + bob + math.sin(a) * 9)
            cr.set_source_rgb(*hexc("3fbd57"))
            cr.set_line_width(6)
            cr.stroke()
            cr.arc(cx - 12, cy - 4 + bob, 6, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.5)
            cr.fill()
            for side in (-1, 1):
                cr.arc(cx + side * 10, cy + 8 + bob, 3.2, 0, 2 * math.pi)
                cr.set_source_rgb(*INK)
                cr.fill()
            cr.arc(cx, cy + 16 + bob, 6, 0.3, math.pi - 0.3)
            stroke(cr, 2.5)
        else:
            text(cr, "☕", cx, cy - 30 + bob, "Sans 40", INK, "center")
        mm, ss = divmod(int(left + 0.99), 60)
        text(cr, f"{mm:02d}:{ss:02d}", 172, 56, "Sans Bold 38")
        state = ("Focus time 🍅" if f.phase == "focus" else "Break time ☕") + ("  (paused)" if f.paused_left is not None else "")
        text(cr, state, 174, 118, "Sans Bold 13", hexc("ff5fa2"))
        text(cr, "Ricky is guarding the door 🛡️" if f.phase == "focus" else "Stretch, sip, breathe 🌿",
             174, 142, "Sans 10", hexc("7a6a99"))
        bx = 174
        for lbl, act, col in ((("▶ Resume" if f.paused_left is not None else "⏸ Pause"), "pause", YELLOW),
                              ("⏭ Skip", "skip", (1, 1, 1))):
            rrect(cr, bx + 2, 168 + 3, 86, 28, 11)
            cr.set_source_rgb(*INK)
            cr.fill()
            rrect(cr, bx, 166, 86, 28, 11)
            cr.set_source_rgb(*col)
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, lbl, bx + 43, 171, "Sans Bold 9.5", INK, "center")
            self.hit.append((bx, 166, 86, 30, act))
            bx += 96

    def click(self, lx, ly, button=1):
        f = self.focus
        for x, y, w, h, act in self.hit:
            if x <= lx <= x + w and y <= ly <= y + h:
                if act == "start":
                    f.start()
                    self.app.cheer("🍅 25 min focus! Notifications are muted. You got this!")
                elif act == "stop":
                    f.stop()
                    self.app.cheer("Focus stopped. Notifications are back on 🔔")
                elif act == "pause":
                    f.toggle_pause()
                elif act == "skip":
                    f.finish_phase()
                return True
        return False


class LaunchWidget(Widget):
    id, title, color = "launch", "🚀  Quick launch", BLUE
    w, h = 600, 330
    APPS = ["google-chrome.desktop", "firefox_firefox.desktop", "code_code.desktop", "org.gnome.Terminal.desktop",
            "org.gnome.Nautilus.desktop", "brave_brave.desktop", "libreoffice-writer.desktop",
            "thunderbird_thunderbird.desktop", "org.gnome.Calculator.desktop", "freeshow_freeshow.desktop",
            "org.gnome.Rhythmbox3.desktop", "org.gnome.Settings.desktop"]
    FOLDERS = [("🏠", "Home", "~"), ("📥", "Downloads", "~/Downloads"), ("📄", "Docs", "~/Documents"),
               ("🛠️", "Projects", "~/Documents/Projects"), ("🏆", "Hacks", "~/Documents/hackathons"),
               ("🖼️", "Photos", "~/Pictures")]
    WEB = [("🐙", "GitHub", "https://github.com"), ("📺", "YouTube", "https://youtube.com"),
           ("💌", "Gmail", "https://mail.google.com"), ("🤖", "Claude", "https://claude.ai"),
           ("📅", "Calendar", "https://calendar.google.com"), ("🎮", "Fun Zone", "funzone")]
    TILE = [PINK, YELLOW, GREEN, BLUE, PURPLE, ORANGE]
    SHORT = {"Google Chrome": "Chrome", "Visual Studio Code": "VS Code", "LibreOffice Writer": "Writer",
             "Brave Web Browser": "Brave", "Firefox Web Browser": "Firefox", "Thunderbird Mail": "Mail",
             "Rhythmbox Music Player": "Music"}

    def __init__(self, app):
        super().__init__(app)
        theme = Gtk.IconTheme.get_default()
        self.apps = []
        for app_id in self.APPS:
            info = Gio.DesktopAppInfo.new(app_id)
            if not info:
                continue
            pix = None
            icon = info.get_icon()
            if icon:
                try:
                    ii = theme.lookup_by_gicon(icon, 44, Gtk.IconLookupFlags.FORCE_SIZE)
                    pix = ii.load_icon() if ii else None
                except GLib.Error:
                    pix = None
            self.apps.append((info, pix))
        self.apps = self.apps[:12]
        self.folders = [(e, n, os.path.expanduser(p)) for e, n, p in self.FOLDERS if os.path.isdir(os.path.expanduser(p))][:6]
        self.buttons = []  # (x, y, w, h, kind, payload, label)
        self.pressed = None
        self._layout()

    def _layout(self):
        self.buttons = []
        cols, size, gap = 6, 64, 22
        x0 = (self.w - (cols * size + (cols - 1) * gap)) / 2
        y = 58
        for i, (info, pix) in enumerate(self.apps):
            r, c = divmod(i, cols)
            self.buttons.append((x0 + c * (size + gap), y + r * 86, size, size, "app", (info, pix), info.get_display_name()))
        y += 86 * math.ceil(len(self.apps) / cols) + 4
        pw = (self.w - 40 - 5 * 8) / 6
        for i, (e, n, p) in enumerate(self.folders):
            self.buttons.append((20 + i * (pw + 8), y, pw, 34, "folder", p, f"{e} {n}"))
        y += 44
        for i, (e, n, u) in enumerate(self.WEB):
            self.buttons.append((20 + i * (pw + 8), y, pw, 34, "web", u, f"{e} {n}"))

    def _hit(self, lx, ly):
        for b in self.buttons:
            if b[0] <= lx <= b[0] + b[2] and b[1] <= ly <= b[1] + b[3] + (16 if b[4] == "app" else 0):
                return b
        return None

    def draw(self, cr, t):
        self.frame(cr)
        hover = self._hit(*self.mouse) if self.mouse else None
        for i, b in enumerate(self.buttons):
            x, y, w, h, kind, payload, label = b
            up = 4 if b is hover else 0
            if b is self.pressed:
                up = -3
            if kind == "app":
                col = self.TILE[i % 6]
                rrect(cr, x + 3, y + 5, w, h, 20)
                cr.set_source_rgb(*INK)
                cr.fill()
                rrect(cr, x, y - up, w, h, 20)
                g = cairo.LinearGradient(x, y, x + w, y + h)
                g.add_color_stop_rgb(0, *(min(1, c * 1.15 + 0.1) for c in col))
                g.add_color_stop_rgb(1, *col)
                cr.set_source(g)
                cr.fill_preserve()
                stroke(cr, 3.5)
                cr.arc(x + 15, y - up + 13, 5, 0, 2 * math.pi)
                cr.set_source_rgba(1, 1, 1, 0.6)
                cr.fill()
                info, pix = payload
                if pix:
                    def icon(pix=pix, px=x + (w - pix.get_width()) / 2, py=y - up + (h - pix.get_height()) / 2):
                        Gdk.cairo_set_source_pixbuf(cr, pix, px, py)
                        cr.paint()
                    keep_colour(cr, icon)
                else:
                    text(cr, "✨", x + w / 2, y - up + 16, "Sans 22", INK, "center")
                name = self.SHORT.get(label, label if len(label) <= 11 else label.split()[-1][:11])
                text(cr, name, x + w / 2, y + h + 4, "Sans Bold 8.5", INK, "center")
            else:
                col = (1, 0.96, 0.85) if kind == "folder" else (0.93, 0.9, 1)
                rrect(cr, x + 2, y + 4, w, h, 14)
                cr.set_source_rgb(*INK)
                cr.fill()
                rrect(cr, x, y - up / 2, w, h, 14)
                cr.set_source_rgb(*(YELLOW if b is hover else col))
                cr.fill_preserve()
                stroke(cr, 3)
                text(cr, label, x + w / 2, y - up / 2 + 9, "Sans Bold 8.5", INK, "center", width=w - 6)

    def click(self, lx, ly, button=1):
        b = self._hit(lx, ly)
        if not b:
            return False
        self.pressed = b
        GLib.timeout_add(160, lambda: setattr(self, "pressed", None) or self.app.redraw(self) or False)
        kind, payload = b[4], b[5]
        try:
            if kind == "app":
                payload[0].launch([], None)
                self.app.cheer(f"Launching {b[6]}! 🚀")
            elif kind == "folder":
                Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(payload, None), None)
            elif payload == "funzone":
                os.spawnlp(os.P_NOWAIT, os.path.expanduser("~/.local/bin/fun-play"), "fun-play", "index")
            else:
                Gio.AppInfo.launch_default_for_uri(payload, None)
        except (GLib.Error, OSError) as e:
            self.app.cheer(f"Oops: {e}")
        return True


class QuestWidget(Widget):
    id, title, color = "quests", "🗺️  Today's quests", PINK
    w, h = 380, 300

    def __init__(self, app):
        super().__init__(app)
        self.state = core.public_state()
        self.rows = []
        self.next = 0

    def tick(self):
        if time.time() < self.next:
            return False
        self.next = time.time() + 4
        new = core.public_state()
        changed = json.dumps(new, sort_keys=True, default=str) != json.dumps(self.state, sort_keys=True, default=str)
        self.state = new
        return changed

    def draw(self, cr, t):
        self.frame(cr)
        s = self.state
        text(cr, f"⭐ Lv {s['level']} {s['rank']}", 18, 52, "Sans Bold 13")
        text(cr, f"🔥 {s['streak']}", self.w - 18, 52, "Sans Bold 12", hexc("ff9a3c"), "right")
        bx, by, bw = 18, 80, self.w - 36
        rrect(cr, bx, by, bw, 16, 8)
        cr.set_source_rgb(0.93, 0.91, 0.96)
        cr.fill_preserve()
        stroke(cr, 2.5)
        if s["pct"] > 0:
            g = cairo.LinearGradient(bx, 0, bx + bw, 0)
            for i, c in enumerate((PINK, ORANGE, YELLOW, GREEN, BLUE, PURPLE)):
                g.add_color_stop_rgb(i / 5, *c)
            rrect(cr, bx + 2, by + 2, max(12, (bw - 4) * s["pct"] / 100), 12, 6)
            cr.set_source(g)
            cr.fill()
        text(cr, f"{s['into']} / {s['need']} XP", self.w / 2, by + 19, "Sans Bold 8", hexc("7a6a99"), "center")
        self.rows = []
        y = 120
        for q in s["quests"]:
            done = q["done"]
            rrect(cr, 16, y, self.w - 32, 36, 12)
            cr.set_source_rgb(*((0.88, 1, 0.9) if done else (1, 1, 1)))
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, q["icon"], 26, y + 6, "Sans 14")
            text(cr, q["name"], 58, y + 9, "Sans Bold 10", INK if not done else hexc("5a9a6a"), width=self.w - 180)
            if done:
                text(cr, "✅", self.w - 28, y + 6, "Sans 14", INK, "right")
            else:
                text(cr, f"{q['progress']}/{q['goal']}", self.w - 76, y + 10, "Sans Bold 9", hexc("7a6a99"), "right")
                if q.get("manual"):
                    bx2 = self.w - 64
                    rrect(cr, bx2, y + 6, 40, 24, 10)
                    cr.set_source_rgb(*YELLOW)
                    cr.fill_preserve()
                    stroke(cr, 2.5)
                    text(cr, "+1", bx2 + 20, y + 9, "Sans Bold 10", INK, "center")
                    self.rows.append((bx2, y + 6, 40, 24, q["id"]))
                else:
                    text(cr, "auto", self.w - 28, y + 11, "Sans 8", hexc("9a8ab9"), "right")
            y += 42

    def click(self, lx, ly, button=1):
        for x, y, w, h, qid in self.rows:
            if x <= lx <= x + w and y <= ly <= y + h:
                msgs = core.manual_quest(qid)
                self.next = 0
                self.app.cheer(msgs[0] if msgs else "Nice! Keep going 💪", big=bool(msgs))
                return True
        return False


class HealthWidget(Widget):
    id, title, color = "health", "💓  Laptop health", GREEN
    w, h = 380, 210

    def __init__(self, app):
        super().__init__(app)
        self.prev = None
        self.vals = {"cpu": 0, "ram": 0, "disk": 0, "bat": None}
        self.next = 0
        self.tick()

    def _cpu(self):
        with open("/proc/stat") as f:
            parts = [int(x) for x in f.readline().split()[1:]]
        idle, total = parts[3] + parts[4], sum(parts)
        pct = 0
        if self.prev:
            dt, di = total - self.prev[1], idle - self.prev[0]
            pct = 100 * (1 - di / dt) if dt else 0
        self.prev = (idle, total)
        return pct

    def tick(self):
        if time.time() < self.next:
            return False
        self.next = time.time() + 2
        mem = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":")
                mem[k] = int(v.split()[0])
        du = shutil.disk_usage(os.path.expanduser("~"))
        b = core.battery()
        self.vals = {"cpu": self._cpu(), "ram": 100 * (1 - mem["MemAvailable"] / mem["MemTotal"]),
                     "disk": 100 * du.used / du.total, "bat": b}
        return True

    def draw(self, cr, t):
        self.frame(cr)
        v = self.vals
        b = v["bat"]
        items = [("🧠", "Brain", v["cpu"], False), ("🫙", "Memory", v["ram"], False),
                 ("💾", "Storage", v["disk"], False)]
        if b:
            items.append(("🔋" if b["status"] in ("Charging", "Full") else "👾", "Battery", b["hp"], True))
        n = len(items)
        cw = (self.w - 20) / n
        for i, (emo, name, pct, inverse) in enumerate(items):
            cx, cy, r = 10 + cw * i + cw / 2, 106, 30
            load = (100 - pct) if inverse else pct
            col = GREEN if load < 55 else YELLOW if load < 80 else hexc("ff4d6d")
            cr.arc(cx, cy, r, 0.75 * math.pi, 2.25 * math.pi)
            cr.set_source_rgb(0.92, 0.9, 0.95)
            cr.set_line_width(11)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.stroke()
            cr.arc(cx, cy, r, 0.75 * math.pi, 0.75 * math.pi + 1.5 * math.pi * max(0.02, pct / 100))
            cr.set_source_rgb(*col)
            cr.stroke()
            # wobble when stressed
            wob = math.sin(t * 12 + i) * 2 if load >= 80 else 0
            text(cr, emo, cx + wob, cy - 14, "Sans 17", INK, "center")
            text(cr, f"{pct:.0f}%", cx, cy + 22, "Sans Bold 10", INK, "center")
            mood = "chill 😎" if load < 55 else "busy 😅" if load < 80 else "help 🥵"
            text(cr, name, cx, cy + 46, "Sans Bold 9", INK, "center")
            text(cr, mood, cx, cy + 62, "Sans 8.5", hexc("7a6a99"), "center")
        self.animated = any(((100 - p) if inv else p) >= 80 for _, _, p, inv in items)


class MusicWidget(Widget):
    id, title, color = "music", "🎧  Now playing", PURPLE
    w, h = 600, 180

    def __init__(self, app):
        super().__init__(app)
        self.proxies = {}
        self.player = None
        self.info = None
        self.buttons = []
        self.next = 0
        self.pressed = None

    def _players(self):
        try:
            names = Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                               "ListNames", None, GLib.VariantType.new("(as)"),
                                               Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
        except GLib.Error:
            return []
        names = [n for n in names if n.startswith("org.mpris.MediaPlayer2.")]
        for n in list(self.proxies):
            if n not in names:
                del self.proxies[n]
        for n in names:
            if n not in self.proxies:
                try:
                    self.proxies[n] = Gio.DBusProxy.new_for_bus_sync(
                        Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None, n,
                        "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", None)
                except GLib.Error:
                    pass
        return names

    def tick(self):
        if time.time() < self.next:
            return False
        self.next = time.time() + 2
        best = None
        for n in self._players():
            p = self.proxies.get(n)
            if not p:
                continue
            st = p.get_cached_property("PlaybackStatus")
            md = p.get_cached_property("Metadata")
            st = st.unpack() if st else "Stopped"
            md = md.unpack() if md else {}
            title = md.get("xesam:title") or ""
            if not title:
                continue
            artist = ", ".join(md.get("xesam:artist") or []) or md.get("xesam:album") or ""
            cand = (st == "Playing", n, {"title": title, "artist": artist, "status": st})
            if best is None or cand[0] > best[0]:
                best = cand
        old = self.info
        self.player, self.info = (best[1], best[2]) if best else (None, None)
        self.animated = bool(self.info and self.info["status"] == "Playing")
        return old != self.info

    def draw(self, cr, t):
        self.frame(cr)
        self.buttons = []
        # a little stage for Ricky
        rrect(cr, 18, 54, 104, 108, 18)
        cr.set_source_rgb(0.95, 0.92, 1)
        cr.fill_preserve()
        stroke(cr, 2.5)
        playing = bool(self.info and self.info["status"] == "Playing")
        self._mini_bloop(cr, 70, 142, t, playing)
        tx = 142
        if not self.info:
            text(cr, "Nothing playing right now 🤫", tx, 58, "Sans Bold 13")
            text(cr, "Play a song in Chrome or Rhythmbox and I'll dance!", tx, 86, "Sans 10", hexc("7a6a99"), width=self.w - tx - 20)
            self._button(cr, tx, 118, 190, 40, "▶  YouTube Music", "open")
            return
        i = self.info
        text(cr, i["title"], tx, 56, "Sans Bold 13", INK, width=self.w - tx - 24)
        text(cr, i["artist"] or " ", tx, 82, "Sans 10.5", hexc("7a6a99"), width=self.w - tx - 24)
        state = "▶ Playing" if playing else "⏸ Paused"
        text(cr, state, self.w - 22, 82, "Sans Bold 9", PINK if playing else hexc("9a8ab9"), "right")
        self._button(cr, tx, 116, 56, 42, "⏮", "Previous")
        self._button(cr, tx + 68, 116, 76, 42, "⏸" if playing else "▶", "PlayPause", PINK)
        self._button(cr, tx + 156, 116, 56, 42, "⏭", "Next")
        # equalizer
        ex = tx + 236
        for k in range(14):
            hgt = (6 + abs(math.sin(t * (2.5 + k * 0.4) + k)) * 30) if playing else 5
            rrect(cr, ex + k * 15, 156 - hgt, 9, hgt, 4)
            cr.set_source_rgb(*(PINK, ORANGE, YELLOW, GREEN, BLUE, PURPLE)[k % 6])
            cr.fill()

    def _button(self, cr, x, y, w, h, label, action, col=YELLOW):
        down = 3 if self.pressed == action else 0
        rrect(cr, x + 2, y + 5, w, h, 13)
        cr.set_source_rgb(*INK)
        cr.fill()
        rrect(cr, x, y + down, w, h, 13)
        cr.set_source_rgb(*col)
        cr.fill_preserve()
        stroke(cr, 3)
        text(cr, label, x + w / 2, y + down + h / 2 - 10, "Sans Bold 13", (1, 1, 1, 1) if col == PINK else INK, "center")
        self.buttons.append((x, y, w, h, action))

    def _mini_bloop(self, cr, x, y, t, dancing):
        bob = abs(math.sin(t * 6)) * 10 if dancing else 0
        tilt = math.sin(t * 6) * 0.25 if dancing else 0
        cr.save()
        cr.translate(x, y - bob)
        cr.rotate(tilt)
        cr.move_to(-26, -10)
        cr.curve_to(-26, -50, 26, -50, 26, -10)
        cr.curve_to(26, 6, -26, 6, -26, -10)
        cr.close_path()
        cr.set_source_rgb(0.36, 0.78, 1)
        cr.fill_preserve()
        stroke(cr, 3)
        for s in (-1, 1):
            if dancing:
                cr.move_to(s * 9 - 5, -20)
                cr.line_to(s * 9, -25)
                cr.line_to(s * 9 + 5, -20)
                stroke(cr, 2.5)
            else:
                cr.arc(s * 9, -22, 3.5, 0, 2 * math.pi)
                cr.set_source_rgb(*INK)
                cr.fill()
        cr.arc(0, -12, 5, 0.2, math.pi - 0.2)
        stroke(cr, 2.5)
        cr.restore()
        if dancing:
            for k in range(2):
                ph = (t * 0.7 + k / 2) % 1
                text(cr, "♪" if k else "♫", x + 22 + ph * 14, y - 50 - ph * 30, "Sans Bold 14", (*PINK, 1 - ph))

    def click(self, lx, ly, button=1):
        for x, y, w, h, action in self.buttons:
            if x <= lx <= x + w and y <= ly <= y + h:
                self.pressed = action
                GLib.timeout_add(150, lambda: setattr(self, "pressed", None) or self.app.redraw(self) or False)
                if action == "open":
                    Gio.AppInfo.launch_default_for_uri("https://music.youtube.com", None)
                elif self.player and self.player in self.proxies:
                    try:
                        self.proxies[self.player].call_sync(action, None, Gio.DBusCallFlags.NONE, 800, None)
                    except GLib.Error as e:
                        self.app.cheer(f"Player said no: {e.message[:60]}")
                    self.next = 0
                    GLib.timeout_add(400, lambda: self.app.refresh(self) or False)
                return True
        return False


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




class ArcadeWidget(Widget):
    id, title, color = "arcade", "🕹️  Arcade", hexc("2ee6c8")
    w, h = 600, 176
    GAMES = [("bubble", "🫧", "Bubbles", "4fc3ff"), ("hop", "🐸", "Hop", "5ee27a"),
             ("memory", "🧠", "Memory", "ff5fa2"), ("blaster", "🚀", "Blaster", "7b5cff"),
             ("doodle", "🎨", "Doodle", "ffd23f"), ("wheel", "🎡", "Wheel", "3ec5ff"),
             ("fortune", "🥠", "Fortune", "ff9a3c"), ("stars", "⭐", "Stars", "c056e8")]

    def __init__(self, app):
        super().__init__(app)
        self.hit = []
        self.pressed = None

    def draw(self, cr, t):
        self.frame(cr, dots=False)
        self.hit = []
        # "all games" pill in the header
        rrect(cr, self.w - 128, 8, 112, 26, 13)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, "All games ›", self.w - 72, 12, "Sans Bold 9.5", INK, "center")
        self.hit.append((self.w - 128, 6, 112, 30, "index"))
        n = len(self.GAMES)
        gap = (self.w - 40) / n
        for i, (gid, emo, name, col) in enumerate(self.GAMES):
            cx, cy = 20 + gap * i + gap / 2, 92
            hov = self.mouse and abs(self.mouse[0] - cx) < 30 and abs(self.mouse[1] - cy) < 34
            bob = -6 if hov else 0
            down = 3 if self.pressed == gid else 0
            r = 28
            cr.arc(cx + 3, cy + bob + 5, r, 0, 2 * math.pi)
            cr.set_source_rgb(*INK)
            cr.fill()
            cr.arc(cx, cy + bob + down, r, 0, 2 * math.pi)
            cr.set_source_rgb(*hexc(col))
            cr.fill_preserve()
            stroke(cr, 3)
            cr.arc(cx - 10, cy + bob + down - 11, 6, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.55)
            cr.fill()
            text(cr, emo, cx, cy + bob + down - 17, "Sans 23", INK, "center")
            text(cr, name, cx, 132, "Sans Bold 9.5", INK, "center")
            self.hit.append((cx - 32, cy - 34, 64, 80, gid))

    def click(self, lx, ly, button=1):
        for x, y, w, h, gid in self.hit:
            if x <= lx <= x + w and y <= ly <= y + h:
                self.pressed = gid
                GLib.timeout_add(160, lambda: setattr(self, "pressed", None) or self.app.redraw(self) or False)
                if gid == "stars":
                    cmd = ["gnome-terminal", "--title=Star Catcher", "--", "python3",
                           os.path.join(os.path.dirname(os.path.abspath(__file__)), "arcade.py")]
                else:
                    cmd = [os.path.expanduser("~/.local/bin/fun-play"), gid]
                try:
                    subprocess.Popen(cmd, start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    self.app.cheer("Game on! 🎮" if gid != "index" else "Opening the Fun Zone ✨")
                except OSError as e:
                    self.app.cheer(f"Oops: {e}")
                return True
        return False


class GalleryWidget(Widget):
    """A polaroid that swipes through ~/Pictures/Gallery by itself."""
    id, title, color = "gallery", "📸  Memories", hexc("ff8fc4")
    w, h = 440, 344
    PW, PH = 400, 246  # photo window
    EVERY = 7.0  # seconds per photo
    FOLDER = os.path.expanduser("~/Pictures/Gallery")
    EXTS = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif")

    def __init__(self, app):
        super().__init__(app)
        self.files = []
        self.idx = 0
        self.cur = self.prev = None  # cairo surfaces, ready to paint
        self.swipe = None  # (start time, direction)
        self.next_at = time.time() + 1
        self.hit = []
        self.scanned = 0
        self.rescan()
        threading.Thread(target=self.sync_if_stale, daemon=True).start()

    def sync_if_stale(self):
        try:
            with open(os.path.join(core.HOME, "gallery.json")) as fh:
                if time.time() - json.load(fh).get("last_sync", 0) < 86400:
                    return
        except (OSError, ValueError):
            pass
        try:
            import gallery_sync
            if gallery_sync.sync():
                GLib.idle_add(self.rescan)
        except Exception as e:  # never let the scan break the widget
            print("gallery sync:", e, flush=True)

    def rescan(self):
        try:
            files = sorted(f for f in os.listdir(self.FOLDER) if f.lower().endswith(self.EXTS))
        except OSError:
            files = []
        random.shuffle(files)
        self.files = files
        self.idx = 0
        self.scanned = time.time()
        self.cur = self.load(0)
        self.app.redraw(self)
        return False

    def load(self, i, tries=6):
        """Load picture i, cropped to fill the photo window. Skips files that won't open."""
        for k in range(tries):
            if not self.files:
                return None
            j = (i + k) % len(self.files)
            path = os.path.join(self.FOLDER, self.files[j])
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file(path) if os.path.getsize(path) < 25_000_000 else None
                if pb is None:
                    continue
                pb = pb.apply_embedded_orientation() or pb
                sc = max(self.PW / pb.get_width(), self.PH / pb.get_height())
                w, h = max(1, int(pb.get_width() * sc)), max(1, int(pb.get_height() * sc))
                pb = pb.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.PW, self.PH)
                c = cairo.Context(surf)
                Gdk.cairo_set_source_pixbuf(c, pb, (self.PW - w) / 2, (self.PH - h) / 2)
                c.paint()
                self.idx = j
                self.report(self.files[j])
                return (surf, self.files[j])
            except (GLib.Error, OSError):
                continue
        return None

    def report(self, fname):
        """Tell Ricky what's on show and where the card is (for visits)."""
        try:
            win = self.app
            if not win.get_visible():
                return
            x, y = win.get_position()
            cap = self.caption(fname)
            with open(os.path.join(core.HOME, "gallery_now.json"), "w") as f:
                json.dump({"t": time.time(), "caption": cap, "dated": cap.startswith(("💬", "📷")),
                           "x": x + M, "y": y + M, "w": self.w, "h": self.h}, f)
        except Exception:
            pass

    def go(self, step):
        if len(self.files) < 2:
            return
        self.prev = self.cur
        nxt = self.load((self.idx + step) % len(self.files))
        if nxt is None:
            return
        self.cur = nxt
        self.swipe = (time.time(), step)
        self.animated = True
        self.next_at = time.time() + self.EVERY

    def tick(self):
        now = time.time()
        if now - self.scanned > 600:
            self.rescan()
        hovering = self.mouse is not None
        if not hovering and now >= self.next_at and self.swipe is None:
            self.go(1)
            return True
        if hovering:
            self.next_at = max(self.next_at, now + 2)  # pause while you look
        return not hovering  # keeps the little progress line moving

    def draw(self, cr, t):
        self.frame(cr, dots=False)
        self.hit = []
        x0, y0 = 20, 52
        rrect(cr, x0 - 4, y0 - 4, self.PW + 8, self.PH + 8, 16)
        cr.set_source_rgb(*INK)
        cr.fill()
        cr.save()
        rrect(cr, x0, y0, self.PW, self.PH, 13)
        cr.clip()
        cr.set_source_rgb(0.98, 0.93, 1)
        cr.paint()
        if self.cur is None:
            text(cr, "No pictures yet 🖼️", x0 + self.PW / 2, y0 + self.PH / 2 - 26, "Sans Bold 14", INK, "center")
            text(cr, "Drop photos in Pictures/Gallery", x0 + self.PW / 2, y0 + self.PH / 2 + 2, "Sans 10", hexc("7a6a99"), "center")
        else:
            p = 1.0
            if self.swipe:
                p = min(1.0, (time.time() - self.swipe[0]) / 0.7)
                if p >= 1:
                    self.swipe, self.prev, self.animated = None, None, False
            e = 1 - (1 - p) ** 3  # ease out
            d = self.swipe[1] if self.swipe else 1
            prev, cur, swipe = self.prev, self.cur, self.swipe

            def photos():  # the photo keeps its real colours in dark mode
                cr.save()
                rrect(cr, x0, y0, self.PW, self.PH, 13)
                cr.clip()
                if prev and swipe:
                    cr.save()
                    cr.translate(x0 - d * e * self.PW, y0)
                    cr.set_source_surface(prev[0], 0, 0)
                    cr.paint()
                    cr.restore()
                cr.translate(x0 + d * (1 - e) * self.PW if swipe else x0, y0)
                cr.set_source_surface(cur[0], 0, 0)
                cr.paint()
                cr.restore()
            keep_colour(cr, photos)
        cr.restore()
        # arrows (always there, brighter on hover)
        for side, step in ((-1, -1), (1, 1)):
            cx = x0 + 26 if side < 0 else x0 + self.PW - 26
            cy = y0 + self.PH / 2
            a = 0.95 if self.mouse else 0.0
            if a:
                cr.arc(cx, cy, 19, 0, 2 * math.pi)
                cr.set_source_rgba(1, 1, 1, a)
                cr.fill_preserve()
                stroke(cr, 3)
                text(cr, "‹" if side < 0 else "›", cx, cy - 15, "Sans Bold 18", INK, "center")
            self.hit.append((cx - 24, cy - 24, 48, 48, step))
        self.hit.append((x0, y0, self.PW, self.PH, "open"))
        # caption strip, polaroid style
        if self.cur:
            name = self.caption(self.cur[1])
            text(cr, name, 22, y0 + self.PH + 12, "Sans Bold 10", INK, width=self.w - 120)
            text(cr, f"{self.idx + 1} / {len(self.files)}", self.w - 22, y0 + self.PH + 12, "Sans Bold 9.5",
                 hexc("9a8ab9"), "right")
        # progress line until the next swipe
        if self.cur and not self.mouse:
            frac = 1 - max(0.0, self.next_at - time.time()) / self.EVERY
            rrect(cr, 22, self.h - 14, (self.w - 44) * max(0.02, min(1, frac)), 5, 2.5)
            cr.set_source_rgb(*self.color)
            cr.fill()

    def caption(self, fname):
        """Friendly caption: dates instead of camera/WhatsApp file names."""
        stem = os.path.splitext(fname)[0]
        m = re.search(r"(20\d\d)[-_]?(\d\d)[-_]?(\d\d)", stem)
        if re.match(r"(?i)(whatsapp image|img[_-]|dsc|pxl_|photo|ppf|image)", stem) or m:
            try:
                if m:
                    d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                else:
                    d = datetime.date.fromtimestamp(os.path.getmtime(os.path.join(self.FOLDER, fname)))
                icon = "💬" if stem.lower().startswith("whatsapp") else "📷"
                return f"{icon}  {d.day} {d.strftime('%B %Y')}"
            except (ValueError, OSError):
                pass
        return "🖼️  " + re.sub(r"\s*\(\d+\)$", "", stem).replace("_", " ")

    def click(self, lx, ly, button=1):
        for x, y, w, h, act in self.hit:
            if x <= lx <= x + w and y <= ly <= y + h:
                if act == "open":
                    if self.cur:
                        Gio.AppInfo.launch_default_for_uri(
                            Gio.File.new_for_path(os.path.join(self.FOLDER, self.cur[1])).get_uri(), None)
                else:
                    self.go(act)
                return True
        return False


# ---------------------------------------------------------------- live weather (Open-Meteo, no key)
WEATHER_FILE = os.path.join(core.HOME, "weather.json")


def weather_kind(code):
    if code in (95, 96, 99):
        return "storm"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if code in (2, 3, 45, 48) or 71 <= code <= 77:
        return "cloudy"
    return "clear"


WEATHER_EMOJI = {"clear": "☀️", "cloudy": "⛅", "rain": "🌧️", "storm": "⛈️"}


def read_weather(max_age=3 * 3600):
    try:
        with open(WEATHER_FILE) as f:
            w = json.load(f)
        return w if time.time() - w.get("t", 0) < max_age else None
    except (OSError, ValueError):
        return None


def fetch_weather():
    import urllib.request
    place = core.settings().get("place")  # set with: fun place "Your City"
    if not place:
        return None
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
           "&current=temperature_2m,weather_code,is_day&timezone=auto" % (place["lat"], place["lon"]))
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            cur = json.load(r)["current"]
    except Exception as e:  # offline is fine: keep the last reading
        print("weather:", e, flush=True)
        return None
    code = int(cur.get("weather_code", 0))
    w = {"t": time.time(), "code": code, "kind": weather_kind(code), "temp": round(cur.get("temperature_2m", 0)),
         "is_day": bool(cur.get("is_day", 1)), "place": place["name"]}
    if core.settings().get("weather_test"):  # `fun weather rain` etc. for trying it out
        w["kind"] = core.settings()["weather_test"]
    with open(WEATHER_FILE, "w") as f:
        json.dump(w, f)
    return w


# ---------------------------------------------------------------- the sky layer
class SkyLayer(Gtk.Window):
    """A full-screen, click-through layer between the desktop icons and the widgets:
    rain and clouds from the real weather, battery gloom, meadow critters, and doodles."""
    COLORS = ["ff5fa2", "ff9a3c", "ffd23f", "5ee27a", "3ec5ff", "a06bff", "ffffff", "2b2340", "rainbow"]
    SIZES = [6, 12, 22]

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr
        wa = mgr.wa
        self.W, self.H = wa.width, wa.height
        self.set_wmclass("funbox-widget", "Funbox-widget")
        self.set_title("Funbox layer")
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
        self.set_default_size(self.W, self.H)
        self.set_size_request(self.W, self.H)
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                             | Gdk.EventMask.POINTER_MOTION_MASK)
        self.area.connect("draw", self.on_draw)
        self.area.connect("button-press-event", self.on_press)
        self.area.connect("button-release-event", self.on_release)
        self.area.connect("motion-notify-event", self.on_motion)
        self.add(self.area)
        self.connect("realize", lambda *_: self.set_input(False))
        self.connect("delete-event", lambda *_: True)

        self.weather = read_weather()
        self.batt = core.battery()
        self.drops, self.splashes, self.clouds, self.critters, self.burst = [], [], [], [], []
        self.flash = 0.0
        self.t = 0.0
        self.next_critters = time.time() + random.uniform(40, 120)
        self.next_bolt = 0
        self.timer = None
        # doodles
        self.doodle_file = os.path.join(core.HOME, "doodles.png")
        self.ink = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.W, self.H)
        try:
            img = cairo.ImageSurface.create_from_png(self.doodle_file)
            c = cairo.Context(self.ink)
            c.set_source_surface(img, 0, 0)
            c.paint()
            self.has_ink = True
        except Exception:
            self.has_ink = False
        self.doodling = False
        self.color, self.size, self.eraser = 0, 1, False
        self.last_pt = None
        self.stroke_len = 0.0
        self.tool_hits = []
        self.life = world.Life(self.W, self.H, mgr.wa.y, text)
        self.story = None
        self.refresh_world()
        GLib.timeout_add_seconds(20, self.refresh_world)
        self.visit_seen = self._visit_mtime()
        GLib.timeout_add_seconds(3, self.check_visit)

    # ---- world state
    def refresh_world(self):
        w = read_weather()
        b = core.battery()
        was_charging = bool(self.batt and self.batt["status"] in ("Charging", "Full"))
        charging = bool(b and b["status"] in ("Charging", "Full"))
        if charging and not was_charging and self.batt:
            self.burst = [[random.uniform(0, self.W), random.uniform(0, self.H * 0.6), random.random(),
                           random.uniform(0, 6.28)] for _ in range(60)]
            self.burst_until = time.time() + 4
        self.weather, self.batt = w, b
        # Ricky's Journey: which place is on the wallpaper, and how far along the road he is
        try:
            with open(os.path.join(core.HOME, "place.json")) as f:
                place = json.load(f)["place"]
        except (OSError, ValueError, KeyError):
            place = "meadow"
        self.life.set_place(place)
        try:
            story = core.story_info()
        except Exception:
            story = None
        if story != self.story:
            self.story = story
            self.area.queue_draw()
        now = time.time()
        if place in world.CAST and not self.life.actors and now > self.life.next_episode:
            self.life.update(0.0, now)
        kind = w["kind"] if w else "clear"
        target = {"clear": 0, "cloudy": 4, "rain": 6, "storm": 7}[kind] + int(round(4 * self.gloom()))
        while len(self.clouds) < target:
            self.clouds.append({"x": random.uniform(-300, self.W), "y": random.uniform(20, self.H * 0.32),
                                "s": random.uniform(0.7, 1.4), "v": random.uniform(6, 16), "a": 0.0, "go": True})
        for i, c in enumerate(self.clouds):
            c["go"] = i < target
        self.ensure_timer()
        return True

    @staticmethod
    def _visit_mtime():
        try:
            return os.path.getmtime(os.path.join(core.HOME, "visit.json"))
        except OSError:
            return 0

    def check_visit(self):
        """A friend's Ricky arrived (written by Ricky's friends listener)."""
        m = self._visit_mtime()
        if m and m != self.visit_seen:
            self.visit_seen = m
            try:
                with open(os.path.join(core.HOME, "visit.json")) as f:
                    v = json.load(f)
                self.life.visit(v["name"], v["level"], v["msg"], friends.COLOURS[v["col"] % len(friends.COLOURS)])
                self.ensure_timer()
            except (OSError, ValueError, KeyError) as e:
                print("visit:", e, flush=True)
        return True

    def gloom(self):
        b = self.batt
        if not b or b["status"] in ("Charging", "Full") or b["hp"] >= 60:
            return 0.0
        return max(0.0, min(1.0, (60 - b["hp"]) / 50))

    def raining(self):
        return bool(self.weather and self.weather["kind"] in ("rain", "storm"))

    def busy(self):
        return (self.raining() or self.critters or self.flash > 0 or self.burst or self.life.active() or
                any(abs(c["a"] - (1 if c["go"] else 0)) > 0.01 for c in self.clouds))

    def ensure_timer(self):
        if self.timer is None and (self.busy() or self.clouds or self.sparkly()):
            self.timer = GLib.timeout_add(40 if self.busy() else 110, self.frame)

    def sparkly(self):
        w = self.weather
        return bool(w and w["kind"] == "clear" and w.get("is_day") and not self.gloom())

    # ---- animation
    def frame(self):
        self.timer = None
        dt = 0.04 if self.busy() else 0.11
        self.t += dt
        now = time.time()
        if self.raining():
            want = 260 if self.weather["kind"] == "storm" else 170
            while len(self.drops) < want:
                self.drops.append([random.uniform(-100, self.W), random.uniform(-self.H, 0),
                                   random.uniform(14, 26), random.uniform(900, 1300)])
            for d in self.drops:
                d[1] += d[3] * dt
                d[0] += d[3] * dt * 0.18
                if d[1] > self.H - random.uniform(0, 160):
                    if random.random() < 0.3:
                        self.splashes.append([d[0], d[1], 0.0])
                    d[0], d[1] = random.uniform(-100, self.W), random.uniform(-80, 0)
            if self.weather["kind"] == "storm" and now > self.next_bolt:
                self.next_bolt = now + random.uniform(6, 18)
                self.flash = 1.0
        else:
            self.drops = []
        self.splashes = [s for s in self.splashes if s[2] < 1]
        for s in self.splashes:
            s[2] += dt * 3
        self.flash = max(0.0, self.flash - dt * 2.5)
        for c in self.clouds:
            c["x"] += c["v"] * dt
            if c["x"] > self.W + 250:
                c["x"] = -300
            c["a"] += ((1 if c["go"] else 0) - c["a"]) * min(1, dt * 0.8)
        self.clouds = [c for c in self.clouds if c["go"] or c["a"] > 0.02]
        if self.burst and now > getattr(self, "burst_until", 0):
            self.burst = []
        self.life.update(dt, now)
        # meadow critters (Rickyland only; the journey places have their own life)
        if now > self.next_critters and not self.critters and self.life.place in (None, "meadow"):
            self.next_critters = now + random.uniform(180, 420)
            self.spawn_critters()
        for c in self.critters:
            if c["pause"] > 0:
                c["pause"] -= dt
            else:
                c["x"] += c["dir"] * c["v"] * dt
                c["ph"] += dt * 9
            if not c["greeted"] and len(self.critters) > 1 and c is self.critters[0]:
                other = self.critters[1]
                if abs(other["x"] - c["x"]) < 90:
                    for x in self.critters:
                        x["pause"], x["greeted"] = 2.6, True
                        x["say"] = random.choice(["hi!", "hey!", "hi Ricky!", "👋", "yo!", "hehe"])
            if c["pause"] <= 0:
                c["say"] = None
        self.critters = [c for c in self.critters if -120 < c["x"] < self.W + 120]
        self.area.queue_draw()
        self.ensure_timer()
        return False

    def spawn_critters(self):
        cols = ["ff7ac8", "ffd84d", "a07bff", "5bc8ff", "7ae08a"]
        n = random.choice([1, 2, 2])
        base = self.H - random.uniform(70, 130)
        for i in range(n):
            d = 1 if i == 0 else -1
            self.critters.append({"x": -80 if d > 0 else self.W + 80, "y": base + random.uniform(-10, 10),
                                  "dir": d, "v": random.uniform(60, 95), "ph": random.random() * 6,
                                  "col": hexc(random.choice(cols)), "s": random.uniform(0.8, 1.1),
                                  "pause": 0, "greeted": False, "say": None})
        self.ensure_timer()

    # ---- drawing
    def on_draw(self, _a, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        g = self.gloom()
        if g:
            grad = cairo.LinearGradient(0, 0, 0, self.H * 0.6)
            grad.add_color_stop_rgba(0, 0.25, 0.25, 0.35, 0.32 * g)
            grad.add_color_stop_rgba(1, 0.25, 0.25, 0.35, 0)
            cr.set_source(grad)
            cr.paint()
        if self.has_ink:
            cr.set_source_surface(self.ink, 0, 0)
            cr.paint()
        dark = 0.55 if self.raining() else 0.0
        dark = max(dark, 0.6 * g)
        for c in self.clouds:
            self.draw_cloud(cr, c, dark)
        if self.sparkly():
            for i in range(16):
                rnd = random.Random(i * 7)
                x, y = rnd.uniform(0, self.W), rnd.uniform(10, self.H * 0.4)
                a = max(0.0, math.sin(self.t * 1.7 + i * 1.3))
                star(cr, x, y, 5 + 4 * a, self.t * 0.5 + i)
                cr.set_source_rgba(1, 1, 0.85, 0.75 * a)
                cr.fill()
        if self.drops:
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_width(2.2)
            cr.set_source_rgba(0.62, 0.8, 1, 0.55)
            for x, y, ln, _v in self.drops:
                cr.move_to(x, y)
                cr.line_to(x + ln * 0.18, y + ln)
            cr.stroke()
            cr.set_line_width(1.6)
            for x, y, k in self.splashes:
                cr.save()
                cr.translate(x, y)
                cr.scale(1, 0.35)
                cr.arc(0, 0, 4 + k * 12, math.pi, 2 * math.pi)
                cr.restore()
                cr.set_source_rgba(0.75, 0.88, 1, 0.6 * (1 - k))
                cr.stroke()
        if self.flash > 0:
            cr.set_source_rgba(1, 1, 0.95, 0.35 * self.flash)
            cr.paint()
        for x, y, hue, rot in self.burst:
            star(cr, x, y, 8, rot + self.t)
            cr.set_source_rgba(*hsv_rgb((hue + self.t * 0.3) % 1), 0.9)
            cr.fill()
        for c in self.critters:
            self.draw_critter(cr, c)
        self.life.draw(cr, self.t)
        self.life.draw_journey(cr, self.story, self.t, self.life.active())
        if self.doodling:
            self.draw_toolbar(cr)
        return False

    def draw_cloud(self, cr, c, dark):
        a = c["a"]
        if a <= 0.01:
            return
        s = c["s"]
        x, y = c["x"], c["y"]
        puffs = ((0, 0, 46), (52, -18, 56), (110, 0, 44), (30, 22, 40), (84, 24, 42))
        cr.save()
        cr.translate(x, y)
        cr.scale(s, s)
        cr.push_group()
        for px, py, r in puffs:
            cr.arc(px, py, r + 5, 0, 2 * math.pi)
            cr.new_sub_path()
        cr.set_source_rgb(*INK)
        cr.fill()
        for px, py, r in puffs:
            cr.arc(px, py, r, 0, 2 * math.pi)
            cr.new_sub_path()
        v = 1 - 0.45 * dark
        cr.set_source_rgb(v, v, min(1, v + 0.06))
        cr.fill()
        cr.arc(20, -14, 14, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.5 * (1 - dark))
        cr.fill()
        cr.pop_group_to_source()
        cr.paint_with_alpha(0.92 * a)
        cr.restore()

    def draw_critter(self, cr, c):
        hop = abs(math.sin(c["ph"])) * 10 if c["pause"] <= 0 else 0
        cr.save()
        cr.translate(c["x"], c["y"] - hop)
        cr.scale(c["s"] * (1 if c["dir"] > 0 else -1), c["s"])
        cr.save()
        cr.translate(0, 26 + hop)
        cr.scale(1, 0.25)
        cr.arc(0, 0, 26, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(0, 0, 0, 0.15)
        cr.fill()
        cr.move_to(0, -24)
        cr.curve_to(0, -40, 8, -44, 10, -50)
        stroke(cr, 3)
        cr.arc(10, -52, 6, 0, 2 * math.pi)
        cr.set_source_rgb(*YELLOW)
        cr.fill_preserve()
        stroke(cr, 2.5)
        cr.move_to(-30, 20)
        cr.curve_to(-32, -34, 32, -34, 30, 20)
        cr.close_path()
        cr.set_source_rgb(*c["col"])
        cr.fill_preserve()
        stroke(cr, 3)
        for side in (-1, 1):
            cr.arc(side * 10 + 4, -2, 6, 0, 2 * math.pi)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            cr.arc(side * 10 + 6, -1, 3, 0, 2 * math.pi)
            cr.set_source_rgb(*INK)
            cr.fill()
        cr.arc(4, 8, 5, 0.3, math.pi - 0.3)
        stroke(cr, 2.5)
        cr.restore()
        if c.get("say"):
            bx, by = c["x"] - 30, c["y"] - 92
            rrect(cr, bx, by, 60, 28, 12)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, c["say"], c["x"], by + 5, "Sans Bold 10", INK, "center")

    # ---- doodle mode
    def set_input(self, full):
        r = cairo.Region(cairo.RectangleInt(0, 0, self.W, self.H)) if full else cairo.Region()
        self.input_shape_combine_region(r)

    def toggle_doodle(self):
        self.doodling = not self.doodling
        self.set_input(self.doodling)
        if not self.doodling:
            self.save_ink()
            self.mgr.toast("Doodles saved! ✏️ Press Super+Alt+D to draw again")
        else:
            self.mgr.toast("🎨 Doodle mode! Draw on your wallpaper. ✅ when done")
        core.sound("pop")
        self.area.queue_draw()
        return True

    def save_ink(self):
        if self.has_ink:
            self.ink.write_to_png(self.doodle_file)
        elif os.path.exists(self.doodle_file):
            os.remove(self.doodle_file)

    def draw_toolbar(self, cr):
        cr.set_source_rgba(*PINK, 0.9)  # dashed border so you know you're drawing
        cr.set_line_width(6)
        cr.set_dash([18, 12])
        cr.rectangle(3, 3, self.W - 6, self.H - 6)
        cr.stroke()
        cr.set_dash([])
        n = len(self.COLORS)
        bw = 46 * n + 46 * 3 + 56 * 3 + 60
        x0, y0 = (self.W - bw) / 2, self.H - 150
        rrect(cr, x0 + 4, y0 + 6, bw, 64, 24)
        cr.set_source_rgb(*INK)
        cr.fill()
        rrect(cr, x0, y0, bw, 64, 24)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        stroke(cr, 4)
        self.tool_hits = []
        x = x0 + 26
        for i, col in enumerate(self.COLORS):
            cr.arc(x + 14, y0 + 32, 15, 0, 2 * math.pi)
            if col == "rainbow":
                g = cairo.LinearGradient(x, y0, x + 28, y0 + 60)
                for k in range(6):
                    g.add_color_stop_rgb(k / 5, *hsv_rgb(k / 6))
                cr.set_source(g)
            else:
                cr.set_source_rgb(*hexc(col))
            cr.fill_preserve()
            stroke(cr, 4.5 if (i == self.color and not self.eraser) else 2)
            self.tool_hits.append((x, y0 + 10, 32, 44, ("color", i)))
            x += 46
        x += 10
        for i, sz in enumerate(self.SIZES):
            cr.arc(x + 14, y0 + 32, sz / 2 + 2, 0, 2 * math.pi)
            cr.set_source_rgb(*INK)
            cr.fill()
            if i == self.size:
                cr.arc(x + 14, y0 + 32, 19, 0, 2 * math.pi)
                stroke(cr, 2.5)
            self.tool_hits.append((x - 4, y0 + 10, 38, 44, ("size", i)))
            x += 46
        for label, act in (("🧽", "eraser"), ("🗑️", "wipe"), ("✅", "done")):
            rrect(cr, x, y0 + 12, 46, 40, 14)
            cr.set_source_rgb(*(YELLOW if (act == "eraser" and self.eraser) else (1, 1, 1)))
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, label, x + 23, y0 + 19, "Sans 15", INK, "center")
            self.tool_hits.append((x, y0 + 12, 46, 40, (act, None)))
            x += 56

    def on_press(self, _a, ev):
        if not self.doodling or ev.button != 1:
            return False
        for x, y, w, h, (act, arg) in self.tool_hits:
            if x <= ev.x <= x + w and y <= ev.y <= y + h:
                if act == "color":
                    self.color, self.eraser = arg, False
                elif act == "size":
                    self.size = arg
                elif act == "eraser":
                    self.eraser = not self.eraser
                elif act == "wipe":
                    c = cairo.Context(self.ink)
                    c.set_operator(cairo.OPERATOR_CLEAR)
                    c.paint()
                    self.has_ink = False
                elif act == "done":
                    self.toggle_doodle()
                core.sound("tick")
                self.area.queue_draw()
                return True
        self.last_pt = (ev.x, ev.y)
        self.paint_segment(ev.x, ev.y, ev.x + 0.1, ev.y + 0.1)
        return True

    def on_motion(self, _a, ev):
        if self.doodling and self.last_pt and ev.state & Gdk.ModifierType.BUTTON1_MASK:
            x0, y0 = self.last_pt
            self.paint_segment(x0, y0, ev.x, ev.y)
            self.last_pt = (ev.x, ev.y)
        return True

    def on_release(self, _a, ev):
        self.last_pt = None
        return True

    def paint_segment(self, x0, y0, x1, y1):
        c = cairo.Context(self.ink)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        w = self.SIZES[self.size] * (2.2 if self.eraser else 1)
        c.set_line_width(w)
        if self.eraser:
            c.set_operator(cairo.OPERATOR_CLEAR)
        else:
            col = self.COLORS[self.color]
            self.stroke_len += math.hypot(x1 - x0, y1 - y0)
            c.set_source_rgb(*(hsv_rgb((self.stroke_len / 600) % 1) if col == "rainbow" else hexc(col)))
        c.move_to(x0, y0)
        c.line_to(x1, y1)
        c.stroke()
        self.has_ink = True
        pad = w + 4
        self.area.queue_draw_area(int(min(x0, x1) - pad), int(min(y0, y1) - pad),
                                  int(abs(x1 - x0) + 2 * pad), int(abs(y1 - y0) + 2 * pad))


def hsv_rgb(h, s=0.7, v=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]


# ---------------------------------------------------------------- calendar (iCal link) + deadlines
DEADLINES_FILE = os.path.join(core.HOME, "deadlines.json")


def load_deadlines():
    try:
        with open(DEADLINES_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def save_deadlines(items):
    with open(DEADLINES_FILE, "w") as f:
        json.dump(items, f, indent=1)


def parse_ics(text, days=14):
    """Tiny iCal reader: upcoming events (with simple DAILY/WEEKLY repeats) for the next `days`."""
    import calendar
    lines = []
    for raw in text.splitlines():
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)

    def when(val, params):
        allday = "VALUE=DATE" in params or len(val) == 8
        if allday:
            return datetime.datetime.strptime(val[:8], "%Y%m%d"), True
        dt = datetime.datetime.strptime(val[:15], "%Y%m%dT%H%M%S")
        if val.endswith("Z"):
            dt = datetime.datetime.fromtimestamp(calendar.timegm(dt.timetuple()))
        return dt, False

    now = datetime.datetime.now()
    horizon = now + datetime.timedelta(days=days)
    out, ev = [], None
    for ln in lines:
        if ln == "BEGIN:VEVENT":
            ev = {}
        elif ln == "END:VEVENT" and ev is not None:
            if "start" in ev:
                start, allday = ev["start"]
                rule = ev.get("rrule", {})
                freq, step = rule.get("FREQ"), int(rule.get("INTERVAL", "1"))
                until = None
                if "UNTIL" in rule:
                    try:
                        until = when(rule["UNTIL"], "")[0]
                    except ValueError:
                        pass
                count = int(rule.get("COUNT", "0")) or None
                byday = rule.get("BYDAY", "")
                days_ = [["MO", "TU", "WE", "TH", "FR", "SA", "SU"].index(d[-2:]) for d in byday.split(",") if d]
                occ, n, cur = [], 0, start
                if freq in ("DAILY", "WEEKLY"):
                    while cur <= horizon and n < 800:
                        if until and cur > until:
                            break
                        if freq == "WEEKLY" and days_:
                            week0 = cur - datetime.timedelta(days=cur.weekday())
                            for d in days_:
                                o = week0 + datetime.timedelta(days=d)
                                if o >= start and (not until or o <= until):
                                    occ.append(o)
                            cur += datetime.timedelta(weeks=step)
                        else:
                            occ.append(cur)
                            cur += datetime.timedelta(days=step) if freq == "DAILY" else datetime.timedelta(weeks=step)
                        n += 1
                    if count:
                        occ = sorted(occ)[:count]
                else:
                    occ = [start]
                end_ok = now - datetime.timedelta(hours=1)
                for o in occ:
                    if (o >= end_ok if not allday else o.date() >= now.date()) and o <= horizon:
                        out.append({"title": ev.get("title", "(busy)"), "start": o.timestamp(), "allday": allday})
            ev = None
        elif ev is not None and ":" in ln:
            key, val = ln.split(":", 1)
            name, _, params = key.partition(";")
            if name == "DTSTART":
                try:
                    ev["start"] = when(val, params)
                except ValueError:
                    pass
            elif name == "SUMMARY":
                ev["title"] = val.replace("\\,", ",").replace("\\n", " ").strip()
            elif name == "RRULE":
                ev["rrule"] = dict(p.split("=", 1) for p in val.split(";") if "=" in p)
    return sorted(out, key=lambda e: e["start"])


class TodayWidget(Widget):
    id, title, color = "today", "📅  Today", hexc("ffb86b")
    w, h = 300, 470

    def __init__(self, app):
        super().__init__(app)
        self.events = []
        self.hit = []
        self.next = 0
        self.boss = None
        self.last_fetch = 0
        self.cache = os.path.join(core.HOME, "calendar-cache.json")
        try:
            with open(self.cache) as f:
                self.events = json.load(f)
        except (OSError, ValueError):
            pass

    def fetch(self):
        url = core.settings().get("ics_url")
        if not url:
            return
        import urllib.request
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                evs = parse_ics(r.read().decode("utf-8", "replace"))
            with open(self.cache, "w") as f:
                json.dump(evs, f)
            GLib.idle_add(lambda: setattr(self, "events", evs) or self.app.redraw(self) or False)
        except Exception as e:
            print("calendar:", e, flush=True)

    def tick(self):
        now = time.time()
        try:  # to-dos can change from the terminal, Claude or the start page
            m = os.path.getmtime(core.TODO_FILE)
        except OSError:
            m = 0
        if m != getattr(self, "todo_mtime", None):
            self.todo_mtime = m
            self.next = 0
        if now < self.next:
            return False
        self.next = now + 30
        if now - self.last_fetch > 1800:
            self.last_fetch = now
            threading.Thread(target=self.fetch, daemon=True).start()
        try:
            self.boss = core.boss_info()
        except Exception:
            self.boss = None
        return True

    @staticmethod
    def until(ts):
        d = ts - time.time()
        if d < 0:
            return "now"
        if d < 3600:
            return f"in {int(d // 60)} min"
        if d < 86400:
            return f"in {int(d // 3600)}h {int(d % 3600 // 60)}m"
        return f"in {int(d // 86400)} days"

    def draw(self, cr, t):
        self.frame(cr, dots=False)
        self.hit = []
        rrect(cr, self.w - 92, 8, 78, 26, 13)
        cr.set_source_rgb(*CREAM)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, "📒 Album", self.w - 53, 12, "Sans Bold 9", INK, "center")
        self.hit.append((self.w - 92, 6, 78, 30, ("album", None)))
        y = 50
        # next event
        upcoming = [e for e in self.events if e["start"] >= time.time() - 3600]
        text(cr, "NEXT UP", 18, y, "Sans Bold 8", hexc("9a8ab9"))
        y += 16
        if upcoming:
            e = upcoming[0]
            when = datetime.datetime.fromtimestamp(e["start"])
            label = ("All day " + when.strftime("%a %d")) if e["allday"] else when.strftime("%a %H:%M")
            text(cr, e["title"], 18, y, "Sans Bold 11.5", INK, width=self.w - 36)
            text(cr, f"{label}  ·  {self.until(e['start'])}", 18, y + 21, "Sans 9.5", hexc("7a6a99"))
            y += 46
        elif core.settings().get("ics_url"):
            text(cr, "Nothing on your calendar 🎉", 18, y, "Sans Bold 10.5", INK)
            y += 30
        else:
            rrect(cr, 18, y, self.w - 36, 30, 12)
            cr.set_source_rgb(0.93, 0.97, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            text(cr, "🔗 Connect Google Calendar", self.w / 2, y + 6, "Sans Bold 9.5", INK, "center")
            self.hit.append((18, y, self.w - 36, 30, ("connect", None)))
            y += 42
        # deadlines
        text(cr, "DEADLINES", 18, y, "Sans Bold 8", hexc("9a8ab9"))
        y += 16
        items = sorted(load_deadlines(), key=lambda d: d["date"])
        today = datetime.date.today()
        for d in items[:3]:
            days = (datetime.date.fromisoformat(d["date"]) - today).days
            col = hexc("ff5c6c") if days <= 2 else ORANGE if days <= 7 else GREEN
            rrect(cr, 18, y, self.w - 36, 28, 10)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            chip = "today!" if days == 0 else ("overdue" if days < 0 else f"{days}d")
            rrect(cr, self.w - 78, y + 4, 54, 20, 10)
            cr.set_source_rgb(*col)
            cr.fill()
            text(cr, chip, self.w - 51, y + 6, "Sans Bold 8.5", (1, 1, 1, 1) if days <= 2 else INK, "center")
            text(cr, d["name"], 28, y + 6, "Sans Bold 9.5", INK, width=self.w - 116)
            self.hit.append((18, y, self.w - 36, 28, ("deadline", d)))
            y += 33
        if not items:
            text(cr, "Exams, demos, submissions...", 18, y, "Sans 9.5", hexc("7a6a99"))
            text(cr, "add them and watch the countdown ⏳", 18, y + 17, "Sans 9.5", hexc("7a6a99"))
            y += 44
        rrect(cr, 18, y, 120, 24, 10)
        cr.set_source_rgb(*YELLOW)
        cr.fill_preserve()
        stroke(cr, 2)
        text(cr, "+ Deadline", 78, y + 4, "Sans Bold 9", INK, "center")
        self.hit.append((18, y, 120, 24, ("add", None)))
        y += 36
        # to-dos (from you, Claude or Ricky)
        text(cr, "TO-DO", 18, y, "Sans Bold 8", hexc("9a8ab9"))
        todo = core.todos()
        if todo:
            text(cr, f"{len(todo)} open", self.w - 22, y, "Sans Bold 8", hexc("9a8ab9"), "right")
        y += 16
        room = max(1, int((self.h - 80 - 34 - y) // 30))
        for it in todo[:room]:
            rrect(cr, 18, y, self.w - 36, 26, 9)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            cr.arc(32, y + 13, 7, 0, 2 * math.pi)  # tick box
            cr.set_source_rgb(0.95, 0.93, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            self.hit.append((18, y, 30, 26, ("todo_done", it)))
            d = it["days"]
            chip = None if d is None else ("late" if d < 0 else "today" if d == 0 else "tmrw" if d == 1 else f"{d}d")
            tw = self.w - 92 - (44 if chip else 0)
            label = ("🤖 " if it["source"] != "you" else "") + it["text"]
            text(cr, label, 46, y + 5, "Sans Bold 9", INK, width=tw)
            if chip:
                col = hexc("ff5c6c") if d <= 0 else ORANGE if d <= 2 else GREEN
                rrect(cr, self.w - 72, y + 4, 46, 18, 9)
                cr.set_source_rgb(*col)
                cr.fill()
                text(cr, chip, self.w - 49, y + 5, "Sans Bold 8", (1, 1, 1, 1) if d <= 0 else INK, "center")
            self.hit.append((48, y, self.w - 66, 26, ("todo_open", it)))
            y += 30
        if not todo:
            text(cr, "All clear! Add one, or ask Claude 🤖", 18, y, "Sans 9.5", hexc("7a6a99"))
            y += 22
        elif len(todo) > room:
            text(cr, f"+{len(todo) - room} more  ·  type  fun todo", 18, y, "Sans 8.5", hexc("7a6a99"))
            y += 18
        rrect(cr, 18, y + 2, 120, 24, 10)
        cr.set_source_rgb(*hexc("c8b6ff"))
        cr.fill_preserve()
        stroke(cr, 2)
        text(cr, "+ To-do", 78, y + 6, "Sans Bold 9", INK, "center")
        self.hit.append((18, y + 2, 120, 24, ("todo_add", None)))
        # weekly boss
        b = self.boss
        if b:
            by = self.h - 74
            rrect(cr, 14, by, self.w - 28, 62, 14)
            cr.set_source_rgb(*((0.93, 1, 0.93) if b["beaten"] else (1, 0.94, 0.96)))
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, f"{b['icon']} {b['name']}", 26, by + 6, "Sans Bold 10.5", INK)
            right = "DEFEATED! 🏆" if b["beaten"] else f"{b['days_left']}d left"
            text(cr, right, self.w - 26, by + 8, "Sans Bold 8.5", hexc("9a8ab9"), "right")
            bw = self.w - 52
            rrect(cr, 26, by + 30, bw, 12, 6)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2)
            frac = b["hp"] / b["goal"]
            if frac > 0:
                rrect(cr, 27, by + 31, max(8, (bw - 2) * frac), 10, 5)
                cr.set_source_rgb(*hexc("ff5c6c"))
                cr.fill()
            text(cr, f"HP {b['hp']}/{b['goal']} · {b['how']}", 26, by + 44, "Sans 7.5", hexc("7a6a99"))

    def click(self, lx, ly, button=1):
        for x, y, w, h, (act, arg) in self.hit:
            if x <= lx <= x + w and y <= ly <= y + h:
                if act == "album":
                    open_album()
                elif act == "connect":
                    self.connect_dialog()
                elif act == "add":
                    self.add_dialog()
                elif act == "deadline":
                    self.remove_dialog(arg)
                elif act == "todo_done":
                    self.todo_done(arg)
                elif act == "todo_open":
                    self.todo_dialog(arg)
                elif act == "todo_add":
                    self.todo_add_dialog()
                return True
        return False

    def connect_dialog(self):
        d = Gtk.Dialog(title="Connect Google Calendar", modal=True)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Connect", Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(10)
        box.set_margin_start(16)
        box.set_margin_end(16)
        box.set_margin_top(12)
        lbl = Gtk.Label(xalign=0)
        lbl.set_markup("In Google Calendar: <b>Settings → your calendar → Integrate calendar</b>,\n"
                       "copy the <b>Secret address in iCal format</b> and paste it here.\n"
                       "<small>It stays on this laptop (in ~/.funbox/settings.json).</small>")
        entry = Gtk.Entry(placeholder_text="https://calendar.google.com/calendar/ical/.../basic.ics")
        entry.set_width_chars(60)
        box.add(lbl)
        box.add(entry)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            url = entry.get_text().strip()
            if url.startswith("https://") and (".ics" in url or "ical" in url):
                core.set_setting("ics_url", url)
                self.last_fetch = 0
                self.next = 0
                self.app.cheer("Calendar connected! 📅")
            else:
                self.app.cheer("That doesn't look like an iCal link 🤔")
        d.destroy()

    def add_dialog(self):
        d = Gtk.Dialog(title="Add a deadline", modal=True)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Add", Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(8)
        box.set_margin_start(16)
        box.set_margin_end(16)
        box.set_margin_top(12)
        entry = Gtk.Entry(placeholder_text="e.g. Hackathon demo")
        cal = Gtk.Calendar()
        box.add(Gtk.Label(label="What's due?", xalign=0))
        box.add(entry)
        box.add(cal)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK and entry.get_text().strip():
            y, m, dd = cal.get_date()
            items = load_deadlines()
            items.append({"name": entry.get_text().strip()[:60], "date": datetime.date(y, m + 1, dd).isoformat()})
            save_deadlines(items)
            self.app.cheer("Deadline added ⏳ You got this!")
        d.destroy()

    def todo_done(self, item):
        core.sound("chime")

        def work():
            try:  # through Ricky, so he celebrates
                import urllib.request
                urllib.request.urlopen(urllib.request.Request(
                    f"http://127.0.0.1:7777/api/todo/{item['id']}/done", data=b"{}", method="POST"), timeout=3).read()
            except Exception:
                core.complete_todo(item["id"])
            GLib.idle_add(lambda: self.app.redraw(self) or False)
        threading.Thread(target=work, daemon=True).start()
        self.app.cheer(f"✅ {item['text'][:40]}  +{core.TODO_XP} XP")

    def todo_dialog(self, item):
        d = Gtk.MessageDialog(modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                              text=item["text"])
        extra = []
        if item.get("due"):
            extra.append(f"Due {item['due']}")
        if item["source"] != "you":
            extra.append(f"Added by {item['source']}")
        if item.get("note"):
            extra.append(item["note"])
        d.format_secondary_text("\n".join(extra) or "What now?")
        d.add_buttons("🗑️ Remove", 2, "Close", Gtk.ResponseType.CLOSE, "✅ Done!", 1)
        r = d.run()
        d.destroy()
        if r == 1:
            self.todo_done(item)
        elif r == 2:
            core.remove_todo(item["id"])
            self.app.redraw(self)

    def todo_add_dialog(self):
        d = Gtk.Dialog(title="Add a to-do", modal=True)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Add", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(8)
        for side in ("start", "end", "top", "bottom"):
            getattr(box, f"set_margin_{side}")(14)
        entry = Gtk.Entry(placeholder_text="e.g. Read chapter 4 of networks", activates_default=True)
        entry.set_width_chars(40)
        when = Gtk.ComboBoxText()
        for k, lbl in (("", "No date"), ("today", "Today"), ("tomorrow", "Tomorrow"),
                       ("in 3 days", "In 3 days"), ("next week", "Next week")):
            when.append(k, lbl)
        when.set_active(0)
        box.add(Gtk.Label(label="What do you need to do?", xalign=0))
        box.add(entry)
        box.add(when)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK and entry.get_text().strip():
            core.add_todo(entry.get_text(), when.get_active_id() or None)
            self.app.cheer("📝 Added! Ricky will remember it.")
            self.app.redraw(self)
        d.destroy()

    def remove_dialog(self, item):
        d = Gtk.MessageDialog(modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                              text=f"Done with “{item['name']}”?")
        d.format_secondary_text("Yes removes it from your deadlines.")
        if d.run() == Gtk.ResponseType.YES:
            save_deadlines([x for x in load_deadlines() if x != item])
            self.app.cheer("Crushed it! 💪")
            core.sound("chime")
        d.destroy()


def open_album():
    subprocess.Popen([os.path.expanduser("~/.local/bin/fun-play"), "album"], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- focus (pomodoro)
FOCUS_FILE = os.path.join(core.HOME, "focus.json")
FOCUS_MIN, BREAK_MIN = 25, 5


class Focus:
    """25 min focus, then a 5 min break. Turns notification banners off while focusing."""

    def __init__(self, mgr):
        self.mgr = mgr
        self.phase, self.until, self.paused_left, self.prev_banners = None, 0, None, None
        try:
            with open(FOCUS_FILE) as f:
                s = json.load(f)
            self.phase, self.until = s.get("phase"), s.get("until", 0)
            self.paused_left, self.prev_banners = s.get("paused_left"), s.get("prev_banners")
        except (OSError, ValueError):
            pass
        if self.phase and not self.paused_left and self.until < time.time():
            self.finish_phase(quiet=True)  # it ended while we weren't running
        GLib.timeout_add_seconds(1, self.tick)

    def notif(self):
        return Gio.Settings.new("org.gnome.desktop.notifications")

    def save(self):
        with open(FOCUS_FILE, "w") as f:
            json.dump({"phase": self.phase, "until": self.until, "paused": self.paused_left is not None,
                       "paused_left": self.paused_left, "prev_banners": self.prev_banners}, f)

    def left(self):
        if self.paused_left is not None:
            return self.paused_left
        return max(0, self.until - time.time())

    def start(self):
        self.phase, self.until, self.paused_left = "focus", time.time() + FOCUS_MIN * 60, None
        try:
            n = self.notif()
            if self.prev_banners is None:
                self.prev_banners = n.get_boolean("show-banners")
            n.set_boolean("show-banners", False)
        except Exception:
            pass
        self.save()
        core.sound("chime")

    def toggle_pause(self):
        if self.paused_left is None:
            self.paused_left = self.left()
        else:
            self.until, self.paused_left = time.time() + self.paused_left, None
        self.save()

    def restore_banners(self):
        if self.prev_banners is not None:
            try:
                self.notif().set_boolean("show-banners", self.prev_banners)
            except Exception:
                pass
            self.prev_banners = None

    def stop(self):
        self.restore_banners()
        self.phase, self.until, self.paused_left = None, 0, None
        self.save()

    def finish_phase(self, quiet=False):
        if self.phase == "focus":
            self.restore_banners()
            msgs = core.on_focus_session(FOCUS_MIN)
            if not quiet:
                core.sound("done")
                self.mgr.toast("🍅 Focus done! " + (msgs[0] if msgs else "") + "  ☕ 5 min break")
                core.notify("🍅 Focus done!", "Take a 5 min break: stand up, stretch, drink water 💧")
            self.phase, self.until, self.paused_left = "break", time.time() + BREAK_MIN * 60, None
        else:
            if not quiet:
                core.sound("chime")
                self.mgr.toast("Break's over! Ready for another 🍅?")
                core.notify("☕ Break's over", "Ready for another focus round? 🍅")
            self.phase, self.until, self.paused_left = None, 0, None
        self.save()

    def tick(self):
        if self.phase and self.paused_left is None and time.time() >= self.until:
            self.finish_phase()
        return True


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
        self.set_wmclass("funbox-widget", "Funbox-widget")
        self.set_title("Funbox sticker")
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


# ---------------------------------------------------------------- login splash
QUOTES = [
    "Small steps every day add up to big wins.", "Done is better than perfect. Ship it! 🚀",
    "You don't have to be great to start, but you have to start to be great.",
    "Today's bug is tomorrow's war story.", "Drink water. Stretch. Then conquer.",
    "Every expert was once a beginner who kept going.", "Focus on progress, not perfection.",
    "One commit at a time.", "Your future self is cheering for you.", "Be curious. Break things. Fix them.",
    "Make it work, make it right, make it fast.", "Little by little, a little becomes a lot.",
    "The best way to predict the future is to build it.", "Rest is part of the work. 🌙",
    "Ask the question. Someone else is wondering too.", "Be the dev you needed when you started.",
    "Celebrate tiny wins. They're still wins! 🎉", "You've solved hard things before. You'll do it again.",
]


class Splash(Gtk.Window):
    """Game-style 'Day N' card shown once when you log in."""
    W, H = 720, 460

    def __init__(self, mgr):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.mgr = mgr
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_size_request(self.W, self.H)
        wa = mgr.wa
        self.move(wa.x + (wa.width - self.W) // 2, wa.y + (wa.height - self.H) // 2 - 30)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", lambda *_: self.close_soon())
        st = core.public_state()
        self.day = st["day_number"]
        self.quests = st["quests"]
        self.level = f"Lv {st['level']} {st['rank']}"
        self.boss = st["boss_week"]
        self.quote = random.choice(QUOTES)
        self.weather = read_weather()
        self.t0 = time.time()
        self.closing = None
        self.show_all()
        core.sound("levelup")
        GLib.timeout_add(30, self.anim)

    def close_soon(self):
        if not self.closing:
            self.closing = time.time()
        return False

    def anim(self):
        el = time.time() - self.t0
        if el > 14 and not self.closing:
            self.closing = time.time()
        if self.closing and time.time() - self.closing > 0.35:
            self.destroy()
            return False
        self.queue_draw()
        return True

    def on_draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        dark_paint(cr, lambda: self.paint_card(cr))
        return False

    def paint_card(self, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        el = time.time() - self.t0
        k = min(1, el / 0.55)
        sc = 1 + 0.12 * math.sin(k * math.pi) * (1 - k) - 0.2 * (1 - k)  # bounce in
        alpha = 1.0
        if self.closing:
            p = min(1, (time.time() - self.closing) / 0.35)
            sc *= 1 - 0.15 * p
            alpha = 1 - p
        cr.push_group()
        cr.translate(self.W / 2, self.H / 2)
        cr.scale(sc, sc)
        cr.translate(-self.W / 2, -self.H / 2)
        W, H = self.W - 30, self.H - 30
        rrect(cr, 22, 24, W, H, 34)
        cr.set_source_rgb(*INK)
        cr.fill()
        rrect(cr, 14, 14, W, H, 34)
        g = cairo.LinearGradient(0, 14, 0, 14 + H)
        g.add_color_stop_rgb(0, *hexc("fff4fb"))
        g.add_color_stop_rgb(1, *hexc("f1ecff"))
        cr.set_source(g)
        cr.fill_preserve()
        stroke(cr, 5)
        # DAY N in rainbow bubble letters
        word = f"DAY {self.day}"
        x = 60
        for i, ch in enumerate(word):
            wob = math.sin(el * 3 + i * 0.7) * 4
            col = hsv_rgb((i / max(1, len(word)) + el * 0.05) % 1, 0.62)
            text(cr, ch, x + 3, 44 + wob + 4, "Sans Heavy 54", (*SHADOW, 1))
            keep_colour(cr, lambda ch=ch, x=x, wob=wob, col=col: text(cr, ch, x, 44 + wob, "Sans Heavy 54", (*col, 1)))
            x += 26 if ch == " " else 46
        hr = datetime.datetime.now().hour
        hello = "Good morning" if hr < 12 else "Good afternoon" if hr < 17 else "Good evening"
        wx = self.weather
        wline = f"  ·  {WEATHER_EMOJI[wx['kind']]} {wx['temp']}° in {wx['place']}" if wx else ""
        text(cr, f"{hello}! {self.level}{wline}", 62, 126, "Sans Bold 13", hexc("7a6a99"))
        # quests
        text(cr, "TODAY'S QUESTS", 62, 164, "Sans Heavy 10", hexc("ff5fa2"))
        y = 186
        for q in self.quests[:4]:
            rrect(cr, 60, y, 380, 34, 12)
            cr.set_source_rgb(*((0.9, 1, 0.9) if q["done"] else (1, 1, 1)))
            cr.fill_preserve()
            stroke(cr, 2.5)
            text(cr, f"{'✅' if q['done'] else q['icon']}  {q['name']}", 74, y + 8, "Sans Bold 10.5", INK)
            text(cr, f"+{q['xp']} XP", 428, y + 9, "Sans Bold 9", hexc("9a8ab9"), "right")
            y += 42
        # boss
        b = self.boss
        rrect(cr, 462, 164, 220, 124, 18)
        cr.set_source_rgb(1, 0.94, 0.96)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, "THIS WEEK'S BOSS", 572, 174, "Sans Heavy 9", hexc("ff5c6c"), "center")
        text(cr, b["icon"], 572, 190, "Sans 30", INK, "center")
        text(cr, b["name"], 572, 238, "Sans Bold 11", INK, "center")
        text(cr, f"HP {b['hp']}/{b['goal']} · {b['days_left']}d left", 572, 260, "Sans 9", hexc("7a6a99"), "center")
        sto = core.story_info()
        rrect(cr, 462, 298, 220, 44, 14)
        cr.set_source_rgb(0.95, 0.92, 1)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, f"📖 Ch.{sto['number']} · {sto['emoji']} {sto['place_name']}", 572, 302, "Sans Bold 9", INK, "center")
        text(cr, f"{int(sto['frac'] * 100)}% of the way to {sto['next_emoji']}", 572, 320, "Sans 8.5", hexc("7a6a99"), "center")
        # bloop + quote
        MusicWidget._mini_bloop(None, cr, 572, 398, el, True)
        rrect(cr, 60, 366, 380, 50, 16)
        cr.set_source_rgb(*YELLOW)
        cr.fill_preserve()
        stroke(cr, 2.5)
        text(cr, "“" + self.quote + "”", 250, 374, "Sans Bold Italic 10", INK, "center", width=350)
        bar = max(0.0, 1 - el / 14)
        rrect(cr, 60, H - 10, (W - 100) * bar, 6, 3)
        cr.set_source_rgb(*PINK)
        cr.fill()
        text(cr, "click anywhere to start ▶", W - 30, H - 34, "Sans Bold 9", hexc("9a8ab9"), "right")
        cr.pop_group_to_source()
        cr.paint_with_alpha(alpha)
        return False


class StoryCard(Gtk.Window):
    """An open storybook: the new chapter of Ricky's Journey, with a picture of the place."""
    W, H = 860, 470
    SEEN = os.path.join(core.HOME, "story_seen.json")

    def __init__(self, mgr, info):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.info = info
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_size_request(self.W, self.H)
        wa = mgr.wa
        self.move(wa.x + (wa.width - self.W) // 2, wa.y + (wa.height - self.H) // 2 - 20)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", lambda *_: self.close_soon())
        self.pic = None
        try:
            theme = core.settings().get("scene", "classic")
            path = os.path.join(core.HOME, "desktop", "scenes", f"{info['place']}-{theme}", "night.png" if DARK else "day.png")
            self.pic = cairo.ImageSurface.create_from_png(path)
        except Exception:
            pass
        self.t0, self.closing = time.time(), None
        with open(self.SEEN, "w") as f:
            json.dump({"key": StoryCard.key(info)}, f)
        self.show_all()
        core.sound("levelup")
        GLib.timeout_add(30, self.anim)

    @staticmethod
    def key(info):
        return f"{info['season']}-{info['chapter']}"

    @classmethod
    def unseen(cls, info):
        try:
            with open(cls.SEEN) as f:
                return json.load(f).get("key") != cls.key(info)
        except (OSError, ValueError):
            return True

    def close_soon(self):
        if not self.closing:
            self.closing = time.time()

    def anim(self):
        if time.time() - self.t0 > 45:
            self.close_soon()
        if self.closing and time.time() - self.closing > 0.35:
            self.destroy()
            return False
        self.queue_draw()
        return True

    def on_draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        dark_paint(cr, lambda: self.paint_card(cr))
        return False

    def paint_card(self, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        el = time.time() - self.t0
        k = min(1, el / 0.6)
        open_ = 1 - (1 - k) ** 3  # the book swings open
        alpha = 1.0
        if self.closing:
            alpha = 1 - min(1, (time.time() - self.closing) / 0.35)
        info = self.info
        cr.push_group()
        W, H = self.W - 30, self.H - 30
        cx = 15 + W / 2
        # cover + pages
        rrect(cr, 22, 24, W, H, 26)
        cr.set_source_rgb(*INK)
        cr.fill()
        rrect(cr, 14, 14, W, H, 26)
        cr.set_source_rgb(*hexc("a06bff"))
        cr.fill_preserve()
        stroke(cr, 5)
        for side in (-1, 1):
            cr.save()
            cr.translate(cx, 0)
            cr.scale(side * (open_ if side < 0 else 1), 1)
            rrect(cr, 4, 32, W / 2 - 26, H - 36, 14)
            cr.set_source_rgb(*hexc("fffaf0"))
            cr.fill_preserve()
            stroke(cr, 3.5)
            cr.restore()
        if open_ > 0.9:
            # left page: the place
            px, py, pw, ph = cx - W / 2 + 36, 56, W / 2 - 66, 250
            rrect(cr, px, py, pw, ph, 14)
            cr.save()
            cr.clip_preserve()
            if self.pic:
                pic = self.pic

                def place_pic():  # the place keeps its real colours in dark mode
                    cr.save()
                    rrect(cr, px, py, pw, ph, 14)
                    cr.clip()
                    sc = max(pw / pic.get_width(), ph / pic.get_height())
                    cr.translate(px + pw / 2, py + ph / 2)
                    cr.scale(sc, sc)
                    cr.set_source_surface(pic, -pic.get_width() / 2, -pic.get_height() * 0.6)
                    cr.paint()
                    cr.restore()
                keep_colour(cr, place_pic)
            else:
                cr.set_source_rgb(*hexc("c9f2ff"))
                cr.fill()
            cr.restore()
            rrect(cr, px, py, pw, ph, 14)
            stroke(cr, 3.5)
            text(cr, f"{info['emoji']}  {info['place_name']}", px + pw / 2, py + ph + 16, "Sans Heavy 15", INK, "center")
            fr = info["frac"]
            rrect(cr, px + 20, py + ph + 54, pw - 40, 14, 7)
            cr.set_source_rgb(1, 1, 1)
            cr.fill_preserve()
            stroke(cr, 2.5)
            if fr > 0:
                rrect(cr, px + 21, py + ph + 55, max(10, (pw - 42) * fr), 12, 6)
                cr.set_source_rgb(*YELLOW)
                cr.fill()
            text(cr, f"Next stop: {info['next_emoji']} {info['next_name']}  ({int(fr * 100)}%)", px + pw / 2,
                 py + ph + 76, "Sans Bold 9.5", hexc("7a6a99"), "center")
            # right page: the chapter
            rx, rw = cx + 26, W / 2 - 66
            season = f"  ·  SEASON {info['season']}" if info["season"] > 1 else ""
            text(cr, f"CHAPTER {info['number']}{season}", rx, 58, "Sans Heavy 11", hexc("ff5fa2"))
            _w, th = text(cr, info["title"], rx, 80, "Sans Heavy 19", INK, width=rw, wrap=True)
            text(cr, info["text"], rx, 96 + th, "Serif 12", hexc("3a3150"), width=rw, wrap=True)
            text(cr, "Finish quests, focus and play to keep Ricky walking 👣", rx, H - 66, "Sans Bold 9.5",
                 hexc("9a8ab9"), width=rw - 140, wrap=True)
            rrect(cr, cx + W / 2 - 160, H - 30, 130, 34, 14)
            cr.set_source_rgb(*YELLOW)
            cr.fill_preserve()
            stroke(cr, 3)
            text(cr, "Continue ▶", cx + W / 2 - 95, H - 23, "Sans Bold 11", INK, "center")
        cr.pop_group_to_source()
        cr.paint_with_alpha(alpha)
        return False


# ---------------------------------------------------------------- one small window per widget
M = 46  # room around the card for its tilt, tape, pin, shadow and doodles
LAYOUT_VERSION = 5
# A pinboard collage: roughly three columns, but every card is nudged, staggered and tilted
# its own way so nothing lines up too neatly. Sun, rainbow and meadow stay visible.
GRID = {"clock": (44, 28), "quests": (72, 288), "health": (30, 646),
        "launch": (488, 52), "music": (482, 428), "arcade": (512, 650),
        "note": (1126, 34), "gallery": (1104, 396), "today": (1590, 404)}
TILT = {"clock": -3.2, "quests": 2.4, "health": -2.6, "launch": 1.5, "music": -2.0, "arcade": 2.2,
        "note": 0.0, "gallery": 3.0, "today": -2.4}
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
        self.set_wmclass("funbox-widget", "Funbox-widget")  # the GNOME extension looks for this
        self.set_title(f"Funbox {w.id}")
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
               GalleryWidget, TodayWidget]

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
        for cls in self.CLASSES:
            win = WidgetWindow(self, cls)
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
        GLib.timeout_add_seconds(20 if os.environ.get("FUNBOX_LOGIN") else 6, self.show_story)
        if os.environ.get("FUNBOX_LOGIN"):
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
                self.extras = [w for w in self.extras if w.get_title() != "Funbox sticker" or w in self.stickers.values()]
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
            "org.gnome.Shell", "/org/funbox/Tracker", "org.funbox.Tracker", method,
            None, sig, Gio.DBusCallFlags.NONE, 800, None)

    def join_normal_layer(self):
        """The desktop-icons window lives in the normal layer and lowers itself to the bottom, so
        'keep below' windows end up UNDER it and can't be clicked. With the Funbox extension (v2)
        running, join the normal layer and let the extension pin us right above the icons and
        below every app. Without it, stay below everything (visible but not clickable)."""
        try:
            version = self.tracker("Version", GLib.VariantType("(u)")).unpack()[0]
        except GLib.Error:
            version = 0
        if version < 2:
            print("Funbox extension v2 not running yet (log out and in once): widgets stay below", flush=True)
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
    os.makedirs(core.HOME, exist_ok=True)
    lock = open(os.path.join(core.HOME, ".widgets.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Widgets are already running! 🦋")
        return
    Manager()
    Gtk.main()


if __name__ == "__main__":
    main()
