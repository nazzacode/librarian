"""Book providers: where the wanted list's editions and fetched files come from.

A provider is anything with:
    name                      str
    search(query)          →  [{key, title, author, year, cover, source, can_get}]
    get(item, inbox_dir)   →  {status: "saved" | "unavailable" | "requested" | "unreached", path?, note?, tried?}

`get` puts a file in inbox_dir and returns its path; the server then imports it to Reader.
Same shape as a search → download tool, so another provider can be dropped in: write a class here (or in a
separate module), and select it with LIBRARIAN_PROVIDER=<name>.

Default: Free = the sources in Free.SOURCES: Standard Ebooks, Project Gutenberg and Wikisource at once, then the Internet
Archive. All of them give away books that are out of copyright (in the United States at least); nothing else is asked.
A source is a class with name, find(title, author) → item | None, and get(item, inbox_dir). A book none of them has
comes back "requested", and one nobody could be asked about "unreached"; both are kept on the wanted list.

While it works a provider may call tell("Standard Ebooks", done, total): the app shows it as progress.
"""
import datetime, html, json, os, pathlib, queue, re, threading, time, unicodedata, urllib.error, urllib.parse, urllib.request, zipfile

UA = {"User-Agent": "librarian/0.2 (a reader's own library tool; one book at a time)"}
BIGGEST = 200_000_000
LOOK = 8   # seconds a library has to answer a question; after that it is slow today and the next is asked
ear = threading.local()   # .tell = who wants to hear how this thread's fetch is going, and may stop it by raising (app/wanted.py)


class Stopped(Exception):
    """The reader does not want this one after all."""


def tell(what, done=0, total=0):
    getattr(ear, "tell", lambda *a: None)(what, done, total)


def silent(e):
    return "did not answer" + (f" (error {e.code})" if getattr(e, "code", 0) else "")


def plain(s):
    s = unicodedata.normalize("NFKD", html.unescape(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s.replace("'", "")).strip()


def bare(title):
    """'The Prince: a new translation' → 'prince': what two editions of one book have in common."""
    return re.sub(r"^(the|a|an) ", "", plain(re.sub(r"\s*[:;(\[].*", "", title or "")))


def surname(author):
    """'Webb, Beatrice, 1858-1943' and 'Beatrice Webb' → 'webb'. Only the first of several authors."""
    first = re.split(r"\s+(?:and|&)\s+|;", author or "")[0]
    return (plain(first.split(",")[0] if "," in first else first).split() or [""])[-1]


def same_book(title, author, got_title, got_author):
    """Same title (subtitles aside) and, when both are known, the asked-for surname among the names given."""
    names = plain(" ".join(got_author) if isinstance(got_author, (list, tuple)) else got_author)
    return bool(bare(title)) and bare(title) == bare(got_title) and (not surname(author) or not names or surname(author) in names.split())


def fetch_text(url, timeout=LOOK):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def download(url, name, timeout=12):
    """The bytes at url, a piece at a time, telling how far it has got. data: may be any file; the caller checks it."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        total, got, parts = int(r.headers.get("Content-Length") or 0), 0, []
        while piece := r.read(65536):
            got += len(piece)
            if got > BIGGEST:
                raise ValueError("the file is too large")
            parts.append(piece)
            tell(name, got, total)
    return b"".join(parts)


def look_inside(data):
    """An epub's own title, authors and amount of text. Raises when it is not an epub."""
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        box = z.read("META-INF/container.xml").decode("utf-8", "replace")
        opf = z.read(html.unescape(re.search(r'full-path="([^"]+)"', box).group(1))).decode("utf-8", "replace")
        size = sum(i.file_size for i in z.infolist() if re.search(r"\.x?html?$", i.filename, re.I))
    find = lambda tag: [html.unescape(re.sub(r"<[^>]+>", "", m)) for m in re.findall(rf"<dc:{tag}\b[^>]*>(.*?)</dc:{tag}>", opf, re.S)]
    return dict(title=(find("title") or [""])[0], authors=find("creator"), size=size)


def picture_in(path):
    """The cover inside an epub → (bytes, type), or (None, "")."""
    kinds = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "svg": "image/svg+xml", "webp": "image/webp"}
    try:
        with zipfile.ZipFile(path) as z:
            box = z.read("META-INF/container.xml").decode("utf-8", "replace")
            at = html.unescape(re.search(r'full-path="([^"]+)"', box).group(1))
            items = re.findall(r"<(?:opf:)?item\b[^>]*>", z.read(at).decode("utf-8", "replace"))
            pick = next((i for i in items if "cover-image" in i), None) or next(i for i in items if re.search(r'(id|href)="[^"]*cover[^"]*"', i) and 'media-type="image/' in i)
            name = html.unescape(re.search(r'href="([^"]+)"', pick).group(1))
            data = z.read(str(pathlib.PurePosixPath(at).parent / urllib.parse.unquote(name)).removeprefix("./"))
            return (data, kinds[name.rsplit(".", 1)[-1].lower()]) if len(data) < 20_000_000 else (None, "")
    except Exception:   # a pdf, or an epub without one
        return None, ""


def keep(data, item, inbox_dir, source, url=""):
    """Check that the file is an epub, with text in it, of the book that was asked for; then put it in the inbox folder."""
    try:
        book = look_inside(data)
    except Exception:
        return {"status": "unavailable", "note": f"{source} did not return an epub"}
    if book["size"] < 3000:
        return {"status": "unavailable", "note": f"the file from {source} is empty"}
    want, got = bare(item.get("title")), plain(book["title"])
    if want and got and want not in got and bare(book["title"]) not in plain(item.get("title")) and surname(item.get("author")) not in plain(" ".join(book["authors"])).split():
        return {"status": "unavailable", "note": f"{source} returned a different book: {book['title'][:60]}"}
    name = re.sub(r"[^\w\- ]", "", f"{item.get('title', 'book')} - {item.get('author', '')}").strip(" -")[:120] or "book"
    path = pathlib.Path(inbox_dir) / f"{name}.epub"
    path.write_bytes(data)
    return {"status": "saved", "path": str(path), "note": source, **({"url": url} if url else {})}


def fetch_json(url, timeout=LOOK):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.load(r)


class OpenCatalogue:
    name = "Open Library + Project Gutenberg"

    def search(self, query):
        if len(query.strip()) < 3:
            return []
        q = urllib.parse.urlencode({"q": query, "limit": 20, "fields": "key,title,author_name,first_publish_year,cover_i,id_project_gutenberg"})
        seen, out = set(), []
        for b in fetch_json(f"https://openlibrary.org/search.json?{q}")["docs"]:
            author = (b.get("author_name") or [""])[0]
            k = (b["title"] + "|" + author).lower()
            if k in seen:
                continue
            seen.add(k)
            pg = (b.get("id_project_gutenberg") or [None])[0]
            out.append(dict(key=b["key"], title=b["title"], author=author, year=b.get("first_publish_year") or "",
                            cover=f"https://covers.openlibrary.org/b/id/{b['cover_i']}-M.jpg" if b.get("cover_i") else "",
                            source="gutenberg" if pg else "", gutenberg=pg, can_get=bool(pg)))
        return out[:8]

    def resolve(self, item):
        """Project Gutenberg epub URL for an item, or None. Uses Gutenberg's own OPDS search; matches on title + author surname."""
        hit = item if item.get("gutenberg") else Gutenberg().find(item.get("title", ""), item.get("author", ""))
        pg = hit and hit["gutenberg"]
        return f"https://www.gutenberg.org/ebooks/{pg}.epub3.images" if pg else None

    def get(self, item, inbox_dir):
        try:
            url = self.resolve(item)
        except OSError as e:   # catalogue slow or down: keep the request, don't fail the click
            return {"status": "unreached", "note": f"the public domain catalogue {silent(e)}"}
        if not url:
            return {"status": "requested", "note": "not in the public domain catalogue; kept on the wish list"}
        return keep(download(url, "Project Gutenberg"), item, inbox_dir, "Project Gutenberg", url)


class StandardEbooks:
    """standardebooks.org: carefully produced public-domain editions. Search = their catalogue page; file = the public epub link."""
    name = "Standard Ebooks"
    BASE = "https://standardebooks.org"

    def search(self, query):
        if len(query.strip()) < 3:
            return []
        url = f"{self.BASE}/ebooks?{urllib.parse.urlencode({'query': query, 'per-page': 12})}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=LOOK) as r:
            page = r.read().decode("utf-8", "replace")
        out = []
        for li in re.findall(r'<li typeof="schema:Book" about="(/ebooks/[^"]+)">(.*?)</li>', page, re.S):
            names = [html.unescape(n) for n in re.findall(r'property="schema:name">([^<]*)', li[1])]
            img = re.search(r'src="(/images/covers/[^"]+)"', li[1])
            if names:
                out.append(dict(key=li[0], title=names[0], author=names[1] if len(names) > 1 else "", year="", format="epub",
                                cover=self.BASE + img.group(1) if img else "", source="standardebooks", can_get=True))
        return out

    def get(self, item, inbox_dir):
        path = item.get("key", "")
        if not path.startswith("/ebooks/"):
            return {"status": "requested", "note": "not at Standard Ebooks"}
        slug = path[len("/ebooks/"):].replace("/", "_")
        url = f"{self.BASE}{path}/downloads/{slug}.epub"
        data = download(url + "?source=download", self.name)
        step = re.search(rb'http-equiv="refresh" content="0; url=([^"]+)"', data)   # their download page hands on to the file
        if data[:2] != b"PK" and step:
            data = download(self.BASE + html.unescape(step.group(1).decode()), self.name)
        return keep(data, item, inbox_dir, self.name)   # no "url": their download address is a web page that hands on to the file, not the file

    def find(self, title, author):
        return next((c for c in self.search(f"{bare(title)} {surname(author)}") if same_book(title, author, c["title"], c["author"])), None)


class Gutenberg(OpenCatalogue):
    name = "Project Gutenberg"

    def find(self, title, author):
        """Their own catalogue feed. Each entry is a title and an author; the number is the book."""
        feed = fetch_text("https://www.gutenberg.org/ebooks/search.opds/?" + urllib.parse.urlencode({"query": f"{bare(title)} {surname(author)}"}))
        for entry in re.findall(r"<entry>(.*?)</entry>", feed, re.S):
            m = re.search(r"/ebooks/(\d+)\.opds", entry)
            field = lambda tag: html.unescape((re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", entry, re.S) or ["", ""])[1])
            if m and same_book(title, author, field("title"), field("content")) and not re.search(r"audio|\bmusic\b", field("content"), re.I):
                return dict(key=m.group(1), gutenberg=m.group(1), title=title, author=author, source="gutenberg", can_get=True)
        return None


class Wikisource:
    """en.wikisource.org: texts proof-read by volunteers, many of them essays and short works nobody else has as a book."""
    name = "Wikisource"
    API = "https://en.wikisource.org/w/api.php"

    def ask(self, **q):
        return fetch_json(self.API + "?" + urllib.parse.urlencode({"format": "json", "formatversion": 2, **q}))

    def find(self, title, author):
        hits = self.ask(action="query", list="search", srsearch=f'intitle:"{re.sub(chr(34), "", re.split("[:;(]", title)[0]).strip()}" {surname(author)}', srnamespace=0, srlimit=10)["query"]["search"]
        for page in sorted((h["title"] for h in hits), key=lambda t: t.count("/")):
            if bare(page.split("/")[-1]) != bare(title) or re.search(r"\b(encyclop|dictionary|britannica)", page, re.I):
                continue
            head = self.ask(action="parse", page=page, prop="wikitext", section=0).get("parse", {}).get("wikitext", "")
            if re.search(r"\{\{\s*(versions|translations|disambig|similar)", head, re.I) or (surname(author) and surname(author) not in plain(head).split()):
                continue   # a list of editions rather than a text, or somebody else's
            return dict(key=page, title=title, author=author, source="wikisource", can_get=True)
        return None

    def get(self, item, inbox_dir):
        url = "https://ws-export.wmcloud.org/?" + urllib.parse.urlencode({"format": "epub-3", "lang": "en", "page": item["key"].replace(" ", "_")})
        return keep(download(url, self.name, timeout=60), item, inbox_dir, self.name)   # made on request, so not an address to hand on


class InternetArchive:
    """archive.org: library scans turned into text by machine, so expect some misread words. Only books scanned by libraries and
    old enough to be out of copyright in the United States: nothing uploaded by members, nothing lent."""
    name, slow = "Internet Archive", True
    LIBRARIES = {"americana", "europeanlibraries", "toronto", "cdl", "library_of_congress", "bostonpubliclibrary", "blc", "cornell", "princeton", "getty", "gutenberg"}

    def find(self, title, author):
        old = datetime.date.today().year - 96
        words = lambda s: re.sub(r"[^\w\s]", " ", s)
        q = f'title:("{words(re.split("[:;(]", title)[0]).strip()}") AND creator:({surname(author) or "*"}) AND mediatype:texts AND format:EPUB AND year:[1000 TO {old}] AND NOT collection:(inlibrary OR printdisabled OR opensource)'
        url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode([("q", q), ("sort[]", "downloads desc"), ("rows", 20), ("output", "json")] + [("fl[]", f) for f in ("identifier", "title", "creator", "year", "collection", "language", "volume")])
        for d in fetch_json(url)["response"]["docs"]:
            lang = d.get("language") or "eng"
            if (d.get("volume") or re.search(r"\b(vol|volume|part|chapters?)\b", d["title"], re.I) or not self.LIBRARIES & set(d.get("collection") or [])
                    or not {"eng", "English", "en"} & set(lang if isinstance(lang, list) else [lang]) or not same_book(title, author, d["title"], d.get("creator") or "")):
                continue
            return dict(key=d["identifier"], title=title, author=author, year=d.get("year", ""), source="archive", can_get=True)
        return None

    def get(self, item, inbox_dir):
        files = fetch_json(f"https://archive.org/metadata/{urllib.parse.quote(item['key'])}/files").get("result", [])
        name = next((f["name"] for f in files if f.get("format") == "EPUB" and f.get("private") != "true"), None)
        if not name:
            return {"status": "unavailable", "note": "the Internet Archive has the scan but no epub of it"}
        url = f"https://archive.org/download/{urllib.parse.quote(item['key'])}/{urllib.parse.quote(name)}"
        r = keep(download(url, self.name, timeout=30), item, inbox_dir, self.name, url)
        return {**r, "note": "Internet Archive scan, read by machine: expect some misread words"} if r["status"] == "saved" else r


class Free:
    """The default: every free, lawful source, best editions first. Metadata from Open Library."""
    GRACE, PATIENCE = 1.5, 4   # seconds
    SOURCES = {"standardebooks": StandardEbooks, "gutenberg": Gutenberg, "wikisource": Wikisource, "archive": InternetArchive}

    def __init__(self):
        self.by = {k: C() for k, C in self.SOURCES.items()}
        self.name = ", ".join(s.name for s in self.by.values())

    def search(self, query):
        out = []
        for src in (self.by["standardebooks"], OpenCatalogue()):
            try:
                out += src.search(query)
            except OSError:
                pass
        return out[:12]

    def get(self, item, inbox_dir):
        """The edition already chosen, if there is one. Then the sources are asked all at once, and the first that has the book
        gives it; a better edition that answers within GRACE seconds goes before it. A slow source (the scans) is asked when the
        others have nothing, or are taking longer than PATIENCE. One that has said nothing after LOOK seconds is left behind. Only one
        file is ever downloaded at a time. "unreached" = nobody answered, or not the one that is known to have it.
        tried = what each of them said, best editions first, for the reader to see."""
        book, said = {"title": item.get("title", ""), "author": item.get("author", "")}, {}
        first = item.get("source") if item.get("source") in self.by and item.get("key") else None
        done = lambda r, k: {**r, "source": k, "tried": [{"source": self.by[x].name, "said": said[x]} for x in self.by if x in said]}

        def take(k, hit):
            tell(self.by[k].name)
            try:
                r = self.by[k].get({**hit, **book}, inbox_dir)
            except Stopped:
                raise
            except Exception as e:   # one source down must not hide the others
                r = {"note": silent(e)}
            said[k] = "had it" if r.get("status") == "saved" else r.get("note", "")
            return done(r, k) if r.get("status") == "saved" else None

        if first and (r := take(first, item)):
            return r
        heard, hits, out, late = queue.Queue(), {}, {}, []

        def ask(k):
            out[k] = time.monotonic()

            def run():
                try:
                    heard.put((k, self.by[k].find(book["title"], book["author"]), None))
                except Exception as e:
                    heard.put((k, None, e))
            threading.Thread(target=run, daemon=True).start()

        rest = [k for k in self.by if k != first]
        quick, slow = [k for k in rest if not getattr(self.by[k], "slow", False)], [k for k in rest if getattr(self.by[k], "slow", False)]
        [ask(k) for k in quick]
        began, since = time.monotonic(), None
        while out or slow or hits:
            better = any(k in out for k in rest[:rest.index(min(hits, key=rest.index))]) if hits else False
            if hits and not (better and time.monotonic() - since < self.GRACE):
                k = min(hits, key=rest.index)
                if r := take(k, hits.pop(k)):
                    return r
                continue
            if not hits and slow and (not out or time.monotonic() - began > self.PATIENCE):
                ask(slow.pop(0))
            for k in [k for k, at in out.items() if time.monotonic() - at > LOOK]:
                del out[k]
                late.append(self.by[k].name)
                said[k] = "did not answer (slow today)"
            tell(" and ".join(self.by[k].name for k in rest if k in out) + (f". {' and '.join(late)}: slow today" if late and out else ""))
            try:
                k, hit, e = heard.get(timeout=.25)
            except queue.Empty:
                continue
            if out.pop(k, None) is None and not hit:   # late, and empty-handed
                continue
            if hit:
                hits[k], since = hit, since or time.monotonic()
            else:
                said[k] = silent(e) if e else "does not have it"
        down = [k for k in self.by if said.get(k, "").startswith("did not answer")]
        names = " and ".join(self.by[k].name for k in down)
        if len(down) == len(said) or first in down:
            return {**done({}, None), "status": "unreached", "note": f"{names} did not answer"}
        return {**done({}, None), "status": "requested", "note": "no free edition found" + (f"; {names} did not answer, so it is worth trying again" if down else "")}


class Command:
    """Any command-line fetcher. LIBRARIAN_FETCH_CMD is the command. The contract is the shape of a search → download-to-file
    tool (search_books / search_by_author / download_book_to_file), so a wrapper round such a tool drops in unchanged:

         <cmd> search "<query>" [--count N] [--ext epub,pdf] [--lang english] [--from-year Y] [--to-year Y] [--exact]
         <cmd> author "<name>"  [same options]
               → JSON list of books. Read: title, author (or authors[]), year, extension (or format), size (or filesize),
                 cover, id (or md5), source. Anything else is kept and handed back untouched.
         <cmd> get '<one book from search, as JSON>' --out <dir>
               → {"path": "<file written in dir>"}   (or {"error": "..."}).  The whole book object comes back, as
                 download_book_to_file takes the whole bookDetails; a fetcher that only needs the id reads book["id"].

       app/fetch.py speaks this contract for the free sources; tools/fake_fetcher.py speaks it with made-up results."""
    name = "book fetcher"

    def __init__(self, cmd=None):
        import shlex
        self.cmd = shlex.split(cmd or os.environ["LIBRARIAN_FETCH_CMD"])
        self.name = os.environ.get("LIBRARIAN_FETCH_NAME", "book fetcher")

    def run(self, *args, timeout=180):
        import subprocess
        out = subprocess.run([*self.cmd, *args], capture_output=True, text=True, timeout=timeout)
        return json.loads(out.stdout or "null")

    @staticmethod
    def item(b):
        authors = b.get("authors")
        author = b.get("author") or (", ".join(a if isinstance(a, str) else a.get("name", "") for a in authors) if isinstance(authors, list) else "")
        return dict(key=str(b.get("id") or b.get("md5") or b.get("title")), title=b.get("title") or b.get("name") or "", author=author, year=b.get("year") or "",
                    format=" ".join(str(x) for x in (b.get("extension") or b.get("format"), b.get("size") or b.get("filesize")) if x),
                    cover=b.get("cover") or "", source=b.get("source") or "fetcher", can_get=True, details=b)

    def search(self, query, verb="search", **opt):
        if len(query.strip()) < 3:
            return []
        flags = [x for k, v in opt.items() if v not in (None, "", False) for x in ([f"--{k.replace('_', '-')}"] + ([] if v is True else [str(v)]))]
        return [self.item(b) for b in (self.run(verb, query, *flags, timeout=60) or []) if isinstance(b, dict)][:12]

    def author(self, name, **opt):
        return self.search(name, verb="author", **opt)

    def get(self, item, inbox_dir):
        book = item.get("details") or {"id": item.get("key"), "title": item.get("title"), "author": item.get("author")}
        r = self.run("get", json.dumps(book, ensure_ascii=False), "--out", str(inbox_dir)) or {}
        return {"status": "saved", "path": r["path"], "note": r.get("source") or self.name, "url": r.get("url", "")} if r.get("path") else \
               {"status": "unavailable", "note": r.get("error", "the fetcher returned nothing")}


class Chain:
    """Free, legal sources first; then the command-line fetcher for whatever they do not have. The default once LIBRARIAN_FETCH_CMD is set."""

    def __init__(self):
        self.free, self.cmd = Free(), Command()
        self.name = f"{self.free.name}, then {self.cmd.name}"

    def search(self, query):
        out = self.free.search(query)
        try:
            out = [c for c in out if c.get("can_get")] + self.cmd.search(query) + [c for c in out if not c.get("can_get")]
        except Exception:   # a broken fetcher must not hide the free results
            pass
        return out[:16]

    def get(self, item, inbox_dir):
        if item.get("details") is not None or item.get("source") == "fetcher":
            return self.cmd.get(item, inbox_dir)
        r = self.free.get(item, inbox_dir)
        if r.get("status") != "saved":   # none of the free sources: let the fetcher look for it
            tell(self.cmd.name)
            hits = self.cmd.search(f"{item.get('title', '')} {item.get('author', '')}".strip())
            if hits:
                return self.cmd.get(hits[0], inbox_dir)
        return r


PROVIDERS = {"free": Free, "open": OpenCatalogue, **Free.SOURCES, "command": Command, "chain": Chain}


def active():
    return PROVIDERS[os.environ.get("LIBRARIAN_PROVIDER", "chain" if os.environ.get("LIBRARIAN_FETCH_CMD") else "free")]()
