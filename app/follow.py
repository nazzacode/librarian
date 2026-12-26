#!/usr/bin/env python3
"""What you follow: any feed, kept here and searched here. Stdlib only.

  python3 app/follow.py list                 what is followed, and how each last answered
  python3 app/follow.py add <any address>    follow it: the feed is looked for
  python3 app/follow.py refresh              ask them all for what is new
  python3 app/follow.py search "green belts"

One SQLite file, data/follow.sqlite ($LIBRARIAN_FOLLOW moves it): sources, their pieces (the newest KEEP of each, with the words, so that a
passage can be found), and the pieces met elsewhere, so that an address or a list still knows what it was. A feed is asked at most
once an hour, with the date of its last answer, so most of the time it only says "nothing new". The words are for searching and for the
first lines on the page; reading happens at the source."""
import json, os, pathlib, re, sqlite3, sys, threading, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import paths  # noqa: E402
from catalogue import distance, plain  # noqa: E402
from sources import feed  # noqa: E402
from sources.common import Quiet, fetch, words  # noqa: E402

DB = pathlib.Path(os.environ.get("LIBRARIAN_FOLLOW") or paths.DATA / "follow.sqlite")
EVERY = int(os.environ.get("LIBRARIAN_FOLLOW_MIN") or 60) * 60
KEEP = 400
SEEDS = paths.ROOT / "demo/follow.json"
# somewhere to start: name, address, what it gives, what it is
SUGGESTED = [
    ("Are.na", "https://www.are.na/editorial", "essay", "Essays on the web and how people collect"),
    ("Astral Codex Ten", "https://www.astralcodexten.com", "essay", "Long arguments, reviews, open questions"),
    ("Brutalist Websites", "https://brutalistwebsites.com", "link", "Raw, unpolished sites"),
    ("Designeer", "https://designeer.xyz", "link", "Tools and work by design engineers"),
    ("Five Books", "https://fivebooks.com", "essay", "An expert names the five best on a subject"),
    ("Gwern", "https://gwern.substack.com", "essay", "Long, sourced essays"),
    ("Hacker News", "https://news.ycombinator.com", "link", "What programmers are reading today"),
    ("Hoverstates", "https://www.hoverstat.es", "link", "Unusual web design"),
    ("Ink & Switch", "https://www.inkandswitch.com", "essay", "Research on tools for thought"),
    ("LessWrong", "https://www.lesswrong.com", "essay", "Reasoning, and AI"),
    ("London Calling", "https://wrightc.substack.com", "essay", "London politics"),
    ("Maggie Appleton", "https://maggieappleton.com", "essay", "Illustrated essays on design and anthropology"),
    ("Marginal Revolution", "https://marginalrevolution.com", "essay", "Economics, several times a day"),
    ("Works in Progress", "https://www.worksinprogress.news", "essay", "How things got better, and could"),
]
SCHEMA = """
create table if not exists sources(id integer primary key, name text, home text unique, feed text, kind text, engine text not null default '', added text, checked real not null default 0,
  etag text not null default '', modified text not null default '', said text not null default '');
create table if not exists pieces(id integer primary key, key text unique, source integer, pos integer, title text, by text, date text, text text, state text not null default '', got real, piece text);
create index if not exists pieces_source on pieces(source, date);
create virtual table if not exists fts using fts5(title, by, text, content='pieces', content_rowid='id', tokenize="unicode61 remove_diacritics 2", prefix='2 3');
create trigger if not exists pieces_ai after insert on pieces begin insert into fts(rowid, title, by, text) values (new.id, new.title, new.by, new.text); end;
create trigger if not exists pieces_ad after delete on pieces begin insert into fts(fts, rowid, title, by, text) values ('delete', old.id, old.title, old.by, old.text); end;
create trigger if not exists pieces_au after update of title, by, text on pieces begin insert into fts(fts, rowid, title, by, text) values ('delete', old.id, old.title, old.by, old.text);
  insert into fts(rowid, title, by, text) values (new.id, new.title, new.by, new.text); end;
create virtual table if not exists vocab using fts5vocab(fts, 'row');
create table if not exists met(key text primary key, at real, piece text);
"""
_open, busy, opening = threading.local(), threading.Lock(), threading.Lock()


def db():
    held = _open.__dict__.setdefault("dbs", {})
    if str(DB) not in held:
        DB.parent.mkdir(parents=True, exist_ok=True)
        with opening:   # several threads at once, on the first day: only one may turn on the log and make the tables
            c = sqlite3.connect(DB, timeout=30)
            c.row_factory = sqlite3.Row
            c.execute("pragma journal_mode=wal")
            c.executescript(SCHEMA)
        held[str(DB)] = c
    return held[str(DB)]


bare = lambda url: re.sub(r"^https?://(www\.)?|/$", "", (url or "").strip().lower())


# ---------- who is followed ----------

def sources():
    out = []
    for s in db().execute("select s.*, count(p.id) n, max(p.date) latest from sources s left join pieces p on p.source = s.id group by s.id order by s.name collate nocase"):
        last = db().execute("select key, title from pieces where source = ? order by date desc, pos limit 1", (s["id"],)).fetchone()
        out.append({"id": s["id"], "name": s["name"], "home": s["home"], "kind": s["kind"], "feed": bool(s["feed"]), "n": s["n"], "latest": s["latest"] or "", "last": dict(last) if last else None, "said": s["said"]})
    return out


def suggestions():
    have = {bare(s["home"]) for s in db().execute("select home from sources")}
    names = {s["name"] for s in db().execute("select name from sources")}
    return [{"name": n, "address": a, "says": says} for n, a, _, says in SUGGESTED if bare(a) not in have and n not in names]


def keep(source, pieces, now=None):
    """Put a feed's pieces in the store. → how many were new"""
    c, new = db(), 0
    for pos, p in enumerate(pieces[:KEEP]):
        text = p.get("text") or ""
        thin = {k: v for k, v in p.items() if k != "text"}
        was = c.execute("select id, title, text from pieces where key = ?", (p["key"],)).fetchone()
        if was:
            c.execute("update pieces set pos = ?, piece = ? where id = ?", (pos, json.dumps(thin, ensure_ascii=False), was["id"]))
            if (was["title"], was["text"]) != (p["title"], text):
                c.execute("update pieces set title = ?, text = ? where id = ?", (p["title"], text, was["id"]))
        else:
            new += 1
            c.execute("insert into pieces(key, source, pos, title, by, date, text, got, piece) values (?,?,?,?,?,?,?,?,?)", (p["key"], source, pos, p["title"], p["by"], p["date"], text, now or time.time(), json.dumps(thin, ensure_ascii=False)))
    c.execute("delete from pieces where source = ? and id not in (select id from pieces where source = ? order by date desc, id desc limit ?)", (source, source, KEEP))
    c.commit()
    return new


def named(got, address):
    """A feed's own name, without the strapline many put after it."""
    name = re.split(r" [|–—:·] |: ", got["name"])[0].strip() if got else ""
    return name or urllib.parse.urlsplit(address).hostname.removeprefix("www.")


def add(address, name="", kind=""):
    """Follow any address. → the source. A site without a feed is kept as a place to visit."""
    address = address.strip() if "://" in address else "https://" + address.strip()
    known = next((s for s in SUGGESTED if bare(s[1]) == bare(address)), None)
    at, data = feed.find(address)
    got = feed.parse(data, at, kind or (known[2] if known else "essay")) if at else None
    home = address if known or not got or not got["home"] or not related(got["home"], at) else got["home"]
    name = name or (known[0] if known else named(got, address))
    c = db()
    was = c.execute("select * from sources where home = ? or (feed != '' and feed = ?)", (home, at or "-")).fetchone()
    if was:
        return next(s for s in sources() if s["id"] == was["id"])
    id = c.execute("insert into sources(name, home, feed, kind, engine, added, checked, said) values (?,?,?,?,?,?,?,?)",
                   (name, home, at or "", kind or (known[2] if known else "essay" if at else "link"), "substack" if got and got["substack"] else "", time.strftime("%Y-%m-%d"), time.time(), "")).lastrowid
    c.commit()
    if got:
        keep(id, [{**p, "source": name} for p in got["pieces"]])
    return next(s for s in sources() if s["id"] == id)


def related(a, b):
    """Two addresses of one site: a feed often lives on another name of it, and some name a home that is somebody else's template."""
    end = lambda u: ".".join((urllib.parse.urlsplit(u).hostname or "").split(".")[-2:])
    return end(a) == end(b)


def drop(id):
    c = db()
    c.execute("delete from pieces where source = ?", (id,))
    c.execute("delete from sources where id = ?", (id,))
    c.commit()


def look(s):
    """Ask one source for what is new. → (new pieces, what went wrong). Runs in a thread; its own connection."""
    try:
        data, at, head = fetch(s["feed"], timeout=20, headers={k: v for k, v in (("If-None-Match", s["etag"]), ("If-Modified-Since", s["modified"])) if v})
        n = 0
        if data is not None:
            n = keep(s["id"], [{**p, "source": s["name"]} for p in feed.parse(data, at, s["kind"])["pieces"]])
            db().execute("update sources set etag = ?, modified = ? where id = ?", (head.get("ETag") or "", head.get("Last-Modified") or "", s["id"]))
        said = ""
    except Quiet as e:
        n, said = 0, str(e)
    db().execute("update sources set checked = ?, said = ? where id = ?", (time.time(), said, s["id"]))
    db().commit()
    return n, said


def refresh(force=False):
    """Everyone not asked within EVERY, four at a time. → how many new pieces"""
    if not busy.acquire(blocking=False):
        return 0
    try:
        due = [dict(s) for s in db().execute("select * from sources where feed != '' and checked < ?", (time.time() - (30 if force else EVERY),))]
        with ThreadPoolExecutor(4) as pool:
            return sum(n for n, _ in pool.map(look, due))
    finally:
        busy.release()


def loop():
    while EVERY > 0:
        try:
            refresh()
        except Exception as e:   # one bad feed must not end the following
            print("following:", type(e).__name__, e, flush=True)
        time.sleep(300)


# ---------- finding ----------

row = lambda r: {**json.loads(r["piece"]), "state": r["state"]}


def nearest(word):
    """A word nobody wrote is read as the closest ones somebody did."""
    most = 1 if len(word) < 6 else 2
    near = [(d, -r["cnt"], r["term"]) for r in db().execute("select term, cnt from vocab where term >= ? and term < ? and length(term) between ? and ?", (word[0], chr(ord(word[0]) + 1), len(word) - most, len(word) + most))
            if (d := distance(word, r["term"], most)) is not None and d <= most]
    return [t for _, _, t in sorted(near)[:3]]


def search(q, n=8, typing=False):
    """Every word must be there, in the title, the author or the text; the last may be half typed. passage = where it was found."""
    want = plain(q).split()[:8]
    if not want or len("".join(want)) < 2:
        return []

    def run(terms):
        try:
            return db().execute("""select p.*, snippet(fts, 2, '\x02', '\x03', '…', 22) passage from fts join pieces p on p.id = fts.rowid where fts match ?
                                   order by bm25(fts, 12, 6, 1) - (p.date > date('now', '-60 day')) * .4 limit ?""", (terms, n)).fetchall()
        except sqlite3.OperationalError:
            return []
    each = [f'"{w}"' for w in want]
    half = " ".join(each[:-1] + [each[-1] + ("*" if len(want[-1]) > 1 else "")])
    got = run(half) if typing else run(" ".join(each)) or run(half)
    if not got and not typing:
        known = lambda w: db().execute("select 1 from vocab where term = ?", (w,)).fetchone()
        near = [[w] if known(w) or len(w) < 4 else nearest(w) for w in want]
        if all(near) and near != [[w] for w in want]:
            got = run(" ".join("(" + " OR ".join(f'"{t}"' for t in some) + ")" for some in near))
    return [{**row(r), **({"passage": r["passage"]} if "\x02" in (r["passage"] or "") else {})} for r in got]


def homes(engine="substack"):
    return [(s["home"], s["name"]) for s in db().execute("select home, name from sources where engine = ? order by checked desc", (engine,))]


def meet(pieces):
    """Remember what another source answered, so that its picture can be fetched and its page opened again."""
    c = db()
    c.executemany("insert or replace into met values (?,?,?)", [(p["key"], time.time(), json.dumps(p, ensure_ascii=False)) for p in pieces])
    c.execute("delete from met where key not in (select key from met order by at desc limit 4000)")
    c.commit()


def known(key, opening=False):
    """One piece by its key, with its first lines when they are here."""
    r = db().execute("select * from pieces where key = ?", (key,)).fetchone()
    if r:
        lines, some = [], 0
        for l in re.split(r"\n\s*\n", r["text"] or "") if opening else ():
            if some > 1100:
                break
            if len(l) > 60 or lines:
                lines.append(l.strip())
                some += len(l)
        return {**row(r), **({"opening": lines, "more": len(r["text"] or "") > some + 200} if opening else {})}
    r = db().execute("select piece from met where key = ?", (key,)).fetchone()
    return json.loads(r["piece"]) if r else None


def mark(key, state):
    """'opened' or 'passed': either way it is not shown as new again."""
    db().execute("update pieces set state = ? where key = ? and state != 'passed'", (state, key))
    db().commit()


def unpass(key):
    db().execute("update pieces set state = '' where key = ?", (key,))
    db().commit()


def seed(today=None):
    """The sample library follows a few things too: essays out of copyright, dated as if they came this week."""
    import datetime as dt
    if not SEEDS.exists():
        return
    c, today = db(), today or dt.date.today()
    once = c.execute("pragma user_version").fetchone()[0]   # after the first time only the dates move on: what was unfollowed stays so
    for s in json.loads(SEEDS.read_text())["sources"]:
        was = c.execute("select id from sources where home = ?", (s["home"],)).fetchone()
        if once and not was:
            continue
        id = was["id"] if was else c.execute("insert into sources(name, home, feed, kind, added, checked) values (?,?,'','essay',?,?)", (s["name"], s["home"], today.isoformat(), time.time())).lastrowid
        pieces = []
        for p in s["pieces"]:
            when = (today - dt.timedelta(days=p["ago"])).isoformat() + "T06:00:00Z"
            pieces.append({**feed.piece("essay", p["title"], p["url"], p["by"], s["name"], date=when, sum=p.get("sum", ""), words=p.get("words"), first=p.get("year")), "text": p["text"]})
        keep(id, pieces)
        for p in pieces:
            c.execute("update pieces set date = ? where key = ?", (p["date"], p["key"]))
    c.execute("pragma user_version = 1")
    c.commit()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["add"] and a[1:]:
        s = add(a[1])
        print(f"{s['name']}: {s['n']} pieces" if s["feed"] else f"{s['name']}: no feed there; kept as a place to visit")
    elif a[:1] == ["refresh"]:
        print(refresh(force=True), "new")
    elif a[:1] == ["search"] and a[1:]:
        for p in search(" ".join(a[1:])):
            print(f"{p['title']} · {p['source']} · {p['url']}\n   {words(p.get('passage', p['sum']))[:160]}")
    else:
        for s in sources():
            print(f"{s['name']:28} {s['n']:4}  {s['latest'][:10]}  {s['said'] or ('' if s['feed'] else 'no feed')}")
