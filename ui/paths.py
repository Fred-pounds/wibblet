"""Files and ports the widgets share."""
import ui  # noqa: F401  (GTK setup)
import os

import core


LAYOUT_FILE = os.path.join(core.HOME, "widgets.json")


NOTE_FILE = os.path.join(core.HOME, "note.txt")


PORT = 7777


# ---------------------------------------------------------------- one small window per widget
M = 46  # room around the card for its tilt, tape, pin, shadow and doodles
