"""wibblet: set up your wibblet, keep it up to date, or start it.

    wibblet                     first time: set your wibblet up (asks how much fun you want)
                               afterwards: update it if this package is newer, then start it
    wibblet setup [--pet|--widgets|--full]    install again or change how much
    wibblet uninstall [--purge] put your desktop back exactly as it was (--purge: also your pet's data)
    wibblet version

This is what the .deb (/usr/bin/wibblet) and the pipx package run, through bin/launcher.py. Everything it needs goes in
your own home folder (~/.wibblet), so each person on the computer gets their own wibblet.
"""
import os
import shutil
import subprocess
import sys

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the bundled app: bin/, wibblet/, scripts/
WIBBLET = os.path.expanduser("~/.wibblet")
APP = os.path.join(WIBBLET, "app")
MODES = (("pet", "Just the pet", "The pet, chat, to-dos, quests and the fun command. Your desktop stays as it is."),
         ("widgets", "Pet + widgets", "Adds desktop cards, the fun terminal prompt and games in the app grid."),
         ("full", "Full fun desktop", "Adds the Wibblet Land wallpaper, cartoon cursor and folders, bubbly dock, "
                                      "VS Code buddy and Chrome new tab. All undone by the uninstaller."))


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def version_tuple(v):
    out = []
    for part in v.split("."):
        digits = "".join(c for c in part if c.isdigit())
        out.append(int(digits or 0))
    return tuple(out)


def bundled():
    return _read(os.path.join(SRC, "wibblet", "VERSION")) or "0"


def installed():
    if os.path.isfile(os.path.join(APP, "bin", "pet.py")):
        return _read(os.path.join(APP, "wibblet", "VERSION"))
    if os.path.isfile(os.path.join(APP, "pet.py")):  # installed before 1.1 moved the files into folders
        return _read(os.path.join(APP, "VERSION"))
    return ""


def uninstaller():
    for script in (os.path.join(APP, "scripts", "uninstall.sh"), os.path.join(APP, "uninstall.sh")):
        if os.path.exists(script):
            return script
    return None


def saved_mode():
    return _read(os.path.join(WIBBLET, "install-mode")) or None


def choose_mode_gui(default="widgets"):
    """A small window with the three choices. Returns a mode, or None if closed."""
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        return default
    d = Gtk.Dialog(title="Welcome to Wibblet 🫧")
    d.add_buttons("Not now", Gtk.ResponseType.CANCEL, "Let's go", Gtk.ResponseType.OK)
    d.get_widget_for_response(Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
    box = d.get_content_area()
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(18)
    box.set_spacing(10)
    title = Gtk.Label(xalign=0)
    title.set_markup("<big><b>How much Wibblet do you want?</b></big>")
    box.add(title)
    group, picks = None, {}
    for mode, name, desc in MODES:
        rb = Gtk.RadioButton.new_with_label_from_widget(group, "")
        rb.get_child().set_markup(f"<b>{name}</b>\n<small>{desc}</small>")
        rb.get_child().set_line_wrap(True)
        rb.get_child().set_max_width_chars(56)
        group = group or rb
        rb.set_active(mode == default)
        picks[mode] = rb
        box.add(rb)
    note = Gtk.Label(xalign=0, wrap=True)
    note.set_max_width_chars(60)
    note.set_markup("<small>Change your mind any time: right-click your pet → ⚙️ Settings, or "
                    "<tt>wibblet setup</tt>. Everything stays on your computer.</small>")
    box.add(note)
    d.show_all()
    r = d.run()
    mode = next((m for m, rb in picks.items() if rb.get_active()), default)
    d.destroy()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return mode if r == Gtk.ResponseType.OK else None


def run_install(mode=None):
    args = ["bash", os.path.join(SRC, "scripts", "install.sh")] + ([f"--{mode}"] if mode else [])
    return subprocess.call(args, env=dict(os.environ, WIBBLET_VIA_LAUNCHER="1"))


def start():
    pet = shutil.which("fun-pet") or os.path.expanduser("~/.local/bin/fun-pet")
    if os.path.exists(pet):
        subprocess.Popen([pet], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    print("Your wibblet isn't set up yet: wibblet setup")
    return 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else ""
    if cmd in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if cmd in ("version", "--version"):
        print(f"wibblet {bundled()}" + (f" (installed for you: {installed()})" if installed() else ""))
        return 0
    if cmd == "uninstall":
        script = uninstaller()
        if not script:
            print("Wibblet isn't installed for you, so there's nothing to undo.")
            return 0
        return subprocess.call(["bash", script] + [a for a in argv[1:] if a == "--purge"])
    if cmd == "setup":
        mode = next((a[2:] for a in argv[1:] if a in ("--pet", "--widgets", "--full")), None)
        if not mode and not sys.stdin.isatty():
            mode = choose_mode_gui(saved_mode() or "widgets")
            if not mode:
                return 0
        return run_install(mode)
    if cmd:
        print(f"Unknown command: {cmd}\n{__doc__}")
        return 1
    have = installed()
    if not have:
        mode = None if sys.stdin.isatty() else choose_mode_gui("widgets")  # install.sh asks in a terminal
        if not sys.stdin.isatty() and not mode:
            return 0
        return run_install(mode)
    if version_tuple(bundled()) > version_tuple(have):
        print(f"🫧 Updating Wibblet {have} → {bundled()}")
        return run_install(saved_mode() or "widgets")  # install.sh restarts him
    return start()

