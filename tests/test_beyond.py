#!/usr/bin/env python3
"""What lies beyond the shelves: sources, feeds, the day's few, lists, getting things in. Stdlib only; nothing leaves this machine: the
answers of the sources are small saved ones (tests/fixtures), and the sites are a stand-in on this one.   python3 tests/test_beyond.py"""
import datetime as dt, json, os, pathlib, re, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TMP = pathlib.Path(tempfile.mkdtemp(prefix="librarian-beyond-"))
os.environ.update(LIBRARY_DATA=str(TMP), LIBRARIAN_CATALOGUE=str(TMP / "catalogue.sqlite"), LIBRARIAN_WANTED=str(TMP / "wanted.json"), LIBRARIAN_INBOX=str(TMP / "inbox"), LIBRARIAN_OPENLIBRARY="http://127.0.0.1:9")
for k in ("LIBRARIAN_LIVE", "LIBRARIAN_UPLOAD", "LIBRARY_DEMO", "LIBRARIAN_FOLLOW", "LIBRARIAN_LISTS", "LIBRARIAN_TODAY", "LIBRARIAN_SOURCES_LOCAL"):
    os.environ.pop(k, None)
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import bring, discover, follow, lists, look  # noqa: E402
from sources import ALL, artic, arena, arxiv, commons, feed, hackernews, met, substack  # noqa: E402
from sources.common import Quiet, ask, fetch, outside, piece, short, web, words  # noqa: E402

kept = lambda name: (ROOT / "tests/fixtures" / name).read_bytes()
saved = lambda name: json.loads(kept(name))
RSS, HITS = kept("feed.rss"), []


class Site(BaseHTTPRequestHandler):
    """/ has a feed at /words.rss · /plain has none · /slow says nothing · /drip never ends · /down is broken · /old has not changed"""
    def do_GET(self):
        HITS.append((self.path, dict(self.headers)))
        page = lambda s: (200, s.encode(), "text/html")
        code, body, kind = {"/": page('<title>The Letters - home</title><link rel="alternate" type="application/rss+xml" title="Comments" href="/comments.rss"><link rel="alternate" type="application/rss+xml" href="/words.rss">'),
                            "/words.rss": (200, RSS, "application/rss+xml"), "/plain": page("<title>Plain</title><p>Nothing to follow"),
                            "/one": page('<title>Defoe - Letters.example</title><meta property="og:site_name" content="Letters.example"><meta property="og:title" content="Defoe - Letters.example"><meta name="author" content="V. W."><meta property="og:type" content="article">'),
                            "/down": (503, b"", "text/plain"), "/away": (302, b"", "text/plain"), "/drip": page("")}.get(self.path, (404, b"", "text/plain"))
        if self.path == "/slow":
            return time.sleep(3)
        if self.path == "/words.rss" and self.headers.get("If-None-Match") == "v1":
            code, body = 304, b""
        self.send_response(code)
        if self.path == "/away":
            self.send_header("Location", "file:///etc/hostname")
        self.send_header("Content-Type", kind)
        if self.path == "/drip":
            self.end_headers()
            try:
                for _ in range(40):
                    self.wfile.write(b"."); self.wfile.flush(); time.sleep(.1)
            except OSError:
                pass
            return
        if self.path == "/words.rss":
            self.send_header("ETag", "v1")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


site = ThreadingHTTPServer(("127.0.0.1", 0), Site)
site.daemon_threads = True
threading.Thread(target=site.serve_forever, daemon=True).start()
AT = f"http://127.0.0.1:{site.server_port}"


class Local:
    """The stand-in is on this machine, where the app itself never looks."""
    def setUp(self):
        os.environ["LIBRARIAN_SOURCES_LOCAL"] = "1"

    def tearDown(self):
        os.environ.pop("LIBRARIAN_SOURCES_LOCAL", None)


class Shape(unittest.TestCase):
    def test_one_shape(self):
        for name, S in ALL.items():
            self.assertTrue(S.NAME and S.KIND in look.KINDS and callable(S.search) and callable(S.parse), name)
            self.assertIn(name, look.KINDS[S.KIND])

    def test_the_same_page_is_the_same_piece(self):
        keys = {piece("essay", "x", u)["key"] for u in ("https://a.org/b", "http://www.a.org/b/", "https://a.org/b?utm_source=x", "https://a.org/b#c")}
        self.assertEqual(len(keys), 1)

    def test_nothing_from_outside_is_markup(self):
        self.assertEqual(words("<p>One &amp; <b>two</b></p><script>x()</script><p>three"), "One & two three")
        self.assertEqual(web("javascript:alert(1)"), "")
        self.assertEqual(piece("link", "<img src=x onerror=y>Hello", "data:text/html,x")["url"], "")

    def test_short(self):
        self.assertEqual(short("A first sentence here. " + "word " * 80, 40), "A first sentence here.")
        self.assertTrue(short("word " * 80, 40).endswith("word…"))


class Parsers(unittest.TestCase):
    def test_hackernews(self):
        a, b = hackernews.parse(saved("hackernews.json"))
        self.assertEqual((a["kind"], a["title"], a["note"], a["said"], a["date"][:10]), ("link", "On calm machines", "463 points", 155, "2019-12-15"))
        self.assertEqual(b["url"], "https://news.ycombinator.com/item?id=102")

    def test_arena(self):
        got = arena.parse(saved("arena.json"))
        self.assertEqual([(p["title"], p["by"], p["url"]) for p in got], [("Slow reading", "A Reader", "https://www.are.na/a-reader/slow-reading-x1")])

    def test_artic(self):
        got = artic.parse(saved("artic.json"))
        self.assertEqual(len(got), 1)   # only what is free, and has a picture
        self.assertEqual((got[0]["title"], got[0]["by"], got[0]["licence"], got[0]["shape"]), ("Under the Wave off Kanagawa, also known as The Great Wave", "Katsushika Hokusai", "Public domain", 1.458))

    def test_met(self):
        w = saved("met.json")
        self.assertEqual(met.parse([w])[0]["title"], w["title"])
        self.assertEqual(met.parse([{}, {**w, "isPublicDomain": False}, {**w, "primaryImageSmall": ""}]), [])
        self.assertTrue(met.about({"title": "Whale Fishing"}, "whales"))
        self.assertFalse(met.about({"title": "Earflare", "tags": None}, "slow reading"))

    def test_commons(self):
        a, b = commons.parse(saved("commons.json"))   # in the order it was found, without what is not free
        self.assertEqual((a["title"], a["by"], a["date"], a["licence"]), ("Girl with a Pearl Earring", "Johannes Vermeer", "c. 1665", "Public domain"))
        self.assertEqual((b["by"], b["date"], b["licence"]), ("A Photographer", "2020", "CC BY-SA 4.0"))
        with self.assertRaises(Quiet):   # an error said with a 200
            commons.parse({"error": {"code": "cirrussearch-too-busy-error"}})

    def test_arxiv(self):
        p, = arxiv.parse(kept("arxiv.xml"))
        self.assertEqual((p["kind"], p["title"], p["date"][:4]), ("paper", "Power-law distributions in empirical data", "2007"))
        self.assertIn("Clauset", p["by"])
        self.assertTrue(p["url"].startswith("https://arxiv.org/abs/0706.1062"))

    def test_substack(self):
        a, b = substack.parse(saved("substack.json"), "The Letters")
        self.assertEqual((a["by"], a["words"], a.get("note"), a["source"]), ("Ann Author", 2100, None, "The Letters"))
        self.assertEqual((b["by"], b["note"]), ("", "for subscribers"))   # nobody is told twice who writes it


class Feeds(Local, unittest.TestCase):
    def test_rss(self):
        f = feed.parse(RSS, AT)   # a bare & in it, as in many
        self.assertEqual((f["name"], f["home"], f["says"]), ("The Letters", "https://letters.example.org", "Letters & notes"))
        a, b = f["pieces"]   # the one that leads to javascript: is left out
        self.assertEqual((a["title"], a["by"], a["date"], a["img"]), ("On keeping a commonplace book", "Ann Author", "2026-12-14T08:00:00Z", "https://letters.example.org/page.jpg"))
        self.assertNotIn("alert", a["text"])
        self.assertTrue(a["sum"].startswith("Why copying"))
        self.assertEqual((b["by"], b["sum"]), ("Ann Author", "Notes in the margin, and who they were for—mostly herself."))

    def test_atom(self):
        f = feed.parse(b'<feed xmlns="http://www.w3.org/2005/Atom"><title>N</title><link rel="self" href="/a.xml"/><link href="/"/><entry><title type="html">A &amp;amp; B</title><link rel="alternate" href="/ab"/><updated>2026-01-02T03:04:05Z</updated><author><name>Z</name></author><content type="html">&lt;p&gt;Hi&lt;/p&gt;</content></entry></feed>', "https://n.org/a.xml")
        self.assertEqual((f["home"], f["pieces"][0]["title"], f["pieces"][0]["url"], f["pieces"][0]["by"]), ("https://n.org/", "A & B", "https://n.org/ab", "Z"))

    def test_not_a_feed(self):
        self.assertFalse(feed.is_feed(b"<!doctype html><html>rss"))
        for bad in (b"<rss><channel>", b'<!DOCTYPE x [<!ENTITY a "aaaa">]><rss>&a;</rss>'):
            with self.assertRaises(Quiet):
                feed.parse(bad)

    def test_dates(self):
        self.assertEqual([feed.day(s) for s in ("Mon, 14 Dec 2026 09:00:00 +0100", "2026-12-01", "last week", "", None)], ["2026-12-14T08:00:00Z", "2026-12-01T00:00:00Z", "", "", ""])

    def test_finding_it(self):
        self.assertEqual(feed.find(AT + "/")[0], AT + "/words.rss")        # named by the page; comments are not it
        self.assertEqual(feed.find(AT + "/words.rss")[0], AT + "/words.rss")
        self.assertEqual(feed.find(AT + "/plain"), (None, None))


class Outside(Local, unittest.TestCase):
    def quiet(self, path, says, **o):
        t = time.time()
        with self.assertRaises(Quiet) as e:
            fetch(AT + path, **o)
        self.assertIn(says, str(e.exception))
        return time.time() - t

    def test_down_slow_and_lost(self):
        self.quiet("/down", "is having trouble")
        self.quiet("/nowhere", "nothing at that address")
        self.assertLess(self.quiet("/slow", "did not answer", timeout=.4), 1.2)
        self.assertLess(self.quiet("/drip", "did not answer", timeout=.5), 1.2)   # the time is for the whole of it
        self.quiet("/words.rss", "too big", limit=50)
        with self.assertRaises(Quiet):
            ask(AT + "/plain")

    def test_never_into_this_machine(self):
        os.environ.pop("LIBRARIAN_SOURCES_LOCAL")
        for url in (AT, "http://localhost/", "http://10.0.0.1/", "http://169.254.169.254/latest", "http://[::1]/", "file:///etc/hostname", "ftp://a.org/"):
            with self.assertRaises(Quiet, msg=url):
                outside(url)

    def test_nor_by_a_detour(self):
        with self.assertRaises(Quiet):
            fetch(AT + "/away")

    def test_it_says_what_it_is_not_whose(self):
        fetch(AT + "/plain")
        self.assertRegex(HITS[-1][1]["User-Agent"], r"^Librarian/[\d.]+ \(a reader's own library tool\)$")


class Look(unittest.TestCase):
    def with_source(self, search):
        S = type("S", (), {"NAME": "Somewhere", "KIND": "link", "search": staticmethod(search)})
        was, ALL["hackernews"] = ALL["hackernews"], S
        look.KEPT.clear()
        try:
            return look.ask("hackernews", "calm"), look.ask("hackernews", "Calm ")
        finally:
            ALL["hackernews"] = was

    def test_kept_for_an_hour(self):
        calls = []
        a, b = self.with_source(lambda q, n: calls.append(q) or [piece("link", "T", "https://t.org")])
        self.assertEqual((len(calls), a["results"], b["results"][0]["title"], a["note"]), (1, b["results"], "T", ""))
        self.assertEqual(follow.known(a["results"][0]["key"])["title"], "T")   # an address or a list still knows what it was

    def test_down_is_a_note_and_is_asked_again(self):
        calls = []

        def down(q, n):
            calls.append(q)
            raise Quiet("is too busy just now")
        self.assertEqual([x["note"] for x in self.with_source(down)], ["Somewhere is too busy just now"] * 2)
        self.assertEqual(len(calls), 2)

    def test_slow_is_left_behind(self):
        was, look.PATIENCE = look.PATIENCE, .2
        try:
            t = time.time()
            self.assertEqual(self.with_source(lambda q, n: time.sleep(1))[0]["note"], "Somewhere did not answer")
            self.assertLess(time.time() - t, .9)
        finally:
            look.PATIENCE = was

    def test_a_strange_answer(self):
        self.assertIn("could not be read", self.with_source(lambda q, n: [][1])[0]["note"])


class Following(Local, unittest.TestCase):
    def test_1_follow_search_unfollow(self):
        s = follow.add(AT)
        self.assertEqual((s["name"], s["n"], s["feed"], s["last"]["title"]), ("The Letters", 2, True, "On keeping a commonplace book"))
        self.assertEqual(follow.add(AT + "/")["id"], s["id"])   # once is enough
        got, = follow.search("jane austen")
        self.assertIn("\x02Jane\x03 \x02Austen\x03", got["passage"])
        self.assertNotIn("text", got)
        self.assertEqual(follow.search("common", typing=True)[0]["title"], "On keeping a commonplace book")   # half a word, as you type
        self.assertEqual(follow.search("comonplace")[0]["title"], "On keeping a commonplace book")            # and a slip
        self.assertEqual(follow.search('"unclosed OR *'), [])
        self.assertTrue(follow.known(got["key"], opening=True)["opening"][0].startswith("Copy it out"))
        # asked again, politely: only if it has changed
        for _ in range(2):
            follow.db().execute("update sources set checked = 0"); follow.db().commit()
            follow.refresh(force=True)
        self.assertEqual(HITS[-1][1].get("If-None-Match"), "v1")
        self.assertEqual(follow.sources()[0]["n"], 2)
        follow.drop(s["id"])
        self.assertEqual((follow.sources(), follow.search("jane austen")), ([], []))

    def test_2_no_feed_is_a_place_to_visit(self):
        s = follow.add(AT + "/plain", "Plain")
        self.assertEqual((s["feed"], s["n"], s["kind"]), (False, 0, "link"))
        follow.drop(s["id"])

    def test_3_down_says_so_and_keeps_what_it_had(self):
        s = follow.add(AT)
        follow.db().execute("update sources set feed = ?", (AT + "/down",)); follow.db().commit()
        self.assertEqual(follow.look(dict(follow.db().execute("select * from sources").fetchone())), (0, "is having trouble"))
        self.assertEqual((follow.sources()[0]["n"], follow.sources()[0]["said"]), (2, "is having trouble"))
        follow.drop(s["id"])


DOC = {"id": "d1", "t": "Emma", "a": "Jane Austen", "kind": "book", "tags": ["5-star", "satire"], "p": 1, "last": ""}


class Today(Local, unittest.TestCase):
    def setUp(self):
        super().setUp()
        discover.FILE.unlink(missing_ok=True)
        self.s = follow.add(AT)

    def tearDown(self):
        follow.drop(self.s["id"])
        super().tearDown()

    def test_a_few_with_a_reason_and_the_same_all_day(self):
        d = discover.today([DOC], [], day=dt.date(2026, 12, 26))
        self.assertEqual(len(d["new"]), 2)
        k = d["new"][0]["key"]
        follow.mark(k, "opened")
        self.assertEqual([p["key"] for p in discover.today([DOC], [], day=dt.date(2026, 12, 26))["new"]], [p["key"] for p in d["new"]])   # opened: still there today
        self.assertNotIn(k, [p["key"] for p in discover.today([DOC], [], day=dt.date(2026, 12, 27))["new"]])                              # and gone tomorrow

    def test_not_for_me(self):
        d = discover.today([DOC], [])
        follow.mark(d["new"][0]["key"], "passed")
        self.assertEqual(len(discover.today([DOC], [])["new"]), 1)
        follow.unpass(d["new"][0]["key"])
        self.assertEqual(len(discover.today([DOC], [])["new"]), 2)

    def test_why(self):
        text = lambda t, body, **o: {"key": t, "title": t, "by": "", "text": body, "source": t, **o}
        others = [text(f"other {i}", "engine lamp " * 9) for i in range(9)]
        likes = discover.liked([DOC, {**DOC, "id": "d2", "t": "Unread", "tags": []}], [])
        self.assertEqual([l["title"] for l in likes], ["Emma"])
        self.assertEqual(discover.near(likes, [text("A", "a word on Jane Austen " * 3), *others]), [("A", "mentions Jane Austen")])
        self.assertEqual(discover.near(likes, [text("Emma", "Jane Austen"), text("B", "satire once"), *others]), [])   # not the thing itself; one word is chance


class Lists(unittest.TestCase):
    def setUp(self):
        lists.FILE.unlink(missing_ok=True)

    a, b, c = (piece("essay", t, f"https://x.org/{t}", "By " + t, "X", date="1909-01-01") for t in "abc")

    def test_make_add_order_note_undo(self):
        r = lists.handle({"make": "Walks", "add": [self.a, self.b, self.a]})
        id = r["list"]
        one = lambda r: next(l for l in r["lists"] if l["id"] == id)
        self.assertEqual([i["title"] for i in one(r)["items"]], ["a", "b"])
        r = lists.handle({"list": id, "add": [self.c, self.b]})
        r = lists.handle({"list": id, "rev": one(r)["rev"], "order": [self.c["key"], self.a["key"]]})
        self.assertEqual([i["title"] for i in one(r)["items"]], ["c", "a", "b"])   # one that was not named is kept
        r = lists.handle({"list": id, "rev": one(r)["rev"], "key": self.a["key"], "note": "Read this first"})
        self.assertEqual(one(r)["items"][1]["note"], "Read this first")
        late = lists.handle({"list": id, "rev": 0, "remove": [self.a["key"]]})   # from a page that had not heard
        self.assertTrue(late["stale"] and len(one(late)["items"]) == 3)
        was = one(r)
        self.assertEqual(lists.handle({"drop": id})["lists"], [])
        self.assertEqual(one(lists.handle({"back": was}))["items"][1]["note"], "Read this first")

    def test_only_what_belongs(self):
        r = lists.handle({"make": "", "add": [{**self.a, "url": "javascript:x", "img": "file:///etc/x", "junk": 1}]})
        i = r["lists"][0]["items"][0]
        self.assertEqual((r["lists"][0]["name"], i["url"], i["img"], "junk" in i), ("A new list", "", "", False))
        with self.assertRaises(ValueError):
            lists.handle({"list": "nope", "add": [self.a]})

    def test_taken_elsewhere(self):
        r = lists.handle({"make": "A <list>", "add": [{**self.a, "title": "On [brackets]", "note": "First\nand second"}, {"key": "doc:1", "doc": "1", "kind": "book", "title": "Emma", "by": "Jane Austen", "url": "https://read.readwise.io/read/1"}]})
        l = r["lists"][0]
        md, page = lists.markdown(l), lists.page(l, lambda i: None)
        self.assertIn("1. [On \\[brackets\\]](<https://x.org/a>), By a, 1909, X\n   First\n   and second\n2. **Emma**, Jane Austen\n", md)
        self.assertNotIn("readwise", md + page)   # yours alone
        self.assertIn("<h1>A &lt;list&gt;</h1>", page)
        self.assertNotRegex(page, r"<script|src=\"http")
        self.assertEqual(lists.filename(l, "md"), "A list.md")


class Bring(Local, unittest.TestCase):
    def test_titles(self):
        got = bring.understand({"text": "Emma - Jane Austen\n2. Walden by Henry David Thoreau"})["things"]
        self.assertEqual([(t["title"], t["by"], t["to"][0]) for t in got], [("Emma", "Jane Austen", "wanted"), ("Walden", "Henry David Thoreau", "wanted")])

    def test_words_are_a_search(self):
        self.assertEqual(bring.understand({"text": "books about whales"}), {"things": [], "search": "books about whales"})

    def test_addresses(self):
        feed_, home, one, gone = bring.understand({"text": f"{AT}/words.rss\n{AT}\nsee {AT}/one.\n[A name]({AT}/down)"})["things"]
        self.assertEqual((feed_["is"], feed_["to"]), ("feed", ["follow"]))
        self.assertEqual((home["is"], home["to"]), ("site", ["follow", "list"]))
        self.assertEqual((one["is"], one["title"], one["by"], one["to"][0]), ("essay", "Defoe", "V. W.", "list"))
        self.assertEqual((gone["is"], gone["title"]), ("link", "A name"))   # down: its address is still worth keeping
        self.assertIn("having trouble", gone["says"])

    def test_files(self):
        b = lambda s: __import__("base64").b64encode(s.encode() if isinstance(s, str) else s).decode()
        file = lambda name, s: bring.understand({"name": name, "data": b(s)})
        self.assertEqual([t["title"] for t in file("goodreads.csv", 'Id,Title,Author\n1,"Emma (Classics #3)",Jane Austen\n2,Walden,Henry David Thoreau\n')["things"]], ["Emma", "Walden"])
        self.assertEqual([t["address"] for t in file("feeds.opml", '<opml><body><outline text="L" xmlUrl="https://l.org/rss"/><outline text="Bad" xmlUrl="file:///x"/></body></opml>')["things"]], ["https://l.org/rss"])
        self.assertEqual(file("A_paper.pdf", b"%PDF-1.4")["things"][0]["to"][0], "inbox")
        for name, s in (("x.epub", b"PK\x03\x04no"), ("x.exe", b"MZ\0\0")):
            got = file(name, s)
            self.assertTrue(not got["things"] and got.get("say"), name)


class Sample(unittest.TestCase):
    """What comes with the app to try it with."""
    def test_whole(self):
        demo = lambda n: json.loads((ROOT / "demo" / n).read_text())
        docs, pics = {d["id"] for d in demo("library.json")}, demo("pictures.json")
        for p in pics:
            self.assertTrue((ROOT / "demo/pictures" / (p["img"][5:] + ".webp")).exists() and p["licence"] == "Public domain", p["title"])
        for l in demo("lists.json"):
            for i in l["items"]:
                self.assertTrue(i.get("doc") in docs if i["kind"] == "book" else i["url"], i["title"])
        self.assertTrue(all(s["home"].startswith("https://en.wikisource.org/") and all(p["year"] < 1930 for p in s["pieces"]) for s in demo("follow.json")["sources"]))

    def test_unfollowed_stays_so(self):
        was = follow.DB
        follow.DB = TMP / "sample.sqlite"
        try:
            follow.seed(); n = len(follow.sources())
            follow.drop(follow.sources()[0]["id"]); follow.seed()
            self.assertEqual((len(follow.sources()), n > 3), (n - 1, True))
        finally:
            follow.DB = was


class Covers(unittest.TestCase):
    """The wanted list, opened: covers for the books that have none, asked for by title and author only."""
    def setUp(self):
        import catalogue, wanted
        self.c, self.w, self.asked, self.was = catalogue, wanted, [], (catalogue.fetch, time.sleep)
        time.sleep = lambda s: None
        books = [("A Quiet Harbour: a tale", "Ann Example", ""), ("Nobody Has This", "Bo Sample", ""), ("Dressed", "Cy Model", "https://covers.openlibrary.org/b/id/5-M.jpg")]
        wanted.save([dict(id=str(i), title=t, author=a, cover=c, status="listed", looked=True, note="mine") for i, (t, a, c) in enumerate(books)])

    def tearDown(self):
        self.c.fetch, time.sleep = self.was
        self.w.LOOKING.clear()
        self.w.FILE.unlink(missing_ok=True)

    def answer(self, url, timeout=20):
        self.asked.append(url)
        return json.dumps({"docs": [dict(title="A Quiet Harbour", author_name=["Someone Else"], cover_i=1, edition_count=90), dict(title="A Quiet Harbour", author_name=["Ann Example"], cover_i=7, edition_count=3)] if "Harbour" in url else []}).encode()

    def opened(self):
        self.w.covers()
        for t in threading.enumerate():
            if t is not threading.current_thread() and getattr(t, "_target", None) is self.w.look_for:
                t.join(5)
        return {r["title"]: r for r in self.w.load()}

    def test_asked_once(self):
        self.c.fetch = self.answer
        got = self.opened()
        self.assertEqual(got["A Quiet Harbour: a tale"]["cover"], "https://covers.openlibrary.org/b/id/7-M.jpg")   # hers, not the other one
        self.assertEqual(got["Nobody Has This"]["cover"], "")
        self.assertEqual(len(self.asked), 2)
        self.assertFalse([u for u in self.asked if "mine" in u or "tale" in u])
        self.opened()
        self.assertEqual(len(self.asked), 2)   # nobody had it: not asked again today
        self.assertFalse(self.w.LOOKING)

    def test_offline_is_asked_again(self):
        def down(url, timeout=20):
            self.asked.append(url)
            raise OSError("down")
        self.c.fetch = down
        self.assertNotIn("asked", self.opened()["Nobody Has This"])
        self.assertEqual(len(self.asked), 1)   # one refusal is enough
        self.opened()
        self.assertEqual(len(self.asked), 2)

    def test_only_covers_by_address(self):
        self.c.fetch = self.answer
        for bad in ("https://covers.openlibrary.org.example/b/id/1-M.jpg", "http://127.0.0.1/b/id/1-M.jpg", "https://covers.openlibrary.org/b/id/1-M.jpg?x=1", "file:///etc/passwd", ""):
            self.assertIsNone(self.c.cover_from(bad))
        self.assertEqual(self.asked, [])


class Missing(unittest.TestCase):
    def test_says_what_to_do(self):
        import paths, server
        was = server.TOKEN, paths.BUILT, paths.DATA
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            server.TOKEN, paths.BUILT, paths.DATA = d / "token", d / "library.js", d
            try:
                self.assertIn("--demo", server.missing())
                self.assertEqual((server.library()["docs"], server.pictures()), ([], {}))
                (d / "token").write_text("x")
                self.assertIn("has not been read", server.missing())
                (d / "library.json").write_text("[]")
                self.assertIn("app/build_data.py", server.missing())
                (d / "library.js").write_text("window.LIB = {};\n")
                self.assertEqual(server.missing(), "")
            finally:
                server.TOKEN, paths.BUILT, paths.DATA = was


if __name__ == "__main__":
    unittest.main()
