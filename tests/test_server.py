"""Ricky's local server only obeys its own pages and local programs that know the token."""
import http.client
import json
import socket
import threading
from http.server import ThreadingHTTPServer

from tests.base import WibbletTest
from wibblet import core


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class TestServerGuards(WibbletTest):
    @classmethod
    def setUpClass(cls):
        from wibblet.pet import server
        cls.server_mod = server
        cls.port = free_port()
        server.PORT = cls.port
        cls.srv = ThreadingHTTPServer(("127.0.0.1", cls.port), server.StartPageHandler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def req(self, method, path, headers=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": f"127.0.0.1:{self.port}"}
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data, r

    def add(self, headers):
        return self.req("POST", "/api/todo/add", {"Content-Type": "application/json", **headers}, {"text": "hi"})[0]

    def test_own_page_can_read_and_write(self):
        self.assertEqual(self.req("GET", "/api/todos")[0], 200)
        self.assertEqual(self.add({"Origin": f"http://127.0.0.1:{self.port}"}), 200)
        self.assertEqual(self.add({"Sec-Fetch-Site": "same-origin"}), 200)

    def test_programs_need_the_token(self):
        self.assertEqual(self.add({}), 403)
        self.assertEqual(self.add({"X-Wibblet-Token": "guess"}), 403)
        self.assertEqual(self.add({"X-Wibblet-Token": core.api_token()}), 200)

    def test_other_websites_are_refused(self):
        self.assertEqual(self.add({"Origin": "https://evil.example"}), 403)
        self.assertEqual(self.add({"Origin": "null"}), 403)
        # a valid token doesn't help a web page from another origin
        self.assertEqual(self.add({"Origin": "https://evil.example", "X-Wibblet-Token": core.api_token()}), 403)

    def test_dns_rebinding_cannot_read(self):
        status, _, _ = self.req("GET", "/api/todos", {"Host": f"evil.example:{self.port}"})
        self.assertEqual(status, 403)
        self.assertEqual(self.add({"Host": f"evil.example:{self.port}", "X-Wibblet-Token": core.api_token()}), 403)

    def test_pages_cannot_be_framed(self):
        _, _, r = self.req("GET", "/api/state")
        self.assertEqual(r.getheader("X-Frame-Options"), "DENY")

    def test_token_file_is_private(self):
        import os
        import stat
        core.api_token()
        self.assertEqual(stat.S_IMODE(os.stat(core.TOKEN_FILE).st_mode), 0o600)
