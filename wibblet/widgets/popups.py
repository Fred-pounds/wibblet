"""The morning splash and the story book card."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import datetime
import json
import math
import os
import random
import time

import cairo
from gi.repository import GLib, Gdk, Gtk

from wibblet import core

from wibblet.widgets.cards.music import MusicWidget
from wibblet.widgets.draw import DARK, INK, PINK, SHADOW, YELLOW, dark_paint, hexc, hsv_rgb, keep_colour, rrect, stroke, text
from wibblet.widgets.weather import WEATHER_EMOJI, read_weather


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
