#!/usr/bin/env python3
"""The wanted list: books to bring in, and the queue that fetches them. One JSON file, data/wanted.json, so the
app, the command line and any other dispatcher share it.

  python3 app/wanted.py list                       what is on the list, with status
  python3 app/wanted.py add "Title" ["Author"]     add one
  python3 app/wanted.py add -                      add many: one "Title - Author" (or "Title by Author") per line on stdin
  python3 app/wanted.py run                        fetch everything not fetched yet, in the foreground

  python3 app/wanted.py reject "Title" ["Author"]  not interested: kept out of sight, and never suggested again

A row: {id, title, author, year, why, ask, cover, status, note, path, source_url, candidates, pick, looked, interested}
status (STATUS below): listed → queued → searching → fetching → inbox → sending → sent (in Reader) | wish | unreached | missing | failed
While a row is on its way it also carries at (which source, in words) and pct (how much has arrived, when that is known).
tried = [{source, said}]: what each source answered, kept so that "no free edition" can be checked.
interested: false = rejected. The row stays in the file so the same book is not added again by a suggestion; the app does
not show it. Adding it again by hand (interested: true) brings it back.
This list is also the reading list for books not yet owned. Files land in data/inbox/ (or $LIBRARIAN_INBOX); the provider
(app/providers.py) decides where they come from. $LIBRARIAN_WANTED moves the list itself (tests use a scratch file).
"""
import json, os, pathlib, re, sys, threading, time

APP = pathlib.Path(__file__).resolve().parent
ROOT = APP.parent
sys.path.insert(0, str(APP))
import paths, providers  # noqa: E402

FILE = pathlib.Path(os.environ.get("LIBRARIAN_WANTED") or paths.DATA / "wanted.json")
INBOX = pathlib.Path(os.environ.get("LIBRARIAN_INBOX") or paths.DATA / "inbox")
ACTIVE = ("queued", "searching", "fetching", "sending")
RUN = {}   # row id → the run that is fetching it; a run that is no longer named here has been stopped and changes nothing
LOOKING = set()   # rows whose cover is being looked for
AGAIN = 30 * 86400   # nobody had a cover: ask again in a month
NOW = {}   # row id → {at, pct}: changes many times a second, so it stays in memory
STATUS = {"listed": "on the list, nothing asked of it yet", "queued": "waiting its turn to be fetched", "searching": "looking for an edition",
          "fetching": "downloading", "sending": "on its way to Reader", "inbox": "file is in the inbox folder, not yet in Reader", "sent": "in Reader (and tagged)", "wish": "no free source has it; kept as a wish", "unreached": "the free sources could not be asked",
          "missing": "editions found but none is clearly this book; choose one", "failed": "the fetch broke; see the note"}
lock = threading.RLock()
worker = None


def load():
    rows = json.loads(FILE.read_text()) if FILE.exists() else []
    for r in rows:   # rows sent before "sent" was a status
        if r.get("reader_id") and r["status"] == "inbox":
            r["status"] = "sent"
    return rows


def save(rows):
    FILE.parent.mkdir(exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    tmp.replace(FILE)


def key(title, author=""):
    norm = lambda s: re.sub(r"\W+", " ", re.sub(r"^(the|a|an)\s+", "", (s or "").lower())).strip()
    return norm(re.sub(r"[:(\[].*", "", title or "")) + "|" + (norm(author).split() or [""])[-1]


def parse_line(line):
    """'12. Title - Author' / 'Title by Author' / 'Title<TAB>Author' → (title, author)."""
    line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip().strip('"“”')
    for sep in ("\t", " — ", " – ", " - ", " by ", ", by "):
        if sep in line:
            t, a = line.split(sep, 1)
            return t.strip().strip('"“”,'), a.strip()
    return line, ""


def visible(rows):
    """What the app shows: everything except what was marked not interested."""
    return [{**r, **NOW.get(r["id"], {}), **({"looking": True} if r["id"] in LOOKING else {})} for r in rows if r.get("interested") is not False]


def add(items, interested=None):
    """Append rows that are not already listed. A rejected book stays rejected unless the item says interested: true
    (a deliberate Want); interested=False adds the rows as rejected. Returns the whole list."""
    with lock:
        rows = load()
        seen = {key(r["title"], r.get("author")): r for r in rows}
        for it in items:
            title = (it.get("title") or "").strip()
            k = key(title, it.get("author"))
            flag = it.get("interested", interested)
            if not title:
                continue
            if k in seen:
                if flag is not None:
                    seen[k]["interested"] = bool(flag)
                continue
            row = {"id": f"w{int(time.time() * 1000):x}{len(rows):x}", "title": title, "author": (it.get("author") or "").strip(),
                   "year": it.get("year") or "", "why": it.get("why") or "", "ask": it.get("ask") or "", "cover": it.get("cover") or "",
                   "status": "listed", "note": "", "added": time.strftime("%Y-%m-%d")}
            if it.get("pick"):          # the edition a catalogue result already points at (Standard Ebooks / Gutenberg)
                row["pick"] = it["pick"]
            if flag is False:
                row.update(interested=False, looked=True)
            seen[k] = row
            rows.append(row)
        save(rows)
        return rows


def ids_for(items):
    """Row ids for [{title, author}] (or ids passed straight through)."""
    by = {key(r["title"], r.get("author")): r["id"] for r in load()}
    return [it if isinstance(it, str) else by.get(key(it.get("title"), it.get("author"))) for it in items]


def reject(items, interested=False):
    """Not interested (or, with interested=True, interested again). items: row ids, or books not on the list yet."""
    with lock:
        add([it for it in items if isinstance(it, dict)], interested=interested)
        ids = set(ids_for(items))
        rows = load()
        for r in rows:
            if r["id"] in ids:
                r["interested"] = interested
        save(rows)
        return rows


def patch(row_id, **kw):
    with lock:
        rows = load()
        for r in rows:
            if r["id"] == row_id:
                r.update(kw)
        save(rows)


def arrived(path, title, author=""):
    """A file brought in by hand: its row, already in the inbox. Sent on in the background when uploads are on. → the list"""
    add([{"title": title, "author": author, "ask": "Brought in from a file", "interested": True}])
    row_id = ids_for([{"title": title, "author": author}])[0]
    patch(row_id, status="inbox", path=str(path), note="from a file on this computer", fetched=time.strftime("%Y-%m-%d"))
    import upload
    if upload.live():
        patch(row_id, status="sending")

        def send():
            r = upload.send(path, next(x for x in load() if x["id"] == row_id))
            if not r.get("sent"):
                patch(row_id, status="inbox", note=f"the file is in the inbox; Reader did not take it: {r.get('error', 'unknown')}"[:160])
        threading.Thread(target=send, daemon=True).start()
    return visible(load())


def remove(ids):
    with lock:
        rows = [r for r in load() if r["id"] not in set(ids)]
        save(rows)
        return rows


def best(cands, row):
    """The search result that is this book: same title and author, else a longer title by the same author; epub before pdf.
    The author has to agree: Ellison's Invisible Man is not Wells's."""
    title, author = row["title"], row.get("author", "")
    fits = lambda c: not author or not c.get("author") or providers.surname(author) in providers.plain(c["author"]).split()
    want = providers.bare(title)
    same = [c for c in cands if providers.same_book(title, author, c.get("title"), c.get("author") or "")] or \
           [c for c in cands if want and fits(c) and want in providers.bare(c.get("title"))]
    same.sort(key=lambda c: (0 if c.get("source") == "standardebooks" else 1, 0 if "epub" in str(c.get("format", "epub")).lower() else 1))
    return same[0] if same else None


def listen(row_id, run):
    """Progress from the provider (providers.tell) → NOW, and searching → fetching once the first bytes arrive."""
    started = []

    def heard(what, done=0, total=0):
        if RUN.get(row_id) is not run:
            raise providers.Stopped
        NOW[row_id] = {"at": what, "pct": min(99, round(done * 100 / total)) if total else None}
        if done and not started:
            started.append(1)
            patch(row_id, status="fetching")
    return heard


def fetch_one(row, provider=None, run=None):
    """Find the book, get the file, pass it on. Updates the row as it goes; returns the final status."""
    provider, run = provider or providers.active(), run or object()
    RUN[row["id"]] = run
    note = lambda **kw: RUN.get(row["id"]) is run and patch(row["id"], **kw)
    INBOX.mkdir(parents=True, exist_ok=True)
    providers.ear.tell = listen(row["id"], run)
    book = {"title": row["title"], "author": row.get("author", "")}
    try:
        note(status="searching", note="", tried=[])
        pick, others = row.get("pick"), []
        find = lambda: provider.search(f"{row['title']} {row.get('author', '')}".strip())
        free = not isinstance(provider, providers.Command)
        choose = lambda cands: (best([c for c in cands if c.get("can_get")], row), [c for c in cands if c.get("can_get")])
        if not pick and not free:   # a command needs a book it knows; the free sources look for title and author themselves
            pick, others = choose(find())
        r = provider.get(pick if (pick or {}).get("details") else {**(pick or {}), **book}, INBOX) if pick or free else {"status": "requested", "note": "the fetcher does not have it"}
        if free and not pick and r.get("status") == "requested":   # not under that name exactly: is there one near it?
            pick, others = choose(find())
            if pick:
                again = provider.get({**pick, **book}, INBOX)
                r = again if again.get("status") == "saved" else r
        others = [c for c in others if c is not pick][:8]
        note(candidates=others)
        if r.get("status") == "requested" and others:
            r = {**r, "status": "unavailable", "note": "not this book, but there are others near it; choose one"}
        status = {"saved": "inbox", "requested": "wish", "unreached": "unreached", "unavailable": "missing"}.get(r.get("status"), "failed")
        note(status=status, note=r.get("note", ""), path=r.get("path", ""), source_url=r.get("url", ""), tried=r.get("tried", []), **({"fetched": time.strftime("%Y-%m-%d")} if status == "inbox" else {}))
        if status == "inbox":   # on to Reader, if uploads are switched on (app/upload.py); otherwise it waits in the inbox
            import upload
            if upload.live():
                note(status="sending")
                fresh = next(x for x in load() if x["id"] == row["id"])
                sent = upload.send(fresh["path"], {**fresh, "source_url": upload.public_url(fresh)})
                if sent.get("sent"):
                    return "sent"
                note(status="inbox", note=f"the file is in the inbox; Reader did not take it: {sent.get('error', 'unknown')}"[:160])
        return status
    except providers.Stopped:
        return "listed"
    except Exception as e:  # one bad book must not stop the run
        note(status="failed", note=f"{type(e).__name__}: {e}"[:160])
        return "failed"
    finally:
        if RUN.get(row["id"]) is run:
            RUN.pop(row["id"])
            NOW.pop(row["id"], None)
        providers.ear.tell = lambda *a: None


def look_up(row):
    """Cover (and a missing author) from Open Library. Not the year: Open Library's first-publication years are often wrong."""
    try:
        import catalogue   # the local store first: no network if it already knows the book
        known = catalogue.cover_for(row["title"], row.get("author", ""))
        if known.get("cover"):
            return patch(row["id"], looked=True, cover=row.get("cover") or known["cover"], author=row.get("author") or known.get("author", ""))
    except Exception:
        pass
    try:
        hit = best(providers.OpenCatalogue().search(f"{row['title']} {row.get('author', '')}".strip()), row) or {}
        patch(row["id"], looked=True, cover=row.get("cover") or hit.get("cover", ""), author=row.get("author") or hit.get("author", ""))
    except Exception:
        patch(row["id"], looked=True)


def covers():
    """The list was opened: books without a cover are looked up at Open Library, title and author and nothing else, one after another.
    What nobody has is asked for again in a month; when nobody answers, the rest wait until the list is next opened."""
    with lock:
        bare = [r for r in visible(load()) if r.get("looked") and not r.get("cover") and time.time() - r.get("asked", 0) > AGAIN]
        if LOOKING or not bare:
            return
        LOOKING.update(r["id"] for r in bare)
    threading.Thread(target=look_for, args=(bare,), daemon=True).start()


def look_for(rows):
    import catalogue
    try:
        for r in rows:
            known = catalogue.cover_for(r["title"], r.get("author", "")).get("cover")
            patch(r["id"], cover=known or catalogue.cover_of(r["title"], r.get("author", "")), asked=int(time.time()))
            LOOKING.discard(r["id"])
            if not known:
                time.sleep(.5)
    except Exception as e:   # offline, or asked to wait
        print("covers:", type(e).__name__, flush=True)
    finally:
        LOOKING.clear()


def work():
    """Background loop: fetch queued rows one at a time, then fill in covers. Stops when there is nothing left."""
    provider = providers.active()
    while True:
        rows = load()
        rows = visible(rows)
        job = next((r for r in rows if r["status"] == "queued"), None)
        if job:   # in a thread of its own: a library that never answers must not keep the next book waiting once this one is stopped
            run = RUN[job["id"]] = object()
            one = threading.Thread(target=fetch_one, args=(job, provider, run), daemon=True)
            one.start()
            while one.is_alive() and RUN.get(job["id"]) is run:
                one.join(.1)
            continue
        bare = next((r for r in rows if not r.get("looked")), None)
        if not bare:
            return
        look_up(bare)
        time.sleep(.3)


def start():
    global worker
    with lock:
        if not (worker and worker.is_alive()):
            worker = threading.Thread(target=work, daemon=True)
            worker.start()


def recover():
    """When the server starts: books that were on their way when it stopped are asked for again (a file already here waits in the inbox)."""
    with lock:
        rows = load()
        if any(r["status"] in ACTIVE for r in rows):
            save([{**r, "status": "inbox" if r["status"] == "sending" else "queued"} if r["status"] in ACTIVE else r for r in rows])
            start()


def stop(ids):
    """Stop fetching these. They stay on the list."""
    with lock:
        rows = [{**r, "status": "listed", "note": ""} if r["id"] in set(ids) and r["status"] in ("queued", "searching", "fetching") else r for r in load()]
        for i in ids:
            RUN.pop(i, None)
            NOW.pop(i, None)
        save(rows)
        return rows


def queue(ids, pick=None):
    with lock:
        rows = load()
        for r in rows:
            if r["id"] in set(ids) and r["status"] not in ACTIVE:
                r.update(status="queued", note="", **({"pick": pick} if pick else {}))
        save(rows)
    start()
    return load()


def handle(body):
    """POST /api/wanted. Always answers with the list as the app shows it (rejected rows left out).
      {add:[{title, author, year?, cover?, why?, ask?, pick?}], fetch?: true}   add; with fetch, queue them in the same call
      {text:"pasted list", ask?}                                                add, one "Title - Author" per line
      {author:"Name"}                                                           add everything by an author that is not owned
      {fetch:[ids], pick?}  {stop:[ids]}  {remove:[ids]}
      {reject:[ids | {title, author}]}  {restore:[ids]}                         not interested / interested again"""
    if body.get("text"):
        body = {"add": [dict(zip(("title", "author"), parse_line(l)), ask=body.get("ask", "")) for l in body["text"].splitlines() if l.strip()]}
    if body.get("author"):
        import catalogue
        catalogue.want_author(body["author"], body.get("ask"))
        start()
    elif isinstance(body.get("add"), list):
        add(body["add"])
        if body.get("fetch") is True:
            return visible(queue([i for i in ids_for(body["add"]) if i]))
        start()
    elif "remove" in body:
        remove(body["remove"])
    elif "reject" in body:
        reject(body["reject"])
    elif "restore" in body:
        reject(body["restore"], interested=True)
    elif "stop" in body:
        stop(body["stop"])
    elif "fetch" in body:
        queue(body["fetch"], body.get("pick"))
    return visible(load())


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["add"] and len(a) > 1:
        add([dict(zip(("title", "author"), parse_line(l))) for l in sys.stdin if l.strip()] if a[1] == "-" else [{"title": a[1], "author": a[2] if len(a) > 2 else ""}])
    elif a[:1] == ["reject"] and len(a) > 1:
        reject([{"title": a[1], "author": a[2] if len(a) > 2 else ""}])
    elif a[:1] == ["run"]:
        for row in [r for r in visible(load()) if r["status"] in ("listed", "queued", "failed")]:
            print(f"{fetch_one(row):9} {row['title']}", flush=True)
    for r in load():
        print(f"{'rejected' if r.get('interested') is False else r['status']:9} {r['title'][:50]:50} {r.get('author', '')[:24]:24} {r.get('note', '')[:50]}")
