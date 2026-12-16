"""Brain providers against a fake local server and a stand-in Anthropic SDK: no network, no real keys."""
import json
import os
import stat
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from tests.base import WibbletTest
from wibblet.ai import brain
from wibblet import core
from wibblet.ai import providers


class Fake(BaseHTTPRequestHandler):
    """Speaks just enough of the OpenAI and Gemini APIs. Records what it was sent."""
    seen = []
    status = 200

    def log_message(self, *a):
        pass

    def _send(self, obj, code=None):
        data = json.dumps(obj).encode()
        self.send_response(code or Fake.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        Fake.seen.append(("GET", self.path, dict(self.headers), None))
        if self.path.startswith("/v1/models"):
            return self._send({"data": [{"id": "text-embed-1"}, {"id": "big-model"}, {"id": "llama-3.3-70b-x"}]})
        if self.path.startswith("/gem/models"):
            return self._send({"models": [
                {"name": "models/gemini-9-flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-9-pro", "supportedGenerationMethods": ["generateContent"]}]})
        self._send({}, 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.seen.append(("POST", self.path, dict(self.headers), body))
        if Fake.status != 200:
            return self._send({"error": {"message": "nope"}})
        if self.path == "/v1/chat/completions":
            return self._send({"choices": [{"message": {"content": "<think>hmm</think>Hi from fake!"}}]})
        if self.path.startswith("/gem/models/"):
            return self._send({"candidates": [{"content": {"parts": [{"text": "thinking...", "thought": True},
                                                                      {"text": "Hi from Gemini!"}]}}]})
        self._send({}, 404)


class ProviderTest(WibbletTest):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        super().setUp()
        Fake.seen.clear()
        Fake.status = 200
        brain._cooldown[0] = 0
        brain._last_call[0] = 0
        self._patch = mock.patch.dict(providers.PROVIDERS, {
            "groq": {**providers.PROVIDERS["groq"], "base": self.url + "/v1"},
            "ollama": {**providers.PROVIDERS["ollama"], "base": self.url + "/v1"},
            "gemini": {**providers.PROVIDERS["gemini"], "base": self.url + "/gem"},
        })
        self._patch.start()

    def tearDown(self):
        self._patch.stop()


class TestKeys(ProviderTest):
    def test_keys_are_private_and_per_provider(self):
        providers.save_key("groq", "  gsk-test  ")
        self.assertEqual(providers.get_key("groq"), "gsk-test")
        self.assertIsNone(providers.get_key("openai"))
        mode = os.stat(os.path.join(providers.SECRETS, "groq.key")).st_mode
        self.assertEqual(stat.S_IMODE(mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(providers.SECRETS).st_mode), 0o700)
        providers.forget_key("groq")
        self.assertIsNone(providers.get_key("groq"))

    def test_old_gemini_installs_still_connected(self):
        self.assertFalse(brain.connected())
        providers.save_key("gemini", "AIza-test")
        self.assertEqual(providers.current(), "gemini")
        self.assertTrue(brain.connected())

    def test_local_needs_no_key(self):
        core.set_setting("brain_provider", "ollama")
        self.assertTrue(brain.connected())


class TestOpenAICompatible(ProviderTest):
    def test_connect_picks_a_chat_model_and_sends_key_in_header(self):
        m = brain.connect("groq", "gsk-secret")
        self.assertEqual(m, "llama-3.3-70b-x")  # preferred, and the embedding model is skipped
        self.assertEqual(providers.current(), "groq")
        method, path, headers, body = Fake.seen[-1]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer gsk-secret")
        self.assertNotIn("gsk-secret", path)  # never in the URL
        self.assertNotIn("Python-urllib", headers.get("User-Agent", ""))  # Groq's firewall blocks it
        self.assertEqual(body["messages"][0]["role"], "system")

    def test_generate_strips_local_thinking_and_maps_roles(self):
        core.set_setting("brain_provider", "ollama")
        out = brain.generate("sys", [("user", "hi"), ("model", "hello"), ("user", "again")])
        self.assertEqual(out, "Hi from fake!")
        roles = [m["role"] for m in Fake.seen[-1][3]["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant", "user"])
        self.assertNotIn("Authorization", Fake.seen[-1][2])  # local: no key sent

    def test_rejected_key_is_a_friendly_error(self):
        Fake.status = 401
        with self.assertRaises(brain.BrainError) as e:
            brain.connect("groq", "bad")
        self.assertIn("key", str(e.exception))
        self.assertIsNone(providers.get_key("groq"))  # a bad key is not saved

    def test_rate_limit_rests_the_brain(self):
        core.set_setting("brain_provider", "ollama")
        Fake.status = 429
        with self.assertRaises(brain.BrainError):
            brain.generate("s", [("user", "x")])
        with self.assertRaises(brain.BrainError) as e:
            brain.generate("s", [("user", "x")])
        self.assertIn("resting", str(e.exception))


class TestGemini(ProviderTest):
    def test_gemini_picks_flash_and_skips_thoughts(self):
        m = brain.connect("gemini", "AIza-secret")
        self.assertEqual(m, "gemini-9-flash")
        method, path, headers, body = Fake.seen[-1]
        self.assertEqual(headers["X-Goog-Api-Key"], "AIza-secret")
        self.assertNotIn("AIza-secret", path)
        self.assertEqual(brain.generate("s", [("user", "x")]), "Hi from Gemini!")


class TestClaude(ProviderTest):
    def fake_sdk(self, reply="Hi from Claude!", stop="end_turn"):
        sdk = types.ModuleType("anthropic")
        calls = []

        class Err(Exception):
            pass

        for name in ("AuthenticationError", "PermissionDeniedError", "NotFoundError", "RateLimitError",
                     "APIStatusError", "APITimeoutError", "APIConnectionError"):
            setattr(sdk, name, type(name, (Err,), {}))

        class Messages:
            def create(self, **kw):
                calls.append(kw)
                return types.SimpleNamespace(stop_reason=stop, content=[
                    types.SimpleNamespace(type="thinking", text=""), types.SimpleNamespace(type="text", text=reply)])

        class Client:
            def __init__(self, **kw):
                calls.append({"client": kw})
                self.messages = Messages()
                self.beta = types.SimpleNamespace(messages=Messages())

        sdk.Anthropic = Client
        return sdk, calls

    def test_claude_through_the_sdk(self):
        sdk, calls = self.fake_sdk()
        with mock.patch.dict(sys.modules, {"anthropic": sdk}):
            m = brain.connect("claude", "sk-ant-test")
            out = brain.generate("sys", [("user", "hi"), ("model", "yo"), ("user", "ok")])
        self.assertEqual(m, "claude-opus-5-5")
        self.assertEqual(out, "Hi from Claude!")
        req = calls[-1]
        self.assertEqual(calls[-2]["client"]["api_key"], "sk-ant-test")
        self.assertEqual([x["role"] for x in req["messages"]], ["user", "assistant", "user"])
        self.assertEqual(req["system"], "sys")
        self.assertNotIn("temperature", req)
        self.assertEqual(req["fallbacks"], "default")

    def test_claude_refusal_is_an_error(self):
        sdk, _ = self.fake_sdk(reply="", stop="refusal")
        core.set_setting("brain_provider", "claude")
        providers.save_key("claude", "sk-ant-test")
        with mock.patch.dict(sys.modules, {"anthropic": sdk}):
            with self.assertRaises(brain.BrainError):
                brain.generate("s", [("user", "x")])

    def test_missing_sdk_explains_how_to_install(self):
        with mock.patch.dict(sys.modules, {"anthropic": None}):
            with self.assertRaises(brain.BrainError) as e:
                providers.call("claude", "s", [("user", "x")], k="k", model_name="claude-opus-5-5")
        self.assertIn("pip install", str(e.exception))


class TestPastedKeys(ProviderTest):
    def test_key_is_pulled_out_of_a_pasted_curl_example(self):
        fake = "gsk_" + "A1b2C3d4" * 6
        pasted = ('curl https://api.groq.com/openai/v1/chat/completions -s \\\n-H "Content-Type: application/json" '
                  f'\\\n-H "Authorization: Bearer {fake}" -d \'{{"model": "x"}}\'')
        self.assertEqual(providers.clean_key(pasted), fake)
        self.assertEqual(providers.clean_key(f"  '{fake}'  "), fake)
        self.assertEqual(providers.clean_key("Bearer abc123"), "abc123")
        with self.assertRaises(brain.BrainError):
            providers.clean_key("this is not a key at all")

    def test_errors_never_show_the_key(self):
        fake = "gsk_" + "Z9y8X7w6" * 6
        Fake.status = 401
        with self.assertRaises(brain.BrainError) as e:
            brain.connect("groq", f"Authorization: Bearer {fake}")
        self.assertNotIn(fake, str(e.exception))
        self.assertNotIn(fake, providers.scrub(f"bad header Bearer {fake}", None))
