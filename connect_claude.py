#!/usr/bin/env python3
"""Connect Ricky to Claude (or undo it). Kept for older docs: same as `connect_agents.py claude`.

  connect_claude.py          Claude Code hooks + Ricky's MCP connector (Claude Code and desktop app)
  connect_claude.py --undo   remove all of it again
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import connect_agents  # noqa: E402

if __name__ == "__main__":
    sys.exit(connect_agents.main(["claude"] + (["--undo"] if "--undo" in sys.argv else [])))
