"""Plugins add quests, lines, cards and reactions; broken or disabled plugins never break Ricky."""
import os
import shutil

from tests.base import WibbletTest
from wibblet import core
from wibblet import plugins

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestPlugins(WibbletTest):
    def setUp(self):
        super().setUp()
        shutil.rmtree(plugins.DIR, ignore_errors=True)
        plugins._cache["key"] = None

    def install(self, name, code=None):
        d = os.path.join(plugins.DIR, name)
        if code is None:
            shutil.copytree(os.path.join(ROOT, "examples", "plugins", "hello"), d)
        else:
            os.makedirs(d)
            with open(os.path.join(d, "plugin.py"), "w") as f:
                f.write(code)

    def test_off_until_turned_on(self):
        self.install("hello")
        self.assertEqual(plugins.available(), ["hello"])
        self.assertEqual(plugins.quests(), [])
        plugins.set_enabled("hello", True)
        q = plugins.quests()
        self.assertEqual(q[0]["id"], "hello.text_friend")
        self.assertTrue(q[0]["manual"])
        self.assertIn("When did you last drink water? 💧", plugins.lines())

    def test_quest_can_be_rolled_and_ticked(self):
        self.install("hello")
        plugins.set_enabled("hello", True)
        self.assertIn("hello.text_friend", [q["id"] for q in core._pool()])
        with core.state_lock() as s:
            s["quests"][0] = {"id": "hello.text_friend", "progress": 0, "done": False}
        msgs = core.manual_quest("hello.text_friend")
        self.assertTrue(any("Text a friend" in m for m in msgs))
        # turning the plugin off later must not break the quest list
        plugins.set_enabled("hello", False)
        self.assertEqual(core.quest_meta(core.read_state(), "hello.text_friend")["icon"], "🧩")
        core.public_state()

    def test_events_make_ricky_talk(self):
        self.install("hello")
        plugins.set_enabled("hello", True)
        said = []
        plugins.emit("todo_done", say=said.append, wait=True, text="x")
        plugins.emit("level_up", say=said.append, wait=True, level=7)
        plugins.emit("commit", say=said.append, wait=True)
        self.assertEqual(len(said), 2)
        self.assertIn("Level 7", said[1])

    def test_broken_plugins_are_skipped_and_logged(self):
        self.install("boom", "raise RuntimeError('nope')\n")
        self.install("badevent", "def on_event(e, d):\n    1 / 0\nQUESTS = [{'id': 'x'}]\n")
        plugins.set_enabled("boom", True)
        plugins.set_enabled("badevent", True)
        self.assertEqual(plugins.quests(), [])
        plugins.emit("start", say=lambda t: None, wait=True)
        with open(plugins.LOG) as f:
            log = f.read()
        self.assertIn("[boom] couldn't load", log)
        self.assertIn("[badevent] on_event(start) failed", log)
        self.assertIn("[badevent] bad QUESTS", log)

    def test_example_card_is_a_widget(self):
        self.install("hello")
        plugins.set_enabled("hello", True)
        cards = plugins.cards()
        self.assertEqual([c.id for c in cards], ["hello.kind"])

    def test_plugins_from_before_the_move_still_work(self):
        """Old plugins use the pre-package names (`import core`, `from ui.card import Widget`)."""
        self.install("oldie", '''import core

LINES = ["Hi from " + core.PET_NAME]


def cards():
    from ui.card import Widget
    from ui.draw import text  # noqa: F401

    class Old(Widget):
        id, title = "old", "Old"
    return [Old]
''')
        plugins.set_enabled("oldie", True)
        self.assertIn("Hi from Ricky", plugins.lines())
        from wibblet.widgets.card import Widget
        self.assertTrue(issubclass(plugins.cards()[0], Widget))  # the very same class, not a copy
