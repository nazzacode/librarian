#!/usr/bin/env python3
"""The catalogue: a local store of books to search, so finding a book does not wait on the network. Stdlib only.

  python3 app/catalogue.py build [--se] [--authors] [--fresh]   seed: library + wanted list (always), Standard Ebooks, authors
  python3 app/catalogue.py search "war and peace"               answer from the store, with the time it took
  python3 app/catalogue.py author "Patrick Radden Keefe"        an author's whole list, oldest first
  python3 app/catalogue.py stats                                size and sources

One SQLite file, data/catalogue.sqlite ($LIBRARIAN_CATALOGUE to move it), one row per work:
  key (title|surname, same as the wanted list) · title · author · year first published · cover · ol (Open Library work)
  · se (Standard Ebooks path) · pg (Project Gutenberg id) · editions (how widely published: ranks results) · src (who told us)
Search is FTS5 over title + author. Owned / wanted / inbox / rejected is worked out at query time from
app/data/library.js and the wanted list, so the store never goes stale when either changes.
Search forgives spelling: a word the store has never seen is read as the nearest ones it has. Then it forgives extra words.
Open Library is asked only when the store has fewer than a handful of hits; every answer is kept.
A new store starts with app/standardebooks.tsv (their public listing: title, author, address, cover), so it is never empty.
"""
import html, json, math, os, pathlib, re, sqlite3, sys, threading, time, unicodedata, urllib.parse, urllib.request

APP = pathlib.Path(__file__).resolve().parent
ROOT = APP.parent
sys.path.insert(0, str(APP))
import paths, wanted  # noqa: E402

DB = pathlib.Path(os.environ.get("LIBRARIAN_CATALOGUE") or paths.DATA / "catalogue.sqlite")
LIBRARY = paths.BUILT
UA = {"User-Agent": "librarian-personal/0.2 (one reader's own library tool; polite, cached)"}
SE = "https://standardebooks.org"
OL = os.environ.get("LIBRARIAN_OPENLIBRARY", "https://openlibrary.org")
OL_FIELDS = "key,title,author_name,first_publish_year,cover_i,id_project_gutenberg,id_standard_ebooks,edition_count,language,publish_year"
FEW = 5            # fewer local hits than this → ask Open Library once for that query, then never again
STALE = 30 * 86400  # an author's list is topped up again after this long

SCHEMA = """
create table if not exists works(
  id integer primary key, key text unique not null, title text not null, author text not null default '',
  year integer, cover text not null default '', ol text not null default '', se text not null default '',
  pg text not null default '', editions integer not null default 0, src text not null default '', added text);
create virtual table if not exists fts using fts5(title, author, content='works', content_rowid='id',
  tokenize="unicode61 remove_diacritics 2", prefix='1 2 3');
create trigger if not exists works_ai after insert on works begin
  insert into fts(rowid, title, author) values (new.id, new.title, new.author); end;
create trigger if not exists works_ad after delete on works begin
  insert into fts(fts, rowid, title, author) values ('delete', old.id, old.title, old.author); end;
create trigger if not exists works_au after update of title, author on works begin
  insert into fts(fts, rowid, title, author) values ('delete', old.id, old.title, old.author);
  insert into fts(rowid, title, author) values (new.id, new.title, new.author); end;
create virtual table if not exists words using fts5vocab(fts, 'row');
create table if not exists lookups(kind text, q text, at real, n integer, primary key(kind, q));
"""


_open = threading.local()


def connect(path=None):
    """One connection per thread and file, opened once: a search must not pay for opening the store."""
    path = pathlib.Path(path or DB)
    held = _open.__dict__.setdefault("dbs", {})
    if str(path) not in held:
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("pragma journal_mode=wal")
        db.executescript(SCHEMA)
        held[str(path)] = db
    return held[str(path)]


def plain(s):
    """Lower case, no accents, no punctuation: 'Günter Grass' → 'gunter grass'."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def fetch(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


# ---------- writing ----------

def upsert(db, it, src):
    """Add a work or fill the gaps of the one already there. The library's year wins (hand-checked); otherwise first in stays."""
    title, author = (it.get("title") or "").strip(), (it.get("author") or "").strip()
    if re.fullmatch(r"[^,]+,[^,]+", author) and len(author.split(",")[0].split()) <= 2:   # 'Keefe, Patrick Radden' → 'Patrick Radden Keefe'
        author = " ".join(x.strip() for x in reversed(author.split(",")))
    if not title:
        return None
    k = wanted.key(title, author)
    row = db.execute("select * from works where key = ?", (k,)).fetchone()
    if not row and (not author or k.endswith("|")):   # no author on one side: the same title alone is the same book
        like = db.execute("select * from works where key like ? limit 2", (k.split("|")[0] + "|%",)).fetchall()
        row = like[0] if len(like) == 1 else None
    year = it.get("year") if isinstance(it.get("year"), int) else (int(it["year"]) if re.fullmatch(r"-?\d{1,4}", str(it.get("year") or "")) else None)
    new = dict(cover=it.get("cover") or "", ol=it.get("ol") or "", se=it.get("se") or "", pg=str(it.get("pg") or ""), editions=int(it.get("editions") or 0))
    if not row:
        db.execute("insert into works(key, title, author, year, cover, ol, se, pg, editions, src, added) values (?,?,?,?,?,?,?,?,?,?,?)",
                   (k, title, author, year, new["cover"], new["ol"], new["se"], new["pg"], new["editions"], src, time.strftime("%Y-%m-%d")))
        return k
    sets = {f: v for f, v in new.items() if v and not row[f]}
    if new["editions"] > row["editions"]:
        sets["editions"] = new["editions"]
    if year is not None and (row["year"] is None or src == "library"):
        sets["year"] = year
    if author and not row["author"]:
        sets["author"] = author
    if src not in row["src"].split(","):
        sets["src"] = ",".join(filter(None, [row["src"], src]))
    if sets:
        db.execute(f"update works set {', '.join(f + ' = ?' for f in sets)} where id = ?", (*sets.values(), row["id"]))
    return row["key"]


def library_docs():
    if not LIBRARY.exists():
        return []
    return json.loads(LIBRARY.read_text()[len("window.LIB = "):-2])["docs"]


def seed_library(db):
    n = 0
    for d in library_docs():
        if d["kind"] == "book":
            n += bool(upsert(db, dict(title=d["t"], author=d["a"], year=d.get("y"), cover=d.get("img")), "library"))
    return n


def seed_shipped(db):
    """The Standard Ebooks listing that comes with the app. Once; `build --se` fetches a fresh one."""
    if db.execute("select 1 from works where se != '' limit 1").fetchone():
        return 0
    rows = [l.split("\t") for l in (APP / "standardebooks.tsv").read_text().splitlines()]
    n = sum(bool(upsert(db, dict(title=t, author=a, se=se, cover=SE + cover if cover else ""), "standardebooks")) for t, a, se, cover in rows)
    db.commit()
    return n


def start():
    """When the server starts: make sure there is something to search, and that new books on the shelves are in it."""
    db = connect()
    seed_shipped(db)
    seed_library(db)
    seed_wanted(db)
    db.commit()


def seed_wanted(db):
    return sum(bool(upsert(db, dict(title=r["title"], author=r.get("author"), year=r.get("year"), cover=r.get("cover")), "wanted")) for r in wanted.load())


def se_page(page):
    """One Standard Ebooks listing page → [{title, author, se, cover}]."""
    out = []
    for path, li in re.findall(r'<li typeof="schema:Book" about="(/ebooks/[^"]+)">(.*?)</li>', page, re.S):
        names = [html.unescape(n) for n in re.findall(r'property="schema:name">([^<]*)', li)]
        img = re.search(r'srcset="[^"]*?(/images/covers/[^" ]+/cover\.jpg) 1x"', li) or re.search(r'src="(/images/covers/[^"]+)"', li)
        if names:
            out.append(dict(title=names[0], author=names[1] if len(names) > 1 else "", se=path, cover=SE + img.group(1) if img else ""))
    return out


def seed_standard_ebooks(db, delay=2.0, say=print):
    """Walk their public listing, 48 a page, one request every `delay` seconds. About 35 requests for the whole catalogue."""
    n, page = 0, 1
    while True:
        text = fetch(f"{SE}/ebooks?page={page}&per-page=48", timeout=60).decode("utf-8", "replace")
        items = se_page(text)
        for it in items:
            n += bool(upsert(db, it, "standardebooks"))
        db.commit()
        say(f"  standard ebooks page {page}: {len(items)} ({n} so far)")
        if not items or not re.search(rf'href="[^"]*page={page + 1}(&|")', text.replace("&amp;", "&")):
            break
        page += 1
        time.sleep(delay)
    db.execute("insert or replace into lookups values ('seed', 'standardebooks', ?, ?)", (time.time(), n))
    db.commit()
    return n


def latin(title):
    """Open Library often leaves the language off: a title in another script is another language's edition."""
    return all(ord(c) < 0x250 or 0x2000 <= ord(c) < 0x2070 for c in title)


def junk(title):
    return bool(re.search(r"\b(collection|box(ed)?) set\b|\bbooks collection\b|^summary of\b|^study guide\b", title, re.I))


def first_year(b):
    """Open Library's own first year is that of its oldest record, right or wrong (Main Street, 1634). A book is printed again
    within a lifetime: a year with nothing for sixty years after it is a slip."""
    ys = sorted(set(b.get("publish_year") or []))
    return next((y for y, after in zip(ys, ys[1:]) if after - y <= 60), None) or b.get("first_publish_year")


def ol_items(params, want_author=None):
    """Open Library search → items. English or unmarked only. With want_author, keep works that name that author."""
    q = urllib.parse.urlencode({**params, "fields": OL_FIELDS})
    out = []
    for b in json.loads(fetch(f"{OL}/search.json?{q}"))["docs"]:
        names = b.get("author_name") or []
        if (b.get("language") and "eng" not in b["language"]) or not latin(b["title"]) or junk(b["title"]):
            continue
        author = next((n for n in names if latin(n)), "")
        if want_author:
            match = [n for n in names if same_author(n, want_author)]
            if not match:
                continue
            author = match[0]
        out.append(dict(title=b["title"], author=author, year=first_year(b), ol=b["key"], editions=b.get("edition_count") or 0,
                        cover=f"https://covers.openlibrary.org/b/id/{b['cover_i']}-M.jpg" if b.get("cover_i") else "",
                        pg=(b.get("id_project_gutenberg") or [""])[0]))
    return out


def same_author(a, b):
    """'Patrick Radden Keefe' = 'Patrick R. Keefe' = 'Keefe, Patrick Radden': same surname and same first initial."""
    def parts(n):
        n = plain(" ".join(reversed(n.split(",", 1))) if "," in n else n).split()
        return (n[-1], n[0][0]) if n else ("", "")
    return parts(a) == parts(b) and bool(parts(a)[0])


def top_up_author(db, name):
    """Everything Open Library lists for an author → the store. Remembered, so it is asked once a month at most."""
    items = ol_items({"author": name, "limit": 100}, want_author=name)
    for it in items:
        upsert(db, it, "openlibrary")
    tidy(db)
    db.execute("insert or replace into lookups values ('author', ?, ?, ?)", (plain(name), time.time(), len(items)))
    db.commit()
    return len(items)


def top_up_search(db, q):
    items = ol_items({"q": q, "limit": 20})
    for it in items:
        upsert(db, it, "openlibrary")
    db.execute("insert or replace into lookups values ('search', ?, ?, ?)", (plain(q), time.time(), len(items)))
    db.commit()
    return len(items)


def tidy(db):
    """Open Library dates undated editions to the turn of a century: three or more works by one author in the same '00 year
    are that placeholder, not a fact. Blank them (the library's own hand-checked years are left alone)."""
    bad = db.execute("""select author, year from works where year is not null and year % 100 = 0 and src not like '%library%'
                        group by author, year having count(*) >= 3""").fetchall()
    for r in bad:
        db.execute("update works set year = null where author = ? and year = ? and src not like '%library%'", (r["author"], r["year"]))
    db.commit()
    return len(bad)


def build(se=False, authors=False, fresh=False, say=print):
    db = connect()
    say(f"library: {seed_library(db)} books · wanted list: {seed_wanted(db)}")
    db.commit()
    done = db.execute("select at from lookups where kind = 'seed' and q = 'standardebooks'").fetchone()
    if se and (fresh or not done or time.time() - done["at"] > 7 * 86400):
        say(f"standard ebooks: {seed_standard_ebooks(db, say=say)}")
    if authors:   # every author on the shelves and the wanted list, one request a second
        names = {}
        for a in [d["a"] for d in library_docs() if d["kind"] == "book"] + [r.get("author", "") for r in wanted.load()]:
            a = re.split(r",| and | & |;", a or "")[0].strip()
            if len(a.split()) >= 2 and plain(a) not in names:
                names[plain(a)] = a
        seen = {r["q"] for r in db.execute("select q from lookups where kind = 'author'")} if not fresh else set()
        todo = [a for k, a in sorted(names.items()) if k not in seen]
        say(f"authors: {len(todo)} to ask Open Library about ({len(names) - len(todo)} already known)")
        for i, a in enumerate(todo):
            try:
                say(f"  {i + 1}/{len(todo)} {a}: {top_up_author(db, a)}")
            except Exception as e:   # one author must not stop the run
                say(f"  {i + 1}/{len(todo)} {a}: {type(e).__name__}")
            time.sleep(1.0)
    tidy(db)
    return stats(db)


# ---------- reading ----------

_marks = {"stamp": None, "by": {}}


def marks():
    """key → {mark, doc?, row?, status?, read?} from the library and the wanted list. Rebuilt only when either file changes."""
    stamp = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in (LIBRARY, wanted.FILE))
    if stamp != _marks["stamp"]:
        by = {}
        for r in wanted.load():
            mark = "rejected" if r.get("interested") is False else r["status"] if r["status"] in ("inbox", "sent") else "wanted"
            by[wanted.key(r["title"], r.get("author"))] = dict(mark=mark, row=r["id"], status=r["status"])
        for d in library_docs():
            if d["kind"] == "book":
                m = dict(mark="owned", doc=d["id"], read=d["loc"] == "archive" or d["p"] >= .95)
                by[wanted.key(d["t"], d["a"])] = m
                by.setdefault(wanted.key(d["t"]), m)   # title alone, for rows with no author
        _marks.update(stamp=stamp, by=by)
    return _marks["by"]


def year_of(row):
    """Open Library dates what it cannot date to 0 or to the turn of a century: better no year than that one."""
    y = row["year"]
    if row["se"] and y and y > 1930:   # out of copyright, so that is a later edition
        return ""
    return "" if y is None or ("library" not in row["src"].split(",") and y % 100 == 0) else y


COVERS_FROM = (SE, "https://covers.openlibrary.org/", "https://www.gutenberg.org/")   # nobody else is asked for a picture


def item(row):
    """A store row as the API gives it: the book, what a fetch would use (pick), and whether it is owned."""
    by = marks()
    m = by.get(row["key"]) or (by.get(row["key"].split("|")[0] + "|") if not row["author"] else None) or {"mark": "none"}
    file = "standardebooks" if row["se"] else "gutenberg" if row["pg"] else ""
    pick = {"key": row["se"], "source": "standardebooks"} if row["se"] else {"key": row["ol"], "source": "gutenberg", "gutenberg": row["pg"]} if row["pg"] else None
    if pick:
        pick.update(title=row["title"], author=row["author"], can_get=True)
    return dict(key=row["key"], title=row["title"], author=row["author"], year=year_of(row),
                cover="/api/cover?k=" + urllib.parse.quote(row["key"]) if row["cover"].startswith(COVERS_FROM) else "",
                ol=row["ol"], sources=row["src"].split(","), file=file, pick=pick, **m)


STOP = set("a an the of and or in on at to for from with about as by is are was were that this it its book books novel novels called one some any".split())


def tokens(q):
    toks = [t for t in plain(q.replace("'", "").replace("’", "")).split() if len(t) > 1 or t.isdigit()] or plain(q).split()
    return [t for t in toks if t not in STOP] or toks


def distance(a, b, most):
    """Letters wrong, missing, added or swapped between two words; gives up past `most`."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    before, row = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        now = [i]
        for j, y in enumerate(b, 1):
            now.append(min(row[j] + 1, now[-1] + 1, row[j - 1] + (x != y)))
            if before and j > 1 and x == b[j - 2] and a[i - 2] == y:
                now[j] = min(now[j], before[j - 2] + 1)
        if min(now) > most:
            return most + 1
        before, row = row, now
    return row[-1]


_words = {"at": None, "by": {}}


def nearest(db, word, n=4):
    """The words of the store closest to one it does not have, commonest first among equals."""
    at = db.execute("select count(*), max(id) from works").fetchone()
    if (id(db), *at) != _words["at"]:
        by = {}
        for w in db.execute("select term, doc from words"):
            if len(w["term"]) > 2:
                by.setdefault(w["term"][0], []).append((w["term"], w["doc"]))
        _words.update(at=(id(db), *at), by=by)
    most = 0 if len(word) < 4 else 1 if len(word) < 7 else 2
    near = lambda pool, k: [(d, -c, t) for t, c in pool if abs(len(t) - len(word)) <= k and (d := distance(word, t, k)) <= k] if k else []
    hits = near(_words["by"].get(word[0], []), most) or near([x for l, pool in _words["by"].items() if l != word[0] for x in pool], min(most, 1))
    return [t for _, _, t in sorted(hits)[:n]]


def known(db, word, last):
    return bool(db.execute("select 1 from words where term >= ? and term < ? limit 1", (word, word + ("\uffff" if last else "\0"))).fetchone())


def queries(db, q):
    """Words → FTS5 queries, strictest first: every word (the last may still be being typed) · with misspelt words put right ·
    any of the words (local() then asks for most of them)."""
    toks = tokens(q)
    if not toks:
        return
    exact = lambda i, t: f'"{t}"' + ("*" if i == len(toks) - 1 else "")
    yield " ".join(exact(i, t) for i, t in enumerate(toks)), None
    fixed = [[exact(i, t)] if known(db, t, i == len(toks) - 1) else [f'"{w}"' for w in nearest(db, t)] for i, t in enumerate(toks)]
    if any(f and f != [exact(i, t)] for i, (t, f) in enumerate(zip(toks, fixed))):
        yield " AND ".join("(" + " OR ".join(f) + ")" for f in fixed if f), None if all(fixed) else fixed
    if len(toks) > 2:
        yield " OR ".join(w for f in fixed for w in f), fixed


def local(db, q, limit=20):
    want, rows = plain(q), []
    core = " ".join(tokens(q))
    words = set(tokens(q))
    for m, groups in queries(db, q):
        if not m:
            continue
        rows = db.execute("select works.*, bm25(fts, 8.0, 5.0) as rank from fts join works on works.id = fts.rowid where fts match ? order by rank limit 120", (m,)).fetchall()
        if groups:   # not every word had to be there: ask for two in three
            def share(r):
                have = plain(r["title"] + " " + r["author"]).split()
                return sum(any(h.startswith(w.strip('"*')) if w.endswith("*") else h == w.strip('"') for w in g for h in have) for g in groups) / len(groups)
            rows = [r for r in rows if share(r) >= .66]
        if rows:
            break

    by_name = any(plain(r["author"]) == want for r in rows)

    def score(r):
        t, a = plain(r["title"]), plain(r["author"])
        s = r["rank"] - math.log1p(r["editions"]) * .8          # bm25: lower is better
        named = by_name and a != want   # the query is an author: books that merely bear the name wait
        s -= 0 if named else -8 if a == t or (by_name and want in t) else 6 if plain(re.sub(r"[:(\[].*", "", r["title"])) in (want, "the " + want) or t == want else 3 if t.startswith(want) else 0
        s -= 4 if a in (want, core) else 2 if want in a.split() else 0   # the author's own books before books about them
        tt, aa = set(tokens(re.sub(r"[:(\[].*", "", r["title"]))), set(a.split())
        s -= 7 if tt and tt | (words & aa) == words and words & aa else 0   # "life and fate grossman": its title and its author, nothing left over
        s -= 5 if r["key"] in marks() else 0                     # yours, or on your list, first
        s -= 2.5 if (r["se"] or r["pg"]) else 0                  # then what can be fetched now
        return s
    return sorted(rows, key=score)[:limit]


def search(q, remote=True, limit=20, db=None):
    """Answer from the store. Fewer than FEW hits and this query never sent before → ask Open Library once, keep what it says."""
    t0 = time.perf_counter()
    db = db or connect()
    rows, source = local(db, q, limit), "local"
    if remote and len(rows) < FEW and len(plain(q)) >= 3 and not db.execute("select 1 from lookups where kind = 'search' and q = ?", (plain(q),)).fetchone():
        try:
            top_up_search(db, q)
            rows, source = local(db, q, limit), "openlibrary"
        except Exception as e:   # offline or slow: what the store has is the answer
            source = f"local (open library did not answer: {type(e).__name__})"
    return dict(q=q, source=source, ms=round((time.perf_counter() - t0) * 1000, 1), results=[item(r) for r in rows])


def author(name, fresh=False, db=None, ask=True):
    """An author's whole list from the store, topped up from Open Library the first time, oldest first. ask=False: only the store;
    known says whether Open Library has been asked before."""
    t0 = time.perf_counter()
    db = db or connect()
    name = re.sub(r"\s+", " ", name or "").strip()
    if not plain(name):
        return dict(name=name, source="local", ms=0, results=[])
    known = db.execute("select at from lookups where kind = 'author' and q = ?", (plain(name),)).fetchone()
    source = "local"
    if ask and (fresh or not known or time.time() - known["at"] > STALE):
        try:
            top_up_author(db, name)
            source = "openlibrary"
        except Exception as e:
            source = f"local (open library did not answer: {type(e).__name__})"
    rows = db.execute("select works.* from fts join works on works.id = fts.rowid where fts match ?",
                      ("author : (" + " ".join(f'"{t}"' for t in plain(name).split()) + ")",)).fetchall()
    rows = [r for r in rows if same_author(r["author"], name) or plain(r["author"]) == plain(name)]
    by = marks()
    # Open Library lists pamphlets, single articles and stray editions as works: keep a work if anything but OL knows it, or it has been published twice
    rows = [r for r in rows if r["src"] != "openlibrary" or (r["editions"] >= 2 and latin(r["title"])) or r["key"] in by]
    rows = [r for r in rows if not junk(r["title"]) or r["key"] in by]
    rows.sort(key=lambda r: (r["year"] is None, r["year"] or 0, r["title"]))
    return dict(name=name, source=source, known=bool(known) or source == "openlibrary", ms=round((time.perf_counter() - t0) * 1000, 1), results=[item(r) for r in rows])


def want_author(name, ask=None):
    """Put every book by an author that is not owned, listed or rejected on the wanted list. One call."""
    books = [b for b in author(name)["results"] if b["mark"] == "none"]
    return wanted.add([dict(title=b["title"], author=b["author"], year=b["year"], cover=b["cover"], ask=ask or f"All of {name}", pick=b["pick"]) for b in books])


def cover_for(title, author=""):
    """A cover the store already knows, so a new wanted row need not wait for Open Library."""
    row = connect().execute("select cover, author from works where key = ?", (wanted.key(title, author),)).fetchone()
    return dict(row) if row else {}


def cover_of(title, author=""):
    """Open Library's cover for a book by its title and author; '' when it has none. A subtitle is left out: editions differ in it."""
    short = re.sub(r"\s*[:;(\[].*", "", title).strip() or title
    q = urllib.parse.urlencode({"title": short, **({"author": wanted.providers.surname(author)} if author else {}), "limit": 20, "fields": "title,author_name,cover_i,edition_count"})
    fits = [b for b in json.loads(fetch(f"{OL}/search.json?{q}"))["docs"] if b.get("cover_i") and wanted.providers.same_book(title, author, b["title"], b.get("author_name") or "")]
    return f"https://covers.openlibrary.org/b/id/{max(fits, key=lambda b: b.get('edition_count') or 0)['cover_i']}-M.jpg" if fits else ""


COVERS = DB.parent / "covers"
OL_COVER = re.compile(r"https://covers\.openlibrary\.org/b/id/\d+-[SML]\.jpg")


def cover_file(key, ask=True):
    """A cover kept on disk (data/covers/), fetched once; with ask=False only if it is there. All covers go through here, so the page
    itself asks nobody; only addresses already in the store are ever fetched."""
    row = connect().execute("select cover from works where key = ?", (key,)).fetchone()
    return kept_cover(row["cover"], ask) if row and row["cover"].startswith(COVERS_FROM) else None


def cover_from(address, ask=True):
    """The same for a book on the wanted list, which the store may not have: by address, and only one of Open Library's covers."""
    return kept_cover(address, ask) if OL_COVER.fullmatch(address) else None


def kept_cover(address, ask):
    import hashlib
    path = COVERS / (hashlib.sha1(address.encode()).hexdigest()[:20] + ".jpg")
    if not path.exists() and not ask:
        return None
    if not path.exists():
        COVERS.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(fetch(address, timeout=30))
        tmp.replace(path)
    return path


def stats(db=None):
    db = db or connect()
    one = lambda sql: db.execute(sql).fetchone()[0]
    src = {}
    for (s,) in db.execute("select src from works"):
        for x in s.split(","):
            src[x] = src.get(x, 0) + 1
    path = pathlib.Path(db.execute("pragma database_list").fetchone()[2])
    return dict(file=str(path), size_kb=round(sum(f.stat().st_size for f in path.parent.glob(path.name + "*")) / 1024), works=one("select count(*) from works"), sources=src,
                with_file=dict(standardebooks=one("select count(*) from works where se != ''"), gutenberg=one("select count(*) from works where pg != '' and se = ''")),
                with_cover=one("select count(*) from works where cover != ''"), with_year=one("select count(*) from works where year is not null"),
                authors_asked=one("select count(*) from lookups where kind = 'author'"), searches_kept=one("select count(*) from lookups where kind = 'search'"))


WORDS = {"owned": "owned", "wanted": "wanted", "inbox": "in inbox", "sent": "in Reader", "rejected": "not interested", "none": "not owned"}


def show(r):
    for b in r["results"]:
        print(f"  {WORDS[b['mark']] + (' · read' if b.get('read') else ''):16} {str(b['year']):5} {b['title'][:52]:52} {b['author'][:26]:26} {b['file']}")
    print(f"  {len(r['results'])} results · {r['source']} · {r['ms']} ms")


if __name__ == "__main__":
    a = sys.argv[1:]
    flags, a = {x for x in a if x.startswith("--")}, [x for x in a if not x.startswith("--")]
    if a[:1] == ["build"]:
        print(json.dumps(build(se="--se" in flags, authors="--authors" in flags, fresh="--fresh" in flags), indent=1))
    elif a[:1] == ["search"] and len(a) > 1:
        show(search(" ".join(a[1:]), remote="--local" not in flags))
    elif a[:1] == ["author"] and len(a) > 1:
        show(author(" ".join(a[1:]), fresh="--fresh" in flags))
    elif a[:1] == ["stats"]:
        s = stats()
        print(f"{s['file']} · {s['size_kb']} KB · {s['works']} works")
        print("sources:   " + " · ".join(f"{k} {v}" for k, v in sorted(s["sources"].items(), key=lambda kv: -kv[1])))
        print(f"free file: Standard Ebooks {s['with_file']['standardebooks']} · Project Gutenberg {s['with_file']['gutenberg']}")
        print(f"covers {s['with_cover']} · years {s['with_year']} · authors asked {s['authors_asked']} · searches kept {s['searches_kept']}")
    else:
        print(__doc__)
