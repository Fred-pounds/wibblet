"""Phone reminders: off by default, only reminders, only when away, details can be hidden. Fake ntfy server."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from tests.base import WibbletTest
from wibblet import core
from wibblet import phone


class Fake(BaseHTTPRequestHandler):
    got = []

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        Fake.got.append({"path": self.path, "auth": self.headers.get("Authorization"),
                         "ua": self.headers.get("User-Agent"), "body": json.loads(self.rfile.read(n))})
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


class TestPhone(WibbletTest):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        super().setUp()
        Fake.got = []

    def on(self, **kw):
        phone.setup(self.url)
        phone._save(**kw)

    def test_off_by_default(self):
        self.assertEqual(phone.push("hi", "x", wait=True), (False, "phone reminders are off"))
        core.notify("💙 Ricky", "x", phone=True)
        self.assertEqual(Fake.got, [])

    def test_setup_and_send(self):
        self.on(away_only=False)
        c = phone.config()
        self.assertRegex(c["topic"], r"^ricky-[a-hjkmnp-z2-9]{15}$")
        self.assertNotEqual(c["topic"], phone.new_topic())
        self.assertEqual(phone.push("📚 Study time", "Sorting (45 min)", tags=["books"], wait=True), (True, ""))
        b = Fake.got[0]["body"]
        self.assertEqual((b["topic"], b["title"], b["message"], b["tags"]),
                         (c["topic"], "📚 Study time", "Sorting (45 min)", ["books"]))
        self.assertIsNone(Fake.got[0]["auth"])
        self.assertTrue(Fake.got[0]["ua"].startswith("Wibblet"))
        phone.save_token("tk_secret")
        phone.push("again", "y", wait=True)
        self.assertEqual(Fake.got[1]["auth"], "Bearer tk_secret")

    def test_details_off_hides_everything(self):
        self.on(away_only=False, details=False)
        phone.push("👋 Codex needs you in raven!", "Allow running: npm test?", wait=True)
        b = Fake.got[0]["body"]
        self.assertNotIn("raven", json.dumps(b))
        self.assertIn("reminder", b["message"])

    def test_only_when_away(self):
        self.on()
        phone.note_presence(10_000)  # 10 s idle: at the laptop
        self.assertEqual(phone.push("x", "y", wait=True), (False, "you're at the laptop"))
        phone.note_presence(400_000)  # 400 s idle
        self.assertTrue(phone.push("x", "y", wait=True)[0])
        self.assertTrue(phone.away(time.time()))
        self.assertFalse(phone.away(time.time() + 3600))  # Ricky stopped checking in: don't guess
        self.assertTrue(phone.push("x", "y", force=True, wait=True)[0])  # the test button always sends

    def test_no_repeats_and_daily_cap(self):
        self.on(away_only=False)
        self.assertTrue(phone.push("same", "msg", wait=True)[0])
        self.assertEqual(phone.push("same", "msg", wait=True), (False, "just sent that"))
        with mock.patch.object(phone, "DAILY_CAP", 3):
            phone.push("b", "1", wait=True)
            phone.push("c", "1", wait=True)
            self.assertEqual(phone.push("d", "1", wait=True), (False, "daily limit reached"))

    def test_reminders_go_xp_does_not(self):
        self.on(away_only=False)
        core.notify("🎉 Level 9!", "xp stuff")          # not a reminder
        core.notify("💙 Ricky", "Claude needs you", phone=True)
        time.sleep(0.3)
        self.assertEqual([g["body"]["message"] for g in Fake.got], ["Claude needs you"])

    def test_server_addresses(self):
        self.assertEqual(phone.check_server("https://ntfy.example.com/"), "https://ntfy.example.com")
        self.assertEqual(phone.check_server("http://192.168.1.9:8080"), "http://192.168.1.9:8080")
        for bad in ("http://ntfy.example.com", "ftp://x", "javascript:alert(1)", "ntfy.sh"):
            with self.assertRaises(ValueError, msg=bad):
                phone.check_server(bad)

    def test_unreachable_server_never_leaks(self):
        phone.setup("http://127.0.0.1:9")
        phone._save(away_only=False)
        phone.save_token("tk_secret")
        ok, why = phone.push("x", "y", wait=True)
        self.assertFalse(ok)
        self.assertNotIn("tk_secret", why)
        self.assertNotIn(phone.config()["topic"], why)
