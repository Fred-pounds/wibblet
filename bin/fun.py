#!/usr/bin/env python3
"""The `fun` command: XP, quests, to-dos, your diary and more. `fun help` lists everything.

The code lives in wibblet/cli.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.cli import main  # noqa: E402

if __name__ == "__main__":
    main(sys.argv)
