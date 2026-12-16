#!/usr/bin/env python3
"""Fill a throwaway Wibblet home with made-up demo data, for screenshots and trying things out.

    WIBBLET_HOME=/tmp/wibblet-demo python3 tools/demo_profile.py

Never point WIBBLET_HOME at your real ~/.wibblet: this overwrites settings, to-dos and the diary.
"""
import datetime
import time
import json
import os
import sys

HOME = os.environ.get("WIBBLET_HOME")
if not HOME or os.path.realpath(HOME) == os.path.realpath(os.path.expanduser("~/.wibblet")):
    sys.exit("Set WIBBLET_HOME to a throwaway folder (not ~/.wibblet).")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wibblet import core  # noqa: E402

today = datetime.date.today()
os.makedirs(HOME, exist_ok=True)
for k, v in {"setup_done": True, "user_name": "Sam", "dark": True, "sounds": False, "install_mode": "full",
             "place": {"name": "Lisbon", "lat": 38.72, "lon": -9.14},
             "about_me": "a computer science student who loves football"}.items():
    core.set_setting(k, v)

core.award(250, "demo")  # level 3: still the classic blue Ricky (bubblegum skin unlocks at 4)
for q in core.public_state().get("quests", [])[:2]:
    if q.get("manual"):
        core.manual_quest(q["id"])

for text, due, source in [("Finish the database assignment", "friday", "claude"),
                          ("Write tests for the login page", "tomorrow", "claude"),
                          ("Fix the failing CI build", None, "claude"),
                          ("Call mum", None, "you"),
                          ("Buy football boots", "saturday", "you")]:
    core.add_todo(text, due, source)

with open(os.path.join(HOME, "deadlines.json"), "w") as f:
    json.dump([{"name": "Algorithms exam", "date": (today + datetime.timedelta(days=6)).isoformat()},
               {"name": "Hackathon demo", "date": (today + datetime.timedelta(days=12)).isoformat()}], f)

os.makedirs(os.path.join(HOME, "diary"), exist_ok=True)
with open(os.path.join(HOME, "diary", (today - datetime.timedelta(days=1)).isoformat() + ".json"), "w") as f:
    json.dump({"date": (today - datetime.timedelta(days=1)).isoformat(), "title": "Bugs Squashed, Boots Hunted",
               "emoji": "🐛", "mood": "proud",
               "diary": "Dear diary, Sam spent most of the morning in the code editor fighting a sneaky bug "
                        "in the login page. Tests went red three times, then green! We celebrated with a "
                        "little dance. After lunch Sam took two proper breaks (I counted) and finished a "
                        "focus session. Tomorrow: the database assignment. I believe in us! 💙",
               "activity": {}, "place": "meadow", "story_moment": ""}, f)

with open(os.path.join(HOME, "chat.json"), "w") as f:
    json.dump([["user", "I have an exam on Friday and a hackathon next week. Help me plan?"],
               ["model", "Ooh, busy week! 💪 Exam first: 2 focus sessions a day until Friday, hackathon prep "
                         "starts Saturday. Want me to put study blocks on your to-do list?"],
               ["user", "yes please"],
               ["model", "Done! Three study blocks are on your list. I'll cheer for every one ✅"]], f)
from wibblet import agents  # noqa: E402  (some AI agents at work, for the agent board)
now = time.time()
for agent, sid, what, cwd, start, end in [
        ("claude", "d1", "Add password reset to the login page", "/demo/campus-app", 540, None),
        ("codex", "d2", "Write tests for the payments module", "/demo/campus-app", 300, None),
        ("gemini", "d3", "Summarise this week's lecture notes", "/demo/notes", 1500, 400)]:
    agents.record(agent, "start", sid, what, cwd, now=now - start)
    if end:
        agents.record(agent, "done", sid, now=now - end)
agents.record("codex", "needs_you", "d2", "Allow running: npm test?", now=now - 20)
print(f"Demo profile ready in {HOME}")
