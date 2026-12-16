#!/usr/bin/env python3
"""`fun` — the Wibblet command line.

  fun              show level, XP bar and today's quests
  fun water        log a glass of water   (also: stretch, tabs)
  fun arcade       play Star Catcher for XP
  fun page         open the start page
  fun log          recent XP
  fun unlocks      what you've unlocked
  fun album        sticker album + wallpaper scenes
  fun boss         this week's boss
  fun story        Ricky's Journey: open the storybook
  fun ask "..."    ask Ricky anything (needs a brain: fun brain)
  fun listen       talk to your pet (push-to-talk; bind it to a keyboard shortcut)
  fun voice        speech-to-text: setup (offline) | wake on|off | hotkey on|off | cloud on|off | speak on|off | test
  fun pet          choose your pet: fun pet cat | bunny | frog | sprout | ricky, fun pet name Mochi
  fun phone        reminders on your phone when you're away (opt-in: fun phone setup)
  fun review       your week in review (fun review now to write one)
  fun study        revision plans for your exams (fun study plan "Algorithms exam")
  fun do "..."     ask Ricky to do something: find, tidy, open, run tests (asks before changing)
  fun undo         put back what Ricky's last job changed (fun undo list)
  fun agents       what Claude, Codex, Gemini are doing (fun agents connect)
  fun plugins      add-ons: new quests, cards and reactions (fun plugins add FOLDER)
  fun brain        which AI powers Ricky; switch with: fun brain use ollama|gemini|claude|groq|...
  fun chat         open the chat window
  fun tidy         sort Downloads into folders (all · undo · on|off)
  fun dark on|off  dark mode for the desktop, cards and pages (on by default)
  fun write        my writing: your own diary, thoughts, poems, stories, blog drafts (private)
  fun write backup        save all your writing as Markdown in one zip · fun write nudge on|off
  fun journal      answer Ricky's evening question
  fun todo         your to-do list (add "..." --due fri  ·  done N  ·  rm N)
  fun focus        start / stop a 25 min focus
  fun friends      friends mode: a friend's Ricky can visit your desktop
  fun visit IP     send your Ricky to a friend's desktop
  fun doodle       draw on the wallpaper (also Super+Alt+D)
  fun splash       show the "Day N" splash again
  fun mute         mute fun sounds   (fun unmute)
  fun weather rain try the sky effects: rain, storm, cloudy, clear, real
  fun place "City" set your city (for real weather on the desktop)
  fun about "..."  tell Ricky a line about you (e.g. "a CS student who loves football")
  fun flavour X    local flavour for Ricky's chat + holidays: ghana, or none
"""
import os
import time
import json
import random
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from wibblet import core  # noqa: E402
from wibblet import characters  # noqa: E402
_print = print


def print(*args, **kw):  # noqa: A001  (everything `fun` prints calls your pet by its name)
    _print(*(characters.named(a) if isinstance(a, str) else a for a in args), **kw)

C = {
    "pink": "\033[38;5;205m", "yellow": "\033[38;5;220m", "cyan": "\033[38;5;51m",
    "green": "\033[38;5;118m", "purple": "\033[38;5;141m", "orange": "\033[38;5;208m",
    "grey": "\033[38;5;245m", "bold": "\033[1m", "off": "\033[0m",
}
RAINBOW = ["\033[38;5;196m", "\033[38;5;208m", "\033[38;5;226m", "\033[38;5;46m",
           "\033[38;5;51m", "\033[38;5;27m", "\033[38;5;129m"]


def rainbow(text):
    return "".join(RAINBOW[i % len(RAINBOW)] + ch for i, ch in enumerate(text)) + C["off"]


def bar(pct, width=24):
    full = int(width * pct / 100)
    cells = "".join(RAINBOW[i * len(RAINBOW) // width] + "█" for i in range(full))
    return cells + C["grey"] + "░" * (width - full) + C["off"]


def say(msgs):
    for m in msgs:
        colour = C["yellow"] if "LEVEL UP" in m or "Quest" in m or "HIGH" in m else C["green"]
        print(f"  {colour}{C['bold']}✨ {m}{C['off']}")


def status():
    s = core.public_state()
    print()
    print(f"  {C['bold']}{rainbow('★ WIBBLET ★')}   {C['pink']}Level {s['level']} {s['rank']}{C['off']}"
          f"   {C['orange']}🔥 streak {s['streak']}{C['off']}")
    print(f"  {bar(s['pct'])} {C['cyan']}{s['into']}/{s['need']} XP{C['off']}")
    if s["next_unlock"]:
        print(f"  {C['grey']}next unlock at Lv {s['next_unlock']['level']}: {s['next_unlock']['label']}{C['off']}")
    print(f"\n  {C['bold']}{C['purple']}Today's quests{C['off']}")
    for q in s["quests"]:
        box = f"{C['green']}✔" if q["done"] else f"{C['grey']}○"
        hint = f"  {C['grey']}(fun {q['id']}){C['off']}" if q.get("manual") and not q["done"] else ""
        print(f"   {box}{C['off']} {q['icon']} {q['name']}  {C['cyan']}{q['progress']}/{q['goal']}{C['off']}"
              f"  {C['yellow']}+{q['xp']}{C['off']}{hint}")
    b = s["battery"]
    if b:
        print(f"\n  {C['bold']}👾 {b['boss']}{C['off']} HP {bar(b['hp'], 12)} {b['hp']}%  {C['grey']}{b['status']}{C['off']}")
    print()


MASCOTS = [
    r"""
      {p}  .-'''-.{o}
      {p} /  {w}o   o{p}\{o}     {msg}
      {p}|    {r}w{p}    |{o}
      {p} \  ~~~  /{o}
      {p}  '-...-'{o}""",
    r"""
      {p}   \ | /{o}
      {p}  .-"o"-.{o}
      {p} ( {w}^   ^{p} ){o}    {msg}
      {p}(   {r}\_/{p}   ){o}
      {p} '-.___.-'{o}""",
    r"""
      {p}  ( ( ({o}
      {p} .-------.{o}
      {p}( {w}>  ‿  <{p} ){o}   {msg}
      {p} '-.___.-'{o}
      {p}  /     \{o}""",
]

GREETINGS = [
    "Ricky! Ready to crush it?",
    "Why do programmers prefer dark mode? Light attracts bugs.",
    "A SQL query walks into a bar, sees two tables: 'Can I join you?'",
    "There are 10 kinds of people: those who get binary and those who don't.",
    "I would tell you a UDP joke, but you might not get it.",
    "Fortune: a bug you squash today will not come back. Probably.",
    "Fortune: your next commit message will be poetry.",
    "Remember to drink water! Hydrated code is happy code.",
    "Knock knock. Race condition. Who's there?",
    "Debugging: being the detective in a crime movie where you're also the murderer.",
    "Today's vibe: maximum sparkle. ✨",
    "Psst... `fun arcade` for a 60-second break.",
    "Fortune: Stack Overflow will have exactly your error today.",
    "Why was the JavaScript developer sad? They didn't Node how to Express themselves.",
]


def greet():
    s = core.public_state()
    todo = [q for q in s["quests"] if not q["done"]]
    msg = random.choice(GREETINGS)
    art = random.choice(MASCOTS).format(
        p=random.choice([C["pink"], C["cyan"], C["purple"], C["yellow"]]),
        w="\033[97m", r=C["pink"], o=C["off"], msg=C["bold"] + msg + C["off"])
    print(art)
    line = f"      {C['grey']}Lv {s['level']}{C['off']} {bar(s['pct'], 14)}"
    if todo:
        line += f"  {C['grey']}{len(todo)} quests left • type {C['cyan']}fun{C['off']}"
    else:
        line += f"  {C['yellow']}🏆 all quests done!{C['off']}"
    print(line + "\n")


def voice_cmd(args):
    """fun voice [status | setup [tiny|base|small] | wake on|off | hotkey on|off | cloud on|off | speak on|off |
           engine auto|local|cloud | test]"""
    from wibblet import voice
    a = args[0] if args else "status"
    onoff = args[1] if len(args) > 1 else ""
    if a == "setup":
        model = args[1] if len(args) > 1 and args[1] in voice.MODELS else "base"
        print("  🎧 This installs faster-whisper (free, offline speech-to-text) into ~/.wibblet/voice:")
        print("     about 400 MB of Python packages now, and the '%s' speech model (75-470 MB) the first" % model)
        print("     time you talk. After that your voice never leaves this computer.")
        if input("  Go ahead? [Y/n] ").strip().lower() not in ("", "y", "yes"):
            return
        try:
            voice.install_local(model, log=lambda m: print("  " + m))
        except Exception as e:
            print(f"  😿 That didn't work: {e}")
            return
        print("  ✅ Done. Try:  fun voice test   or right-click your pet → 🎤 Talk to me")
        return
    if a in ("cloud", "speak") and onoff in ("on", "off"):
        voice.save(**{a: onoff == "on"})
        if a == "cloud" and onoff == "on":
            print("  ☁️  Recordings will go to your Groq or OpenAI brain for speech-to-text (only when no")
            print("     offline engine is installed, unless you set:  fun voice engine cloud).")
    elif a == "wake" and onoff in ("on", "off"):
        if onoff == "on" and not voice.wake_ready():
            print("  The wake word runs offline only. Get the offline engine first:  fun voice setup")
            return
        voice.save(wake=onoff == "on")
        from wibblet import characters
        print(f"  👂 Wake word {onoff}." + (f" Say “Hey {characters.name()}” any time (your pet must be running)."
                                          if onoff == "on" else ""))
        if onoff == "on":
            print("     The mic stays open while it's on, offline only: nothing is saved or sent.")
        return
    elif a == "hotkey" and onoff in ("on", "off"):
        try:
            voice.set_hotkey(onoff == "on")
        except voice.VoiceError as e:
            print(f"  {e}")
            return
        print("  ⌨️  Press Super+Alt+R anywhere to talk." if onoff == "on" else "  ⌨️  Shortcut removed.")
        return
    elif a == "engine" and onoff in ("auto", "local", "cloud"):
        voice.save(engine=onoff)
    elif a == "test":
        print("  🎤 Say something (I stop when you stop talking)…")
        loudest = [0.0]

        def meter(lv):
            loudest[0] = max(loudest[0], lv)
            n = min(30, int(lv / 120))
            sys.stdout.write("\r  mic " + "█" * n + "·" * (30 - n) + f" {int(lv):>5}")
            sys.stdout.flush()
        try:
            rec = voice.Recording(on_level=meter).start()
            while rec.why is None and rec.error is None:
                time.sleep(0.1)
            print()
            if rec.error:
                raise voice.VoiceError(rec.error)
            if rec.why == "nothing":
                print(f"  🙉 I didn't hear you talk (loudest sound: {int(loudest[0])}). If you did, your microphone")
                print("     may be turned down: Settings → Sound → Input → raise the volume, then try again.")
                return
            print("  ✍️  …")
            text = voice.transcribe(rec.pcm)
        except voice.VoiceError as e:
            print(f"  {e}")
            return
        except KeyboardInterrupt:
            rec.stop()
            return
        print(f"  You said: “{text}”" if text else "  🙉 I didn't catch anything.")
        if text:
            r = voice.route(text)
            print("  I'd " + {"todo": f"add a to-do: {r[1]}" + (f" (due {r[2]})" if len(r) > 2 and r[2] else ""),
                             "do": f"start a job: {r[1]}", "chat": "answer it in the chat"}[r[0]])
        return
    elif a != "status":
        print(voice_cmd.__doc__)
        return
    c = voice.config()
    kind, name = voice.engine()
    print(f"  🎧 Speech-to-text: " + ({"local": f"offline ({name}) ✅", "cloud": f"cloud ({name}) ☁️"}.get(kind)
                                     or "not set up yet:  fun voice setup   (or: fun voice cloud on)"))
    print(f"     engine: {c['engine']}   cloud allowed: {'yes' if c['cloud'] else 'no'}   "
          f"read replies aloud: {'yes' if c['speak'] else 'no'}   model: {c['model']}")
    from wibblet import characters
    print(f"     Wake word “Hey {characters.name()}”: {'on' if c['wake'] else 'off'}  (fun voice wake on|off)   "
          f"Shortcut Super+Alt+R: {'on' if voice.hotkey_on() else 'off'}  (fun voice hotkey on|off)")
    print("     Or right-click your pet → 🎤 Talk to me, or  fun listen")


def pet_cmd(args):
    """fun pet [<kind>] [name <name...>] [colour natural|bubblegum|rainbow]"""
    from wibblet import characters
    try:
        if args and args[0] in characters.CHARACTERS:
            characters.choose(kind=args.pop(0))
        if len(args) >= 2 and args[0] == "name":
            characters.choose(name=" ".join(args[1:]))
            args = []
        if len(args) == 2 and args[0] in ("colour", "color", "skin"):
            level = core.level_info(core.read_state()["xp"])["level"]
            if args[1] in characters.SKINS and args[1] not in characters.skins_for(level):
                raise ValueError(f"{characters.SKINS[args[1]]} unlocks at a higher level: keep going!")
            characters.choose(skin=args[1])
            args = []
        if args:
            raise ValueError("Try: fun pet cat   |   fun pet name Mochi   |   fun pet colour bubblegum")
    except ValueError as e:
        print(f"  {e}")
        return
    ch = characters.current()
    print(f"  {ch['emoji']}  Your pet: {ch['name']} the {ch['label'].lower()}  (colour: {ch['skin']})")
    print("  Choose from: " + "  ".join(f"{characters.CHARACTERS[k]['emoji']} {k}" for k in characters.ORDER))
    print("  Or right-click your pet → 🐾 Choose your pet…")


def phone_cmd(args):
    """fun phone [setup [--server URL] | test | on | off | details on|off | away on|off | token | new]"""
    import getpass
    from wibblet import phone
    sub = args[0] if args else "status"
    val = args[1] if len(args) > 1 else ""
    try:
        if sub == "setup":
            c = phone.setup(args[args.index("--server") + 1] if "--server" in args[:-1] else None)
            own = c["server"] != phone.DEFAULT_SERVER
            print("  📱 Phone reminders are on. To get them on your phone:")
            print("     1. Install the free ntfy app (Google Play, F-Droid or the App Store).")
            print(f"     2. Tap + and subscribe to:  {c['topic']}"
                  + (f"\n        (tick \"Use another server\" and enter {c['server']})" if own else ""))
            print(f"        or open this link on your phone:  {phone.link(c)}")
            print("     3. Then:  fun phone test")
            print("  🔒 Your channel name is random: keep it to yourself. Reminders pass through "
                  + ("your server." if own else "ntfy.sh and aren't end-to-end encrypted.\n"
                     "     Want only \"Ricky has a reminder for you\"?  fun phone details off"))
            return
        if sub == "test":
            ok, why = phone.push("💙 Ricky says hi!", "Phone reminders work. I'll ping you here when you're away. 🫧",
                                 force=True, wait=True)
            print("  📱 Sent! Check your phone." if ok else f"  Not sent: {why}")
            return
        if sub in ("on", "off"):
            if sub == "on" and not phone.config()["topic"]:
                print("  Set it up first:  fun phone setup")
                return
            phone._save(on=sub == "on")
        elif sub == "details" and val in ("on", "off"):
            phone._save(details=val == "on")
        elif sub == "away" and val in ("on", "off"):
            phone._save(away_only=val == "on")
        elif sub == "token":
            phone.save_token(getpass.getpass("  Access token for your ntfy server (Enter to remove): "))
            print("  🔑 Saved in ~/.wibblet/secrets (readable only by you)." if phone.token() else "  Token removed.")
            return
        elif sub == "new":
            phone._save(topic=phone.new_topic())
            print("  🔁 New channel made. Subscribe to it on your phone (and remove the old one):")
            print(f"     {phone.config()['topic']}   ({phone.link()})")
            return
        elif sub != "status":
            print("  " + phone_cmd.__doc__)
            return
    except ValueError as e:
        print(f"  {e}")
        return
    c = phone.config()
    if not c["topic"]:
        print("  📱 Phone reminders are off. Get reminders on your phone when you're away:  fun phone setup")
        return
    print(f"  📱 Phone reminders: {'on' if c['on'] else 'off'}   ·   channel {c['topic']} on {c['server']}")
    print(f"     details {'shown' if c['details'] else 'hidden'} (fun phone details on|off)   ·   "
          f"{'only when you are away' if c['away_only'] else 'always'} (fun phone away on|off)")


def review_cmd(args):
    """fun review: the latest week in review · fun review now: write one for the last 7 days"""
    from wibblet import review
    if args[:1] == ["now"]:
        print("  📜 Looking back at your week…")
        r = review.make()
    else:
        r = review.latest()
        if not r:
            print("  Your first week in review arrives on Sunday evening. Can't wait?  fun review now")
            return
    print("\n".join("  " + x for x in review.as_text(r).splitlines()))
    if r.get("todo"):
        print(f"\n  ➕ Want it on your list?  fun todo add \"{r['todo']}\" --due monday")


def study_cmd(args):
    """fun study · plan NAME [--date D] [--topics "a, b"] [--daily MIN] · show NAME · replan NAME · drop NAME"""
    import datetime as dt
    from wibblet import study
    sub = args[0] if args else "list"

    def opt(flag, default=None):
        return args[args.index(flag) + 1] if flag in args and args.index(flag) + 1 < len(args) else default
    words = [a for i, a in enumerate(args[1:], 1) if not a.startswith("--") and not args[i - 1].startswith("--")]
    name = " ".join(words)
    if sub == "list":
        ps = study.plans()
        if not ps:
            print('  📚 No study plans yet.  fun study plan "Algorithms exam" --date friday --topics "sorting, graphs, DP"')
            return
        for p in ps:
            st = study.status(p)
            bar = "█" * round(10 * st["done"] / max(1, st["total"]))
            print(f"  📚 {p['name']}  ·  {st['days_left']} days left  ·  {bar:<10} {st['done']}/{st['total']} sessions"
                  + (f"  ·  {st['missed']} missed (fun study replan {p['name'].split()[0]})" if st["missed"] else ""))
            for s in st["today"]:
                print(f"      today: {study.ICON[s['kind']]} {s['topic']} ({s['mins']} min)")
        return
    if sub == "plan":
        if not name:
            print('  fun study plan "NAME" [--date friday] [--topics "a, b, c"] [--daily 90]')
            return
        date = opt("--date") or study.deadline_date(name)
        if not date:
            date = input(f"  When is {name}? (e.g. friday, 2026-12-20): ").strip()
        topics = [t.strip() for t in (opt("--topics") or "").split(",") if t.strip()]
        if not topics:
            try:
                print("  🧠 Thinking of topics…")
                topics = study.suggest_topics(name)
                print("  Suggested: " + ", ".join(topics))
                edit = input("  Press Enter to use these, or type your own (comma separated): ").strip()
            except Exception as e:  # no brain: ask
                print(f"  ({e})")
                edit = input("  Which topics? (comma separated): ").strip()
            if edit:
                topics = [t.strip() for t in edit.split(",") if t.strip()]
        try:
            p = study.make(name, date, topics, int(opt("--daily", 90)))
        except ValueError as e:
            print(f"  {e}")
            return
        print(f"  ✅ Plan made: {len(p['sessions'])} sessions until {p['date']}. They're on your to-do list.")
        study_cmd(["show", p["name"]])
        return
    p = study.find(name) if name else (study.plans() or [None])[0]
    if not p:
        print("  No plan by that name. See: fun study")
        return
    if sub == "show":
        done = study._done_ids()
        last = None
        for s in p["sessions"]:
            if s["date"] != last:
                last = s["date"]
                print(f"  {dt.date.fromisoformat(last).strftime('%a %d %b')}")
            tick = "✅" if s.get("todo") in done else study.ICON[s["kind"]]
            print(f"     {tick} {s['topic']}  ({s['mins']} min{', review' if s['kind'] == 'review' else ''})")
    elif sub == "replan":
        p = study.replan(p["name"])
        print(f"  🔁 Re-planned {p['name']}: {len(p['sessions'])} sessions now, starting today.")
    elif sub == "drop":
        study.drop(p["name"])
        print(f"  🗑️ Dropped the plan for {p['name']} (finished sessions stay ticked).")
    else:
        print(study_cmd.__doc__)


def do_cmd(goal):
    """fun do "find my database assignment and move it to School" """
    from wibblet.ai import brain
    from wibblet.ai import doer
    if not goal.strip():
        print('  🐾 Tell me what to do:  fun do "find my CV and open it"')
        return

    def ask(step):
        badge = {"change": "✏️  I'd like to", "run": "▶️  I'd like to"}.get(step["kind"], "")
        print(f"\n  {badge}: {step['what']}")
        if step["kind"] == "run":
            print("     (this runs a command; it can't be undone)")
        try:
            a = input("     OK?  [y]es / [n]o / [s]top: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return "stop"
        return {"y": "yes", "yes": "yes", "s": "stop", "stop": "stop"}.get(a, "no")

    print(f"  🐾 On it: {goal}")
    try:
        out = doer.run_job(goal, ask, progress=lambda t: print(f"  … {t}"))
    except brain.BrainError as e:
        print(f"  🧠 {e}")
        return
    print(f"\n  💬 {out['answer']}")
    if out["changes"]:
        print("  ↩️  Changed your mind?  fun undo")
    core.pet_post("/api/say", {"text": out["answer"][:150], "trick": "jump"}, timeout=2)


def undo_cmd(args):
    """fun undo  (the last job Ricky did)  ·  fun undo list"""
    import datetime as dt
    from wibblet.ai import doer
    if args and args[0] == "list":
        js = doer.jobs()[:10]
        if not js:
            print("  Nothing yet: Ricky hasn't changed anything for you.")
        for j in js:
            when = dt.datetime.fromtimestamp(j["t"]).strftime("%d %b %H:%M")
            print(f"  {when}  {'(undone) ' if j['undone'] else ''}{j['goal'][:60]}")
            for s in j["steps"]:
                print(f"      · {s['summary'].splitlines()[0][:90]}")
        return
    j, ok, bad = doer.undo()
    if not j:
        print("  Nothing to undo. (Downloads tidying has its own: fun tidy undo)")
        return
    print(f"  ↩️  Undid \"{j['goal'][:60]}\": {ok} change{'s' if ok != 1 else ''} put back"
          + (f", {bad} couldn't be (something else changed them since)" if bad else ""))


def agents_cmd(args):
    """fun agents [connect|disconnect [NAMES] | status | clear]"""
    from wibblet import agents
    import connect_agents
    sub = args[0] if args else "board"
    if sub == "connect":
        connect_agents.main(args[1:])
    elif sub == "disconnect":
        connect_agents.main(args[1:] + ["--undo"])
    elif sub == "status":
        connect_agents.main(["--status"])
    elif sub == "clear":
        agents.clear_done()
        print("  🧹 Cleared finished jobs from the board.")
    else:
        now = time.time()
        rows = agents.sessions(now)
        print(f"  🤖 Agent board: {agents.summary(now)}")
        for s in rows:
            if s["state"] == "working":
                st = f"⏳ working {agents.ago(now - s.get('start', now))}"
            elif s["state"] == "needs_you":
                st = "👋 needs you"
            else:
                st = f"✅ done in {agents.ago(s.get('secs', 0))}, {agents.ago(now - s['t'])} ago"
            where = f" [{s['project']}]" if s.get("project") else ""
            print(f"   {s['icon']} {s['label']:8}{where} {st}")
            line = s.get("note") if s["state"] == "needs_you" and s.get("note") else s.get("what")
            if line:
                print(f"      {line}")
        if not rows:
            print("  Connect your agents:  fun agents connect   (status: fun agents status)")


def plugins_cmd(args):
    """fun plugins [add FOLDER | on NAME | off NAME | remove NAME]"""
    import shutil
    from wibblet import plugins
    sub = args[0] if args else "list"
    if sub == "list":
        names, on = plugins.available(), plugins.enabled()
        if not names:
            print("  🧩 No plugins yet. Try the example:  fun plugins add examples/plugins/hello")
        for n in names:
            print(f"  {'✔' if n in on else ' '} {n}")
        print("  fun plugins add FOLDER · on NAME · off NAME · remove NAME   (restart Ricky after: fun-pet)")
        return
    if sub == "add" and len(args) > 1:
        src = os.path.abspath(os.path.expanduser(args[1]))
        name = os.path.basename(src.rstrip("/")).lower()
        if not os.path.isfile(os.path.join(src, "plugin.py")):
            print(f"  No plugin.py in {src}")
            return
        import re
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", name):
            print("  Plugin folder names use a-z, 0-9, - and _ only.")
            return
        dest = os.path.join(plugins.DIR, name)
        if os.path.exists(dest):
            print(f"  {name} is already installed (remove it first: fun plugins remove {name})")
            return
        os.makedirs(plugins.DIR, exist_ok=True)
        shutil.copytree(src, dest)
        print(f"  🧩 Copied {name} into {dest}")
        print("  ⚠️  A plugin is Python code that runs as you, with your files. Only turn on plugins you trust.")
        try:
            ok = input(f"  Turn {name} on now? [y/N] ").strip().lower() == "y"
        except (EOFError, KeyboardInterrupt):
            ok = False
        if ok:
            plugins.set_enabled(name, True)
            print(f"  ✔ {name} is on. Restart Ricky to see it: fun-pet")
        else:
            print(f"  Left off. Turn it on later: fun plugins on {name}")
        return
    if sub in ("on", "off", "remove") and len(args) > 1:
        name = args[1]
        if name not in plugins.available():
            print(f"  No plugin called {name}. See: fun plugins")
            return
        if sub == "remove":
            plugins.set_enabled(name, False)
            subprocess.run(["gio", "trash", os.path.join(plugins.DIR, name)])
            print(f"  🗑️ {name} moved to the Trash.")
            return
        plugins.set_enabled(name, sub == "on")
        print(f"  {'✔' if sub == 'on' else '✖'} {name} is {sub}. Restart Ricky to apply: fun-pet")
        return
    print("  fun plugins [add FOLDER | on NAME | off NAME | remove NAME]")


def brain_cmd(args):
    """fun brain [use P [--model M] [--url U] [--new-key] | model M | test | on | off | forget]"""
    import getpass
    from wibblet.ai import brain
    from wibblet.ai import providers
    sub = args[0] if args else "status"
    p = providers.current()
    if sub == "status":
        on = brain.connected()
        print(f"  🧠 Brain: {providers.label(p) if p else 'none'}"
              + (f" · {(core.settings().get('brain_models') or {}).get(p) or core.settings().get('brain_model') or 'auto'}" if p else "")
              + ("" if on else "  (off)" if p else ""))
        print("\n  Providers (fun brain use NAME):")
        for pid, pv in providers.PROVIDERS.items():
            mark = "✔" if pid == p else " "
            saved = " · key saved" if providers.get_key(pid) else ""
            print(f"   {mark} {pid:<11} {pv['label']}" + (f"  ({pv['free']})" if pv["free"] else "") + saved)
        print("\n  More: fun brain model NAME · fun brain test · fun brain off|on · fun brain forget")
        return
    if sub == "use":
        if len(args) < 2 or args[1] not in providers.PROVIDERS:
            print("  Usage: fun brain use " + "|".join(providers.PROVIDERS) + " [--model M] [--url URL] [--new-key]")
            return
        pid = args[1]
        opt = {a: args[i + 1] for i, a in enumerate(args) if a in ("--model", "--url") and i + 1 < len(args)}
        pv = providers.PROVIDERS[pid]
        k = None
        if pv["needs_key"] and (not providers.get_key(pid) or "--new-key" in args):
            if pv["key_url"]:
                print(f"  Get a key at {pv['key_url']}")
            if pid == "claude":
                print("  (Leave empty to use ANTHROPIC_API_KEY or your `ant auth login` sign-in.)")
            try:
                k = getpass.getpass(f"  Paste your {pv['label']} key (hidden): ").strip() or None
            except (EOFError, KeyboardInterrupt):
                print()
                return
            if not k and pid != "claude":
                print("  No key, no brain. 🙂")
                return
        if pid == "custom" and not (opt.get("--url") or core.settings().get("brain_custom_url")):
            print("  Tell me the server address: fun brain use custom --url http://HOST:PORT/v1")
            return
        print(f"  Saying hi to {pv['label']}..." + (" (the first reply from a local model can take a minute)"
                                                   if pv.get("local") else ""))
        try:
            m = brain.connect(pid, k, opt.get("--model"), opt.get("--url"))
        except brain.BrainError as e:
            print(f"  ❌ {e}")
            return
        print(f"  ✅ Ricky's brain is now {pv['label']} ({m}).")
        return
    if not p:
        print("  No brain yet. Try: fun brain use ollama   (free, on this computer)  or  fun brain use gemini")
        return
    if sub == "model":
        if len(args) < 2:
            try:
                names = providers.list_models(p)
            except brain.BrainError as e:
                print(f"  ❌ {e}")
                return
            print("  Models you can use:\n   " + "\n   ".join(names[:40]) + ("\n   ..." if len(names) > 40 else ""))
            print("  Pick one: fun brain model NAME")
            return
        providers.set_model(p, args[1])
        print(f"  🧠 {providers.label(p)} will use {args[1]}. (fun brain test to check)")
    elif sub == "test":
        try:
            print("  💙 Ricky: " + brain.generate(brain.persona(), [("user", "Say hi to me in one short sentence.")]))
        except brain.BrainError as e:
            print(f"  ❌ {e}")
    elif sub in ("on", "off"):
        core.set_setting("brain", sub == "on")
        print(f"  🧠 Brain {sub.upper()}.")
    elif sub == "forget":
        brain.forget()
        print(f"  🔌 Forgot the {providers.label(p)} key and disconnected.")
    else:
        print("  fun brain [use NAME | model NAME | test | on | off | forget]")


# ---------------------------------------------------------------- small commands
WIDGETS = r"^(/usr/bin/)?python3 .*/\.wibblet/app/widgets\.py"
PET = r"^(/usr/bin/)?python3 .*/\.wibblet/app/pet\.py"


def arg(args, i, default=""):
    return args[i] if len(args) > i else default


def signal_app(pattern, sig):
    """Poke the running pet or widgets with a signal. Returns False if it isn't running."""
    return subprocess.run(["pkill", f"-{sig}", "-f", pattern]).returncode == 0


def open_quietly(cmd):
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def quest_cmd(name):
    msgs = core.manual_quest(name)
    if msgs:
        say(msgs)
        return
    q = next((q for q in core.public_state()["quests"] if q["id"] == name), None)
    if q is None:
        print(f"  {C['grey']}'{name}' isn't one of today's quests, but good on you anyway!{C['off']}")
    elif q["done"]:
        print(f"  {C['green']}Already done today! 🎉{C['off']}")
    else:
        print(f"  {C['cyan']}{q['icon']} {q['progress']}/{q['goal']} — keep going!{C['off']}")


def arcade_cmd(_args):
    here = os.path.dirname(os.path.realpath(__file__))
    os.execvp(sys.executable, [sys.executable, os.path.join(here, "arcade.py")])


def log_cmd(_args):
    for h in core.read_state()["history"][-15:][::-1]:
        print(f"  {C['green']}+{h['xp']:>3}{C['off']} {h['reason']}")


def unlocks_cmd(_args):
    lvl = core.public_state()["level"]
    for lv, _, label in core.UNLOCKS:
        mark = f"{C['green']}✔" if lvl >= lv else f"{C['grey']}🔒"
        print(f"  {mark} Lv {lv:>2}  {label}{C['off']}")


def widgets_signal_cmd(sig):
    """The widgets listen for USR1 (doodle mode) and USR2 (the login splash)."""
    def run(_args):
        if not signal_app(WIDGETS, sig):
            print("  Widgets aren't running. Start them with: fun-widgets")
    return run


def sounds_cmd(on):
    def run(_args):
        core.set_setting("sounds", on)
        print("  🔊 Fun sounds on" if on else "  🔇 Fun sounds off")
        core.sound("pop")
    return run


def weather_cmd(args):
    """fun weather [rain|storm|cloudy|clear|real]: try the sky effects without waiting for real rain."""
    kind = arg(args, 0, "real")
    core.set_setting("weather_test", None if kind == "real" else kind)
    path = os.path.join(core.HOME, "weather.json")
    try:
        with open(path) as f:
            w = json.load(f)
    except (OSError, ValueError):
        w = {"temp": 25, "place": (core.settings().get("place") or {}).get("name", "home"), "is_day": True, "code": 0}
    if kind != "real":
        w.update({"kind": kind, "t": time.time()})
        with open(path, "w") as f:
            json.dump(w, f)
    print(f"  Weather set to {kind}. The sky updates within ~20 s.")


def listen_cmd(_args):
    if core.pet_post("/api/listen") is None:
        print("  Your pet isn't running. Start it with: fun-pet")


def place_cmd(args):
    if not args:
        p = core.settings().get("place")
        print(f"  📍 Your place: {p['name']}" if p else '  📍 No place set yet. Try: fun place "Nairobi"')
        return
    q = " ".join(args)
    try:
        hit = core.geocode(q)
    except Exception as e:  # network trouble of any kind
        print(f"  Couldn't look that up ({e}). Are you online?")
        return
    if not hit:
        print(f"  Hmm, I couldn't find “{q}”. Try a bigger nearby city.")
        return
    core.set_setting("place", {"name": hit["name"], "lat": hit["lat"], "lon": hit["lon"]})
    print(f"  📍 Set to {hit['name']}, {hit['country']}. The sky updates within ~20 min "
          "(or restart widgets: fun-widgets).")


def about_cmd(args):
    core.set_setting("about_me", " ".join(args)[:200] or None)
    print("  💙 Got it. Ricky will keep that in mind." if args else "  Cleared.")


def flavour_cmd(args):
    f = arg(args, 0)
    if f not in ("ghana", "none"):
        print(f"  Flavour is {core.settings().get('flavour') or 'none'}.  fun flavour ghana|none")
        return
    core.set_setting("flavour", None if f == "none" else f)
    print(f"  Flavour set to {f}.")


def dark_cmd(args):
    if arg(args, 0) not in ("on", "off"):
        print(f"  🌙 Dark mode is {'ON' if core.settings().get('dark', True) else 'OFF'}.  fun dark on|off")
        return
    core.apply_dark(args[0] == "on")
    print("  🌙 Dark mode ON: night sky, dark cards and pages." if args[0] == "on"
          else "  ☀️ Dark mode OFF: the sky follows the clock again.")


def tidy_cmd(args):
    from wibblet import sorter
    sub = arg(args, 0, "status")
    if sub == "undo":
        n = sorter.undo()
        print(f"  ↩️  Put {n} files back where they were." if n else "  Nothing to undo.")
    elif sub == "all":
        plan = sorter.plan(new_only=False)
        if not plan:
            print("  ✨ Downloads is already tidy!")
            return
        counts = {}
        for _, f in plan:
            counts[f] = counts.get(f, 0) + 1
        print(f"  🧹 This moves {len(plan)} files into folders inside {sorter.downloads()}:")
        print(f"     {sorter.describe(counts)}")
        if input("  Go? Nothing is deleted, and `fun tidy undo` puts them back [y/N] ").strip().lower() == "y":
            c = sorter.tidy(new_only=False)
            print(f"  ✅ Moved {sum(c.values())} files.")
    elif sub in ("on", "off"):
        core.set_setting("tidy", sub == "on")
        if sub == "on":
            sorter.since()
        print(f"  🧹 Auto-tidy for new downloads is {sub.upper()}.")
    else:
        new, allp = sorter.plan(True), sorter.plan(False)
        print(f"  🧹 Auto-tidy: {'ON' if sorter.enabled() else 'OFF'} (new downloads get sorted every 2 min)")
        print(f"     {len(new)} new files waiting · {len(allp)} files in total could be sorted")
        print("     fun tidy all  ·  fun tidy undo  ·  fun tidy on|off")


def journal_cmd(args):
    from wibblet.ai import brain
    if arg(args, 0) in ("on", "off"):
        core.set_setting("journal", args[0] == "on")
        print(f"  📝 Evening question is {args[0].upper()}.")
        return
    j = brain.journal()
    q = j["question"] if j else brain.journal_question()
    if j and j.get("answer"):
        print(f"  📝 {q}\n  {C['grey']}You said: {j['answer']}{C['off']}")
        if input("  Answer again? [y/N] ").strip().lower() != "y":
            return
    print(f"  📝 {C['pink']}{q}{C['off']}")
    try:
        ans = input("  ➜ ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if not ans:
        return
    brain.save_journal(q, ans)
    say(core.award(10, "evening journal 📝"))
    if brain.connected():
        try:
            print(f"  {C['cyan']}💙 Ricky:{C['off']} {brain.journal_reply(q, ans)}")
        except brain.BrainError:
            pass


def todo_line(t):
    d = t["days"]
    when = ("" if d is None else "  OVERDUE" if d < 0 else "  today" if d == 0
            else "  tomorrow" if d == 1 else f"  in {d}d")
    src = " 🤖" if t["source"] != "you" else ""
    col = C["pink"] if d is not None and d <= 0 else C["yellow"] if d is not None and d <= 2 else C["cyan"]
    return f"  {col}#{t['id']:<3}{C['off']} {t['text']}{C['grey']}{when}{src}{C['off']}"


def todo_cmd(args):
    sub = arg(args, 0, "list")
    if sub == "add" and len(args) > 1:
        words, due = args[1:], None
        if "--due" in words:
            k = words.index("--due")
            due, words = " ".join(words[k + 1:]), words[:k]
        it = core.add_todo(" ".join(words), due)
        print(f"  📝 Added #{it['id']}: {it['text']}" + (f"  (due {it['due']})" if it["due"] else ""))
        core.pet_post("/api/say", {"text": f"📝 New to-do: {it['text'][:50]}", "trick": "jump"}, timeout=1)
    elif sub == "done" and arg(args, 1).isdigit():
        hit, msgs = core.complete_todo(int(args[1]))
        print(f"  ✅ {hit['text']}" if hit else "  No open to-do with that number.")
        say(msgs)
    elif sub in ("rm", "remove") and arg(args, 1).isdigit():
        print("  🗑️ Removed." if core.remove_todo(int(args[1])) else "  No to-do with that number.")
    else:
        items = core.todos()
        if not items:
            print("  🎉 Nothing on your list! Add one:  fun todo add \"read chapter 4\" --due fri")
            return
        for t in items:
            print(todo_line(t))
        print(f"  {C['grey']}fun todo done N  ·  fun todo add \"...\" --due tomorrow{C['off']}")


def friends_cmd(args):
    from wibblet import friends
    sub = arg(args, 0, "status")
    if sub == "on":
        c = friends.code() or friends.set_code()
        core.set_setting("friends", True)
        print("  👋 Friends mode ON. Friends on the same Wi-Fi can send their Ricky to you.")
        print(f"     Your address: {C['cyan']}{friends.my_ip()}{C['off']}   Friend code: {C['yellow']}{c}{C['off']}")
        print("     Share the code only with friends (in person or a private chat).")
    elif sub == "off":
        core.set_setting("friends", False)
        print("  Friends mode OFF. Ricky stops listening for visits.")
    elif sub == "join" and len(args) > 1:
        core.set_setting("friends", True)
        print(f"  🤝 Joined friend code {friends.set_code(args[1])}. Friends mode ON.")
    elif sub == "name" and len(args) > 1:
        name = " ".join(args[1:])[:20]
        core.set_setting("friend_name", name)
        print(f"  Your Ricky will visit as: {name}")
    elif sub == "colour" and arg(args, 1) in friends.COLOUR_NAMES:
        core.set_setting("friend_colour", friends.COLOUR_NAMES.index(args[1]))
        print(f"  Your visiting Ricky is now {args[1]}! 🎨")
    else:
        on = friends.enabled()
        print(f"  👋 Friends mode: {'ON' if on else 'OFF'}"
              + (f"   address {friends.my_ip()}   code {friends.code()}" if on else ""))
        print("     fun friends on | off | join CODE | name NAME | colour " + "/".join(friends.COLOUR_NAMES))
        print('     fun visit ADDRESS "message"   send your Ricky to a friend')


def visit_cmd(args):
    from wibblet import friends
    if not args:
        print('  Usage: fun visit 192.168.1.23 "Hi from my desktop!"')
        return
    try:
        print(f"  🚶 Ricky is on his way... {friends.send_visit(args[0], ' '.join(args[1:]))}")
    except Exception as e:  # network trouble of any kind
        print(f"  {C['grey']}Couldn't visit: {e}{C['off']}")


def focus_cmd(_args):
    """Start the 25 min focus timer, or stop it if one is running."""
    signal_app(WIDGETS, "HUP")
    print("  🎯 Toggled the focus timer (look at the top bar)")


def chat_cmd(args):
    """`fun chat` opens the chat window; `fun chat ...` / `fun ask ...` asks right here."""
    if not args:
        signal_app(PET, "USR1")
        return
    ask_cmd(args)


def ask_cmd(args):
    from wibblet.ai import brain
    msg = " ".join(args).strip()
    if not msg:
        print('  Usage: fun ask "what should I focus on today?"')
        return
    hist = brain.load_chat()
    try:
        reply = brain.chat(hist, msg)
    except brain.BrainError as e:
        print(f"  {C['grey']}{e}{C['off']}")
        return
    brain.save_chat(hist + [("user", msg), ("model", reply)])
    print(f"  {C['cyan']}💙 Ricky:{C['off']} {reply}")


def write_cmd(args):
    from wibblet import writing
    if arg(args, 0) == "nudge" and arg(args, 1) in ("on", "off"):
        writing.set_prefs(nudge=args[1] == "on")
        print(f"  ✍️  Evening writing nudge {'on 🌙' if args[1] == 'on' else 'off'}")
        return
    if arg(args, 0) == "backup":
        if writing.lock_on():
            print("  🔒 Your writing is locked: make a backup from the page (⚙️ → Backup), after unlocking.")
            return
        out = os.path.expanduser(time.strftime("~/wibblet-writing-%Y-%m-%d.zip"))
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # never overwrite an old backup
        with os.fdopen(fd, "wb") as f:
            f.write(writing.export_zip())
        print(f"  💾 Saved every piece as Markdown in {out}")
        return
    if writing.lock_on():
        print("  ✍️  🔒 Your writing is locked with a passcode: opening it so you can unlock it.")
    else:
        s = writing.stats()
        print(f"  ✍️  {s['pieces']} pieces · {s['words']:,} words · 🔥 {s['streak']} day streak")
    print(f"  {C['grey']}Private: kept in {writing.root()} and never sent anywhere.{C['off']}")
    play = os.path.expanduser("~/.local/bin/fun-play")
    url = f"http://127.0.0.1:{os.environ.get('WIBBLET_PORT', '7777')}/write.html"
    open_quietly([play, "write"] if os.path.exists(play) else ["xdg-open", url])


def story_cmd(_args):
    i = core.story_info()
    print(f"  📖 Chapter {i['number']}: {i['title']}  ({i['emoji']} {i['place_name']})")
    print(f"     {bar(i['frac'] * 100)} {int(i['frac'] * 100)}% to {i['next_emoji']} {i['next_name']}")
    signal_app(WIDGETS, "WINCH")  # the widgets open the storybook


def boss_cmd(_args):
    b = core.boss_info()
    print(f"  {b['icon']} {b['name']}: HP {b['hp']}/{b['goal']} ({b['how']}), {b['days_left']} days left"
          + ("  DEFEATED 🏆" if b["beaten"] else ""))


# ---------------------------------------------------------------- dispatch
COMMANDS = {
    "status": lambda _a: status(), "s": lambda _a: status(),
    "greet": lambda _a: greet(),
    "water": lambda _a: quest_cmd("water"), "stretch": lambda _a: quest_cmd("stretch"),
    "tabs": lambda _a: quest_cmd("tabs"),
    "_commit": lambda _a: say(core.on_commit()),  # called by the git hook
    "arcade": arcade_cmd,
    "page": lambda _a: open_quietly(["xdg-open", "http://127.0.0.1:7777"]),
    "log": log_cmd,
    "unlocks": unlocks_cmd,
    "doodle": widgets_signal_cmd("USR1"), "splash": widgets_signal_cmd("USR2"),
    "mute": sounds_cmd(False), "unmute": sounds_cmd(True),
    "album": lambda _a: open_quietly([os.path.expanduser("~/.local/bin/fun-play"), "album"]),
    "weather": weather_cmd,
    "brain": brain_cmd,
    "phone": phone_cmd,
    "pet": pet_cmd,
    "voice": voice_cmd,
    "listen": listen_cmd,
    "review": review_cmd,
    "study": study_cmd,
    "do": lambda a: do_cmd(" ".join(a)),
    "undo": undo_cmd,
    "agents": agents_cmd, "agent": agents_cmd,
    "plugins": plugins_cmd, "plugin": plugins_cmd,
    "place": place_cmd,
    "about": about_cmd,
    "flavour": flavour_cmd,
    "dark": dark_cmd,
    "tidy": tidy_cmd,
    "journal": journal_cmd,
    "todo": todo_cmd, "todos": todo_cmd,
    "friends": friends_cmd,
    "visit": visit_cmd,
    "focus": focus_cmd,
    "chat": chat_cmd,
    "ask": ask_cmd,
    "write": write_cmd,
    "story": story_cmd,
    "boss": boss_cmd,
}


def main(argv):
    cmd = arg(argv, 1, "status")
    run = COMMANDS.get(cmd)
    if run is None:
        print(__doc__)
        return
    run(argv[2:])


if __name__ == "__main__":
    main(sys.argv)
