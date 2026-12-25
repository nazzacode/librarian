#!/usr/bin/env python3
"""Back-end tests. Stdlib only; nothing leaves this machine (Open Library and Readwise are local stand-ins) and the real
wanted list, outbox and catalogue are never opened.   python3 tests/test_backend.py"""
import io, json, os, pathlib, sys, tempfile, threading, time, unittest, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TMP = pathlib.Path(tempfile.mkdtemp(prefix="librarian-test-"))
os.environ.update(LIBRARIAN_WANTED=str(TMP / "wanted.json"), LIBRARIAN_OUTBOX=str(TMP / "outbox.jsonl"),
                  LIBRARIAN_CATALOGUE=str(TMP / "catalogue.sqlite"), LIBRARIAN_INBOX=str(TMP / "inbox"))
for k in ("LIBRARIAN_LIVE", "LIBRARIAN_UPLOAD", "LIBRARIAN_TOKEN_FILE", "LIBRARIAN_UPLOAD_MODE", "LIBRARIAN_FETCH_CMD"):
    os.environ.pop(k, None)
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]

SEEN = []   # every request the stand-in servers receive


class Mock(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):   # Reader: POST /api/v3/save/
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(("POST", self.path, self.headers.get("Authorization"), body))
        if self.headers.get("Authorization") != "Token mock-token":
            return self.reply(401, {"detail": "Invalid token"})
        self.reply(201, {"id": "01mock", "url": "https://read.readwise.io/new/read/01mock"})

    def do_PATCH(self):  # Reader: PATCH /api/v3/update/<id>/
        if self.path.endswith("/busy/") and not any(s[1] == self.path for s in SEEN):   # too many changes a minute
            SEEN.append(("429", self.path, None, None))
            self.send_response(429); self.send_header("Retry-After", "0"); self.send_header("Content-Length", "0"); self.end_headers()
            return self.rfile.read(int(self.headers["Content-Length"]))
        SEEN.append(("PATCH", self.path, self.headers.get("Authorization"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        self.reply(200, {"id": "01mock"})

    def do_GET(self):    # Open Library: /search.json
        SEEN.append(("GET", self.path, None, None))
        docs = [{"key": "/works/OL1W", "title": "Say Nothing: A True Story", "author_name": ["Patrick Radden Keefe"], "first_publish_year": 2018, "edition_count": 30, "cover_i": 7},
                {"key": "/works/OL2W", "title": "Empire of Pain", "author_name": ["Patrick Radden Keefe"], "first_publish_year": 2021, "edition_count": 20},
                {"key": "/works/OL3W", "title": "Chatter", "author_name": ["Patrick Radden Keefe"], "first_publish_year": 2005, "edition_count": 6},
                {"key": "/works/OL4W", "title": "Say Nothing", "author_name": ["Keefe, Patrick Radden"], "first_publish_year": 2019, "edition_count": 2},
                {"key": "/works/OL5W", "title": "A stray pamphlet", "author_name": ["Patrick Radden Keefe"], "edition_count": 1},
                {"key": "/works/OL6W", "title": "Summary of Say Nothing", "author_name": ["Somebody Else"], "edition_count": 3},
                {"key": "/works/OL7W", "title": "No digas nada", "author_name": ["Patrick Radden Keefe"], "language": ["spa"], "edition_count": 4}]
        self.reply(200, {"docs": docs})

    def log_message(self, *a):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Mock)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{server.server_port}"
os.environ.update(LIBRARIAN_READWISE_API=BASE, LIBRARIAN_OPENLIBRARY=BASE)

import catalogue, changes, fake_fetcher, paths, providers, similar, sync, upload, wanted  # noqa: E402

catalogue.LIBRARY = TMP / "library.js"
catalogue.LIBRARY.write_text("window.LIB = " + json.dumps({"docs": [
    {"id": "d1", "t": "Empire of Pain: The Secret History of the Sackler Dynasty", "a": "Patrick Radden Keefe", "kind": "book", "loc": "archive", "p": 1, "y": 2021, "img": ""},
    {"id": "d2", "t": "War and Peace", "a": "Leo Tolstoy", "kind": "book", "loc": "later", "p": 0, "y": 1869, "img": ""}]}) + ";\n")
wanted.start = lambda: None   # no background fetching in tests
outbox = lambda: [json.loads(l) for l in (TMP / "outbox.jsonl").read_text().splitlines()] if (TMP / "outbox.jsonl").exists() else []


class Catalogue(unittest.TestCase):
    def test_1_search_is_local_and_marked(self):
        db = catalogue.connect()
        catalogue.seed_library(db)
        catalogue.upsert(db, dict(title="War and Peace", author="Leo Tolstoy", se="/ebooks/leo-tolstoy/war-and-peace/louise-maude_aylmer-maude"), "standardebooks")
        db.commit()
        n = len(SEEN)
        r = catalogue.search("war and pea", remote=False)
        self.assertEqual(len(SEEN), n)                                   # nothing asked of the network
        self.assertEqual([(b["title"], b["mark"], b["file"]) for b in r["results"]], [("War and Peace", "owned", "standardebooks")])
        self.assertEqual(r["results"][0]["year"], 1869)                  # one row: the library's year, the Standard Ebooks file
        self.assertLess(r["ms"], 100)

    def test_2_few_hits_ask_open_library_once(self):
        r = catalogue.search("say nothing")
        self.assertEqual(r["source"], "openlibrary")
        n = len(SEEN)
        r = catalogue.search("say nothing")
        self.assertEqual((r["source"], len(SEEN)), ("local", n))          # kept: the same question is not sent again
        self.assertEqual(r["results"][0]["title"], "Say Nothing: A True Story")

    def test_3_author_list(self):
        r = catalogue.author("Patrick Radden Keefe")
        self.assertEqual([(b["title"].split(":")[0], b["year"], b["mark"]) for b in r["results"]],
                         [("Chatter", 2005, "none"), ("Say Nothing", 2018, "none"), ("Empire of Pain", 2021, "owned")])   # by work, oldest first; no pamphlet, summary or translation
        self.assertTrue(r["results"][2]["read"])

    def test_4_want_all_by_author_and_reject(self):
        rows = wanted.handle({"author": "Patrick Radden Keefe"})
        self.assertEqual(sorted(r["title"].split(":")[0] for r in rows), ["Chatter", "Say Nothing"])       # the owned one is not added
        chatter = next(r["id"] for r in rows if r["title"] == "Chatter")
        self.assertEqual([r["title"].split(":")[0] for r in wanted.handle({"reject": [chatter]})], ["Say Nothing"])
        self.assertEqual(len(wanted.load()), 2)                                                             # still on file
        self.assertEqual(len(wanted.handle({"add": [{"title": "Chatter", "author": "Patrick Radden Keefe", "ask": "a suggestion"}]})), 1)   # a suggestion does not bring it back
        self.assertEqual(next(b["mark"] for b in catalogue.author("Patrick Radden Keefe")["results"] if b["title"] == "Chatter"), "rejected")
        self.assertEqual(len(wanted.handle({"reject": [{"title": "The Snakehead", "author": "Patrick Radden Keefe"}]})), 1)                 # rejecting a book that was never listed
        self.assertEqual(len(wanted.handle({"add": [{"title": "Chatter", "author": "Patrick Radden Keefe", "interested": True}]})), 2)      # a deliberate Want does


class Upload(unittest.TestCase):
    def setUp(self):
        self.book = pathlib.Path(fake_fetcher.get("fake:the leopard:0", TMP / "inbox")["path"])
        for k in ("LIBRARIAN_LIVE", "LIBRARIAN_UPLOAD"):
            os.environ.pop(k, None)

    def posts(self):
        return [s for s in SEEN if s[0] == "POST"]

    def test_1_off_without_the_switch(self):
        for env in ({}, {"LIBRARIAN_LIVE": "1"}, {"LIBRARIAN_UPLOAD": "true"}, {"LIBRARIAN_UPLOAD": "0"}):
            os.environ.update(env)
            before = len(outbox())
            r = upload.send(self.book, {"title": "The Leopard", "author": "Giuseppe Tomasi di Lampedusa", "year": 1958})
            self.assertEqual((r["sent"], r["mode"]), (False, "dry-run"), env)
            self.assertEqual(self.posts(), [], env)                       # the stand-in Reader heard nothing
            last = outbox()[-1]
            self.assertEqual((len(outbox()), last["op"], last["sent"], last["why"]), (before + 1, "upload", False, "dry run"))
            self.assertNotIn("Placeholder", json.dumps(last))             # the book's text is not copied into the log
            for k in env:
                os.environ.pop(k)

    def test_2_live_against_the_stand_in(self):
        os.environ.update(LIBRARIAN_UPLOAD="1")
        r = upload.send(self.book, {"title": "The Leopard", "author": "Giuseppe Tomasi di Lampedusa", "year": 1958, "cover": "https://example.org/c.jpg"})
        self.assertEqual((r["sent"], r["status"], r["id"]), (True, 201, "01mock"))
        _, path, auth, body = self.posts()[-1]
        self.assertEqual((path, auth), ("/api/v3/save/", "Token mock-token"))   # the real token is never read for a server that is not readwise.io
        self.assertEqual({k: body[k] for k in ("title", "author", "category", "location", "saved_using", "published_date", "image_url")},
                         {"title": "The Leopard", "author": "Giuseppe Tomasi di Lampedusa", "category": "epub", "location": "later", "saved_using": "librarian",
                          "published_date": "1958-01-01T00:00:00+00:00", "image_url": "https://example.org/c.jpg"})
        self.assertIn("Placeholder written by fake_fetcher.py", body["html"])
        self.assertTrue(body["url"].startswith("https://librarian.invalid/book/"))
        self.assertTrue(outbox()[-1]["sent"])
        self.assertEqual(SEEN[-1][:2] + SEEN[-1][3:], ("PATCH", "/api/v3/update/01mock/", {"category": "epub"}))   # text arrives as an article; made a book afterwards

    def test_4_fetch_goes_on_to_reader_when_switched_on(self):
        class Shop:   # a provider that always has the book
            def search(self, q): return [{"key": "x", "title": "The Leopard", "author": "Giuseppe Tomasi di Lampedusa", "can_get": True}]
            def get(self, item, inbox): return {"status": "saved", "path": str(fake_fetcher.get("fake:the leopard:0", inbox)["path"]), "note": "shop"}
        row = next(r for r in wanted.add([{"title": "The Leopard", "author": "Giuseppe Tomasi di Lampedusa"}]) if r["title"] == "The Leopard")
        n = len(self.posts())
        self.assertEqual((wanted.fetch_one(row, Shop()), len(self.posts())), ("inbox", n))          # switch off: stops at the inbox
        os.environ.update(LIBRARIAN_UPLOAD="1")
        self.assertEqual((wanted.fetch_one(row, Shop()), len(self.posts())), ("sent", n + 1))       # switch on: straight to Reader
        row = next(r for r in wanted.load() if r["id"] == row["id"])
        self.assertEqual((row["status"], row["reader_id"], row["note"]), ("sent", "01mock", "in Reader"))
        self.assertEqual(catalogue.marks()[wanted.key(row["title"], row["author"])]["mark"], "sent")

    def test_3_public_address_is_sent_instead_of_text(self):
        body = upload.payload(self.book, {"title": "Middlemarch", "source_url": "https://standardebooks.org/ebooks/george-eliot/middlemarch/downloads/george-eliot_middlemarch.epub"})
        self.assertEqual(body["url"], "https://standardebooks.org/ebooks/george-eliot/middlemarch/downloads/george-eliot_middlemarch.epub")
        self.assertNotIn("html", body)


class Similar(unittest.TestCase):
    """Books near a book: by the subjects they share; asked once; without what you own, passed on, or the same author again."""
    def test_near(self):
        import similar
        b = lambda key, title, author, *subjects: dict(key=key, title=title, author_name=[author], edition_count=20, first_publish_year=1900, subject=list(subjects))
        me = b("/w/0", "Moby Dick", "Herman Melville", "Whaling", "Whales, fiction", "Sea stories", "Fiction", "Reading Level-Grade 9")
        shelf = [me, b("/w/1", "Fighting the Whales", "R. M. Ballantyne", "Whales", "Whaling", "Sea stories"), b("/w/2", "Typee", "Herman Melville", "Whaling", "Sea stories"),
                 b("/w/3", "War and Peace", "Leo Tolstoy", "Whaling", "Sea stories", "Whales"), b("/w/4", "Knots", "A. Sailor", "Sea stories")]
        asked, similar.ask = [], lambda **q: (asked.append(q), [me] if "title" in q else shelf)[1]
        self.assertEqual([x["title"] for x in similar.similar("Moby Dick", "Herman Melville")], ["Fighting the Whales"])
        self.assertEqual(sum("q" in q for q in asked), 3)                  # one question a telling subject: not Fiction, not a reading level
        n = len(asked)
        similar.similar("Moby Dick", "Herman Melville")
        self.assertEqual(len(asked), n)                                    # kept

    def test_a_year_that_is_a_slip(self):
        self.assertEqual(catalogue.first_year({"first_publish_year": 1634, "publish_year": [1920, 1634, 1921, 1998]}), 1920)
        self.assertEqual(catalogue.first_year({"first_publish_year": 1813, "publish_year": [1813, 1833]}), 1813)


def epub(title, author, text="word " * 2000):
    """A small but real epub, as bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="c.opf"/></rootfiles></container>')
        z.writestr("c.opf", f"<package><metadata><dc:title>{title}</dc:title><dc:creator>{author}</dc:creator></metadata></package>")
        z.writestr("t.xhtml", f"<html><body>{text}</body></html>")
    return out.getvalue()


ASKED = []   # the free sources asked, in the order they answered


class Several(unittest.TestCase):
    """Several books changed at once in the table: nothing leaves without the switch; with it, one at a time to the stand-in."""
    many = {"many": [{"id": "a", "title": "A", "op": "location", "value": "archive"}, {"id": "busy", "title": "B", "op": "tags", "value": ["fave"]}, {"id": "c", "title": "C", "op": "progress", "value": 1}]}

    def test_1_off(self):
        import server as app
        n, m = len(SEEN), len(outbox())
        r = app.write(self.many)
        self.assertEqual((r["mode"], [(e["id"], e["off"]) for e in r["waiting"]]), ("dry-run", [("a", True), ("busy", True), ("c", True)]))
        self.assertEqual((len(SEEN), [(e["op"], e["sent"]) for e in outbox()[m:]]), (n, [("location", False), ("tags", False), ("progress", False)]))

    def test_2_on_against_the_stand_in(self):
        import server as app
        n, m, app.LIVE = len(SEEN), len(outbox()), True
        try:
            app.write(self.many)
            for _ in range(200):
                if len(outbox()) == m + 3:
                    break
                time.sleep(.02)
        finally:
            app.LIVE = False
        self.assertEqual([(s[0], s[1], s[3]) for s in SEEN[n:]], [("PATCH", "/api/v3/update/a/", {"location": "archive"}), ("429", "/api/v3/update/busy/", None), ("PATCH", "/api/v3/update/busy/", {"tags": ["fave"]})])
        self.assertEqual([e["sent"] for e in outbox()[m:]], [False, True, True])   # there is no field for progress: that one stays here


class Changes(unittest.TestCase):
    """What is changed here is on disk before anything else happens to it, and is laid over the library until Readwise has it."""
    def setUp(self):
        self.was, self.lib, self.state = paths.BUILT, TMP / "changes.js", sync.STATE
        paths.BUILT, sync.STATE = self.lib, TMP / "sync-state.json"
        self.lib.write_text("window.LIB = " + json.dumps({"docs": [{"id": "x", "t": "Emma", "a": "Jane Austen", "p": 0, "tags": ["novel"], "loc": "later", "y": 1815}]}) + ";\n")
        changes.FILE.unlink(missing_ok=True)
        import server
        self.app = server

    def tearDown(self):
        paths.BUILT, sync.STATE, self.app.LIVE = self.was, self.state, False
        changes.FILE.unlink(missing_ok=True)

    one = staticmethod(lambda op, value, i="x": {"id": i, "title": "Emma", "op": op, "value": value})

    def wait(self, ok):
        for _ in range(300):
            if ok():
                return
            time.sleep(.02)
        self.fail("nothing happened")

    def test_1_they_survive_the_server(self):
        for e in (self.one("progress", 1), self.one("tags", ["4-star", "novel"]), self.one("title", "Emma, a Novel"), self.one("location", "archive")):
            self.app.write(e)
        kept = json.loads(changes.FILE.read_text())                       # what another server would find
        self.assertEqual({e["op"]: e["value"] for e in kept}, {"progress": 1, "tags": ["4-star", "novel"], "title": "Emma, a Novel", "location": "archive"})
        self.assertIn('"Emma, a Novel"', self.app.laid_over())            # the page gets them before it is drawn
        d = self.app.library()["docs"][0]
        self.assertEqual((d["t"], d["p"], d["loc"]), ("Emma, a Novel", 1, "archive"))   # and so does the librarian

    def test_2_the_last_word_counts_and_undo_leaves_nothing(self):
        self.app.write(self.one("location", "archive"))
        self.app.write(self.one("location", "shortlist"))
        self.assertEqual([e["value"] for e in changes.current()], ["shortlist"])
        self.app.write(self.one("location", "later"))
        self.assertEqual(changes.current(), [])
        self.app.write(self.one("highlight keep", "It is a truth"))
        self.app.write(self.one("highlight keep", "undo: It is a truth"))
        self.assertEqual(changes.current(), [])

    def test_3_closed_before_it_was_sent(self):
        n = len(SEEN)
        changes.take([self.one("location", "archive")], True, self.app.FIELDS)   # on disk, and the server stops here
        self.assertEqual(len(SEEN), n)
        changes.start(self.app.send)                                             # the next one starts
        self.wait(lambda: "sent" in changes.load()[0])
        self.assertEqual([(s[0], s[3]) for s in SEEN[n:]], [("PATCH", {"location": "archive"})])
        self.assertEqual(changes.current()[0]["value"], "archive")               # still laid over: the library here is the old one
        sync.STATE.write_text(json.dumps({"since": time.time() + 1}))            # read again since
        self.assertEqual(changes.current(), [])

    def test_4_no_answer_is_asked_again_and_a_no_is_kept_as_a_no(self):
        said, waits = iter([("again", "no answer", None), ("again", "503", None), ("again", "429", 7), ("sent", "", None), ("refused", "404 Not Found", None)]), []
        changes.take([self.one("location", "archive"), self.one("location", "archive", "gone")], True, self.app.FIELDS)
        changes.drain(lambda e: next(said), waits.append)
        self.assertEqual(waits, [2, 4, 7])
        self.assertEqual([("sent" in e, e.get("refused")) for e in changes.load()], [(True, None), (False, "404 Not Found")])

    def test_5_made_while_off_is_not_sent_by_switching_on(self):
        n = len(SEEN)
        self.app.write(self.one("location", "archive"))
        self.app.LIVE = True
        changes.drain(self.app.send)
        self.assertEqual(len(SEEN), n)
        self.app.write({"send": True})                                           # the person says so
        self.wait(lambda: "sent" in changes.load()[0])
        self.assertEqual(SEEN[n][3], {"location": "archive"})


class Quiet(unittest.TestCase):
    """Opening a book asks nobody anything."""
    def test_only_what_is_kept(self):
        import server as app
        n = len(SEEN)
        get = lambda path, **q: app.ROUTES[("GET", path)]({k: [v] for k, v in q.items()}, {})
        self.assertIsNone(get("/api/similar", title="Unheard Of", author="Nobody Known", kept="1"))
        self.assertFalse(get("/api/author", name="Nobody Known", kept="1")["known"])
        db = catalogue.connect()
        k = catalogue.upsert(db, dict(title="Unheard Of", author="Nobody Known", cover="https://covers.openlibrary.org/b/id/1-M.jpg"), "openlibrary")
        db.commit()
        self.assertIsNone(catalogue.cover_file(k, ask=False))
        self.assertEqual(len(SEEN), n)
        self.assertTrue(catalogue.item(db.execute("select * from works where key = ?", (k,)).fetchone())["cover"].startswith("/api/cover?"))   # never an outside address in the page


class Librarian(unittest.TestCase):
    def cli(self, reply):
        f = TMP / f"claude-{time.monotonic_ns()}"
        f.write_text(f"#!/bin/sh\ncat <<'E'\n{json.dumps(reply)}\nE\n")
        f.chmod(0o755)
        return str(f)

    def test_not_signed_in(self):
        import server as app
        was = app.CLAUDE
        app.SIGNED["at"] = time.time()                                    # no check of its own in between
        try:
            app.CLAUDE = self.cli({"loggedIn": False})
            app.signed_in()
            self.assertFalse(app.librarian())
            app.CLAUDE = self.cli({"loggedIn": True})
            app.signed_in()
            self.assertTrue(app.librarian())
            app.CLAUDE = self.cli({"is_error": True, "result": "Not logged in · Please run /login"})
            with self.assertRaisesRegex(RuntimeError, "^The librarian is not signed in"):
                app.told(__import__("subprocess").run([app.CLAUDE], capture_output=True, text=True))
        finally:
            app.CLAUDE = was
            app.SIGNED.update({"in": bool(was), "at": 0})


def source(name, hit=True, data=None, down=False, wait=0, slow=False):
    """A stand-in for one free library."""
    class Src:
        def find(self, title, author):
            time.sleep(wait)
            ASKED.append(name)
            if down:
                raise TimeoutError
            return {"key": "k"} if hit else None

        def get(self, item, inbox):
            if down:
                raise TimeoutError
            providers.tell(name, 50, 100)
            return providers.keep(data, item, inbox, name)
    Src.name, Src.slow = name, slow
    return Src()


class Sources(unittest.TestCase):
    """Where a book comes from: the free sources at once, the right book or nothing, and an honest account of it."""
    book = {"title": "Common Sense", "author": "Thomas Paine"}

    def free(self, *sources):
        f = providers.Free()
        f.by = {str(i): s for i, s in enumerate(sources)}
        f.search = lambda q: []
        return f

    def test_1_the_first_that_has_it(self):
        wanted.INBOX.mkdir(parents=True, exist_ok=True)
        r = self.free(source("A", hit=False), source("B", data=epub("Something Else", "Somebody")), source("C", data=b"<html>sorry</html>"), source("D", data=epub("Common Sense", "Thomas Paine"))).get(self.book, wanted.INBOX)
        self.assertEqual((r["status"], r["note"]), ("saved", "D"))
        self.assertEqual([t["said"] for t in r["tried"]], ["does not have it", "B returned a different book: Something Else", "C did not return an epub", "had it"])

    def test_1b_all_at_once(self):
        wanted.INBOX.mkdir(parents=True, exist_ok=True)
        good, now = epub("Common Sense", "Thomas Paine"), time.monotonic
        get = lambda *s: (ASKED.clear(), now(), self.free(*s).get(self.book, wanted.INBOX), now())[1:]
        a, r, b = get(source("A", wait=.3, hit=False), source("B", wait=.3, hit=False), source("C", wait=.3, data=good), source("Scans", slow=True, data=good))
        self.assertEqual(r["note"], "C")
        self.assertLess(b - a, .8)                                        # together, not one after the other
        self.assertNotIn("Scans", ASKED)                                  # the slow one was not needed
        a, r, b = get(source("Best", wait=.2, data=good), source("Quick", data=good))
        self.assertEqual(r["note"], "Best")                               # a better edition just behind goes first
        a, r, b = get(source("Best", wait=6, data=good), source("Quick", data=good))
        self.assertEqual(r["note"], "Quick")                              # but is not waited for
        self.assertLess(b - a, 3)
        a, r, b = get(source("A", hit=False), source("Scans", slow=True, data=good))
        self.assertEqual((r["note"], [t["said"] for t in r["tried"]]), ("Scans", ["does not have it", "had it"]))

    def test_2_none_has_it_and_one_is_down(self):
        r = self.free(source("A", hit=False), source("B", down=True)).get(self.book, wanted.INBOX)
        self.assertEqual(r["status"], "requested")
        self.assertIn("B did not answer", r["note"])

    def test_2b_nobody_answered(self):
        r = self.free(source("A", down=True), source("B", down=True)).get(self.book, wanted.INBOX)
        self.assertEqual(r["status"], "unreached")
        self.assertNotRegex(json.dumps(r), "Error")                       # no program words
        r = self.free(source("A", down=True), source("B", hit=False)).get({**self.book, "source": "0", "key": "k"}, wanted.INBOX)
        self.assertEqual(r["status"], "unreached")                        # the one that is known to have it said nothing

    def test_2c_slow_ones_are_left_behind(self):
        look, heard = providers.LOOK, []
        providers.LOOK, providers.ear.tell = .6, lambda what, *a: heard.append(what)
        try:
            f = self.free(source("A", wait=30, hit=False), source("B", wait=30, hit=False), source("Scans", slow=True, wait=30))
            f.PATIENCE, t = .3, time.monotonic()
            r = f.get(self.book, wanted.INBOX)
        finally:
            providers.LOOK, providers.ear.tell = look, lambda *a: None
        self.assertLess(time.monotonic() - t, 2)
        self.assertEqual(r["status"], "unreached")
        self.assertIn("Scans. A and B: slow today", heard)

    def test_2d_stop(self):
        row = next(r for r in wanted.add([{"title": "Slow Book", "author": "A. Snail"}]) if r["title"] == "Slow Book")
        t = threading.Thread(target=wanted.fetch_one, args=(row, self.free(source("A", wait=5, data=epub("Slow Book", "A. Snail")))))
        t.start()
        time.sleep(.3)
        r = next(r for r in wanted.handle({"stop": [row["id"]]}) if r["id"] == row["id"])
        self.assertEqual(r["status"], "listed")
        t.join(2)
        self.assertFalse(t.is_alive())
        self.assertEqual(next(r for r in wanted.load() if r["id"] == row["id"])["status"], "listed")   # and it stays stopped

    def test_3_the_row_tells_the_story(self):
        row = next(r for r in wanted.add([self.book]) if r["title"] == "Common Sense")
        seen, patch = [], wanted.patch
        wanted.patch = lambda i, **kw: (seen.append(kw.get("status")), patch(i, **kw))[1]
        try:
            status = wanted.fetch_one(row, self.free(source("A", data=epub("Common Sense", "Thomas Paine"))))
        finally:
            wanted.patch = patch
        self.assertEqual((status, [s for s in seen if s]), ("inbox", ["searching", "fetching", "inbox"]))
        self.assertEqual(wanted.NOW, {})
        row = next(r for r in wanted.load() if r["id"] == row["id"])
        self.assertTrue(pathlib.Path(row["path"]).is_file())
        self.assertEqual(wanted.fetch_one(row, self.free(source("A", hit=False))), "wish")   # nobody has it: it stays on the list

    def test_4_an_author_has_to_agree(self):
        cands = [{"title": "Invisible Man", "author": "H. G. Wells", "can_get": True}]
        self.assertIsNone(wanted.best(cands, {"title": "Invisible Man", "author": "Ralph Ellison"}))

    def test_5_misspelt(self):
        db = catalogue.connect()
        catalogue.upsert(db, dict(title="Wuthering Heights", author="Emily Brontë", se="/x"), "standardebooks")
        db.commit()
        self.assertEqual([b["title"] for b in catalogue.search("wuthering hieghts", remote=False)["results"]], ["Wuthering Heights"])
        self.assertEqual(catalogue.search("zzqqxy", remote=False)["results"], [])

    def test_6_a_file_from_this_computer(self):
        import base64, server as app
        rows = app.take_in({"name": "../../a book.epub", "data": base64.b64encode(epub("The Time Machine", "H. G. Wells")).decode()})
        row = next(r for r in rows if r["title"] == "The Time Machine")
        self.assertEqual((row["status"], pathlib.Path(row["path"]).parent), ("inbox", wanted.INBOX))
        for bad in ({"name": "x.exe", "data": "TVo="}, {"name": "x.epub", "data": "aGVsbG8="}):
            self.assertRaises(ValueError, app.take_in, bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
