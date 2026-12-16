"""Hands-free: the "Hey Ricky" wake word and the talk shortcut."""
import json
import os
import stat
import sys
import time
from unittest import mock

from tests.base import WibbletTest
from tests.test_voice import quiet, tone
from wibblet import core
from wibblet import voice
from wibblet import voice_dsp

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wake_listener  # noqa: E402


def read_json(path):
    with open(path) as f:
        return json.load(f)

FAKE_GSETTINGS = r'''#!/usr/bin/env python3
import json, os, sys
db = os.environ["FAKE_GS"]
d = {}
if os.path.exists(db):
    with open(db) as f:
        d = json.load(f)
cmd, schema, key = sys.argv[1], sys.argv[2], sys.argv[3]
k = schema + " " + key
if cmd == "get":
    print(d.get(k, "@as []" if key == "custom-keybindings" else "''"))
elif cmd == "set":
    d[k] = sys.argv[4]
elif cmd == "reset":
    d.pop(k, None)
with open(db, "w") as f:
    json.dump(d, f)
'''


class TestWakeWord(WibbletTest):
    def test_match(self):
        names = ["Ricky"]
        m = voice_dsp.wake_match
        self.assertEqual(m("Hey Ricky.", names), (True, ""))
        self.assertEqual(m("Hey Ricky, remind me to call mum.", names), (True, "remind me to call mum"))
        self.assertEqual(m(" hi Rikki!", names)[0], True)
        self.assertEqual(m("Ricky, what's on today?", names), (True, "what's on today"))
        self.assertEqual(m("Okay Ricky's here", names)[0], True)
        for no in ("I told Ricky yesterday", "hey there", "", "the tricky part", "Hey, can you pass that"):
            self.assertFalse(m(no, names)[0], no)
        self.assertTrue(m("Hey Mochi!", ["Mochi", "Ricky"])[0])
        self.assertFalse(m("hey pop", ["Pip"])[0])  # short names must match exactly
        self.assertTrue(m("hey pip", ["Pip"])[0])

    def test_bursts(self):
        cut = wake_listener.Bursts()
        pcm = quiet(1.0, 200) + tone(1.2, 3000) + quiet(1.5, 200) + tone(0.1, 3000) + quiet(1.0, 200)
        out = []
        for i in range(0, len(pcm), voice_dsp.CHUNK):
            b = cut.feed(pcm[i:i + voice_dsp.CHUNK])
            if b:
                out.append(len(b) / (voice_dsp.RATE * 2))
        self.assertEqual(len(out), 1)  # the 0.1 s click is too short to bother the model
        self.assertAlmostEqual(out[0], 1.2 + 0.3 + wake_listener.END_QUIET, delta=0.25)

    def test_pet_acts_on_a_wake(self):
        import wibblet.pet  # noqa: F401
        from wibblet.pet import voice_ui
        pet = mock.Mock(recording=None, mode="idle")
        w = voice_ui.Wake(pet)
        w.on_message({"wake": True, "text": "remind me to water the plants tomorrow"})
        todos = core.list_todos() if hasattr(core, "list_todos") else core.todos()
        self.assertTrue(any("Water the plants" in t["text"] for t in todos))
        with mock.patch.object(voice_ui, "listen") as listen:
            w.on_message({"wake": True, "text": ""})  # within 2 s of the last one: ignored
            listen.assert_not_called()
            w.last_heard = 0
            w.on_message({"wake": True, "text": ""})
            listen.assert_called_once_with(pet)
            pet.recording = object()  # already listening: a wake changes nothing
            w.last_heard = 0
            w.on_message({"wake": True, "text": ""})
            self.assertEqual(listen.call_count, 1)

    def test_supervisor_runs_only_when_on(self):
        import wibblet.pet  # noqa: F401
        from wibblet.pet import voice_ui
        pet = mock.Mock(recording=None, mode="idle")
        w = voice_ui.Wake(pet)
        fake = [sys.executable, "-c", "import time, json; print(json.dumps({'ready': True}), flush=True); time.sleep(30)"]
        with mock.patch.object(voice, "wake_ready", return_value=True), \
                mock.patch.object(voice, "wake_command", return_value=fake):
            w.sync()
            self.assertIsNone(w.proc)  # off by default
            voice.save(wake=True)
            w.sync()
            self.assertIsNotNone(w.proc)
            p = w.proc
            w.sync()
            self.assertIs(w.proc, p)  # still running: left alone
            voice.save(wake=False)
            w.sync()
            self.assertIsNone(w.proc)
            self.assertIsNotNone(p.poll())  # really stopped
            # a listener that keeps dying gets switched off, with a word to you
            voice.save(wake=True)
            with mock.patch.object(voice, "wake_command", return_value=["false"]):
                for _ in range(5):
                    w.sync()
                    time.sleep(0.2)
            self.assertFalse(voice.config()["wake"])
            self.assertIn("wake.log", pet.say.call_args[0][0])

    def test_hotkey(self):
        bindir = os.path.join(core.HOME, "fakebin")
        os.makedirs(bindir)
        gs = os.path.join(bindir, "gsettings")
        with open(gs, "w") as f:
            f.write(FAKE_GSETTINGS)
        os.chmod(gs, os.stat(gs).st_mode | stat.S_IEXEC)
        db = os.path.join(core.HOME, "gs.json")
        doodle = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/wibblet-doodle/"
        with open(db, "w") as f:
            json.dump({f"{voice.KEYS} custom-keybindings": str([doodle])}, f)
        env = {"PATH": bindir + os.pathsep + os.environ["PATH"], "FAKE_GS": db}
        with mock.patch.dict(os.environ, env):
            self.assertFalse(voice.hotkey_on())
            voice.set_hotkey(True)
            self.assertTrue(voice.hotkey_on())
            d = read_json(db)
            self.assertEqual(eval(d[f"{voice.KEYS} custom-keybindings"]), [doodle, voice.KB])
            self.assertEqual(d[f"{voice.KEYS}.custom-keybinding:{voice.KB} binding"], "<Super><Alt>r")
            self.assertTrue(d[f"{voice.KEYS}.custom-keybinding:{voice.KB} command"].endswith("fun listen"))
            voice.set_hotkey(True)  # twice: still one entry
            self.assertEqual(eval(read_json(db)[f"{voice.KEYS} custom-keybindings"]), [doodle, voice.KB])
            voice.set_hotkey(False)
            d = read_json(db)
            self.assertEqual(eval(d[f"{voice.KEYS} custom-keybindings"]), [doodle])  # the doodle key stays
            self.assertNotIn(f"{voice.KEYS}.custom-keybinding:{voice.KB} binding", d)
