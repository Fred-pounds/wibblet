"""The music card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import math
import time
from gi.repository import GLib, Gio

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import BLUE, GREEN, INK, ORANGE, PINK, PURPLE, YELLOW, hexc, rrect, stroke, text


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
