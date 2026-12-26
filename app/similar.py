#!/usr/bin/env python3
"""Books near one book, from Open Library's subject headings. Stdlib only.

  python3 app/similar.py "Middlemarch" "George Eliot"      what is near it
  python3 app/similar.py --demo                            the sample library's answers → demo/similar.json

One question for the book's own subjects, then one for each of the more telling of them; what shares the most, and the rarest,
comes first. Each answer is kept in the catalogue. Opening a book only reads what is kept; somebody has to ask before a title is sent
out. What you own or have passed on is left out when it is read, not
when it is kept."""
import collections, json, math, pathlib, re, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import catalogue, paths, providers, wanted  # noqa: E402
import urllib.parse  # noqa: E402

SHIPPED = paths.ROOT / "demo/similar.json"
FIELDS = "key,title,author_name,first_publish_year,publish_year,cover_i,edition_count,id_project_gutenberg,subject"
# headings that say how a book is shelved, not what it is about
VAGUE = re.compile(r"reading level|long now|accessible|daisy|in library|large (type|print)|text-?book|juvenile|translations|works? by one|criticism|syllabus|nyt:|new york times|award|collection|series:|"
                   r"in literature|literature$|^(general|fiction|classics?|classic fiction|literary|history|english.*|american fiction|fiction,? \(?general\)?|non-?fiction|social aspects|early works.*|open library.*|"
                   r"biography|novels?|drama|poetry|essays|manners and customs|social (conditions|life and customs)|authors?|women|men|england|great britain|united states|france|russia|london.*|romans.*)$", re.I)
FOREIGN = re.compile(r"\b(le|la|les|une?|sous|et|du|des|der|die|das|und|il|lo|el|los|las|del|y)\b", re.I)


def heading(s):
    """'Young women, fiction' = 'Young women'."""
    return " ".join(sorted(re.sub(r"[^a-z ]", " ", s.lower().replace("fiction", "")).split()))


def ask(**q):
    return json.loads(catalogue.fetch(f"{catalogue.OL}/search.json?{urllib.parse.urlencode({**q, 'fields': FIELDS})}", timeout=30))["docs"]


def look(title, author):
    """→ [{title, author, year, ol, cover, pg, editions}], nearest first."""
    me = next(iter(ask(title=re.split(r"[:;(]", title)[0].strip(), author=author, limit=1)), {})
    about = {}
    for s in me.get("subject", []):
        if s.isascii() and 3 < len(s) < 48 and heading(s) and not VAGUE.search(s.strip()):
            about.setdefault(heading(s), s)
    with ThreadPoolExecutor(2) as pool:
        found = pool.map(lambda s: ask(q=f'subject:"{s}" language:eng', sort="editions", limit=40), list(about.values())[:8])
        near = {b["key"]: b for docs in found for b in docs if b.get("author_name")}
    share = {k: {heading(s) for s in b.get("subject", [])} & set(about) for k, b in near.items()}
    common = collections.Counter(h for hs in share.values() for h in hs)
    score = lambda b: sum(math.log(1 + len(near) / common[h]) for h in share[b["key"]]) / math.sqrt(8 + len(b.get("subject", []))) * math.log(3 + b.get("edition_count", 1))
    mine, out, by = providers.bare(title), [], collections.Counter()
    best = 0
    for b in sorted(near.values(), key=score, reverse=True):
        t, a = b["title"], next((n for n in b["author_name"] if catalogue.latin(n)), "")
        name = providers.surname(a)
        if (len(share[b["key"]]) < 2 or b.get("edition_count", 0) < 5 or not a or name == providers.surname(author) or by[name] >= 2 or not catalogue.latin(t) or catalogue.junk(t)
                or FOREIGN.search(t) or " / " in t or mine in providers.bare(t) or providers.surname(author) in providers.plain(t).split()):
            continue
        best = best or score(b)
        if score(b) < best * .35:   # from here on they share a shelf mark and little else
            break
        by[name] += 1
        out.append(dict(title=t.title() if t.isupper() else t, author=a, year=catalogue.first_year(b), ol=b["key"], editions=b.get("edition_count") or 0, pg=(b.get("id_project_gutenberg") or [""])[0],
                        cover=f"https://covers.openlibrary.org/b/id/{b['cover_i']}-M.jpg" if b.get("cover_i") else ""))
    return out[:16]


def shipped(title, author):
    """Did the answer for this book come with the sample library?"""
    return SHIPPED.exists() and wanted.key(title, author) in json.loads(SHIPPED.read_text())


def similar(title, author, limit=6, ask=True):
    """The kept answer if there is one, else ask Open Library; with ask=False, None instead. Books you do not have, as the catalogue gives
    them (mark, file, pick)."""
    db, k = catalogue.connect(), wanted.key(title, author)
    db.execute("create table if not exists similar(key text primary key, at real, books text)")
    row = db.execute("select * from similar where key = ?", (k,)).fetchone()
    came = json.loads(SHIPPED.read_text()) if ask and not row and paths.DEMO and SHIPPED.exists() else {}
    if row:
        books = json.loads(row["books"])
    elif not ask:
        return None
    else:
        books = came[k] if k in came else look(title, author)
        db.execute("insert or replace into similar values (?,?,?)", (k, time.time(), json.dumps(books, ensure_ascii=False)))
    out = []
    for b in books:
        at = catalogue.upsert(db, b, "openlibrary")
        it = catalogue.item(db.execute("select * from works where key = ?", (at,)).fetchone())
        if it["mark"] not in ("owned", "rejected") and it["key"] not in {o["key"] for o in out}:
            out.append(it)
    db.commit()
    return sorted(out[:limit], key=lambda b: not b["file"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--demo"]:
        books = [l.split("\t")[:2] for l in (paths.ROOT / "demo/books.tsv").read_text().splitlines()]
        kept = json.loads(SHIPPED.read_text()) if SHIPPED.exists() else {}
        for t, a in books:
            if wanted.key(t, a) not in kept:
                kept[wanted.key(t, a)] = look(t, a)
                print(f"{t}: {', '.join(b['title'] for b in kept[wanted.key(t, a)][:4])}", flush=True)
                SHIPPED.write_text(json.dumps(kept, indent=0, ensure_ascii=False) + "\n")
                time.sleep(1)
    else:
        for b in look(*sys.argv[1:3]):
            print(f"{b['title']} · {b['author']} · {b['year']}{' · free' if b['pg'] else ''}")
