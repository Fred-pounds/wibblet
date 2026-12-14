"""The chat window, the evening journal window and the 'connect brain' dialog."""
import ricky  # noqa: F401  (GTK setup)
import random
import threading
import time
from gi.repository import GLib, Gdk, Gtk, Pango

import brain
import core


CHAT_CSS = b"""
.rchat { background: #1b1430; }
.rchat-head { background: #6b45c9; color: #fff; padding: 10px 14px; font-weight: 800; font-size: 15px; }
.rchat-me, .rchat-ricky, .rchat-wait { border-radius: 16px; padding: 8px 12px; margin: 4px 10px; font-size: 13px;
    border: 2.5px solid #0c0818; color: #efe9ff; }
.rchat-me { background: #5a4410; color: #fff3c4; }
.rchat-ricky { background: #2c2147; }
.rchat-wait { background: #251b3d; color: #b3a6d6; font-style: italic; }
.rchat-entry { border-radius: 14px; border: 2.5px solid #4a3d6e; padding: 6px 10px; background: #251b3d; color: #efe9ff;
    font-size: 13px; caret-color: #ff5fa2; }
.rchat-send { border-radius: 14px; border: 2.5px solid #0c0818; background: #d94a8a; color: #fff; font-weight: 800; }
.rchat-tip { color: #b3a6d6; font-size: 11px; margin: 2px 12px 6px; }
"""


class ChatWindow(Gtk.Window):
    """Talk to Ricky (powered by your Gemini key)."""

    def __init__(self, pet):
        super().__init__(title="Chat with Ricky")
        self.pet = pet
        self.history = brain.load_chat()
        self.set_default_size(440, 620)
        self.set_icon_name("face-smile")
        css = Gtk.CssProvider()
        css.load_from_data(CHAT_CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("rchat")
        head = Gtk.Label(label="💙  Ricky", xalign=0)
        head.get_style_context().add_class("rchat-head")
        box.pack_start(head, False, False, 0)
        self.scroll = Gtk.ScrolledWindow(vexpand=True)
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=8, margin_bottom=8)
        self.scroll.add(self.list)
        box.pack_start(self.scroll, True, True, 0)
        tip = Gtk.Label(label="Ask me anything: plan your day, explain stuff, or just chat 🫧", xalign=0)
        tip.get_style_context().add_class("rchat-tip")
        box.pack_start(tip, False, False, 0)
        row = Gtk.Box(spacing=8, margin_start=10, margin_end=10, margin_bottom=10)
        self.entry = Gtk.Entry(placeholder_text="Say something to Ricky...")
        self.entry.get_style_context().add_class("rchat-entry")
        self.entry.connect("activate", self.send)
        btn = Gtk.Button(label="Send ➤")
        btn.get_style_context().add_class("rchat-send")
        btn.connect("clicked", self.send)
        row.pack_start(self.entry, True, True, 0)
        row.pack_start(btn, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.add(box)
        if not self.history:
            self.bubble("model", "Hiii! I'm Ricky 💙 What are we doing today?")
        for r, t in self.history[-20:]:
            self.bubble(r, t)
        self.busy = False
        self.show_all()
        self.entry.grab_focus()

    def bubble(self, role, text, wait=False):
        lbl = Gtk.Label(label=text, xalign=0, wrap=True, selectable=not wait)
        lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lbl.set_max_width_chars(42)
        lbl.get_style_context().add_class("rchat-wait" if wait else "rchat-me" if role == "user" else "rchat-ricky")
        holder = Gtk.Box()
        holder.pack_end(lbl, False, False, 0) if role == "user" else holder.pack_start(lbl, False, False, 0)
        self.list.pack_start(holder, False, False, 0)
        holder.show_all()
        GLib.timeout_add(60, self.to_bottom)
        return holder

    def to_bottom(self):
        adj = self.scroll.get_vadjustment()
        adj.set_value(adj.get_upper())
        return False

    def send(self, *_):
        msg = self.entry.get_text().strip()
        if not msg or self.busy:
            return
        self.entry.set_text("")
        self.bubble("user", msg)
        wait = self.bubble("model", "Ricky is thinking... 🤔", wait=True)
        self.busy = True
        self.pet.say("🤔💭", 30)

        def work():
            try:
                reply, ok = brain.chat(self.history, msg, self.pet.activity), True
            except brain.BrainError as e:
                reply, ok = str(e), False
            GLib.idle_add(self.got, msg, reply, ok, wait)
        threading.Thread(target=work, daemon=True).start()

    def got(self, msg, reply, ok, wait):
        wait.destroy()
        self.bubble("model", reply)
        if ok:
            self.history += [("user", msg), ("model", reply)]
            brain.save_chat(self.history)
            self.pet.do_trick(random.choice(["jump", "dance", None]))
        self.pet.say(reply if len(reply) < 70 else "💬 (I replied in the chat!)", 4)
        self.busy = False
        return False


class JournalWindow(Gtk.Window):
    """Ricky's one evening question."""

    def __init__(self, pet, question):
        super().__init__(title="Ricky's question 📝")
        self.pet, self.question = pet, question
        self.set_default_size(470, 330)
        self.set_icon_name("face-smile")
        css = Gtk.CssProvider()
        css.load_from_data(CHAT_CSS + b"""
.jq { font-size: 16px; font-weight: 800; color: #efe9ff; margin: 14px 16px 6px; }
.jtext, .jtext text { font-size: 14px; color: #efe9ff; background: #251b3d; padding: 10px; caret-color: #ff5fa2; }
.jbox { border: 2.5px solid #4a3d6e; border-radius: 14px; background: #251b3d; margin: 4px 14px; }
.jskip { border-radius: 14px; border: 2.5px solid #0c0818; background: #33284f; color: #efe9ff; font-weight: 700; }
""")
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("rchat")
        head = Gtk.Label(label="📝  Ricky's evening question", xalign=0)
        head.get_style_context().add_class("rchat-head")
        box.pack_start(head, False, False, 0)
        q = Gtk.Label(label=question, xalign=0, wrap=True)
        q.set_max_width_chars(44)
        q.get_style_context().add_class("jq")
        box.pack_start(q, False, False, 0)
        frame = Gtk.ScrolledWindow(vexpand=True)
        frame.get_style_context().add_class("jbox")
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.view.get_style_context().add_class("jtext")
        frame.add(self.view)
        box.pack_start(frame, True, True, 0)
        tip = Gtk.Label(label="Only you and Ricky see this. It helps him write the diary and give better advice 💙",
                        xalign=0, wrap=True)
        tip.get_style_context().add_class("rchat-tip")
        box.pack_start(tip, False, False, 0)
        row = Gtk.Box(spacing=8, margin_start=14, margin_end=14, margin_bottom=12)
        skip = Gtk.Button(label="Skip tonight")
        skip.get_style_context().add_class("jskip")
        skip.connect("clicked", self.skip)
        save = Gtk.Button(label="Save 💙  (+10 XP)")
        save.get_style_context().add_class("rchat-send")
        save.connect("clicked", self.save)
        row.pack_end(save, False, False, 0)
        row.pack_end(skip, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.add(box)
        self.connect("delete-event", self.closing)
        self.done = False
        self.show_all()

    def closing(self, *_):
        """Closed with the window's X: counts as skipping tonight."""
        if not self.done:
            self.done = True
            brain.save_journal(self.question, "", skipped=True)
        return False

    def skip(self, *_):
        if not self.done:
            self.done = True
            brain.save_journal(self.question, "", skipped=True)
            self.pet.say("No worries! Sleep well later 🌙", 4)
        self.destroy()

    def save(self, *_):
        buf = self.view.get_buffer()
        answer = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True).strip()
        if not answer:
            return self.view.grab_focus()
        self.done = True
        brain.save_journal(self.question, answer)
        msgs = core.award(10, "evening journal 📝")
        self.pet.do_trick("dance")
        self.pet.say("Thank you for telling me 💙 " + (msgs[0] if msgs else ""), 5)
        self.destroy()
        if brain.connected():
            q = self.question
            self.pet._think(f"jreply-{time.time()}", lambda: brain.journal_reply(q, answer),
                            lambda r: self.pet.say(r, 9))


def connect_brain_dialog(pet):
    d = Gtk.Dialog(title="Connect Ricky's brain 🧠", modal=True)
    d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Connect", Gtk.ResponseType.OK)
    box = d.get_content_area()
    box.set_spacing(10)
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(16)
    lbl = Gtk.Label(xalign=0, wrap=True)
    lbl.set_max_width_chars(60)
    lbl.set_markup("Paste your <b>Gemini API key</b> (from <b>aistudio.google.com</b> → Get API key).\n\n"
                   "<small>It's saved only on this laptop (~/.funbox/secrets, readable just by you). Ricky sends Gemini "
                   "your quests, story, deadlines, calendar titles, weather, minutes per <i>kind</i> of app, and what "
                   "you type in the chat. Never window titles, files or screenshots. On the free tier Google may use "
                   "requests to improve its products.</small>")
    entry = Gtk.Entry(placeholder_text="Paste your Gemini API key here", visibility=False)
    entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    status = Gtk.Label(xalign=0)
    box.add(lbl)
    box.add(entry)
    box.add(status)
    d.show_all()
    while d.run() == Gtk.ResponseType.OK:
        k = entry.get_text().strip()
        if not k:
            continue
        status.set_markup("<i>Checking with Google...</i>")
        while Gtk.events_pending():
            Gtk.main_iteration()
        try:
            m = brain.pick_model(k)
        except brain.BrainError as e:
            status.set_markup(f"<span foreground='#e0405a'>{GLib.markup_escape_text(str(e))}</span>")
            continue
        brain.save_key(k)
        core.set_setting("brain_model", m)
        core.set_setting("brain", True)
        d.destroy()
        pet.confetti()
        pet.do_trick("spin")
        pet.say(f"My brain is ON! 🧠✨ Right-click me → 💬 Chat", 7)
        pet.brain_next = 0
        return
    d.destroy()
