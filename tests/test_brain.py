"""The brain without the network: offline diary, journal, persona."""
import datetime
from unittest import mock

from tests.base import WibbletTest
from wibblet.ai import brain
from wibblet import core


class TestBrainOffline(WibbletTest):
    def test_not_connected_without_key(self):
        self.assertFalse(brain.connected())

    def test_diary_falls_back_when_gemini_fails(self):
        core.award(20, "focus hour")
        brain.save_journal("What went well?", "I shipped the demo")
        with mock.patch.object(brain, "generate", side_effect=brain.BrainError("down")):
            e = brain.write_diary(None)
        self.assertTrue(e["offline"])
        self.assertIn("focus hour", e["diary"])
        self.assertIn("I shipped the demo", e["diary"])
        self.assertEqual(brain.diary_entry(e["date"])["title"], e["title"])

    def test_diary_strict_mode_raises(self):
        with mock.patch.object(brain, "generate", side_effect=brain.BrainError("down")):
            with self.assertRaises(brain.BrainError):
                brain.write_diary(None, allow_offline=False)

    def test_diary_from_gemini_is_not_marked_offline(self):
        fake = {"title": "Big day", "diary": "Dear diary...", "story_moment": "Ricky ran.", "mood": "🌟"}
        with mock.patch.object(brain, "generate", return_value=fake):
            e = brain.write_diary(None, day="2026-01-02")
        self.assertNotIn("offline", e)
        self.assertEqual(brain.diary_entries()[0]["date"], "2026-01-02")

    def test_journal_round_trip_and_fallback_question(self):
        self.assertIsNone(brain.journal())
        brain.save_journal("Q?", "  A  ")
        self.assertEqual(brain.journal()["answer"], "A")
        self.assertIn(brain.journal_question(), brain.FALLBACK_QUESTIONS)

    def test_persona_uses_settings_not_hardcoded_people(self):
        p = brain.persona()
        self.assertNotIn("Ghana", p)
        core.set_setting("about_me", "a nurse who loves chess")
        core.set_setting("place", {"name": "Lisbon", "lat": 0, "lon": 0})
        core.set_setting("flavour", "ghana")
        p = brain.persona()
        self.assertIn("a nurse who loves chess", p)
        self.assertIn("Lisbon", p)
        self.assertIn("chale", p)

    def test_context_mentions_todos(self):
        core.add_todo("finish slides", "tomorrow")
        self.assertIn("finish slides", brain.context())
        self.assertIn(datetime.date.today().strftime("%Y"), brain.context())
