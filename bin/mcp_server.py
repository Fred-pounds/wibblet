#!/usr/bin/env python3
"""Your wibblet's MCP server over stdio: to-dos, your day, study plans and reminders for AI agents.

The code lives in wibblet/agents/mcp_server.py; this file only starts it."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # the app folder, not bin/

from wibblet.agents.mcp_server import main  # noqa: E402

if __name__ == "__main__":
    main()
