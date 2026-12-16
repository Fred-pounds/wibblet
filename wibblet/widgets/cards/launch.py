"""The launch card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import math
import os

import cairo
from gi.repository import GLib, Gdk, Gio, Gtk

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import BLUE, GREEN, INK, ORANGE, PINK, PURPLE, YELLOW, keep_colour, rrect, stroke, text


class LaunchWidget(Widget):
    id, title, color = "launch", "🚀  Quick launch", BLUE
    w, h = 600, 330
    APPS = ["google-chrome.desktop", "firefox_firefox.desktop", "code_code.desktop", "org.gnome.Terminal.desktop",
            "org.gnome.Nautilus.desktop", "brave_brave.desktop", "libreoffice-writer.desktop",
            "thunderbird_thunderbird.desktop", "org.gnome.Calculator.desktop", "freeshow_freeshow.desktop",
            "org.gnome.Rhythmbox3.desktop", "org.gnome.Settings.desktop"]
    FOLDERS = [("🏠", "Home", "~"), ("📥", "Downloads", "~/Downloads"), ("📄", "Docs", "~/Documents"),
               ("🛠️", "Projects", "~/Documents/Projects"), ("🏆", "Hacks", "~/Documents/hackathons"),
               ("🖼️", "Photos", "~/Pictures"), ("🎵", "Music", "~/Music"), ("🖥️", "Desktop", "~/Desktop")]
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
            try:
                info = Gio.DesktopAppInfo.new(app_id)
            except TypeError:  # PyGObject raises (instead of returning None) when the app isn't installed
                info = None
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
