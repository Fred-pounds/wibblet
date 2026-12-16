"""Ricky's study-plan window: pick the exam, list the topics (or let the brain suggest them), done."""
import wibblet.pet  # noqa: F401  (GTK setup)
import datetime
import html
import threading
from gi.repository import GLib, Gtk

from wibblet.ai import brain
from wibblet import study


def open_study(pet):
    d = Gtk.Dialog(title="Make a study plan 📚", modal=False)
    d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Make my plan", Gtk.ResponseType.OK)
    d.set_default_size(500, -1)
    d.get_widget_for_response(Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
    d.set_keep_above(True)
    box = d.get_content_area()
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(16)
    box.set_spacing(8)

    name = Gtk.ComboBoxText.new_with_entry()
    today = datetime.date.today().isoformat()
    for dl in sorted(study.deadlines(), key=lambda x: x["date"]):
        if dl["date"] > today:
            name.append(dl["date"], dl["name"])
    name.get_child().set_placeholder_text("e.g. Algorithms exam")
    date = Gtk.Entry(placeholder_text="When? e.g. friday, in 10 days, 2026-12-20")
    topics = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD)
    for side in ("left", "right", "top", "bottom"):
        getattr(topics, f"set_{side}_margin")(6)
    scroll = Gtk.ScrolledWindow()
    scroll.set_min_content_height(140)
    scroll.set_shadow_type(Gtk.ShadowType.IN)
    scroll.add(topics)
    suggest = Gtk.Button(label="✨ Suggest topics")
    suggest.set_sensitive(brain.connected())
    suggest.set_halign(Gtk.Align.START)
    daily = Gtk.SpinButton.new_with_range(20, 360, 10)
    daily.set_value(90)
    status = Gtk.Label(xalign=0, wrap=True)
    status.set_max_width_chars(60)
    note = Gtk.Label(xalign=0, wrap=True)
    note.set_max_width_chars(60)
    note.set_markup("<small>Each topic gets a learn session, then short reviews 1, 3 and 7 days later, and the "
                    "day before is a full review. Sessions go on your to-do list; busy calendar days get less. "
                    "Missed some? <tt>fun study replan</tt>.</small>")
    row = Gtk.Box(spacing=8)
    row.add(Gtk.Label(label="Minutes a day:"))
    row.add(daily)
    for w in (Gtk.Label(label="Which exam or deadline?", xalign=0), name, date,
              Gtk.Label(label="Topics, one per line (in the order you'll learn them):", xalign=0), scroll, suggest,
              row, status, note):
        box.add(w)

    def picked(combo):
        if combo.get_active_id():
            date.set_text(combo.get_active_id())
    name.connect("changed", picked)

    def think(_b):
        title = name.get_child().get_text().strip()
        if not title:
            status.set_text("Type the exam's name first 🙂")
            return
        suggest.set_sensitive(False)
        status.set_text("🧠 Thinking of topics…")

        def work():
            try:
                res, err = study.suggest_topics(title), None
            except Exception as e:
                res, err = None, str(e)

            def show():
                suggest.set_sensitive(True)
                if res:
                    topics.get_buffer().set_text("\n".join(res))
                    status.set_text("Here's a start: edit them to match your course ✏️")
                else:
                    status.set_text(err or "Couldn't think of any 🤔")
                return False
            GLib.idle_add(show)
        threading.Thread(target=work, daemon=True).start()
    suggest.connect("clicked", think)
    d.show_all()

    def resp(dlg, r):
        if r != Gtk.ResponseType.OK:
            dlg.destroy()
            return
        buf = topics.get_buffer()
        tlist = [t.strip(" -•\t") for t in buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True).splitlines()]
        try:
            p = study.make(name.get_child().get_text(), date.get_text().strip(), [t for t in tlist if t],
                           int(daily.get_value()))
        except (ValueError, TypeError) as e:
            status.set_markup(f"<b>{html.escape(str(e) or 'Check the date and topics')}</b>")
            return
        dlg.destroy()
        first = p["sessions"][0]
        pet.confetti()
        pet.announce(f"📚 Plan made: {len(p['sessions'])} sessions until {p['name']}!\n"
                     f"First up: {first['topic']} ({first['mins']} min)", "dance")
    d.connect("response", resp)
