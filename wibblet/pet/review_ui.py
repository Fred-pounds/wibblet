"""The 'My week' window: Ricky's weekly review."""
import wibblet.pet  # noqa: F401  (GTK setup)
import html
from gi.repository import Gtk

from wibblet import core
from wibblet import review


def _label(markup, size=None):
    lbl = Gtk.Label(xalign=0, wrap=True, selectable=True)
    lbl.set_max_width_chars(62)
    lbl.set_markup(markup)
    return lbl


def open_review(pet, r=None):
    r = r or review.latest()
    if not r:
        pet.say("Your first week in review comes on Sunday evening! 📜", 5)
        return
    f = r["facts"]
    d = Gtk.Dialog(title="My week 📜", modal=False)
    if r.get("todo"):
        d.add_button("➕ Add to my to-dos", 1)
    d.add_button("Thanks, Ricky!", Gtk.ResponseType.OK)
    d.get_widget_for_response(Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
    d.set_default_size(540, -1)
    box = d.get_content_area()
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(18)
    box.set_spacing(10)
    e = html.escape
    box.add(_label(f"<big><b>📜 {e(r['title'])}</b></big>\n<small>{e(f['from'])} → {e(f['to'])}</small>"))
    box.add(_label(e(r["story"])))
    if r["went_well"]:
        box.add(_label("<b>🌟 Went well</b>\n" + "\n".join(f"•  {e(x)}" for x in r["went_well"])))
    if r["slipped"]:
        box.add(_label("<b>🌧️ Slipped</b>\n" + "\n".join(f"•  {e(x)}" for x in r["slipped"])))
    if r["suggestion"]:
        box.add(_label(f"<b>💡 Next week</b>\n{e(r['suggestion'])}"))
    stats = review.stats_line(f)
    box.add(_label(f"<small>{e(stats)}</small>"))
    d.show_all()

    def resp(dlg, rid):
        if rid == 1:
            core.add_todo(r["todo"], "monday", "ricky")
            pet.say("Added for Monday! ✅", 4)
        dlg.destroy()
    d.connect("response", resp)
