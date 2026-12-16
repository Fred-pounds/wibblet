"""The agent board: hooks from Claude, Codex, Gemini and Cursor, and connecting/undoing them safely."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from tests.base import WibbletTest
from wibblet import agents
from wibblet.agents import connect as connect_agents
from wibblet.agents import hook as agent_hook


class TestHook(WibbletTest):
    def setUp(self):
        super().setUp()
        self.sent = []
        p = mock.patch.object(agent_hook, "post", self.sent.append)
        p.start()
        self.addCleanup(p.stop)

    def test_claude_prompt_then_long_stop_makes_ricky_dance(self):
        agent_hook.handle("claude", {"hook_event_name": "UserPromptSubmit", "session_id": "s1",
                                     "prompt": "fix   the login\nbug please", "cwd": "/home/x/raven"})
        [s] = agents.sessions()
        self.assertEqual((s["state"], s["what"], s["project"], s["label"]), ("working", "fix the login bug please",
                                                                             "raven", "Claude"))
        with mock.patch("time.time", return_value=s["start"] + 120):
            out = agent_hook.handle("claude", {"hook_event_name": "Stop", "session_id": "s1"})
        self.assertEqual((out["kind"], out["secs"], out["label"]), ("done", 120, "Claude"))
        self.assertEqual(self.sent, [out])

    def test_quick_jobs_and_loops_stay_quiet(self):
        agent_hook.handle("codex", {"hook_event_name": "UserPromptSubmit", "session_id": "a", "prompt": "hi"})
        self.assertIsNone(agent_hook.handle("codex", {"hook_event_name": "Stop", "session_id": "a"}))
        self.assertIsNone(agent_hook.handle("claude", {"hook_event_name": "Stop", "stop_hook_active": True}))
        self.assertIsNone(agent_hook.handle("claude", {"hook_event_name": "Notification",
                                                       "message": "Claude is waiting for your input"}))
        self.assertEqual(self.sent, [])
        self.assertEqual(agents.sessions()[0]["state"], "done")

    def test_permission_request_needs_you(self):
        out = agent_hook.handle("gemini", {"hook_event_name": "Notification", "session_id": "g",
                                           "notification_type": "ToolPermission", "message": "Allow run_shell?"})
        self.assertEqual((out["state"], out["note"], out["label"]), ("needs_you", "Allow run_shell?", "Gemini"))

    def test_gemini_and_cursor_shapes(self):
        agent_hook.handle("gemini", {"hook_event_name": "BeforeAgent", "session_id": "g", "prompt": "plan",
                                     "cwd": "/p/farm"})
        agent_hook.handle("cursor", {"hook_event_name": "beforeSubmitPrompt", "conversation_id": "c",
                                     "prompt": "x", "workspace_roots": ["/w/site"]})
        got = {s["agent"]: s for s in agents.sessions()}
        self.assertEqual((got["gemini"]["project"], got["cursor"]["project"]), ("farm", "site"))
        self.assertEqual(agent_hook.reply("gemini", {"hook_event_name": "AfterAgent"}), "{}")
        self.assertEqual(json.loads(agent_hook.reply("cursor", {"hook_event_name": "beforeSubmitPrompt"})),
                         {"continue": True})
        self.assertEqual(agent_hook.reply("claude", {"hook_event_name": "Stop"}), "")

    def test_run_never_fails_on_bad_input(self):
        for stdin in ("not json", "[1, 2]", ""):
            with mock.patch.object(sys, "stdin", io.StringIO(stdin)), \
                    mock.patch.object(sys, "stdout", io.StringIO()) as out, self.assertRaises(SystemExit) as e:
                agent_hook.run("gemini")
            self.assertEqual(e.exception.code, 0)
            self.assertEqual(out.getvalue().strip(), "{}")


class TestBoard(WibbletTest):
    def test_order_forget_and_clear(self):
        import time
        t = time.time() - 4000
        agents.record("claude", "start", "1", "old job", now=t)
        agents.record("claude", "done", "1", now=t + 100)
        agents.record("codex", "start", "2", "working job", now=t + 3000)
        agents.record("gemini", "needs_you", "3", "allow?", now=t + 3100)
        now = t + 3200
        self.assertEqual([s["agent"] for s in agents.sessions(now=now)], ["gemini", "codex", "claude"])
        self.assertEqual(agents.summary(now=now), "1 needs you · 1 working · 1 done")
        self.assertNotIn("claude", [s["agent"] for s in agents.sessions(now=t + 100 + agents.FORGET_DONE + 1)])
        self.assertEqual(agents.sessions(now=t + 3100 + agents.STALE + 1), [])  # closed without a goodbye
        agents.clear_done()
        self.assertEqual(agents.summary(now=now), "1 needs you · 1 working")
        self.assertEqual(agents.ago(3725), "1h02")


class TestConnect(unittest.TestCase):
    """Runs against a fake home with existing settings that must survive connect + undo."""

    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="wibblet-agents-")
        self.addCleanup(shutil.rmtree, self.home, True)
        empty = os.path.join(self.home, "bin")
        os.makedirs(empty)
        p = mock.patch.dict(os.environ, {"HOME": self.home, "PATH": empty})  # no real agent CLIs run
        p.start()
        self.addCleanup(p.stop)
        self.codex_hooks = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "other-tool hook"}]}]}}
        self.gemini = {"security": {"auth": {"selectedType": "oauth-personal"}}}
        self.write(".codex/hooks.json", self.codex_hooks)
        self.write(".gemini/settings.json", self.gemini)

    def write(self, rel, data):
        path = os.path.join(self.home, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f)

    def read(self, rel):
        with open(os.path.join(self.home, rel)) as f:
            return json.load(f)

    def test_connect_finds_agents_keeps_other_hooks_and_undoes(self):
        with mock.patch("sys.stdout", io.StringIO()):
            connect_agents.main([])
        st = connect_agents.status()
        self.assertTrue(st["codex"]["hooks"] and st["gemini"]["hooks"] and st["gemini"]["mcp"])
        self.assertFalse(st["claude"]["hooks"] or st["cursor"]["mcp"])  # not installed: left alone
        codex = self.read(".codex/hooks.json")["hooks"]
        self.assertEqual(codex["Stop"][0]["hooks"][0]["command"], "other-tool hook")
        self.assertTrue(codex["Stop"][1]["hooks"][0]["command"].endswith("/bin/agent_hook.py codex Stop"))
        gem = self.read(".gemini/settings.json")
        self.assertEqual(gem["security"], self.gemini["security"])
        self.assertEqual(gem["hooks"]["AfterAgent"][0]["hooks"][0]["timeout"], 5000)
        self.assertTrue(gem["mcpServers"]["wibblet"]["args"][-1].endswith("/bin/mcp_server.py"))
        with mock.patch("sys.stdout", io.StringIO()):  # twice is the same as once
            connect_agents.main(["codex"])
        self.assertEqual(len(self.read(".codex/hooks.json")["hooks"]["Stop"]), 2)
        with mock.patch("sys.stdout", io.StringIO()):
            connect_agents.main(["--undo"])
        self.assertEqual(self.read(".codex/hooks.json"), self.codex_hooks)
        self.assertEqual(self.read(".gemini/settings.json"), self.gemini)
        self.assertTrue(os.path.exists(os.path.join(self.home, ".gemini/settings.json.before-wibblet")))
        self.assertFalse(os.path.exists(os.path.join(self.home, ".claude/settings.json")))

    def test_old_funbox_entries_are_replaced(self):
        """Hooks and the "ricky" MCP entry from when the project was called Funbox."""
        old = "python3 /home/someone/.funbox/app/agent_hook.py gemini AfterAgent"
        self.write(".gemini/settings.json", dict(self.gemini, hooks={"AfterAgent": [{"hooks": [
            {"type": "command", "command": old, "name": "ricky"}]}]},
            mcpServers={"ricky": {"command": "python3", "args": ["/home/someone/.funbox/app/ricky_mcp.py"]},
                        "other": {"command": "x"}}))
        with mock.patch("sys.stdout", io.StringIO()):
            connect_agents.main(["gemini"])
        gem = self.read(".gemini/settings.json")
        cmds = [h["command"] for g in gem["hooks"]["AfterAgent"] for h in g["hooks"]]
        self.assertEqual(len(cmds), 1)
        self.assertIn("/.wibblet/app/bin/agent_hook.py", cmds[0])
        self.assertEqual(sorted(gem["mcpServers"]), ["other", "wibblet"])

    def test_refresh_moves_hooks_from_the_old_layout(self):
        """Before 1.1 the programs sat loose in ~/.wibblet/app; an update points connected agents at bin/."""
        old = "python3 /home/someone/.wibblet/app/agent_hook.py gemini AfterAgent"
        self.write(".gemini/settings.json", dict(self.gemini, hooks={"AfterAgent": [{"hooks": [
            {"type": "command", "command": old}]}]},
            mcpServers={"wibblet": {"command": "python3", "args": ["/home/someone/.wibblet/app/ricky_mcp.py"]}}))
        with mock.patch("sys.stdout", io.StringIO()):
            connect_agents.main(["--refresh"])
        gem = self.read(".gemini/settings.json")
        cmds = [h["command"] for g in gem["hooks"]["AfterAgent"] for h in g["hooks"]]
        self.assertEqual(len(cmds), 1)
        self.assertIn("/.wibblet/app/bin/agent_hook.py gemini AfterAgent", cmds[0])
        self.assertTrue(gem["mcpServers"]["wibblet"]["args"][-1].endswith("/bin/mcp_server.py"))
        self.assertEqual(self.read(".codex/hooks.json"), self.codex_hooks)  # never connected: left alone

    def test_unknown_agent(self):
        with mock.patch("sys.stdout", io.StringIO()) as out:
            self.assertEqual(connect_agents.main(["skynet"]), 1)
        self.assertIn("Unknown agent", out.getvalue())
