"""Connect your wibblet to your AI agents (or undo it). Run it as bin/connect_agents.py or `fun agents`.

  connect_agents.py                    every agent found on this computer
  connect_agents.py claude codex       just these
  connect_agents.py --undo [NAMES]     take your wibblet out again
  connect_agents.py --status           what's connected
  connect_agents.py --refresh          reconnect the agents already connected (after an update moves files)

For each agent this adds two things:
  hooks    so Ricky knows when it starts, finishes or needs you (the agent board)
  MCP      Ricky's tools, so the agent can read your day and add to-dos

  agent     hooks                          MCP
  claude    ~/.claude/settings.json        `claude mcp add --scope user` + Claude desktop app
  codex     ~/.codex/hooks.json            `codex mcp add`
  gemini    ~/.gemini/settings.json        ~/.gemini/settings.json
  cursor    (not yet)                      ~/.cursor/mcp.json

Each settings file is backed up once (*.before-ricky) before the first change, and only Ricky's
own entries are ever added or removed.
"""
import json
import os
import re
import shutil
import subprocess

APP = os.environ.get("WIBBLET_APP") or os.path.expanduser("~/.wibblet/app")
HOOK = f"python3 {APP}/bin/agent_hook.py"
MCP = ["python3", f"{APP}/bin/mcp_server.py"]
NAME = "wibblet"           # what agents call the tools (mcp__wibblet__add_todos ...)
OLD_NAMES = ("ricky",)     # from when the project was called Funbox: removed on sight
# every hook command Wibblet has ever written, so old ones are replaced, never doubled
OURS = re.compile(r"python3 \S*/\.(?:wibblet|funbox)/app/(?:bin/)?(?:agent|claude)_hook\.py")
H = os.path.expanduser


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and not any(os.path.exists(path + b) for b in (".before-wibblet", ".before-ricky")):
        shutil.copy2(path, path + ".before-wibblet")
    tmp = path + ".wibblet-tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def ours(group):
    return any(str(h.get("command", "")).startswith(HOOK) or OURS.match(str(h.get("command", "")))
               for h in group.get("hooks", []))


def set_hooks(path, agent, events, undo, entry):
    """Claude-style hooks: {"hooks": {Event: [{"hooks": [{"type": "command", ...}]}]}}."""
    s = load(path)
    hk = s.setdefault("hooks", {})
    for ev in events:
        groups = [g for g in hk.get(ev, []) if not ours(g)]
        if not undo:
            groups.append({"hooks": [dict(entry, type="command", command=f"{HOOK} {agent} {ev}")]})
        if groups:
            hk[ev] = groups
        else:
            hk.pop(ev, None)
    if not hk:
        s.pop("hooks")
    if s or os.path.exists(path):
        save(path, s)
    return f"hooks ({', '.join(events)})"


def has_hooks(path):
    return any(ours(g) for groups in load(path).get("hooks", {}).values() for g in groups)


def set_mcp_json(path, undo):
    if undo and not os.path.exists(path):
        return
    d = load(path)
    servers = d.setdefault("mcpServers", {})
    for n in (NAME, *OLD_NAMES):
        servers.pop(n, None)
    if not undo:
        servers[NAME] = {"command": MCP[0], "args": MCP[1:]}
    if not servers:
        d.pop("mcpServers")
    save(path, d)


def run_cli(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(args, 1, "", str(e))


# ---------------------------------------------------------------- each agent
def claude(undo):
    done = [set_hooks(H("~/.claude/settings.json"), "claude", ("UserPromptSubmit", "Stop", "Notification"),
                      undo, {"timeout": 5})]
    cli = shutil.which("claude") or H("~/.local/bin/claude")
    if os.path.exists(cli):
        for n in (NAME, *OLD_NAMES):
            run_cli([cli, "mcp", "remove", "--scope", "user", n])
        if undo or run_cli([cli, "mcp", "add", "--scope", "user", NAME, "--", *MCP]).returncode == 0:
            done.append("MCP (Claude Code)")
    desktop = H("~/.config/Claude/claude_desktop_config.json")
    if os.path.exists(desktop):
        set_mcp_json(desktop, undo)
        done.append("MCP (Claude desktop app: restart it)")
    return done


def codex(undo):
    done = [set_hooks(H("~/.codex/hooks.json"), "codex", ("UserPromptSubmit", "Stop"), undo, {"timeout": 5})]
    cli = shutil.which("codex")
    if cli:
        for n in (NAME, *OLD_NAMES):
            run_cli([cli, "mcp", "remove", n])
        if undo or run_cli([cli, "mcp", "add", NAME, "--", *MCP]).returncode == 0:
            done.append("MCP")
    if not undo:
        done.append("Codex asks you to trust new hooks the first time: say yes")
    return done


def gemini(undo):
    path = H("~/.gemini/settings.json")
    # Gemini wants JSON on stdout (agent_hook prints {}) and timeouts in milliseconds
    done = [set_hooks(path, "gemini", ("BeforeAgent", "AfterAgent", "Notification"), undo,
                      {"name": NAME, "timeout": 5000})]
    set_mcp_json(path, undo)
    return done + ["MCP"]


def cursor(undo):
    set_mcp_json(H("~/.cursor/mcp.json"), undo)
    return ["MCP (agent board hooks for Cursor are coming)"]


AGENTS = {
    "claude": (claude, lambda: bool(shutil.which("claude")) or os.path.isdir(H("~/.claude"))),
    "codex": (codex, lambda: bool(shutil.which("codex")) or os.path.isdir(H("~/.codex"))),
    "gemini": (gemini, lambda: bool(shutil.which("gemini")) or os.path.isfile(H("~/.gemini/settings.json"))),
    "cursor": (cursor, lambda: os.path.isdir(H("~/.cursor"))),
}


def status():
    """{agent: {"found": bool, "hooks": bool, "mcp": bool}} without running any agent."""
    codex_cfg = ""
    try:
        with open(H("~/.codex/config.toml")) as f:
            codex_cfg = f.read()
    except OSError:
        pass
    claude_mcp = NAME in load(H("~/.claude.json")).get("mcpServers", {}) or \
        NAME in load(H("~/.config/Claude/claude_desktop_config.json")).get("mcpServers", {})
    return {
        "claude": {"hooks": has_hooks(H("~/.claude/settings.json")), "mcp": claude_mcp},
        "codex": {"hooks": has_hooks(H("~/.codex/hooks.json")),
                  "mcp": bool(re.search(r"^\[mcp_servers\.\"?(?:wibblet|ricky)\"?\]", codex_cfg, re.M))},
        "gemini": {"hooks": has_hooks(H("~/.gemini/settings.json")),
                   "mcp": NAME in load(H("~/.gemini/settings.json")).get("mcpServers", {})},
        "cursor": {"hooks": False, "mcp": NAME in load(H("~/.cursor/mcp.json")).get("mcpServers", {})},
    }


def main(argv):
    undo = "--undo" in argv
    if "--status" in argv:
        st = status()
        for name, (_, found) in AGENTS.items():
            s = st[name]
            print(f"  {name:8} {'found' if found() else 'not found':10} hooks {'✔' if s['hooks'] else '·'}  "
                  f"MCP {'✔' if s['mcp'] else '·'}")
        return 0
    if "--refresh" in argv:
        st = status()
        names = [n for n in AGENTS if st[n]["hooks"] or st[n]["mcp"]]
        if not names:
            return 0
        argv = names
    names = [a for a in argv if not a.startswith("-")]
    bad = [n for n in names if n not in AGENTS]
    if bad:
        print(f"Unknown agent: {', '.join(bad)}. Choose from: {', '.join(AGENTS)}")
        return 1
    if not names and undo:
        names = list(AGENTS)
    if not names:
        names = [n for n, (_, found) in AGENTS.items() if found()]
        if not names:
            print("No AI agents found (looked for Claude Code, Codex, Gemini CLI and Cursor).")
            return 0
    for n in names:
        try:
            done = AGENTS[n][0](undo)
            print(f"  {'✖' if undo else '✔'} {n}: " + ("removed " if undo else "") + ", ".join(done))
        except (OSError, ValueError) as e:
            print(f"  ! {n}: skipped ({e})")
    if not undo:
        print("  Restart running agents so they pick it up. Undo any time: fun agents disconnect")
    return 0

