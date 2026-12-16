import datetime
import unittest

from tests.base import WibbletTest
from wibblet import core

TODAY = datetime.date.today()


def days(n):
    return (TODAY + datetime.timedelta(days=n)).isoformat()


class TestLevels(unittest.TestCase):
    def test_level_one_at_zero(self):
        info = core.level_info(0)
        self.assertEqual((info["level"], info["into"], info["need"]), (1, 0, 100))

    def test_each_level_costs_50_more(self):
        self.assertEqual(core.level_info(100)["level"], 2)
        self.assertEqual(core.level_info(249)["level"], 2)
        self.assertEqual(core.level_info(250)["level"], 3)


class TestParseDue(unittest.TestCase):
    def test_words(self):
        self.assertEqual(core.parse_due("today"), days(0))
        self.assertEqual(core.parse_due("Tomorrow"), days(1))
        self.assertEqual(core.parse_due("in 3 days"), days(3))
        self.assertEqual(core.parse_due("in 2 weeks"), days(14))
        self.assertEqual(core.parse_due("next week"), days(7))

    def test_iso_and_garbage(self):
        self.assertEqual(core.parse_due("2030-01-05"), "2030-01-05")
        self.assertIsNone(core.parse_due("whenever"))
        self.assertIsNone(core.parse_due(""))

    def test_weekdays(self):
        name = core.WEEKDAYS[TODAY.weekday()]
        self.assertEqual(core.parse_due(name), days(0))          # same weekday = today
        self.assertEqual(core.parse_due(name[:3]), days(0))
        self.assertEqual(core.parse_due("next " + name), days(7))  # "next" = a week on
        tomorrow = core.WEEKDAYS[(TODAY.weekday() + 1) % 7]
        self.assertEqual(core.parse_due(tomorrow), days(1))


class TestTodos(WibbletTest):
    def test_add_list_complete_remove(self):
        a = core.add_todo("  write   report ", "tomorrow", source="Claude")
        b = core.add_todo("buy milk")
        self.assertEqual(a["text"], "write report")
        self.assertEqual(a["days"], 1)
        self.assertIsNone(b["due"])
        self.assertEqual([t["id"] for t in core.todos()], [a["id"], b["id"]])  # dated first

        xp_before = core.read_state()["xp"]
        hit, _msgs = core.complete_todo(a["id"])
        self.assertTrue(hit)
        self.assertEqual(core.read_state()["xp"], xp_before + core.TODO_XP)
        self.assertEqual([t["id"] for t in core.todos()], [b["id"]])
        self.assertEqual(core.complete_todo(a["id"]), (None, []))  # can't finish twice

        self.assertTrue(core.remove_todo(b["id"]))
        self.assertFalse(core.remove_todo(b["id"]))
        self.assertEqual(core.todos(), [])

    def test_empty_text_rejected(self):
        with self.assertRaises(ValueError):
            core.add_todo("   ")

    def test_overdue_sorts_first(self):
        core.add_todo("later", "in 5 days")
        core.add_todo("late!", "2000-01-01")
        self.assertEqual(core.todos()[0]["text"], "late!")
        self.assertLess(core.todos()[0]["days"], 0)


class TestXpAndSettings(WibbletTest):
    def test_award_adds_xp_and_history(self):
        core.award(30, "testing")
        st = core.read_state()
        self.assertEqual(st["xp"], 30)
        self.assertEqual(st["history"][-1]["reason"], "testing")

    def test_settings_round_trip(self):
        core.set_setting("place", {"name": "Lagos", "lat": 6.5, "lon": 3.4})
        self.assertEqual(core.settings()["place"]["name"], "Lagos")
        self.assertTrue(core.settings()["sounds"] is False)

    def test_public_state_has_the_basics(self):
        st = core.public_state()
        for k in ("level", "xp", "quests", "story", "trophies"):
            self.assertIn(k, st)
