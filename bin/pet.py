#!/usr/bin/env python3
"""Your wibblet, the desktop pet. Also serves the start page and Fun Zone on 127.0.0.1:7777.

The code lives in wibblet/pet/pet.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.pet.pet import main  # noqa: E402

if __name__ == "__main__":
    main()
