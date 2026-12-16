"""Ricky's brain: model jobs, diary, journal, announcements, friends."""
import wibblet.pet  # noqa: F401  (GTK setup)
import datetime
import json
import os
import subprocess
import threading
import time
from gi.repository import GLib, Gtk

from wibblet.ai import brain
from wibblet import characters
from wibblet import core
from wibblet import friends
from wibblet import sorter

from wibblet.pet.chat import ChatWindow, JournalWindow, connect_brain_dialog


class BrainMixin:
    """Ricky's brain: model jobs, diary, journal, announcements, friends."""

    def _think(self, key, fn, done, retry_after=900):
        """Run a brain job off the UI thread: once it works it's done for that key; if the model
        fails, try again after retry_after seconds (instead of giving up for the whole day)."""
        st = self.brain_tried.get(key)
        if st in ("busy", "done") or (isinstance(st, float) and time.time() - st < retry_after):
            return
        self.brain_tried[key] = "busy"

        def work():
            try:
                res = fn()
            except brain.BrainError as e:
                print("brain:", e, flush=True)
                self.brain_tried[key] = time.time()
                return
            except Exception as e:  # never let the brain crash Ricky
                print("brain error:", e, flush=True)
                self.brain_tried[key] = time.time()
                return
            self.brain_tried[key] = "done"
            GLib.idle_add(lambda: done(res) and False)
        threading.Thread(target=work, daemon=True).start()

    def brain_tick(self):
        now = time.time()
        hr = datetime.datetime.now().hour
        today = datetime.date.today().isoformat()
        cur, mins = self.activity.stretch()
        # gentle nudges and cheers (work even without the brain; smarter with it)
        if (cur in ("browser", "media", "chat", "games") and mins >= 50 and not self.focusing
                and now - self.last_nudge > 3600 and 8 <= hr <= 23 and self.mode != "drag"):
            self.last_nudge = now
            if brain.connected():
                self._think(f"nudge-{int(now)}", lambda: brain.nudge(self.activity), lambda t: self.say(t, 8))
            else:
                self.say(brain.fallback_nudge(), 7)
        if cur == "code" and mins >= 90 and now - self.last_praise > 7200:
            self.last_praise = now
            self.do_trick("dance")
            self.say("90 minutes of coding! 🔥 Stretch + water break? 💧", 7)
        # downloads: quietly tidy new files every couple of minutes
        if sorter.enabled() and now - getattr(self, "tidy_t", 0) > 120:
            self.tidy_t = now

            def tidy_done(c):
                if c:
                    n = sum(c.values())
                    self.say(f"🧹 Tidied {n} new download{'s' if n > 1 else ''}: {sorter.describe(c)}", 7)
            self._think(f"tidy-{now}", lambda: sorter.tidy(new_only=True), tidy_done)
        # evening journal question (works with or without the brain)
        if (20 <= hr < 24 and core.settings().get("journal", True) and not brain.journal(today)
                and not self.brain_tried.get(f"journal-{today}") and self.mode != "drag" and not self.focusing):
            self.ask_journal()
        # Sunday evening (or Monday morning if missed): the week in review
        if not self.focusing:
            try:
                from wibblet import review
                end = review.due()
            except Exception:
                end = None
            if end:
                def ready(r):
                    self.confetti()
                    self.announce(f"📜 Your week in review is ready!\n{r['title']}", "dance", notify=True)
                    GLib.timeout_add_seconds(4, lambda: __import__("wibblet.pet.review_ui", fromlist=["x"])
                                             .open_review(self, r) and False)
                self._think(f"review-{end}", lambda: review.make(end), ready)
        # study plans: today's sessions in the morning, a gentle nudge in the evening (no brain needed)
        for when, lo, hi in (("am", 8, 12), ("pm", 18, 21)):
            if lo <= hr < hi and not self.brain_tried.get(f"study-{when}-{today}") and not self.focusing:
                self.brain_tried[f"study-{when}-{today}"] = True
                try:
                    from wibblet import study
                    todo = study.today_sessions()
                except Exception:
                    todo = []
                if todo:
                    name, s = todo[0]
                    more = f" (+{len(todo) - 1} more)" if len(todo) > 1 else ""
                    line = (f"📚 Today's study for {name}:\n{s['topic']}, {s['mins']} min{more}" if when == "am" else
                            f"📚 Still time for {s['topic']} ({s['mins']} min) tonight? You've got this!")
                    GLib.timeout_add_seconds(40, lambda t=line: self.announce(t, "jump", notify=True) and False)
        if not brain.connected() or now < self.brain_next:
            return True
        self.brain_next = now + 60
        st = core.read_state()
        # this morning: the story moment from last night's diary
        if 6 <= hr < 12 and not self.brain_tried.get(f"moment-{today}"):
            self.brain_tried[f"moment-{today}"] = True
            y = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
            try:
                with open(os.path.join(brain.DIARY_DIR, f"{y}.json")) as fh:
                    moment = json.load(fh).get("story_moment")
                if moment:
                    GLib.timeout_add_seconds(25, lambda: self.say("📖 " + moment, 12) and False)
            except (OSError, ValueError):
                pass
        # today's smart quest
        if hr >= 6 and st.get("smart_day") != today:
            def made(res):
                icon, name, why = res
                if name and core.set_smart_quest(name, icon, why):
                    core.notify(f"{icon} Today's smart quest", name + (f"\n{why}" if why else ""))
                    self.confetti()
                    self.say(f"New smart quest! {icon} {name}" + (f"\n{why}" if why else ""), 10)
            self._think(f"quest-{today}", lambda: brain.smart_quest(self.activity), made)
        # tonight's diary
        jdone = brain.journal(today) is not None  # wait for tonight's answer (or skip) until 22:30
        page = brain.diary_entry(today)
        if (hr >= 21 and (jdone or now > time.mktime(datetime.datetime.now().replace(hour=22, minute=30).timetuple()))
                and page is None):
            self._think(f"diary-{today}", lambda: brain.write_diary(self.activity),
                        lambda e: (self.do_trick("dance"),
                                   self.say(f"I wrote today's diary 📔 “{e['title']}”. Right-click me → Ricky's diary", 9)))
        # pages written while the brain was down get rewritten properly once it's back (today + last 3 days)
        for back in range(0, 4):
            day = (datetime.date.today() - datetime.timedelta(days=back)).isoformat()
            e = page if back == 0 else brain.diary_entry(day)
            if e and e.get("offline"):
                self._think(f"diary-up-{day}", lambda day=day: brain.write_diary(self.activity, day, allow_offline=False),
                            lambda e: self.say(f"My brain is back, so I rewrote my diary page 📔 “{e['title']}”", 7),
                            retry_after=1800)
                break
        # missed nights (laptop off or asleep at 9pm): fill in the last 3 days the next morning
        if hr >= 7:
            st = core.read_state()
            for back in range(1, 4):
                d = datetime.date.today() - datetime.timedelta(days=back)
                day = d.isoformat()
                had_day = any(datetime.date.fromtimestamp(h["t"]) == d for h in st.get("history", [])) \
                    or brain.journal(day)
                if had_day and brain.diary_entry(day) is None:
                    self._think(f"diary-{day}", lambda day=day: brain.write_diary(None, day),
                                lambda e, day=day: self.say(f"I caught up on my diary for {day} 📔", 6))
                    break
        return True

    def panel_tick(self):
        """A tiny summary for the top-bar Ricky (read by the GNOME extension)."""
        try:
            ps = core.public_state()
            data = {"level": ps["level"], "rank": ps["rank"], "into": ps["into"], "need": ps["need"],
                    "xp": ps["xp"], "streak": ps["streak"], "name": characters.name(),
                    "quests": [{"icon": q["icon"], "name": q["name"], "count": q.get("progress", 0), "goal": q["goal"],
                                "done": q["done"]} for q in ps["quests"]],
                    "story": f'{ps["story"]["emoji"]} Ch.{ps["story"]["number"]} {ps["story"]["place_name"]}',
                    "mood": "focus" if self.focusing else ("dance" if self.music else "happy")}
            blob = json.dumps(data, ensure_ascii=False)
            if blob != getattr(self, "_panel_blob", None):
                self._panel_blob = blob
                tmp = os.path.join(core.HOME, ".panel.tmp")
                with open(tmp, "w") as f:
                    f.write(blob)
                os.replace(tmp, os.path.join(core.HOME, "panel.json"))
        except Exception as e:  # the top bar is a nice-to-have
            print("panel:", e, flush=True)
        return True

    def ask_journal(self, force=False):
        today = datetime.date.today().isoformat()
        if getattr(self, "journal_win", None):
            return self.journal_win.present()
        if force:
            self.brain_tried.pop(f"journal-{today}", None)

        def show(q):
            self.journal_win = JournalWindow(self, q)
            self.journal_win.connect("destroy", lambda *_: setattr(self, "journal_win", None))
            self.do_trick("jump")
            self.say("📝 I have a question for you tonight!", 6)
        self._think(f"journal-{today}", lambda: brain.journal_question(self.activity), show)

    def tidy_all(self):
        todo = sorter.plan(new_only=False)
        if not todo:
            return self.say("Downloads is already tidy! ✨", 4)
        counts = {}
        for _, f in todo:
            counts[f] = counts.get(f, 0) + 1
        d = Gtk.MessageDialog(modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                              text=f"Tidy {len(todo)} files in Downloads?")
        d.format_secondary_text("They'll move into folders inside Downloads:\n" + sorter.describe(counts) +
                                "\n\nNothing is deleted. Changed your mind? Run  fun tidy undo  to put them all back.")
        if d.run() == Gtk.ResponseType.YES:
            c = sorter.tidy(new_only=False)
            self.do_trick("dance")
            self.say(f"🧹 All tidy! Moved {sum(c.values())} files.", 6)
        d.destroy()

    def open_chat(self):
        if not brain.connected():
            return connect_brain_dialog(self)
        if self.chat_win:
            self.chat_win.present()
            return
        self.chat_win = ChatWindow(self)
        self.chat_win.connect("destroy", lambda *_: setattr(self, "chat_win", None))

    def diary_now(self):
        self.brain_tried.pop(f"diary-{datetime.date.today().isoformat()}", None)
        self.say("Writing my diary... ✍️", 5)
        self._think(f"diary-{datetime.date.today().isoformat()}", lambda: brain.write_diary(self.activity),
                    lambda e: (self.do_trick("dance"),
                               self.say("My brain is busy, so I wrote a short page for now. I'll rewrite it when "
                                        "it's back 📔" if e.get("offline") else f"Done! 📔 “{e['title']}”", 8),
                               self.open_diary()))

    def open_diary(self):
        subprocess.Popen([os.path.expanduser("~/.local/bin/fun-play"), "diary"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def disconnect_brain(self):
        brain.forget()
        self.say("Brain disconnected. I'm still me though! 💙", 5)

    def friends_check(self):
        """Listen for friends' visits only while friends mode is on."""
        on = friends.enabled() and friends.code()
        srv = getattr(self, "friend_srv", None)
        if on and not srv:
            try:
                self.friend_srv = friends.serve(lambda v: GLib.idle_add(self.friend_visit, v))
            except OSError as e:
                print("friends:", e, flush=True)
        elif not on and srv:
            threading.Thread(target=srv.shutdown, daemon=True).start()
            self.friend_srv = None
        return True

    def announce(self, text, trick="jump", notify=False):
        """Say something with a little trick (and optionally a desktop/phone notification)."""
        core.sound("chime")
        if trick:
            self.do_trick(trick)
        self.say(text, 7)
        if notify:
            core.notify("💙 Ricky", text, phone=True)
        return False

    def agent_event(self, ev):
        """An AI agent finished a long job or needs you (from agents/hook.py)."""
        kind = ev.get("kind")
        who = str(ev.get("label") or "Your agent")[:20]
        what = str(ev.get("what") or ev.get("text") or "")[:60]
        where = str(ev.get("project") or "")[:30]
        if kind == "done":
            mins = int(ev.get("secs", 0) // 60)
            head = f"✅ {who} finished{f' ({mins} min)' if mins else ''}" + (f" in {where}" if where else "")
            self.announce(f"{head}:\n{what}" if what else head + "!", "dance", notify=mins >= 5)
        elif kind == "needs_you":
            note = str(ev.get("note") or ev.get("text") or "")[:70]
            head = f"👋 {who} needs you" + (f" in {where}" if where else "") + "!"
            self.announce(f"{head}\n{note}" if note else head, "jump", notify=True)
        try:
            from wibblet import plugins
            plugins.emit("agent_" + str(kind), agent=ev.get("agent", ""), what=what, project=where)
        except Exception:
            pass
        return False

    def friend_visit(self, v):
        core.sound("chime")
        self.do_trick("jump")
        self.say(f"👋 {v['name']}'s Ricky came to visit!", 6)
        core.notify("👋 A friend is visiting!", f"{v['name']} (Lv {v['level']}): {v['msg'] or 'Hi!'}")
        return False
