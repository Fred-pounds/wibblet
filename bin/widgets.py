#!/usr/bin/env python3
"""The desktop widgets: a cartoon layer on the wallpaper, under your windows.

The code lives in wibblet/widgets/manager.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.widgets.manager import main  # noqa: E402

if __name__ == "__main__":
    main()
