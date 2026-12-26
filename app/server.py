#!/usr/bin/env python3
"""Librarian server: static front end + small JSON API. Stdlib only.

  python3 app/server.py [port]           → http://127.0.0.1:8823, your own library (needs a Readwise token: README.md)
  python3 app/server.py --demo [port]    → http://127.0.0.1:8824, a sample library; no account, nothing of yours is read or written

Writes are DRY RUN unless LIBRARIAN_LIVE=1: every change is kept in data/waiting.json (app/changes.py) and logged in
data/outbox.jsonl, and nothing is sent to Readwise. The live path below has not been exercised against the real library yet.
"""
import base64, getpass, gzip, json, os, pathlib, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP = pathlib.Path(__file__).resolve().parent
ROOT = APP.parent
sys.path.insert(0, str(APP))


def demo():
    """Point everything at a set-aside copy of demo/ and switch off every way out to Readwise. Before the other parts load."""
    data = pathlib.Path(os.environ.get("LIBRARY_DEMO_DATA") or ROOT / "data/demo")
    data.mkdir(parents=True, exist_ok=True)
    for name in ("library.js", "library.json", "enrich.json"):
        shutil.copyfile(ROOT / "demo" / name, data / name)
    os.environ.update(LIBRARY_DATA=str(data), LIBRARY_DEMO="1", LIBRARY_SYNC_MIN="0", LIBRARIAN_FOLLOW_MIN="0")
    for k in ("LIBRARIAN_LIVE", "LIBRARIAN_UPLOAD", "LIBRARIAN_FETCH_CMD", "LIBRARIAN_WANTED", "LIBRARIAN_INBOX", "LIBRARIAN_OUTBOX", "LIBRARIAN_CATALOGUE", "LIBRARIAN_FOLLOW", "LIBRARIAN_LISTS", "LIBRARIAN_TODAY"):
        os.environ.pop(k, None)


DEV = "--dev" in sys.argv
if __name__ == "__main__" and "--demo" in sys.argv:
    demo()
if __name__ == "__main__" and DEV:                       # for working on it: reads and sends nothing by itself, starts again when a .py is saved
    os.environ["LIBRARY_SYNC_MIN"] = os.environ["LIBRARIAN_FOLLOW_MIN"] = "0"
    for k in ("LIBRARIAN_LIVE", "LIBRARIAN_UPLOAD"):
        os.environ.pop(k, None)


PARTS = lambda: [*APP.glob("*.py"), *APP.glob("sources/*.py")]


def again_when_saved():
    stamp = lambda: max(f.stat().st_mtime for f in PARTS())
    was = stamp()
    while True:
        time.sleep(.5)
        if stamp() == was:
            continue
        was = stamp()
        try:
            for f in PARTS():
                compile(f.read_text(), str(f), "exec")
        except SyntaxError as e:
            print(f"{e}: still running what was there", flush=True)
            continue
        os.execv(sys.executable, [sys.executable, *sys.argv])
import catalogue  # noqa: E402
import bring  # noqa: E402
import changes  # noqa: E402
import discover  # noqa: E402
import follow  # noqa: E402
import images  # noqa: E402
import lists  # noqa: E402
import look  # noqa: E402
import paths  # noqa: E402
import providers  # noqa: E402
import similar  # noqa: E402
import sync  # noqa: E402
import upload  # noqa: E402
import wanted  # noqa: E402

LIVE = os.environ.get("LIBRARIAN_LIVE") == "1"
OUTBOX = pathlib.Path(os.environ.get("LIBRARIAN_OUTBOX") or paths.DATA / "outbox.jsonl")
TOKEN = pathlib.Path.home() / ".config/readwise/token"
CLAUDE = os.environ.get("LIBRARIAN_CLAUDE") or shutil.which("claude") or shutil.which("claude", path=f"/etc/profiles/per-user/{getpass.getuser()}/bin")
MODEL = os.environ.get("LIBRARIAN_MODEL", "claude-sonnet-5-5")
# front-end op → Reader v3 update field. progress is not in the public update API as far as checked → stays queued
FIELDS = {"tags": "tags", "location": "location", "title": "title", "author": "author", "published date": "published_date"}


def library():
    if not paths.BUILT.exists():   # the rest still works; the page says what to do (missing)
        return {"docs": [], "hl": {}, "shelves": []}
    lib = paths.books()
    return {**lib, "docs": changes.over(lib["docs"])}


def log(entry):
    OUTBOX.parent.mkdir(exist_ok=True)
    with OUTBOX.open("a") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **entry}, ensure_ascii=False) + "\n")


def send(entry):
    """One change → Reader. → (sent | again | refused, why, seconds to wait if it said)"""
    req = urllib.request.Request(f"{upload.api()}/api/v3/update/{entry['id']}/", method="PATCH", data=json.dumps({FIELDS[entry["op"]]: entry["value"]}).encode(),
                                 headers={"Authorization": f"Token {upload.token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30):
            said = ("sent", "", None)
    except urllib.error.HTTPError as e:   # 429 says how long to wait; other 4xx will not change by asking again
        after = e.headers.get("Retry-After") or ""
        said = ("again" if e.code == 429 or e.code >= 500 else "refused", f"{e.code} {e.reason}", min(90, int(after)) if after.isdigit() else None)
    except OSError as e:
        said = ("again", f"no answer ({type(e).__name__})", None)
    if said[0] != "again":
        log({**entry, "sent": said[0] == "sent", **({"why": said[1]} if said[1] else {})})
    return said


def write(body):
    """One change from the UI, or {"many": [changes]}, or {"send": true} for those made while the switch was off. On disk first
    (app/changes.py); then, when live, to Reader one at a time in the background. → what is kept"""
    if body.get("send"):
        if LIVE:
            changes.release()
        some = []
    else:
        some = body.get("many") or [body]
    kept = changes.take(some, LIVE, FIELDS)
    for e in some:
        if not LIVE or e["op"] not in FIELDS:
            log({**e, "sent": False, "why": "dry run" if not LIVE else f"no API field for {e['op']}"})
    if LIVE:
        changes.start(send)
    return {"mode": "live" if LIVE else "dry-run", "waiting": kept}


def laid_over():
    """GET /data/edits.js: what the page lays over the library before it is first drawn."""
    return "window.EDITS = " + json.dumps({"live": LIVE, "changes": changes.current(), "rows": wanted.visible(wanted.load())}, ensure_ascii=False).replace("</", "<\\/") + ";\n"


SYSTEM = """You are the librarian of one reader's personal library. You know every item on the shelves (listed below, one per line:
index | title | author | year first published | kind | tags | progress%). Answer the reader's request in at most three plain sentences, warm and exact, no lists.
Pick up to 8 items from the library that answer it best (by index, each with a reason of at most 12 words).
If the request is for something new, or the library is thin on it, add up to 5 books not in the library (title, author, reason).
Only recommend real books you are confident exist. Never invent library items."""
SHELF = ("\n\n(Make this a shelf: up to 8 from the library, and unless I said only my own books, 4 to 6 I do not own that belong beside them. "
         "In `say`, one sentence on what holds the shelf together.)")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["say", "picks", "elsewhere"], "properties": {
    "say": {"type": "string"},
    "picks": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["i", "why"],
                                         "properties": {"i": {"type": "integer"}, "why": {"type": "string"}}}},
    "elsewhere": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["title", "author", "why"],
                                             "properties": {"title": {"type": "string"}, "author": {"type": "string"}, "why": {"type": "string"}}}}}}


SIGNED = {"in": bool(CLAUDE), "at": 0}   # is the Claude command line there and signed in? Asked at the start, and again now and then while it is not


def signed_in():
    try:
        out = subprocess.run([CLAUDE, "auth", "status"], capture_output=True, text=True, timeout=20, cwd="/tmp").stdout
        SIGNED["in"] = json.loads(out).get("loggedIn") is not False
    except (ValueError, AttributeError, OSError, subprocess.TimeoutExpired):   # an older one that cannot say: asking will show
        pass


def librarian():
    if CLAUDE and time.time() - SIGNED["at"] > (3600 if SIGNED["in"] else 120):
        SIGNED["at"] = time.time()
        threading.Thread(target=signed_in, daemon=True).start()
    return SIGNED["in"]


def need_claude():
    if not CLAUDE:
        raise RuntimeError("The librarian needs the Claude command line (claude.com/claude-code), which is not installed here. Search works without it.")


def told(out):
    """The command line's reply, or what went wrong in words a reader can use."""
    try:
        reply = json.loads(out.stdout)
    except ValueError:
        raise RuntimeError("The Claude command line gave no answer. Try again.") from None
    if reply.get("is_error"):
        said = str(reply.get("result"))
        if re.search(r"log ?in|logged|auth|api key", said, re.I):
            SIGNED.update({"in": False, "at": time.time()})
            raise RuntimeError("The librarian is not signed in. Run `claude` in a terminal, sign in, and ask again.")
        raise RuntimeError(said[:300])
    return reply


def ask(question, history=()):
    """Plain-English request → {say, picks:[{id, why}], elsewhere:[{title, author, why}]}. Runs on the Claude CLI login."""
    need_claude()
    docs = library()["docs"]
    lines = "\n".join(f"{i} | {d['t'][:70]} | {d['a'][:40]} | {d.get('y') or ''} | {d['kind']} | {' '.join(d['tags'][:8])} | {round(d['p'] * 100)}"
                      for i, d in enumerate(docs))
    out = subprocess.run(
        [CLAUDE, "-p", "--model", MODEL, "--output-format", "json", "--no-session-persistence",
         "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "",
         "--json-schema", json.dumps(SCHEMA), "--system-prompt", SYSTEM + "\n\n<library>\n" + lines + "\n</library>",
         "".join(f"Earlier, the reader asked: {h.get('q', '')}\nYou answered: {h.get('say', '')}\n\n" for h in history) + question],
        capture_output=True, text=True, timeout=180, cwd="/tmp")
    reply = told(out)
    a = reply.get("structured_output") or {}
    picks = [{"id": docs[p["i"]]["id"], "why": p["why"]} for p in a.get("picks", []) if 0 <= p["i"] < len(docs)]
    return {"say": a.get("say", ""), "picks": picks, "elsewhere": a.get("elsewhere", [])}


SUGGEST = """You are the librarian of one reader's personal library (listed below for their taste: title | author | tags).
The reader wants books to acquire. Return a list of real books that answer the request: as many as they ask for, otherwise 12, never more than 100.
If the request names one specific book, return that book first and then up to 5 close neighbours.
Prefer books NOT already in the library unless the request is a canon or reading list, in which case list the canon as it is.
For each: title (no subtitle), author, year first published (negative for BCE), why (at most 12 words, specific, no hype).
Only books you are confident exist. Order them the way a good bookseller would lay them out."""
BOOKS = {"type": "object", "additionalProperties": False, "required": ["say", "books"], "properties": {
    "say": {"type": "string"},
    "books": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["title", "author", "year", "why"],
                                         "properties": {"title": {"type": "string"}, "author": {"type": "string"}, "year": {"type": ["integer", "null"]}, "why": {"type": "string"}}}}}}


def suggest(question):
    """Plain-English request → {say, books:[{title, author, year, why}]} to put on the wanted list."""
    need_claude()
    docs = [d for d in library()["docs"] if d["kind"] == "book"]
    lines = "\n".join(f"{d['t'][:60]} | {d['a'][:30]} | {' '.join(d['tags'][:5])}" for d in docs)
    out = subprocess.run(
        [CLAUDE, "-p", "--model", MODEL, "--output-format", "json", "--no-session-persistence",
         "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "",
         "--json-schema", json.dumps(BOOKS), "--system-prompt", SUGGEST + "\n\n<library>\n" + lines + "\n</library>", question],
        capture_output=True, text=True, timeout=600, cwd="/tmp")
    reply = told(out)
    a = reply.get("structured_output") or {}
    return {"say": a.get("say", ""), "books": a.get("books", [])}


PICS = {"at": 0, "url": {}}


def pictures():
    """id → cover address, from the library itself: the image route fetches nothing else."""
    at = paths.BUILT.stat().st_mtime if paths.BUILT.exists() else 0
    if not at:
        return {}
    if at != PICS["at"]:
        PICS.update(at=at, url={d["id"]: d["img"] for d in paths.books()["docs"] if d["img"]})
    return PICS["url"]


def take_in(body):
    """A file from this computer → the inbox folder and the list; on to Reader when uploads are on. {name, data: base64}"""
    name = re.sub(r"[^\w\-. ()]", "", pathlib.PurePath(body.get("name") or "").name).strip(". ")[:120]
    data = base64.b64decode(body.get("data") or "")
    if not re.search(r"\.(epub|pdf)$", name, re.I) or not data.startswith((b"PK", b"%PDF")):
        raise ValueError("only epub and pdf files can be brought in")
    wanted.INBOX.mkdir(parents=True, exist_ok=True)
    path = wanted.INBOX / name
    path.write_bytes(data)
    title, author = path.stem, ""
    if path.suffix.lower() == ".epub":
        book = providers.look_inside(data)
        title, author = book["title"] or title, " and ".join(book["authors"][:2])
    return wanted.arrived(path, title, author)


def get_book(item):
    """Ask the book provider for a file. It lands in data/inbox/; sending it on to Reader is a write → dry run unless live."""
    wanted.INBOX.mkdir(parents=True, exist_ok=True)
    result = providers.active().get(item, wanted.INBOX)
    log({"op": "get", "title": item.get("title"), "value": result, "sent": False, "why": "import to Reader not wired yet"})
    return result


def following(b):
    """{address, name?} follow it · {all: true} everything suggested · {drop: id} · {refresh: true} → {sources, suggestions, added?, note?}"""
    out = {}
    if b.get("address"):
        out["added"] = follow.add(b["address"], b.get("name") or "")
    elif b.get("all"):   # each on its own: one that is down must not lose the rest
        def one(s):
            try:
                follow.add(s["address"])
            except follow.Quiet as e:
                return f"{s['name']} {e}"
        with ThreadPoolExecutor(5) as pool:
            out["note"] = ". ".join(n for n in pool.map(one, follow.suggestions()) if n)
    elif b.get("drop"):
        follow.drop(b["drop"])
    elif b.get("refresh"):
        out["new"] = follow.refresh(force=True)
    return {**out, "sources": follow.sources(), "suggestions": follow.suggestions()}


def today(q, b):
    """What Discover shows. POST {pass|unpass|opened: key} · {more} · {ask: true} asks Open Library for books near yours · {picture: true}"""
    for k, f in (("pass", lambda k: follow.mark(k, "passed")), ("unpass", follow.unpass), ("opened", lambda k: follow.mark(k, "opened"))):
        if b.get(k):
            f(b[k])
            return {"ok": True}
    return {**discover.today(library()["docs"], lists.load(), more=bool(b.get("more")), ask=bool(b.get("ask")), pic=bool(b.get("picture"))), "sources": follow.sources(), "suggestions": follow.suggestions()}


def piece_picture(p, w):
    """A piece's small picture on this disk: a sample one, a cover, or a copy made of the original. Only of pieces the server itself has met."""
    url = (p or {}).get("img") or ""
    if url.startswith("demo:"):
        name = re.sub(r"[^a-z0-9-]", "", url[5:]) + ".webp"
        return next((f for d in ("covers", "pictures") if (f := ROOT / "demo" / d / name).is_file()), None)
    if url.startswith("/api/cover?"):
        return asked_cover(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query))
    if p.get("doc") and not url:
        return piece_picture({"img": pictures().get(p["doc"], "")}, w)
    return look.picture(url, w) if url.startswith("http") else None


def asked_cover(q):
    """?k=<work in the store> or ?u=<address of an Open Library cover> → the file; kept=1 = only if it is here"""
    ask = not q.get("kept")
    return catalogue.cover_from(q["u"][0], ask) if q.get("u") else catalogue.cover_file(q.get("k", [""])[0], ask)


def missing():
    """No shelves to show: what is wrong and what to do, or '' when all is well."""
    if paths.BUILT.exists():
        return ""
    if (paths.DATA / "library.json").exists():
        return "Your library is here, but its shelves have not been built. In the folder of the app run: python3 app/build_data.py. Then load this page again."
    if TOKEN.exists():
        return "Your library has not been read from Readwise yet. It is fetched while the server runs and takes a minute or so; then load this page again. If nothing comes, run: python3 tools/fetch_library.py and then python3 app/build_data.py."
    return "There is no library here yet. Put your Readwise access token (readwise.io/access_token) in ~/.config/readwise/token and start the server again. To look around first: python3 app/server.py --demo"


def item_met(key):
    """A piece by its key: followed, found, or on a list."""
    return follow.known(key) or next((i for l in lists.load() for i in l["items"] if i["key"] == key), None)


ROUTES = {
    ("GET", "/api/health"): lambda q, b: {"ok": True, "mode": "live" if LIVE else "dry-run", "upload": "live" if upload.live() else "off", "provider": providers.active().name, "inbox": str(wanted.INBOX).replace(str(pathlib.Path.home()), "~", 1),
                                             "missing": missing(), "demo": paths.DEMO, "dev": DEV, "librarian": librarian(), "library": int(sync.BUILT.stat().st_mtime) if sync.BUILT.exists() else 0, "synced": int(sync.state().get("since", 0)), "version": VERSION,
                                             "build": round(max((APP / f).stat().st_mtime for f in ("index.html", "app.css", "beyond.css", "app.js", "box.js", "search.js", "window.js", "pick.js", "edits.js", "address.js", "piece.js", "look.js", "discover.js", "lists.js", "bring.js", "keys.js")), 2)},
    ("GET", "/api/catalogue"): lambda q, b: providers.active().search(q.get("q", [""])[0]),
    ("GET", "/api/outbox"): lambda q, b: [json.loads(l) for l in OUTBOX.read_text().splitlines()][-50:] if OUTBOX.exists() else [],
    ("POST", "/api/write"): lambda q, b: write(b),
    ("GET", "/api/changes"): lambda q, b: changes.current(),
    ("POST", "/api/ask"): lambda q, b: ask((f"(I am looking at: {b['where']})\n" if b.get("where") else "") + b["q"] + (SHELF if b.get("shelf") else ""), b.get("history") or ()),
    ("POST", "/api/import"): lambda q, b: take_in(b),
    ("POST", "/api/get"): lambda q, b: get_book(b),
    ("POST", "/api/sync"): lambda q, b: sync.now(full=bool(b.get("full"))),
    ("POST", "/api/suggest"): lambda q, b: suggest(b["q"]),
    ("GET", "/api/wanted"): lambda q, b: wanted.load() if q.get("all") else (q.get("open") and wanted.covers()) or wanted.visible(wanted.load()),
    # the local catalogue: fast, marked owned / wanted / inbox / rejected / none. remote=0 → never ask Open Library (as-you-type)
    ("GET", "/api/search"): lambda q, b: catalogue.search(q.get("q", [""])[0], remote=q.get("remote", ["1"])[0] != "0", limit=min(int(q.get("limit", ["20"])[0]), 60)),
    ("GET", "/api/author"): lambda q, b: catalogue.author(q.get("name", [""])[0], fresh=bool(q.get("fresh")), ask=not q.get("kept")),
    ("GET", "/api/similar"): lambda q, b: similar.similar(q.get("title", [""])[0], q.get("author", [""])[0], ask=not q.get("kept")),   # kept=1 → ask nobody
    ("GET", "/api/stats"): lambda q, b: catalogue.stats(),
    # inbox → Reader. Logs to the outbox unless LIBRARIAN_UPLOAD=1; with it, the fetch queue sends each book by itself
    ("GET", "/api/upload"): lambda q, b: upload.plan(),
    ("POST", "/api/upload"): lambda q, b: upload.send_rows(b.get("ids")),
    ("POST", "/api/wanted"): lambda q, b: wanted.handle(b),
    # beyond the shelves (docs/discovery.md)
    ("GET", "/api/discover"): today,
    ("POST", "/api/discover"): today,
    ("POST", "/api/follow"): lambda q, b: following(b),
    ("GET", "/api/look"): lambda q, b: look.ask(q.get("from", [""])[0], q.get("q", [""])[0], min(int(q.get("n", ["8"])[0]), 24)),
    ("GET", "/api/essays"): lambda q, b: follow.search(q.get("q", [""])[0], 3, typing=True),   # as you type: only what is here
    ("GET", "/api/piece"): lambda q, b: follow.known(q.get("k", [""])[0], opening=True) or item_met(q.get("k", [""])[0]) or {},
    ("GET", "/api/lists"): lambda q, b: lists.load(),
    ("POST", "/api/lists"): lambda q, b: lists.handle(b),
    ("POST", "/api/understand"): lambda q, b: bring.understand(b),
}


VERSION = (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "dev"
HOSTS = {"127.0.0.1", "localhost", *os.environ.get("LIBRARY_HOSTS", "").split()}   # names this app is reached by; anything else is refused
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".webmanifest": "application/manifest+json",
         ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
BOOKS_AS = {".epub": "application/epub+zip", ".pdf": "application/pdf"}
ZIPPED = {}   # path → (etag, gzipped bytes)


class Handler(BaseHTTPRequestHandler):
    def known_host(self):
        return (self.headers.get("Host") or "").rsplit(":", 1)[0] in HOSTS

    def body(self, code, data, ctype, **headers):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def static(self):
        """The front end's own files, nothing else in the folder. Text goes gzipped; unchanged files answer 304."""
        name = urllib.parse.unquote(urllib.parse.urlparse(self.path).path).lstrip("/") or "index.html"
        if name == "data/edits.js":
            return self.body(200, laid_over().encode(), TYPES[".js"], Cache_Control="no-store")
        path = paths.BUILT if name == "data/library.js" else (APP / name).resolve()
        if path.suffix not in TYPES or not (path == paths.BUILT or APP in path.parents) or not path.is_file():
            return self.send_error(404)
        st = path.stat()
        tag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
        if tag in (self.headers.get("If-None-Match") or ""):
            self.send_response(304)
            self.send_header("ETag", tag)
            self.send_header("Cache-Control", "no-cache")
            return self.end_headers()
        extra = {"ETag": tag, "Cache_Control": "no-cache"}
        if path.suffix in (".png", ".ico") or "gzip" not in (self.headers.get("Accept-Encoding") or ""):
            return self.body(200, path.read_bytes(), TYPES[path.suffix], **extra)
        if ZIPPED.get(path, ("",))[0] != tag:
            ZIPPED[path] = (tag, gzip.compress(path.read_bytes(), 6))
        self.body(200, ZIPPED[path][1], TYPES[path.suffix], Content_Encoding="gzip", Vary="Accept-Encoding", **extra)

    def picture(self):
        """GET /api/img?id=<document>&w=<width> → a small copy of its cover; 404 when it has none worth showing."""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        url = pictures().get(q.get("id", [""])[0])
        if (url or "").startswith("demo:"):   # the sample library carries its own covers
            path = ROOT / "demo/covers" / (re.sub(r"[^a-z0-9-]", "", url[5:]) + ".webp")
            return self.body(200, path.read_bytes(), "image/webp", Cache_Control="max-age=86400") if path.is_file() else self.send_error(404)
        try:
            path = url and images.get(url, int(q.get("w", ["320"])[0]))
        except Exception:
            path = None
        if url and not images.MAGICK:   # no ImageMagick on this machine: the original
            self.send_response(302)
            self.send_header("Location", url)
            return self.end_headers()
        if not path:
            return self.send_error(404)
        self.body(200, path.read_bytes(), "image/webp", Cache_Control="max-age=31536000, immutable")

    def api(self, method):
        url = urllib.parse.urlparse(self.path)
        route = ROUTES.get((method, url.path))
        if not route:
            return False
        origin = self.headers.get("Origin")   # only this app's own pages may call the API
        if method == "POST" and (self.headers.get("Content-Type", "").split(";")[0] != "application/json"
                                 or (origin and urllib.parse.urlparse(origin).hostname not in HOSTS)):
            self.send_error(403)
            return True
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n)) if n else {}
            code, out = 200, route(urllib.parse.parse_qs(url.query), body)
        except follow.Quiet as e:   # something to say, not a fault
            code, out = 422, {"error": str(e)}
        except FileNotFoundError as e:
            name = pathlib.Path(e.filename or "").name
            code, out = 500, {"error": (missing() if name in ("library.js", "library.json") else "") or f"The file {name or 'it needs'} is missing. If it came with the app, get the app again; if you moved it out of data/, put it back"}
        except Exception as e:  # report to the UI rather than drop the connection
            code, out = 500, {"error": str(e)[:300] if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}"[:300]}
        data = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        return True

    def cover(self):
        """GET /api/cover?k=<work key> → the image, from data/covers/ (fetched once; with kept=1, only if it is there)."""
        try:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            path = asked_cover(q)
            data = path.read_bytes() if path else None
        except Exception:
            data = None
        if not data:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "max-age=31536000, immutable")
        self.end_headers()
        self.wfile.write(data)

    def piece_file(self):
        """GET /api/pic?k=<piece key>&w= → its picture, small. Asked for here, so that no museum or newsletter sees your browser."""
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        p = item_met(q.get("k", [""])[0])
        try:
            path = p and piece_picture(p, int(q.get("w", ["320"])[0]))
        except Exception:
            path = None
        if not path:
            return self.send_error(404)
        self.body(200, path.read_bytes(), "image/jpeg" if path.suffix == ".jpg" else "image/webp", Cache_Control="max-age=86400")

    def list_file(self):
        """GET /api/lists/file?id=&as=md|html → a list to take elsewhere."""
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        one = next((l for l in lists.load() if l["id"] == q.get("id", [""])[0]), None)
        if not one:
            return self.send_error(404)

        def small(i):
            try:
                return (f := piece_picture(i, 320)) and f.stat().st_size < 400_000 and f
            except Exception:
                return None
        web = q.get("as", [""])[0] == "html"
        data = lists.page(one, small) if web else lists.markdown(one)
        name = urllib.parse.quote(lists.filename(one, "html" if web else "md"))
        self.body(200, data.encode(), "text/html; charset=utf-8" if web else "text/markdown; charset=utf-8", Content_Disposition=f"attachment; filename*=UTF-8''{name}", X_Content_Type_Options="nosniff", Cache_Control="no-store",
                  Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'; img-src data:")

    def book_file(self):
        """GET /api/file?id=<wanted row> → the fetched book. /api/file/cover?id= → the picture inside it. Only files in the inbox folder."""
        url = urllib.parse.urlparse(self.path)
        row = next((r for r in wanted.load() if r["id"] == urllib.parse.parse_qs(url.query).get("id", [""])[0]), {})
        path = pathlib.Path(row.get("path") or "/").resolve()
        if wanted.INBOX.resolve() not in path.parents or path.suffix.lower() not in BOOKS_AS or not path.is_file():
            return self.send_error(404)
        if url.path == "/api/file/cover":
            data, kind = providers.picture_in(path)
            return self.body(200, data, kind, Cache_Control="max-age=86400", Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'; img-src data:") if data else self.send_error(404)
        name = urllib.parse.quote(path.name)
        self.body(200, path.read_bytes(), BOOKS_AS[path.suffix.lower()], Content_Disposition=f"{'inline' if path.suffix.lower() == '.pdf' else 'attachment'}; filename*=UTF-8''{name}", X_Content_Type_Options="nosniff")

    def do_GET(self):
        if not self.known_host():
            return self.send_error(403)
        if re.match(r"/api/file(/cover)?\?", self.path):
            return self.book_file()
        if self.path.startswith("/api/cover?"):
            return self.cover()
        if self.path.startswith("/api/pic?"):
            return self.piece_file()
        if self.path.startswith("/api/lists/file?"):
            return self.list_file()
        if self.path.startswith("/api/img?"):
            return self.picture()
        self.api("GET") or self.static()

    do_HEAD = do_GET

    def do_POST(self):
        if not self.known_host():
            return self.send_error(403)
        self.api("POST") or self.send_error(404)

    def log_message(self, fmt, *args):
        line = str(args[0] if args else "")
        if "/api/" in line and "/api/img" not in line and "/api/pic" not in line and "/api/health" not in line:
            super().log_message(fmt, *args)


if __name__ == "__main__":
    port = next((int(a) for a in sys.argv[1:] if a.isdigit()), 8831 if DEV else 8824 if paths.DEMO else 8823)
    if paths.OWN and not paths.BUILT.exists() and not TOKEN.exists():
        print(f"No library yet. Put your Readwise access token (https://readwise.io/access_token) in {TOKEN} and start again, or try: python3 app/server.py --demo", flush=True)
    print(f"Librarian on http://127.0.0.1:{port} · {'sample library' if paths.DEMO else 'writes: ' + ('LIVE' if LIVE else 'dry run')} · books from: {providers.active().name}", flush=True)
    librarian()
    wanted.recover()
    if LIVE:
        changes.start(send)
    threading.Thread(target=catalogue.start, daemon=True).start()
    threading.Thread(target=sync.loop, args=(lambda: images.MAGICK and images.warm(list(pictures().values())),), daemon=True).start()
    if paths.DEMO:
        follow.seed()
        if not wanted.FILE.exists():
            wanted.add(json.loads((ROOT / "demo/wanted.json").read_text()))
    threading.Thread(target=follow.loop, daemon=True).start()
    if DEV:
        threading.Thread(target=again_when_saved, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
