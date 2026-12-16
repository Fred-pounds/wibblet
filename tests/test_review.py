"""The weekly review: gathering the week, writing it with or without a brain, and when it's due."""
import datetime
import json
import os
from unittest import mock

from tests.base import WibbletTest
from wibblet import core
from wibblet import review


class TestReview(WibbletTest):
    def setUp(self):
        super().setUp()
        today = datetime.date.today()
        self.y = (today - datetime.timedelta(days=1)).isoformat()
        with open(os.path.join(core.HOME, "activity.json"), "w") as f:
            json.dump({self.y: {"code": 7200, "browser": 3600},
                       "1999-01-01": {"code": 99999}}, f)  # outside the week: ignored
        os.makedirs(os.path.join(core.HOME, "diary"), exist_ok=True)
        with open(os.path.join(core.HOME, "diary", f"{self.y}.json"), "w") as f:
            json.dump({"title": "Bugs Squashed", "mood": "😄"}, f)
        a = core.add_todo("Finish the database assignment", None, "you")
        core.complete_todo(a["id"])
        core.add_todo("Call the bank", "2001-01-01", "you")  # overdue
        core.award(30, "test")
        core.on_break()

    def test_gather_counts_this_week_only(self):
        f = review.gather()
        self.assertEqual(f["minutes"], {"code": 120, "browser": 60})
        self.assertEqual(f["todos_done"], ["Finish the database assignment"])
        self.assertEqual(f["overdue"], ["Call the bank"])
        self.assertGreaterEqual(f["xp"], 30 + core.TODO_XP)
        self.assertEqual(next(d for d in f["days"] if d["date"] == self.y)["diary"], "Bugs Squashed")
        self.assertEqual(len(f["days"]), 7)

    def test_offline_write_up(self):
        r = review.make(use_brain=False)
        self.assertEqual(r["by"], "ricky")
        self.assertTrue(any("Finish the database assignment" in x for x in r["went_well"]))
        self.assertTrue(any("Call the bank" in x for x in r["slipped"]))
        self.assertIn("Call the bank", r["suggestion"])
        self.assertEqual(review.latest()["key"], r["key"])
        text = review.as_text(r)
        self.assertIn("🌟 Went well", text)
        self.assertIn("2h 00m coding", text)

    def test_brain_write_up_and_fallback(self):
        from wibblet.ai import brain
        good = {"title": "A solid week", "story": "You smashed it.", "went_well": ["db done"] * 9,
                "slipped": [], "suggestion": "Call the bank Monday", "todo": "Call the bank"}
        with mock.patch.object(brain, "connected", return_value=True), \
                mock.patch.object(brain, "generate", return_value=good) as gen:
            r = review.make()
        self.assertEqual((r["by"], r["title"], len(r["went_well"])), ("brain", "A solid week", 4))
        self.assertIn("Finish the database assignment", gen.call_args[0][1][0][1])  # facts went in
        with mock.patch.object(brain, "connected", return_value=True), \
                mock.patch.object(brain, "generate", side_effect=brain.BrainError("busy")):
            self.assertEqual(review.make()["by"], "ricky")

    def test_due_sunday_evening_or_monday_morning(self):
        sun = datetime.datetime(2026, 12, 13, 18, 0)
        self.assertEqual(review.due(sun), datetime.date(2026, 12, 13))
        self.assertIsNone(review.due(datetime.datetime(2026, 12, 13, 10, 0)))
        self.assertEqual(review.due(datetime.datetime(2026, 12, 14, 9, 0)), datetime.date(2026, 12, 13))
        self.assertIsNone(review.due(datetime.datetime(2026, 12, 16, 18, 0)))
        review.make(datetime.date(2026, 12, 10), use_brain=False)  # an early `fun review now`…
        self.assertIsNotNone(review.due(sun))                       # …doesn't block Sunday's
        review.make(datetime.date(2026, 12, 13), use_brain=False)
        self.assertIsNone(review.due(sun))  # already written

    def test_unknown_counts_before_tracking_started(self):
        with core.state_lock() as s:
            s["daily"] = {datetime.date.today().isoformat(): {"breaks": 1}}  # tracking began today
        f = review.gather()
        self.assertIsNone(f["breaks"])
        self.assertIn("aren't known", f["note"])
        r = review.make(use_brain=False)
        self.assertFalse(any("break" in x for x in r["slipped"]))
        self.assertNotIn("breaks", review.stats_line(f))

    def test_daily_tally(self):
        core.award(5, "x")
        today = datetime.date.today().isoformat()
        self.assertGreaterEqual(core.read_state()["daily"][today]["xp"], 35)

    def test_mcp_tool(self):
        from wibblet.agents import mcp_server as ricky_mcp
        self.assertIn("Went well", ricky_mcp.t_get_week_review({"fresh": True}))
