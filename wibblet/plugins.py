"""Wibblet plugins: small Python add-ons that give Ricky new quests, lines, cards and reactions.

A plugin is a folder ~/.wibblet/plugins/<name>/ with a plugin.py that may define any of:

    QUESTS = [{"id": "water_plants", "name": "Water the plants", "icon": "🪴", "goal": 1, "xp": 20}]
    LINES = ["Did you know octopuses have three hearts? 🐙"]

    def on_event(event, data):          # "start", "todo_done", "quest_done", "level_up", "commit",
        if event == "level_up":         # "test_pass", "test_fail", "cmd_fail", "long_done",
                                        # "agent_done", "agent_needs_you" (data: agent, what, project)
            return f"Level {data['level']}! 🎉"   # return text for Ricky to say, or None

    def cards():                        # desktop widget cards (see wibblet/widgets/card.py)
        from wibblet.widgets.card import Widget
        class MyCard(Widget):
            id, title = "hello", "👋  Hello"
            def draw(self, cr, t):
                self.frame(cr)
        return [MyCard]

Plugins are code that runs as you, so each one stays OFF until you turn it on:
    fun plugins                 list them
    fun plugins add FOLDER      copy a plugin in (asks before turning it on)
    fun plugins on|off NAME
A plugin that raises an error is skipped and logged to ~/.wibblet/plugins.log; Ricky keeps going.
See examples/plugins/hello for a complete one. Plugins written before the code moved into the wibblet
package (`from ui.card import Widget`, `import core`) keep working: see legacy.py.
"""
import importlib.util
import os
import re
import threading
import time
import traceback

from wibblet import core, legacy

DIR = os.path.join(core.HOME, "plugins")
LOG = os.path.join(core.HOME, "plugins.log")
EVENTS = ("start", "todo_done", "quest_done", "level_up", "commit", "test_pass", "test_fail", "cmd_fail",
          "long_done", "agent_done", "agent_needs_you")
_cache = {"key": None, "mods": {}}
_lock = threading.Lock()


def _log(name, what):
    try:
        with open(LOG, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{name}] {what}\n{traceback.format_exc()[-1500:]}\n")
    except OSError:
        pass


def available():
    try:
        return sorted(n for n in os.listdir(DIR) if re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", n)
                      and os.path.isfile(os.path.join(DIR, n, "plugin.py")))
    except OSError:
        return []


def enabled():
    on = core.settings().get("plugins") or []
    return [n for n in available() if n in on]


def set_enabled(name, on):
    cur = [n for n in (core.settings().get("plugins") or []) if n != name]
    core.set_setting("plugins", cur + ([name] if on else []))


def load():
    """The enabled plugins as {name: module}. Reloads when the list or a plugin file changes."""
    names = enabled()
    key = tuple((n, os.path.getmtime(os.path.join(DIR, n, "plugin.py"))) for n in names)
    with _lock:
        if key == _cache["key"]:
            return _cache["mods"]
        mods = {}
        if names:
            legacy.install()  # old plugins may still use the pre-package module names
        for n in names:
            try:
                spec = importlib.util.spec_from_file_location(f"wibblet_plugin_{n.replace('-', '_')}",
                                                              os.path.join(DIR, n, "plugin.py"))
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                mods[n] = mod
            except Exception:
                _log(n, "couldn't load")
        _cache["key"], _cache["mods"] = key, mods
        return mods


def quests():
    """Extra quests (always ticked by hand with +1). Ids become '<plugin>.<id>'."""
    out = []
    for n, m in load().items():
        try:
            for q in getattr(m, "QUESTS", [])[:10]:
                qid = re.sub(r"[^a-z0-9_]", "_", str(q["id"]).lower())[:30]
                out.append({"id": f"{n}.{qid}", "name": str(q["name"])[:40], "icon": str(q.get("icon", "🧩"))[:4],
                            "goal": max(1, min(20, int(q.get("goal", 1)))),
                            "xp": max(5, min(60, int(q.get("xp", 20)))), "manual": True, "plugin": n})
        except Exception:
            _log(n, "bad QUESTS")
    return out


def lines():
    out = []
    for n, m in load().items():
        try:
            out += [str(x)[:120] for x in getattr(m, "LINES", [])[:50] if str(x).strip()]
        except Exception:
            _log(n, "bad LINES")
    return out


def cards():
    """Widget card classes from plugins. Ids become '<plugin>.<id>'."""
    from wibblet.widgets.card import Widget
    out = []
    for n, m in load().items():
        fn = getattr(m, "cards", None)
        if not callable(fn):
            continue
        try:
            for cls in fn()[:3]:
                if isinstance(cls, type) and issubclass(cls, Widget):
                    if not str(cls.id).startswith(n + "."):
                        cls.id = f"{n}.{cls.id}"
                    out.append(cls)
        except Exception:
            _log(n, "cards() failed")
    return out


def emit(event, say=None, wait=False, **data):
    """Tell plugins something happened. Text they return is said by Ricky. Runs in the background
    so a slow plugin never freezes Ricky (wait=True is for tests)."""
    mods = load()
    if not mods:
        return

    def run():
        for n, m in mods.items():
            fn = getattr(m, "on_event", None)
            if not callable(fn):
                continue
            try:
                r = fn(event, dict(data))
            except Exception:
                _log(n, f"on_event({event}) failed")
                continue
            if isinstance(r, str) and r.strip():
                (say or (lambda t: core.pet_post("/api/say", {"text": t, "trick": "jump"}, timeout=2)))(r.strip()[:160])
    if wait:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()
