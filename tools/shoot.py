#!/usr/bin/env python3
"""Render Ricky or the desktop widgets into PNG layers, for README pictures.

    shoot.py widgets OUT_DIR [seconds]   run the widgets, then save every window as OUT_DIR/w-N.png
    shoot.py pet OUT_DIR [seconds]       same for Ricky (OUT_DIR/p-N.png); repeat for animation frames
    shoot.py compose OUT_DIR WALLPAPER OUT.png [scale]   lay the layers over a wallpaper

Every window is drawn by GTK itself (Gtk.Widget.draw), so see-through corners stay see-through
even without a compositor. Run it against a demo profile (tools/demo_profile.py), in a nested X
server, never against your real ~/.wibblet.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def dump(prefix, out, frames=1, gap_ms=120):
    import cairo
    from gi.repository import GLib, Gtk
    os.makedirs(out, exist_ok=True)
    meta = []
    state = {"n": 0}

    def grab():
        if state["n"] == 0 and os.environ.get("SAY"):  # make Ricky do something for the camera
            pet = next((w for w in Gtk.Window.list_toplevels() if hasattr(w, "do_trick")), None)
            if pet and not state.get("said"):
                state["said"] = True
                pet.say(os.environ["SAY"], 12)
                pet.do_trick(os.environ.get("TRICK", "dance"))
                return True
        for i, w in enumerate(Gtk.Window.list_toplevels()):
            if not w.get_visible() or not w.get_window() or w.get_window_type() == Gtk.WindowType.POPUP and \
                    w.get_size()[0] < 2:
                continue
            ww, hh = w.get_allocated_width(), w.get_allocated_height()
            if ww < 4 or hh < 4:
                continue
            x, y = w.get_window().get_origin()[1:]
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, ww, hh)
            w.draw(cairo.Context(surf))
            name = f"{prefix}-{state['n']}-{i}.png"
            surf.write_to_png(os.path.join(out, name))
            meta.append({"file": name, "x": x, "y": y, "frame": state["n"], "title": w.get_title() or ""})
        state["n"] += 1
        if state["n"] < frames:
            return True
        with open(os.path.join(out, f"{prefix}.json"), "w") as f:
            json.dump(meta, f, indent=1)
        Gtk.main_quit()
        return False
    return grab


def compose(out, wallpaper, dest, scale=1.0, frame=0, only=None):
    import cairo
    bg = cairo.ImageSurface.create_from_png(wallpaper)
    W, H = bg.get_width(), bg.get_height()
    final = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(W * scale), int(H * scale))
    cr = cairo.Context(final)
    cr.scale(scale, scale)
    cr.set_source_surface(bg, 0, 0)
    cr.paint()
    for prefix in ("w", "p"):
        if only and prefix not in only:
            continue
        try:
            with open(os.path.join(out, f"{prefix}.json")) as f:
                meta = json.load(f)
        except OSError:
            continue
        pick = frame if prefix == "p" else 0
        for m in meta:
            if m["frame"] != pick or (prefix == "w" and not m["title"]):  # skip pop-up story cards
                continue
            s = cairo.ImageSurface.create_from_png(os.path.join(out, m["file"]))
            cr.set_source_surface(s, m["x"], m["y"])
            cr.paint()
    final.write_to_png(dest)


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "compose":
        frames = int(os.environ.get("FRAMES", "1"))
        for f in range(frames):
            dest = sys.argv[4] if frames == 1 else sys.argv[4].replace(".png", f"-{f:03d}.png")
            compose(sys.argv[2], sys.argv[3], dest, float(sys.argv[5]) if len(sys.argv) > 5 else 1.0, f)
        sys.exit(0)
    out = sys.argv[2]
    wait = float(sys.argv[3]) if len(sys.argv) > 3 else 8
    frames = int(os.environ.get("FRAMES", "1"))
    from gi.repository import GLib
    if what == "widgets":
        import wibblet.widgets  # noqa: F401
        from wibblet.widgets import manager
        GLib.timeout_add(int(wait * 1000), lambda: GLib.timeout_add(120, dump("w", out, frames)) and False)
        manager.main()
    else:
        import wibblet.pet  # noqa: F401
        from wibblet.pet import pet
        GLib.timeout_add(int(wait * 1000), lambda: GLib.timeout_add(int(os.environ.get("GAP", "120")),
                                                                    dump("p", out, frames)) and False)
        pet.main()
