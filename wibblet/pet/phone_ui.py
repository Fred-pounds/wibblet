"""The phone reminders window: set up ntfy, show the channel to subscribe to, send a test."""
import wibblet.pet  # noqa: F401  (GTK setup)
import html
import threading
from gi.repository import Gdk, GLib, Gtk

from wibblet import phone


def open_phone(pet=None, on_change=None):
    c = phone.config()
    d = Gtk.Dialog(title="Reminders on your phone 📱", modal=False)
    d.set_default_size(520, -1)
    d.set_keep_above(True)
    box = d.get_content_area()
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(18)
    box.set_spacing(10)

    def lbl(markup):
        w = Gtk.Label(xalign=0, wrap=True, selectable=True)
        w.set_max_width_chars(62)
        w.set_markup(markup)
        return w
    box.add(lbl("<b>Get Ricky's reminders on your phone when you step away</b>: an agent needs you, a long "
                "job finished, today's study session, focus timers, your weekly review. Not XP or chatter."))
    box.add(lbl("<small>It uses <b>ntfy</b>, a free open-source push service. Install the <b>ntfy</b> app "
                "(Google Play, F-Droid or the App Store), then subscribe to your private channel below.</small>"))
    server = Gtk.Entry(text=c["server"])
    grid = Gtk.Grid(column_spacing=12, row_spacing=8)
    details = Gtk.Switch(active=c["details"], halign=Gtk.Align.START)
    away = Gtk.Switch(active=c["away_only"], halign=Gtk.Align.START)
    for y, (text, w) in enumerate((("Server", server), ("Show what it's about", details),
                                   ("Only when I'm away", away))):
        grid.attach(Gtk.Label(label=text, xalign=0), 0, y, 1, 1)
        grid.attach(w, 1, y, 1, 1)
    server.set_hexpand(True)
    box.add(grid)
    channel = lbl("")
    box.add(channel)
    status = lbl("")
    box.add(status)
    box.add(lbl("<small>🔒 The channel name is random, so keep it to yourself. Messages pass through the ntfy "
                "server and aren't end-to-end encrypted: switch off <i>Show what it's about</i> and the phone "
                "only gets \"Ricky has a reminder for you\", or run your own ntfy server.</small>"))
    row = Gtk.Box(spacing=8, halign=Gtk.Align.END)
    off = Gtk.Button(label="Turn off")
    copy = Gtk.Button(label="📋 Copy link")
    test = Gtk.Button(label="📱 Send a test")
    go = Gtk.Button(label="Turn on" if not c["on"] else "Save")
    go.get_style_context().add_class("suggested-action")
    for b in (off, copy, test, go):
        row.add(b)
    box.add(row)

    def refresh():
        c = phone.config()
        if c["topic"] and c["on"]:
            channel.set_markup(f"Your channel: <tt><b>{html.escape(c['topic'])}</b></tt>\n"
                               f"<small>or open on your phone: {html.escape(phone.link(c))}</small>")
        else:
            channel.set_markup("<i>Off. Press Turn on to make your private channel.</i>")
        for b in (off, copy, test):
            b.set_sensitive(bool(c["on"] and c["topic"]))
        go.set_label("Save" if c["on"] else "Turn on")
        if on_change:
            on_change()

    def save(*_):
        try:
            phone.setup(server.get_text().strip() or phone.DEFAULT_SERVER)
        except ValueError as e:
            status.set_markup(f"<b>{html.escape(str(e))}</b>")
            return
        phone._save(details=details.get_active(), away_only=away.get_active())
        status.set_markup("✅ On. Subscribe on your phone, then send a test.")
        refresh()

    def send_test(*_):
        status.set_markup("<i>Sending…</i>")

        def work():
            ok, why = phone.push("💙 Ricky says hi!", "Phone reminders work! 🫧", force=True, wait=True)
            GLib.idle_add(lambda: status.set_markup("📱 Sent! Check your phone." if ok else
                                                    f"Not sent: {html.escape(why)}") and False)
        threading.Thread(target=work, daemon=True).start()

    def copy_link(*_):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(phone.link(), -1)
        status.set_markup("📋 Copied. Send it to your phone and open it there.")

    def turn_off(*_):
        phone._save(on=False)
        status.set_markup("Phone reminders are off.")
        refresh()
    go.connect("clicked", save)
    test.connect("clicked", send_test)
    copy.connect("clicked", copy_link)
    off.connect("clicked", turn_off)
    refresh()
    d.show_all()
    d.connect("response", lambda dlg, r: dlg.destroy())
