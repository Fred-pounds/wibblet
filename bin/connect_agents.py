#!/usr/bin/env python3
"""Connect your wibblet to your AI agents, or undo it:  connect_agents.py [NAMES] [--undo | --status | --refresh]

The code lives in wibblet/agents/connect.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.agents.connect import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
