#!/usr/bin/env python3
"""Connect Ricky to Claude (or undo it).

  connect_claude.py          add Ricky's hooks to Claude Code, register Ricky's MCP connector
                             (Claude Code user scope + the Claude desktop app's chat)
  connect_claude.py --undo   remove all of it again

Backs up each settings file once (*.before-ricky) before the first change.
"""
import json
import os
import shutil
import subprocess
import sys

APP = os.path.expanduser("~/.funbox/app")
HOOK = f"python3 {APP}/claude_hook.py"
MCP = [sys.executable, f"{APP}/ricky_mcp.py"]
CC_SETTINGS = os.path.expanduser("~/.claude/settings.json")
DESKTOP = os.path.expanduser("~/.config/Claude/claude_desktop_config.json")
EVENTS = ("UserPromptSubmit", "Stop", "Notification")


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save(path, data):
    if os.path.exists(path) and not os.path.exists(path + ".before-ricky"):
        shutil.copy2(path, path + ".before-ricky")
    tmp = path + ".ricky-tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def ours(group):
    return any(h.get("command", "").startswith(HOOK) for h in group.get("hooks", []))


def hooks(undo):
    s = load(CC_SETTINGS)
    hk = s.setdefault("hooks", {})
    for ev in EVENTS:
        groups = [g for g in hk.get(ev, []) if not ours(g)]
        if not undo:
            groups.append({"hooks": [{"type": "command", "command": f"{HOOK} {ev}", "timeout": 5}]})
        if groups:
            hk[ev] = groups
        else:
            hk.pop(ev, None)
    if not hk:
        s.pop("hooks")
    save(CC_SETTINGS, s)
    print(("Removed" if undo else "Added") + " Ricky's Claude Code hooks (" + ", ".join(EVENTS) + ")")


def claude_code_mcp(undo):
    claude = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    if not os.path.exists(claude):
        print("Claude Code CLI not found; skipped its connector")
        return
    subprocess.run([claude, "mcp", "remove", "--scope", "user", "ricky"], capture_output=True)
    if not undo:
        r = subprocess.run([claude, "mcp", "add", "--scope", "user", "ricky", "--", *MCP], capture_output=True, text=True)
        print("Registered Ricky's connector with Claude Code" if r.returncode == 0 else f"Claude Code: {r.stderr.strip()}")
    else:
        print("Removed Ricky's connector from Claude Code")


def desktop_mcp(undo):
    if not os.path.exists(DESKTOP):
        print("Claude desktop config not found; skipped")
        return
    d = load(DESKTOP)
    servers = d.setdefault("mcpServers", {})
    servers.pop("ricky", None)
    if not undo:
        servers["ricky"] = {"command": MCP[0], "args": MCP[1:]}
    if not servers:
        d.pop("mcpServers")
    save(DESKTOP, d)
    print(("Removed Ricky from" if undo else "Added Ricky to") + " the Claude desktop app (restart it to load)")


if __name__ == "__main__":
    undo = "--undo" in sys.argv
    hooks(undo)
    claude_code_mcp(undo)
    desktop_mcp(undo)
