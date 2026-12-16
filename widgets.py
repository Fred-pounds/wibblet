#!/usr/bin/env python3
"""Wibblet desktop widgets: a cartoon layer that sits on the wallpaper, under your windows.
Clock, quick launch, quests, laptop health, now playing, sticky note, and butterflies.
Drag a widget by its title bar. Right-click any widget for options.

The code lives in wibblet/widgets/; this file just starts it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from wibblet.widgets.manager import main  # noqa: E402

if __name__ == "__main__":
    main()
