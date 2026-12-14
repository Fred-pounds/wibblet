#!/usr/bin/env python3
"""Claude Code hook -> Ricky (kept for existing setups; the work happens in agent_hook.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agent_hook  # noqa: E402

if __name__ == "__main__":
    agent_hook.run("claude", sys.argv[1] if len(sys.argv) > 1 else "")
