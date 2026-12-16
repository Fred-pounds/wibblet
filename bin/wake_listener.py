#!/usr/bin/env python3
"""The "Hey Ricky" wake-word listener (runs on the voice add-on's own Python).

The code lives in wibblet/wake_listener.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.wake_listener import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
