"""The first-run setup window, which is also Ricky's Settings window (right-click → ⚙️ Settings)."""
import wibblet.pet  # noqa: F401  (GTK setup)
import threading
from gi.repository import GLib, Gtk

from wibblet.ai import brain
from wibblet import core
from wibblet.ai import providers

FLAVOURS = [("", "None"), ("ghana", "Ghana 🇬🇭 (holidays, a bit of local slang)")]


def _row(grid, y, label, widget, hint=None):
    lbl = Gtk.Label(label=label, xalign=1)
    lbl.get_style_context().add_class("dim-label")
    grid.attach(lbl, 0, y, 1, 1)
    grid.attach(widget, 1, y, 1, 1)
    if hint:
        h = Gtk.Label(xalign=0, wrap=True)
        h.set_max_width_chars(48)
        h.set_markup(f"<small>{hint}</small>")
        h.get_style_context().add_class("dim-label")
        grid.attach(h, 1, y + 1, 1, 1)
        return y + 2
    return y + 1


def open_setup(pet, first_run=False):
    from wibblet.pet.chat import connect_brain_dialog
    st = core.settings()
    win = Gtk.Window(title="Welcome to Wibblet 👋" if first_run else "Settings ⚙️")
    win.set_default_size(560, -1)
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_keep_above(True)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    for side in ("start", "end", "top", "bottom"):
        getattr(outer, f"set_margin_{side}")(22)
    win.add(outer)

    head = Gtk.Label(xalign=0, wrap=True)
    head.set_max_width_chars(56)
    head.set_markup("<span size='x-large' weight='bold'>Hi! I'm your new wibblet 🫧</span>\n"
                    "Pick what I look like and give me a name. The rest is optional, and you can change "
                    "everything later (right-click me → ⚙️ Settings)." if first_run else
                    "<span size='large' weight='bold'>Settings</span>")
    outer.add(head)
    pet_name = None
    if first_run:
        from wibblet.pet.pick_ui import creature_row
        from wibblet import characters
        row, picked, _ = creature_row(win, characters.current()["id"], 1, size=(96, 122))
        outer.add(row)
        pet_name = Gtk.Entry(max_length=20, placeholder_text="e.g. Kofi, Mochi, Biscuit, Nova…")
        pet_name.set_hexpand(True)
        name_row = Gtk.Box(spacing=12)
        nl = Gtk.Label()
        nl.set_markup("<b>Call me</b>")
        name_row.pack_start(nl, False, False, 0)
        name_row.pack_start(pet_name, True, True, 0)
        outer.add(name_row)

    grid = Gtk.Grid(column_spacing=14, row_spacing=8)
    outer.add(grid)
    y = 0
    name = Gtk.Entry(text=st.get("user_name") or "", placeholder_text="e.g. Ama")
    y = _row(grid, y, "What should I call you?", name)
    place = Gtk.Entry(text=(st.get("place") or {}).get("name", ""), placeholder_text="e.g. Accra, Nairobi, Berlin")
    place.set_hexpand(True)
    y = _row(grid, y, "Your city", place, "For the weather and the sky on your desktop. Leave empty to skip.")
    about = Gtk.Entry(text=st.get("about_me") or "", placeholder_text="e.g. a nursing student who loves football")
    y = _row(grid, y, "About you", about, "One line, so my chats and diary fit your life. Stays with the "
                                         "brain you choose.")
    look = Gtk.ComboBoxText()
    look.append("dark", "Dark 🌙 (easy on the eyes)")
    look.append("light", "Light ☀️ (sky follows the clock)")
    look.set_active_id("dark" if st.get("dark", True) else "light")
    y = _row(grid, y, "Look", look)
    flav = Gtk.ComboBoxText()
    for fid, flabel in FLAVOURS:
        flav.append(fid or "none", flabel)
    flav.set_active_id(st.get("flavour") or "none")
    y = _row(grid, y, "Local touches", flav)
    sounds = Gtk.Switch(active=bool(st.get("sounds", True)), halign=Gtk.Align.START)
    y = _row(grid, y, "Sounds", sounds)

    brain_box = Gtk.Box(spacing=10)
    brain_lbl = Gtk.Label(xalign=0, wrap=True)
    brain_lbl.set_max_width_chars(34)
    brain_btn = Gtk.Button()

    def refresh_brain():
        p = providers.current()
        if brain.connected():
            brain_lbl.set_markup(f"✅ {GLib.markup_escape_text(providers.label(p))}")
            brain_btn.set_label("Change…")
        else:
            brain_lbl.set_markup("Not connected. Free options: Groq, Gemini, or Ollama on this computer.")
            brain_btn.set_label("Connect…")
    refresh_brain()
    brain_btn.connect("clicked", lambda *_: connect_brain_dialog(pet))
    win.connect("focus-in-event", lambda *_: refresh_brain() and False)
    brain_box.pack_start(brain_lbl, True, True, 0)
    brain_box.pack_start(brain_btn, False, False, 0)
    y = _row(grid, y, "Brain", brain_box, "Lets me chat, plan smart quests and write a diary. Use your own "
                                          "key; it never leaves this computer except to that provider.")

    from wibblet import characters
    pet_box = Gtk.Box(spacing=10)
    pet_lbl = Gtk.Label(xalign=0)
    pet_btn = Gtk.Button(label="Choose…")

    def refresh_pet():
        ch = characters.current()
        pet_lbl.set_text(f"{ch['emoji']} {ch['name']} the {ch['label'].lower()}")
    refresh_pet()
    pet_btn.connect("clicked", lambda *_: __import__("wibblet.pet.pick_ui", fromlist=["x"]).open_picker(pet, refresh_pet))
    pet_box.pack_start(pet_lbl, True, True, 0)
    pet_box.pack_start(pet_btn, False, False, 0)
    if not first_run:
        y = _row(grid, y, "Your pet", pet_box, "A blob, cat, bunny, frog or sprout, with any name you like.")

    from wibblet import phone
    phone_box = Gtk.Box(spacing=10)
    phone_lbl = Gtk.Label(xalign=0, wrap=True)
    phone_lbl.set_max_width_chars(34)
    phone_btn = Gtk.Button()

    def refresh_phone():
        on = phone.config()["on"]
        phone_lbl.set_text("✅ On (when you're away)" if on and phone.config()["away_only"] else
                           "✅ On" if on else "Off. Reminders on your phone when you step away.")
        phone_btn.set_label("Change…" if on else "Set up…")
    refresh_phone()
    phone_btn.connect("clicked", lambda *_: __import__("wibblet.pet.phone_ui", fromlist=["x"])
                      .open_phone(pet, refresh_phone))
    phone_box.pack_start(phone_lbl, True, True, 0)
    phone_box.pack_start(phone_btn, False, False, 0)
    y = _row(grid, y, "Phone", phone_box, "Optional, through the free ntfy app.")

    status = Gtk.Label(xalign=0, wrap=True)
    status.set_max_width_chars(56)
    outer.add(status)
    buttons = Gtk.Box(spacing=10, halign=Gtk.Align.END)
    later = Gtk.Button(label="Skip for now" if first_run else "Close")
    save = Gtk.Button(label="Let's go! ✨" if first_run else "Save")
    save.get_style_context().add_class("suggested-action")
    buttons.add(later)
    buttons.add(save)
    outer.add(buttons)

    def finish(*_):
        core.set_setting("setup_done", True)
        win.destroy()

    later.connect("clicked", finish)

    def on_save(*_):
        save.set_sensitive(False)
        status.set_markup("<i>Saving…</i>")
        want = {"user_name": name.get_text().strip()[:40] or None,
                "about_me": about.get_text().strip()[:200] or None,
                "flavour": None if flav.get_active_id() == "none" else flav.get_active_id(),
                "sounds": sounds.get_active()}
        city = place.get_text().strip()
        dark = look.get_active_id() == "dark"
        if pet_name is not None:
            from wibblet import characters
            try:
                characters.choose(kind=picked["kind"],
                                  name=pet_name.get_text().strip() or characters.CHARACTERS[picked["kind"]]["name"])
            except ValueError as e:
                save.set_sensitive(True)
                status.set_markup(f"<span foreground='#e0405a'>{GLib.markup_escape_text(str(e))}</span>")
                return
            pet._char_at = 0

        def work():
            err = None
            old = (core.settings().get("place") or {}).get("name", "")
            if city and city != old:
                try:
                    hit = core.geocode(city)
                    if hit:
                        core.set_setting("place", {"name": hit["name"], "lat": hit["lat"], "lon": hit["lon"]})
                    else:
                        err = f"I couldn't find “{city}”. Try a bigger city nearby."
                except Exception:
                    err = "I couldn't look up your city (offline?). Everything else is saved."
            elif not city:
                core.set_setting("place", None)
            for k, v in want.items():
                core.set_setting(k, v)
            if dark != bool(core.settings().get("dark", True)):
                core.apply_dark(dark)
            GLib.idle_add(lambda: done(err) and False)
        threading.Thread(target=work, daemon=True).start()

    def done(err):
        if err:
            save.set_sensitive(True)
            status.set_markup(f"<span foreground='#e0405a'>{GLib.markup_escape_text(err)}</span>")
            return
        core.set_setting("setup_done", True)
        win.destroy()
        who = core.settings().get("user_name")
        pet.confetti()
        pet.do_trick("jump")
        from wibblet import characters
        pet.say(f"All set{', ' + who if who else ''}! I'm {characters.name()} 💙" + ("" if brain.connected() else
                " Right-click me any time to connect a brain."), 7)

    save.connect("clicked", on_save)
    win.show_all()
    win.present()
    return win
