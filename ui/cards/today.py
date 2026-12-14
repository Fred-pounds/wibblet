"""The today card."""
import ui  # noqa: F401  (GTK setup)
import datetime
import json
import math
import os
import threading
import time
from gi.repository import GLib, Gtk

import core

from ui.card import Widget
from ui.draw import CREAM, GREEN, INK, ORANGE, YELLOW, hexc, rrect, stroke, text
from ui.stickers import open_album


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
