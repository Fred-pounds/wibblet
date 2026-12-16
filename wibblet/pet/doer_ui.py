"""Ask Ricky to do something: the ask box, live progress in his bubble, and the confirm card."""
import wibblet.pet  # noqa: F401  (GTK setup)
import html
import threading
from gi.repository import GLib, Gtk

from wibblet.ai import brain
from wibblet import core
from wibblet.ai import doer

EXAMPLES = ("Find my database assignment and open it",
            "Put the PDFs in Downloads into Documents/School",
            "Run the tests in my raven project",
            "What did I change in fun_box today?")


def _pad(box, n=16):
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(n)
    box.set_spacing(10)


def ask_dialog(pet):
    if not brain.connected():
        pet.say("I need a brain for jobs! Right-click me → 🧠 Connect a brain", 6)
        return
    d = Gtk.Dialog(title="What should I do? 🐾", modal=False)
    d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Go!", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    d.set_default_size(480, -1)
    d.set_keep_above(True)
    box = d.get_content_area()
    _pad(box)
    entry = Gtk.Entry(placeholder_text=EXAMPLES[0], activates_default=True)
    tips = Gtk.Label(xalign=0, wrap=True)
    tips.set_max_width_chars(60)
    tips.set_markup("<small>Try: " + " · ".join(f"<i>{html.escape(e)}</i>" for e in EXAMPLES[1:]) + "\n\n"
                    "I look around your home folder by myself, but I <b>ask before changing anything</b> "
                    "(moving, renaming, Trash, running commands). Changes can be undone. Hidden folders, keys "
                    "and passwords are off limits. File names and the parts of files I read are sent to your "
                    "brain provider.</small>")
    for w in (Gtk.Label(label="Tell me in your own words:", xalign=0), entry, tips):
        box.add(w)
    d.show_all()

    def done(dlg, resp):
        goal = entry.get_text().strip()
        dlg.destroy()
        if resp == Gtk.ResponseType.OK and goal:
            start(pet, goal)
    d.connect("response", done)


def start(pet, goal):
    pet.do_trick("jump")
    pet.say("🐾 On it!", 4)

    def progress(text):
        GLib.idle_add(lambda: pet.say(f"🐾 {text}", 8) and False)

    def ask(step):
        ev, res = threading.Event(), {}
        GLib.idle_add(lambda: confirm_card(pet, step, res, ev) and False)
        if not ev.wait(timeout=900):  # nobody answered in 15 minutes: don't do it
            return "stop"
        return res.get("answer", "stop")

    def work():
        try:
            out = doer.run_job(goal, ask, progress)
        except brain.BrainError as e:
            GLib.idle_add(lambda: pet.say(str(e), 6) and False)
            return
        except Exception as e:  # never leave Ricky stuck in "working"
            GLib.idle_add(lambda: pet.say(f"Oops, that job tripped me up 🙈 ({type(e).__name__})", 6) and False)
            return
        GLib.idle_add(lambda: finished(pet, out) and False)
    threading.Thread(target=work, daemon=True).start()


def confirm_card(pet, step, res, ev):
    core.sound("chime")
    pet.do_trick("jump")
    pet.say("👀 Can I? (check the card)", 8)
    d = Gtk.Dialog(title="Ricky asks first ✋", modal=False)
    d.add_buttons("Stop the job", 2, "Skip this", Gtk.ResponseType.NO, "Do it", Gtk.ResponseType.YES)
    d.set_default_response(Gtk.ResponseType.NO)  # Enter never approves by accident
    yes = d.get_widget_for_response(Gtk.ResponseType.YES)
    yes.get_style_context().add_class("destructive-action" if step["kind"] == "run" else "suggested-action")
    d.set_keep_above(True)
    d.set_default_size(460, -1)
    box = d.get_content_area()
    _pad(box)
    what = Gtk.Label(xalign=0, wrap=True, selectable=True)
    what.set_max_width_chars(60)
    what.set_markup(f"<big><b>{html.escape(step['what'])}</b></big>")
    note = Gtk.Label(xalign=0, wrap=True)
    note.set_max_width_chars(60)
    note.set_markup("<small>" + ("▶️ This <b>runs a command</b> on your computer and <b>can't be undone</b>. "
                                 "Only say yes if you know what it does."
                                 if step["kind"] == "run" else
                                 "↩️ You can undo this later: right-click Ricky → Undo my last job, or "
                                 "<tt>fun undo</tt>.") + "</small>")
    for w in (what, note):
        box.add(w)
    d.show_all()

    def answered(dlg, resp):
        res["answer"] = {Gtk.ResponseType.YES: "yes", 2: "stop"}.get(resp, "no")
        dlg.destroy()
        ev.set()
    d.connect("response", answered)
    return False


def finished(pet, out):
    answer = out["answer"]
    pet.announce(answer if len(answer) <= 140 else answer[:130] + "…", "dance" if out["changes"] else "jump")
    if len(answer) <= 140 and not out["changes"]:
        return False
    d = Gtk.Dialog(title="Ricky's report 🐾", modal=False)
    if out["changes"]:
        d.add_button("Undo it all", 1)
    d.add_button("Thanks!", Gtk.ResponseType.OK)
    d.set_default_size(480, -1)
    box = d.get_content_area()
    _pad(box)
    lbl = Gtk.Label(label=answer, xalign=0, wrap=True, selectable=True)
    lbl.set_max_width_chars(64)
    box.add(lbl)
    d.show_all()

    def resp(dlg, r):
        dlg.destroy()
        if r == 1:
            undo_last(pet)
    d.connect("response", resp)
    return False


def undo_last(pet):
    j, ok, bad = doer.undo()
    if not j:
        pet.say("Nothing to undo! ✨", 4)
        return
    pet.do_trick("spin")
    pet.say(f"↩️ Put back {ok} thing{'s' if ok != 1 else ''}" + (f" ({bad} had changed since)" if bad else "") + "!", 6)
