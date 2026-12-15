"""My writing: your own pieces, private files, and a server that only lets its own page read them."""
import http.client
import json
import os
import stat
import threading
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from unittest import mock

from tests.base import WibbletTest
from tests.test_server import free_port
import core
import writing


class TestWriting(WibbletTest):
    def test_save_read_update(self):
        e = writing.save(body="Rain on the roof\nand on the hills", title="Rain", kind="poem", mood="🥰")
        self.assertEqual((e["kind"], e["title"], e["mood"], e["words"]), ("poem", "Rain", "🥰", 8))
        full = writing.read(e["id"])
        self.assertEqual(full["body"], "Rain on the roof\nand on the hills")
        writing.save(e["id"], body="Rain\n---\nnot a header", title="Rain, again", kind="poem")
        full = writing.read(e["id"])
        self.assertEqual((full["title"], full["body"]), ("Rain, again", "Rain\n---\nnot a header"))
        self.assertEqual(full["created"], e["created"])
        self.assertEqual([x["id"] for x in writing.entries()], [e["id"]])

    def test_unknown_kind_and_mood_are_cleaned_and_titles_cant_break_the_file(self):
        e = writing.save(body="x", title="line one\nkind: poem", kind="spell", mood="<b>")
        full = writing.read(e["id"])
        self.assertEqual((full["kind"], full["mood"], full["title"]), ("thought", "", "line one kind: poem"))

    def test_private_files(self):
        e = writing.save(body="secret")
        d = os.path.join(core.HOME, "writing")
        self.assertEqual(stat.S_IMODE(os.stat(d).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, e["id"] + ".md")).st_mode), 0o600)

    def test_ids_cannot_reach_other_files(self):
        for bad in ("../settings", "/etc/passwd", "x", ""):
            with self.assertRaises(ValueError):
                writing.read(bad)

    def test_empty_new_piece_is_not_saved(self):
        with self.assertRaises(ValueError):
            writing.save(body="   ")
        self.assertEqual(writing.entries(), [])

    def test_delete_and_bring_back(self):
        e = writing.save(body="oops")
        writing.delete(e["id"])
        self.assertEqual(writing.entries(), [])
        self.assertEqual([x["id"] for x in writing.entries(deleted=True)], [e["id"]])
        writing.restore(e["id"])
        self.assertEqual([x["id"] for x in writing.entries()], [e["id"]])

    def test_xp_once_a_day_for_fifty_words(self):
        self.assertEqual(writing.save(body="short")["msgs"], [])
        xp = core.read_state().get("xp", 0)
        writing.save(body="word " * 60)
        self.assertEqual(core.read_state()["xp"], xp + writing.WRITE_XP)
        writing.save(body="word " * 60)
        self.assertEqual(core.read_state()["xp"], xp + writing.WRITE_XP)

    def test_streak_counts_days_in_a_row(self):
        today = datetime.now()
        for days_ago in (0, 1, 2, 4):
            e = writing.save(body="hi")
            full = writing.read(e["id"])
            full["created"] = (today - timedelta(days=days_ago)).replace(microsecond=0).isoformat()
            with open(writing._path(e["id"]), "w") as f:
                f.write(writing._dump(full))
        s = writing.stats()
        self.assertEqual((s["pieces"], s["streak"]), (4, 3))


class TestWritingServer(WibbletTest):
    @classmethod
    def setUpClass(cls):
        from ricky import server
        cls.port = free_port()
        cls.patch = mock.patch.object(server, "PORT", cls.port)
        cls.patch.start()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", cls.port), server.StartPageHandler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.patch.stop()

    def req(self, method, path, headers=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": f"127.0.0.1:{self.port}", **(headers or {})}
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, (json.loads(data) if data else None)

    def test_only_its_own_page_can_read_or_write(self):
        writing.save(body="dear diary")
        self.assertEqual(self.req("GET", "/api/writing")[0], 403)  # another program, no token
        self.assertEqual(self.req("GET", "/api/writing", {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/writing/save", {"Origin": "https://evil.example"}, {"body": "x"})[0], 403)
        st, j = self.req("GET", "/api/writing", {"Sec-Fetch-Site": "same-origin"})
        self.assertEqual(st, 200)
        self.assertEqual(j["entries"][0]["preview"], "dear diary")

    def test_page_saves_opens_and_deletes(self):
        own = {"Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json"}
        st, e = self.req("POST", "/api/writing/save", own, {"title": "Hi", "body": "# Post\n\nHello **world**", "kind": "blog"})
        self.assertEqual((st, e["kind"]), (200, "blog"))
        st, full = self.req("GET", "/api/writing/" + e["id"], {"Sec-Fetch-Site": "same-origin"})
        self.assertEqual(full["body"], "# Post\n\nHello **world**")
        self.assertEqual(self.req("POST", f"/api/writing/{e['id']}/delete", own, {})[0], 200)
        self.assertEqual(self.req("GET", "/api/writing/" + e["id"], {"Sec-Fetch-Site": "same-origin"})[0], 404)
        self.assertEqual(self.req("GET", "/api/writing/..%2Fsettings", {"Sec-Fetch-Site": "same-origin"})[0], 404)
