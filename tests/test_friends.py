"""Friends mode: a signed visit is accepted, a wrong code is refused."""
import json
import socket
import time
import urllib.error
import urllib.request

from tests.base import WibbletTest
from wibblet import friends


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class TestFriends(WibbletTest):
    def setUp(self):
        super().setUp()
        friends._Handler.last.clear()
        friends.PORT = free_port()
        self.visits = []
        self.srv = friends.serve(self.visits.append)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def post(self, code, payload):
        body = json.dumps({"payload": payload, "sig": friends._sign(code, payload)}).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{friends.PORT}/visit", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def payload(self, **kw):
        return json.dumps({"name": "Ama", "level": 3, "col": 1, "msg": "hi!", "t": int(time.time()), **kw})

    def test_right_code_visits(self):
        friends.set_code("mango-drum-river-star")
        self.assertEqual(self.post("mango-drum-river-star", self.payload()), 200)
        self.assertEqual(self.visits[0]["name"], "Ama")

    def test_wrong_code_refused(self):
        friends.set_code("mango-drum-river-star")
        self.assertEqual(self.post("guess-guess-guess-guess", self.payload()), 403)
        self.assertEqual(self.visits, [])

    def test_old_visits_refused(self):
        friends.set_code("a-b-c-d")
        self.assertEqual(self.post("a-b-c-d", self.payload(t=int(time.time()) - 3600)), 403)
