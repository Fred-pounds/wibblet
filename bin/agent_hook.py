#!/usr/bin/env python3
"""Hook for AI coding agents -> your wibblet:  agent_hook.py AGENT [EVENT]   (event JSON on stdin)

The code lives in wibblet/agents/hook.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.agents.hook import main  # noqa: E402

if __name__ == "__main__":
    main(sys.argv[1:])
