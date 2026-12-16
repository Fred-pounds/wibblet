"""Voice: when to stop listening, engines (fake whisper.cpp and a fake cloud), and what you meant."""
import array
import json
import math
import os
import stat
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from tests.base import WibbletTest
from wibblet import core
from wibblet import voice


def tone(secs, amp=6000):
    n = int(voice.RATE * secs)
    return array.array("h", (int(amp * math.sin(2 * math.pi * 440 * i / voice.RATE)) for i in range(n))).tobytes()


def quiet(secs, amp=60):
    n = int(voice.RATE * secs)
    return array.array("h", ((amp if i % 2 else -amp) for i in range(n))).tobytes()


class FakeCloud(BaseHTTPRequestHandler):
    got = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        FakeCloud.got.append({"path": self.path, "auth": self.headers.get("Authorization"),
                              "ctype": self.headers.get("Content-Type"), "body": body})
        if b"whisper-fail" in body:
            self.send_response(401)
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"bad key gsk_abcdefghijklmnopqrstuvwxyz"}}')
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"text": " Remind me to call mum tomorrow. "}).encode())

    def log_message(self, *a):
        pass


class TestVoice(WibbletTest):
    def setUp(self):
        super().setUp()
        self.tmp = os.path.join(core.HOME, "test-scratch")
        os.makedirs(self.tmp)

    def test_endpointer(self):
        ep = voice.Endpointer()
        levels = [50] * 8 + [3000] * 10 + [60] * 20
        stops = [ep.feed(lv) for lv in levels]
        first = next(i for i, s in enumerate(stops) if s)
        self.assertEqual(stops[first], "done")
        self.assertAlmostEqual((first - 17) * 0.1, voice.SILENCE_END, delta=0.15)
        ep = voice.Endpointer()
        stops = [ep.feed(50) for _ in range(100)]
        self.assertEqual(next(s for s in stops if s), "nothing")
        ep = voice.Endpointer()
        self.assertEqual(next(s for s in (ep.feed(3000) if i > 4 else ep.feed(40) for i in range(400)) if s), "max")

    def test_mic_startup_pop_is_not_the_room(self):
        """Laptop mics often start with a big DC offset that drains away: it must not raise the bar."""
        pop = array.array("h", (int(-32000 * math.exp(-i / 4000)) for i in range(int(voice.RATE * 1.0)))).tobytes()
        pcm = pop + quiet(0.5, 300) + tone(1.0, 1500) + quiet(2.5, 300)
        ep = voice.Endpointer()
        why = None
        for i in range(0, len(pcm), voice.CHUNK):
            why = ep.feed(voice.level(pcm[i:i + voice.CHUNK]))
            if why:
                break
        self.assertEqual(why, "done")
        tidy = voice.tidy_audio(pcm)
        a = array.array("h")
        a.frombytes(tidy)
        self.assertLess(abs(sum(a[-8000:]) / 8000), 50)  # offset gone
        self.assertGreater(voice.level(tidy[int(1.7 * voice.RATE) * 2:][:voice.CHUNK]), 3000)  # quiet voice lifted

    def test_level_and_wav(self):
        self.assertLess(voice.level(quiet(0.1)), 100)
        self.assertGreater(voice.level(tone(0.1)), 3000)
        wav = voice.to_wav(tone(0.5))
        self.assertTrue(wav.startswith(b"RIFF") and b"WAVE" in wav[:12])

    def test_recording_stops_when_you_stop_talking(self):
        pcm = quiet(0.6) + tone(1.0) + quiet(3.0)
        src = os.path.join(self.tmp, "mic.raw")
        with open(src, "wb") as f:
            f.write(pcm)
        done = threading.Event()
        rec = voice.Recording(on_done=lambda r: done.set(), cmd=["cat", src]).start()
        self.assertTrue(done.wait(10))
        self.assertEqual(rec.why, "done")
        self.assertLess(len(rec.pcm), len(pcm))  # didn't need the trailing silence
        # a click stops it at once
        slow = ["sh", "-c", f"cat {src}; sleep 30"]
        done.clear()
        rec = voice.Recording(on_done=lambda r: done.set(), cmd=slow).start()
        time.sleep(0.3)
        rec.stop()
        self.assertTrue(done.wait(5))
        # a mic that dies
        done.clear()
        rec = voice.Recording(on_done=lambda r: done.set(), cmd=["true"]).start()
        self.assertTrue(done.wait(5))
        self.assertIn("microphone", rec.error)

    def test_no_engine_means_a_friendly_hint(self):
        self.assertEqual(voice.engine()[0], None)
        with self.assertRaises(voice.VoiceError) as e:
            voice.transcribe(tone(1))
        self.assertIn("fun voice setup", str(e.exception))
        self.assertEqual(voice.transcribe(b"\0" * 100), "")  # too short to bother

    def test_local_whisper_cpp(self):
        bindir = os.path.join(self.tmp, "bin")
        os.makedirs(bindir)
        fake = os.path.join(bindir, "whisper-cli")
        with open(fake, "w") as f:
            f.write("#!/bin/sh\nfor a; do case $a in *.wav) test -s $a && echo '  Hello   there. ';; esac; done\n")
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        os.makedirs(voice.VOICE_DIR, exist_ok=True)
        open(os.path.join(voice.VOICE_DIR, "ggml-base.bin"), "w").close()
        with mock.patch.dict(os.environ, {"PATH": bindir + os.pathsep + os.environ["PATH"]}):
            self.assertEqual(voice.engine(), ("local", "whisper.cpp"))
            self.assertEqual(voice.transcribe(tone(1)), "Hello there.")
        self.assertEqual(os.listdir(os.path.join(voice.VOICE_DIR, "tmp")), [])  # temp audio removed

    def test_cloud_only_when_allowed(self):
        srv = HTTPServer(("127.0.0.1", 0), FakeCloud)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        from wibblet.ai import providers
        providers.save_key("groq", "gsk_abcdefghijklmnopqrstuvwxyz")
        core.set_setting("brain_provider", "groq")
        url = f"http://127.0.0.1:{srv.server_port}/v1"
        with mock.patch.object(providers, "current", return_value="groq"), \
                mock.patch.dict(voice.CLOUD, {"groq": (url, "whisper-large-v3-turbo")}):
            self.assertEqual(voice.engine()[0], None)  # off until you say so
            voice.save(cloud=True)
            self.assertEqual(voice.engine(), ("cloud", "groq"))
            self.assertEqual(voice.transcribe(tone(1)), "Remind me to call mum tomorrow.")
            g = FakeCloud.got[-1]
            self.assertEqual(g["path"], "/v1/audio/transcriptions")
            self.assertEqual(g["auth"], "Bearer gsk_abcdefghijklmnopqrstuvwxyz")
            self.assertIn(b"whisper-large-v3-turbo", g["body"])
            self.assertIn(b"RIFF", g["body"])
            self.assertNotIn("gsk_", g["path"])
            with mock.patch.dict(voice.CLOUD, {"groq": (url, "whisper-fail")}):
                with self.assertRaises(voice.VoiceError) as e:
                    voice.transcribe(tone(1))
                self.assertNotIn("gsk_abc", str(e.exception))

    def test_route(self):
        r = voice.route("Remind me to call mum tomorrow.")
        self.assertEqual((r[0], r[1]), ("todo", "Call mum"))
        self.assertEqual(r[2], core.parse_due("tomorrow"))
        self.assertEqual(voice.route("add buy milk to my list")[:2], ("todo", "Buy milk"))
        self.assertEqual(voice.route("Remind me to submit the lab report on Friday")[1], "Submit the lab report")
        self.assertEqual(voice.route("can you find my CV")[:2], ("do", "find my CV"))
        self.assertEqual(voice.route("Please tidy up my downloads folder")[0], "do")
        self.assertEqual(voice.route("What's on today?"), ("chat", "What's on today?"))
        self.assertEqual(voice.route("add me to the group")[0], "chat")

    def test_clean_drops_whisper_ghosts(self):
        for ghost in ("[BLANK_AUDIO]", " (music) ", "Thank you for watching!", "...", ""):
            self.assertEqual(voice.clean(ghost), "", ghost)
        self.assertEqual(voice.clean("  hi   there "), "hi there")

    def test_speak_off_by_default(self):
        with mock.patch.object(voice.subprocess, "Popen") as p:
            self.assertFalse(voice.speak("hello"))
            p.assert_not_called()
            voice.save(speak=True)
            if voice.shutil.which("spd-say"):
                voice.speak("Hi <b>there</b> 💙")
                args = p.call_args[0][0]
                self.assertEqual(args[:2], ["spd-say", "--"])
                self.assertNotIn("<", args[2])
