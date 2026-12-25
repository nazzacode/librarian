#!/usr/bin/env python3
"""Sync, covers and the web server. Stdlib only; Readwise is never called.   python3 tests/test_app.py"""
import http.client, json, os, pathlib, sys, tempfile, threading, time, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.update(LIBRARY_SYNC_MIN="0", LIBRARY_HOSTS="library.example")
for k in ("LIBRARIAN_LIVE", "LIBRARIAN_UPLOAD"):
    os.environ.pop(k, None)
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
import images, moved, server, sync  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402

TMP = pathlib.Path(tempfile.mkdtemp(prefix="library-test-"))


class Sync(unittest.TestCase):
    def setUp(self):
        self.was = sync.SNAP, sync.STATE, sync.BUILT, sync.build, sync.fetch_library.fetch_all, sync.fetch_library.TOKEN_PATH
        d = pathlib.Path(tempfile.mkdtemp(dir=TMP))
        sync.SNAP, sync.STATE, sync.BUILT = d / "library.json", d / "sync.json", d / "library.js"
        (d / "token").write_text("t")
        sync.fetch_library.TOKEN_PATH = d / "token"
        self.builds, self.asked, self.rows = 0, [], [{"id": str(i), "t": 0} for i in range(4)]

        def build():
            self.builds += 1
            sync.BUILT.write_text("x")

        def fetch(token, log=None, **params):
            self.asked.append(params)
            return self.rows
        sync.build, sync.fetch_library.fetch_all = build, fetch

    def tearDown(self):
        sync.SNAP, sync.STATE, sync.BUILT, sync.build, sync.fetch_library.fetch_all, sync.fetch_library.TOKEN_PATH = self.was

    def test_first_full_then_changes_only(self):
        self.assertTrue(sync.now()["full"])
        self.rows = [{"id": "1", "t": 9}, {"id": "new", "t": 1}]
        r = sync.now()
        self.assertFalse(r["full"])
        self.assertIn("updatedAfter", self.asked[1])
        kept = {x["id"]: x["t"] for x in json.loads(sync.SNAP.read_text())}
        self.assertEqual(kept, {"0": 0, "1": 9, "2": 0, "3": 0, "new": 1})

    def test_nothing_new_builds_nothing(self):
        sync.now()
        self.rows = []
        sync.now()
        self.assertEqual(self.builds, 1)

    def test_daily_full_read_drops_deleted(self):
        sync.now()
        sync.STATE.write_text(json.dumps({"since": time.time(), "full": time.time() - 2 * sync.DAY}))
        self.rows = self.rows[:3]
        self.assertEqual(sync.now()["docs"], 3)

    def test_short_answer_is_refused(self):
        sync.now()
        self.rows = self.rows[:1]
        with self.assertRaises(RuntimeError):
            sync.now(full=True)
        self.assertEqual(len(json.loads(sync.SNAP.read_text())), 4)


class Covers(unittest.TestCase):
    def test_kind_by_content(self):
        self.assertEqual([images.kind(x) for x in (b"\xff\xd8\xff\xe0", b"\x89PNG\r\n", b"RIFF0000WEBP", b"<?xml version='1.0'?><svg>", b"<html>", b"push graphic-context")],
                         ["jpeg", "png", "webp", "rsvg", None, None])

    def test_only_web_addresses(self):
        self.assertIsNone(images.get("file:///etc/passwd", 320))


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def ask(self, path, method="GET", body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=5)
        c.request(method, path, body, {"Host": "library.example", **{k.replace("_", "-"): v for k, v in headers.items()}})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()

    def test_pages(self):
        for path in ("/", "/app.js", "/sw.js", "/manifest.webmanifest", "/icons/192.png"):
            self.assertEqual(self.ask(path)[0], 200, path)

    def test_unchanged_file_is_304(self):
        tag = self.ask("/app.js", Accept_Encoding="gzip")[1]["ETag"]
        self.assertEqual(self.ask("/app.js", If_None_Match=tag)[0], 304)

    def test_only_front_end_files(self):
        for path in ("/server.py", "/data/", "/../data/wanted.json", "/%2e%2e/README.md", "/nope.js"):
            self.assertEqual(self.ask(path)[0], 404, path)

    def test_a_fetched_book_can_be_opened(self):
        import wanted
        was = wanted.FILE, wanted.INBOX
        wanted.FILE, wanted.INBOX = TMP / "wanted.json", TMP / "inbox"
        wanted.INBOX.mkdir(exist_ok=True)
        (wanted.INBOX / "A Book.epub").write_bytes(b"PK the book")
        (TMP / "secret.epub").write_bytes(b"PK not yours")
        try:
            wanted.save([{"id": "in", "title": "A Book", "status": "inbox", "path": str(wanted.INBOX / "A Book.epub")}, {"id": "out", "title": "B", "status": "inbox", "path": str(wanted.INBOX / "../secret.epub")}])
            code, head, data = self.ask("/api/file?id=in")
            self.assertEqual((code, head["Content-Type"], data), (200, "application/epub+zip", b"PK the book"))
            self.assertIn("A%20Book.epub", head["Content-Disposition"])
            for path in ("/api/file?id=out", "/api/file?id=nope", "/api/file/cover?id=in"):   # outside the inbox · unknown · no picture inside
                self.assertEqual(self.ask(path)[0], 404, path)
        finally:
            wanted.FILE, wanted.INBOX = was

    def test_strangers_refused(self):
        self.assertEqual(self.ask("/", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("/api/sync", "POST", "{}", Content_Type="application/json", Origin="https://evil.example")[0], 403)
        self.assertEqual(self.ask("/api/sync", "POST", "{}", Content_Type="text/plain")[0], 403)



class Moved(unittest.TestCase):
    """The old desktop address: sends you on, and makes a page still open there reload."""
    def test_old_address(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), moved.Moved)
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def ask(path):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
            c.request("GET", path)
            r = c.getresponse()
            return r.status, r.read().decode()
        self.assertIn(moved.TO, ask("/")[1])
        self.assertEqual(json.loads(ask("/api/health")[1])["build"], "moved")
        self.assertEqual(ask("/app.js")[0], 404)   # nothing of the old app is served, so no copy of it is kept
        srv.shutdown()


if __name__ == "__main__":
    unittest.main()
