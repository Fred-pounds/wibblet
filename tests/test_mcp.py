"""Ricky's MCP server speaks JSON-RPC over stdio: run it for real as a subprocess."""
import json
import os
import subprocess
import sys

from tests import ROOT
from tests.base import WibbletTest
from wibblet import core


class TestMcpServer(WibbletTest):
    def rpc(self, *msgs):
        inp = "".join(json.dumps(m) + "\n" for m in msgs)
        out = subprocess.run([sys.executable, os.path.join(ROOT, "bin", "mcp_server.py")], input=inp,
                             capture_output=True, text=True, timeout=30, env=os.environ.copy()).stdout
        return [json.loads(line) for line in out.splitlines() if line.strip()]

    def test_handshake_and_tools(self):
        init, tools = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                               {"jsonrpc": "2.0", "method": "notifications/initialized"},
                               {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(init["result"]["serverInfo"]["name"], "wibblet")
        names = {t["name"] for t in tools["result"]["tools"]}
        self.assertTrue({"get_my_day", "add_todos", "complete_todo", "notify_me"} <= names)

    def call(self, mid, name, args):
        return {"jsonrpc": "2.0", "id": mid, "method": "tools/call", "params": {"name": name, "arguments": args}}

    def test_add_then_complete(self):
        add, done, missing = self.rpc(
            self.call(1, "add_todos", {"items": [{"text": "read chapter 3", "due": "tomorrow"}]}),
            self.call(2, "complete_todo", {"id": 1}),
            self.call(3, "complete_todo", {"id": 99}))
        self.assertIn("read chapter 3", add["result"]["content"][0]["text"])
        self.assertIn("Marked #1 done", done["result"]["content"][0]["text"])
        self.assertIn("No open to-do #99", missing["result"]["content"][0]["text"])
        self.assertEqual(core.todos(), [])

    def test_bad_input_is_an_error_not_a_crash(self):
        bad, unknown = self.rpc(self.call(1, "add_todos", {"items": []}),
                                {"jsonrpc": "2.0", "id": 2, "method": "nope"})
        self.assertTrue(bad["result"]["isError"])
        self.assertEqual(unknown["error"]["code"], -32601)
