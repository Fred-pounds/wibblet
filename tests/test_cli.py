"""The `fun` command line: every command is wired up, and the everyday ones work end to end."""
import contextlib
import io
from unittest import mock

from tests.base import WibbletTest

from wibblet import core
from wibblet import cli as fun


class TestCli(WibbletTest):
    def run_fun(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch("builtins.input", return_value="n"):
            fun.main(["fun", *args])
        return out.getvalue()

    def test_every_command_is_callable(self):
        for name, run in fun.COMMANDS.items():
            self.assertTrue(callable(run), name)

    def test_unknown_command_shows_help(self):
        self.assertIn("the Wibblet command line", self.run_fun("no-such-command"))

    def test_no_command_shows_status(self):
        self.assertIn("Today's quests", self.run_fun())

    def test_todo_add_list_done(self):
        out = self.run_fun("todo", "add", "read", "chapter", "4", "--due", "tomorrow")
        self.assertIn("Added #1: read chapter 4", out)
        self.assertIn("tomorrow", self.run_fun("todo"))
        self.assertIn("✅ read chapter 4", self.run_fun("todo", "done", "1"))
        self.assertIn("Nothing on your list", self.run_fun("todo"))
        self.assertIn("No to-do with that number", self.run_fun("todo", "rm", "7"))

    def test_settings_commands(self):
        self.run_fun("flavour", "ghana")
        self.assertEqual(core.settings().get("flavour"), "ghana")
        self.assertIn("Flavour is ghana", self.run_fun("flavour", "bogus"))
        self.run_fun("about", "a", "CS", "student")
        self.assertEqual(core.settings().get("about_me"), "a CS student")
        self.assertIn("Cleared", self.run_fun("about"))
        self.assertIsNone(core.settings().get("about_me"))

    def test_manual_quest(self):
        out = self.run_fun("water")
        self.assertTrue(out.strip())  # either progress or a cheer, never silence

    def test_usage_hints_need_no_network(self):
        self.assertIn("Usage: fun visit", self.run_fun("visit"))
        self.assertIn("Usage: fun ask", self.run_fun("ask"))
