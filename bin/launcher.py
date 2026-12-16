#!/usr/bin/env python3
"""wibblet: set your wibblet up, keep it up to date, or start it (what the .deb and pipx run).

The code lives in wibblet/launcher.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.launcher import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
