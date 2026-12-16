"""Files and ports the widgets share."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import os

from wibblet import core


LAYOUT_FILE = os.path.join(core.HOME, "widgets.json")


NOTE_FILE = os.path.join(core.HOME, "note.txt")


PORT = int(os.environ.get("WIBBLET_PORT", "7777"))  # change for a second Ricky (demos, development)


# ---------------------------------------------------------------- one small window per widget
M = 46  # room around the card for its tilt, tape, pin, shadow and doodles
