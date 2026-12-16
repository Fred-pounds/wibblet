#!/usr/bin/env python3
"""Star Catcher, the 60-second terminal game.

The code lives in wibblet/arcade.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.arcade import main  # noqa: E402

if __name__ == "__main__":
    main()
