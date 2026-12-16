"""The gallery card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import datetime
import json
import math
import os
import random
import re
import threading
import time

import cairo
from gi.repository import GLib, Gdk, GdkPixbuf, Gio

from wibblet import core

from wibblet.widgets.card import Widget
from wibblet.widgets.draw import INK, hexc, keep_colour, rrect, stroke, text
from wibblet.widgets.paths import M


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
            from wibblet import gallery_sync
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
