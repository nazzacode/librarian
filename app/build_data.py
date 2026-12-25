#!/usr/bin/env python3
"""data/library.json (Reader v3 snapshot) → app/data/library.js for the front end. Stdlib only, read-only."""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "app")]
from paths import BUILT, DATA  # noqa: E402


def shelves_config():
    """Shelf names + queries from tools/home_shelves.py without importing it (it pulls in the web client)."""
    src = (ROOT / "tools/home_shelves.py").read_text()
    head = src[: src.index("def main")]
    head = re.sub(r"^import reader_web as r\n", "", head, flags=re.M)
    ns = {}
    exec(head, ns)
    return ns["SHELVES"], ns["GENRES"]


def matcher(query):
    """Reader filter query → predicate. Covers what the shelves use: tag, tag__not, category, in, AND/OR/()."""
    py = re.sub(r'tag__not:"([^"]+)"', lambda m: f"({m[1]!r} not in d['tags'])", query)
    py = re.sub(r'tag:"([^"]+)"', lambda m: f"({m[1]!r} in d['tags'])", py)
    py = re.sub(r"category:(\w+)", lambda m: f"(d['c'] == {m[1]!r})", py)
    py = re.sub(r"in:(\w+)", lambda m: f"(d['loc'] == {('new' if m[1] == 'inbox' else m[1])!r})", py)
    py = py.replace(" AND ", " and ").replace(" OR ", " or ")
    return lambda d: eval(py, {}, {"d": d})


def clean_author(a):
    """'Kazuo Ishiguro [Ishiguro, Kazuo]' → 'Kazuo Ishiguro'; 'Gottfried, Paul Edward' → 'Paul Edward Gottfried'. Display only."""
    a = re.sub(r"\s*\[[^\]]*\]", "", (a or "").replace("þÿ", "")).strip().rstrip(";,").strip()
    parts = [s.strip() for s in a.split(",")]
    if len(parts) == 2 and all(parts) and len(parts[0].split()) <= 2 and len(parts[1].split()) <= 3 and " and " not in a:
        a = f"{parts[1]} {parts[0]}"
    return a


def clean_title(t):
    return re.sub(r"\s+", " ", (t or "Untitled").replace("_", " ")).strip() if "_" in (t or "") else (t or "Untitled")


def surname(author):
    first = re.split(r",| and | & |;", author or "")[0].strip()
    return (first.split()[-1] if first else "").lower()


def doc(x, n_hl):
    tags = sorted((x.get("tags") or {}).keys())
    words = x.get("word_count") or 0
    cat = x["category"]
    kind = "book" if cat == "epub" or (cat == "pdf" and (words > 30000 or "textbooks" in tags)) else \
           "paper" if cat == "pdf" else cat
    author = clean_author(x.get("author"))
    return dict(id=x["id"], t=clean_title(x.get("title")), a=author, sn=surname(author),
                c=cat, kind=kind, loc=x.get("location"), tags=tags, w=words,
                p=round(x.get("reading_progress") or 0, 3), img=x.get("image_url") or "",
                saved=(x.get("saved_at") or "")[:10], pub=(x.get("published_date") or "")[:10] if x.get("published_date") else "",
                last=(x.get("last_opened_at") or "")[:10] if x.get("last_opened_at") else "",
                sum=x.get("summary") or "", url=x.get("url"), site=x.get("site_name") or "", note=x.get("notes") or "", nh=n_hl)


def main():
    rows = json.loads((DATA / "library.json").read_text())
    parents = {x["id"]: x for x in rows if not x.get("parent_id")}
    hls = [x for x in rows if x.get("parent_id") in parents and x["category"] == "highlight"]
    notes = {x["parent_id"]: x.get("content") or "" for x in rows if x["category"] == "note"}
    by_doc = {}
    for h in sorted(hls, key=lambda h: int(h.get("highlight_offset") or 0)):
        by_doc.setdefault(h["parent_id"], []).append(
            {"x": h.get("content") or "", **({"n": notes[h["id"]]} if h["id"] in notes else {})})
    docs = [doc(x, len(by_doc.get(x["id"], []))) for x in parents.values()]
    enrich = json.loads((DATA / "enrich.json").read_text()) if (DATA / "enrich.json").exists() else {}
    for d in docs:   # y = year first published (books: looked up, tools/enrich.py; else Reader's date), born = author's birth year
        e = enrich.get(d["id"], {})
        d["y"] = e.get("year") if e.get("year") is not None else (int(d["pub"][:4]) if d["pub"] and d["kind"] not in ("book", "paper") else None)
        d["born"] = e.get("born")
    leaning = json.loads((DATA / "leaning.json").read_text()) if (DATA / "leaning.json").exists() else {}
    for d in docs:   # lean = left | right, shown as a subject (tools/leaning.py); local, not a Readwise tag yet
        if leaning.get(d["id"], {}).get("lean") in ("left", "right"):
            d["lean"] = leaning[d["id"]]["lean"]
    born = {d["a"]: d["born"] for d in docs if d["a"] and d["born"] is not None}   # one known birth year serves all of an author's works
    covers = json.loads((DATA / "covers.json").read_text()) if (DATA / "covers.json").exists() else {}   # found for books Reader has no cover for
    bad = json.loads((DATA / "bad_covers.json").read_text()) if (DATA / "bad_covers.json").exists() else {}
    for d in docs:
        if d["born"] is None:
            d["born"] = born.get(d["a"])
        if d["id"] in bad:   # Reader's image is dead or a blank first page (data/bad_covers.json, found by measuring each image)
            d["img"] = ""
        d["img"] = d["img"] or covers.get(d["id"], "")
    periods = json.loads((DATA / "periods.json").read_text()) if (DATA / "periods.json").exists() else {}
    for d in docs:   # from/to = the stretch of history the book is about (tools/periods.py); absent when it is not about one
        e = periods.get(d["id"], {})
        if e.get("from") is not None and e.get("to") is not None:
            d["from"], d["to"] = e["from"], e["to"]
    SHELVES, GENRES = shelves_config()
    local = json.loads((DATA / "local.json").read_text()) if (DATA / "local.json").exists() else {}   # yours, not in git: {offshelf: [tags], shelves: {name: {tags, about}}}
    mine = {name: " OR ".join(f'tag:"{t}"' for t in x["tags"]) for name, x in local.get("shelves", {}).items()}
    shelves = [dict(name=g, ids=[d["id"] for d in docs if matcher(q)(d)]) for g, q in {**{g: SHELVES[g][0] for g in GENRES}, **mine}.items()]
    out = dict(built=max(x.get("updated_at") or "" for x in rows)[:16], docs=docs, hl=by_doc, shelves=shelves, mine=list(mine), offshelf=local.get("offshelf", []))
    dest = BUILT
    body = lambda o: json.dumps({k: v for k, v in o.items() if k != "built"}, ensure_ascii=False, separators=(",", ":"))
    if not dest.exists() or body(json.loads(dest.read_text()[len("window.LIB = "):-2])) != body(out):   # same shelves → same file, so open pages stay put
        dest.parent.mkdir(exist_ok=True)
        tmp = dest.with_suffix(".part")
        tmp.write_text("window.LIB = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
        tmp.replace(dest)
    print(len(docs), "docs ·", sum(map(len, by_doc.values())), "highlights ·", [(s["name"], len(s["ids"])) for s in shelves])


if __name__ == "__main__":
    main()
