"""Study mode: the spaced schedule, sessions as to-dos, the study quest and re-planning."""
import datetime
from unittest import mock

from tests.base import WibbletTest
from wibblet import core
from wibblet import study

D = datetime.date


class TestSchedule(WibbletTest):
    def test_spaced_reviews_and_final_day(self):
        start, exam = D(2026, 12, 1), D(2026, 12, 11)  # 10 study days
        plan = study.schedule(["Sorting", "Graphs", "DP", "Greedy"], start, exam, daily=90)
        learn = [s for s in plan if s["kind"] == "learn"]
        self.assertEqual([s["topic"] for s in learn], ["Sorting", "Graphs", "DP", "Greedy"])
        self.assertTrue(all(s["date"] < "2026-12-08" for s in learn))  # learned in the first ~70%
        sorting = [s["date"] for s in plan if s["topic"] == "Sorting"]
        self.assertEqual(sorting, ["2026-12-01", "2026-12-02", "2026-12-04", "2026-12-08"])  # +1, +3, +7
        self.assertEqual(plan[-1]["kind"], "final")
        self.assertEqual(plan[-1]["date"], "2026-12-10")
        self.assertTrue(all(s["date"] < "2026-12-11" for s in plan))
        for day in {s["date"] for s in plan if s["kind"] != "final"}:  # never over the daily budget (+weekend bonus)
            self.assertLessEqual(sum(s["mins"] for s in plan if s["date"] == day), 120)

    def test_short_notice_and_busy_days(self):
        plan = study.schedule(["A", "B", "C", "D", "E"], D(2026, 12, 1), D(2026, 12, 2))
        self.assertEqual(len([s for s in plan if s["kind"] == "learn"]), 5)  # one day: everything, no final
        self.assertFalse([s for s in plan if s["kind"] == "final"])
        with self.assertRaises(ValueError):
            study.schedule(["A"], D(2026, 12, 2), D(2026, 12, 2))
        with self.assertRaises(ValueError):
            study.schedule([" ", ""], D(2026, 12, 1), D(2026, 12, 9))
        quiet = study.budget_for(D(2026, 12, 2), 90, {})
        busy = study.budget_for(D(2026, 12, 2), 90, {"2026-12-02": 4})
        self.assertEqual((quiet, busy), (90, 45))
        self.assertEqual(study.budget_for(D(2026, 12, 5), 90, {}), 120)  # Saturday


class TestPlans(WibbletTest):
    def test_make_puts_sessions_on_the_list_and_quest_today(self):
        exam = (D.today() + datetime.timedelta(days=8)).isoformat()
        p = study.make("Algorithms exam", exam, ["Sorting", "Graphs"], 60)
        todos = core.todos()
        self.assertEqual(len(todos), len(p["sessions"]))
        self.assertTrue(todos[0]["text"].startswith("📚 Algorithms exam: Sorting"))
        self.assertEqual(todos[0]["source"], "study")
        self.assertEqual(study.deadline_date("algorithms"), exam)  # now on the Today card's countdown
        self.assertIn("study", [q["id"] for q in core.read_state()["quests"]])
        hit, msgs = core.complete_todo(todos[0]["id"])
        self.assertTrue(any("Do today's study session" in m for m in msgs))
        st = study.status(study.find("algorithms"))
        self.assertEqual((st["done"], st["today"]), (1, []))

    def test_replan_moves_missed_sessions_forward(self):
        exam = (D.today() + datetime.timedelta(days=6)).isoformat()
        study.make("Physics", exam, ["Waves", "Optics", "Heat"])
        data = study.load()  # pretend the plan started 3 days ago and nothing was done
        for s in data["plans"][0]["sessions"]:
            s["date"] = (D.fromisoformat(s["date"]) - datetime.timedelta(days=3)).isoformat()
        study.save(data)
        self.assertGreater(study.status(study.find("physics"))["missed"], 0)
        p = study.replan("physics")
        st = study.status(p)
        self.assertEqual(st["missed"], 0)
        self.assertEqual({s["topic"] for s in p["sessions"] if s["kind"] == "learn"}, {"Waves", "Optics", "Heat"})
        self.assertEqual(len(core.todos()), len(p["sessions"]))  # old to-dos replaced, not doubled

    def test_remake_and_drop_clean_up_todos(self):
        exam = (D.today() + datetime.timedelta(days=5)).isoformat()
        study.make("Chem", exam, ["Acids"])
        study.make("Chem", exam, ["Acids", "Bases"])
        self.assertEqual(len(study.plans()), 1)
        self.assertEqual(len(core.todos()), len(study.plans()[0]["sessions"]))
        self.assertTrue(study.drop("chem"))
        self.assertEqual(core.todos(), [])
        with self.assertRaises(ValueError):
            study.make("Chem", "someday maybe", ["Acids"])

    def test_suggest_topics_uses_the_brain(self):
        from wibblet.ai import brain
        with mock.patch.object(brain, "generate", return_value={"topics": ["Limits", " Derivatives ", ""]}):
            self.assertEqual(study.suggest_topics("Calculus"), ["Limits", "Derivatives"])
        with mock.patch.object(brain, "generate", return_value={}), self.assertRaises(brain.BrainError):
            study.suggest_topics("Calculus")

    def test_mcp_tool(self):
        from wibblet.agents import mcp_server as ricky_mcp
        exam = (D.today() + datetime.timedelta(days=4)).isoformat()
        with mock.patch.object(ricky_mcp, "_post"):
            out = ricky_mcp.t_make_study_plan({"name": "Stats", "date": exam, "topics": ["Mean", "Variance"]})
        self.assertIn("sessions added to the to-do list", out)
        self.assertIn("Study plan: Stats", ricky_mcp.t_get_my_day({}))
