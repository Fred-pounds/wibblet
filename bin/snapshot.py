#!/usr/bin/env python3
"""Remember your desktop look before Wibblet changes it, and put it back:  snapshot.py save | restore | show

The code lives in wibblet/snapshot.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.snapshot import main  # noqa: E402

if __name__ == "__main__":
    main(sys.argv[1:])
