#!/usr/bin/env python3
"""The fetcher contract, spoken by the free sources. This is the template any other fetcher follows (see providers.Command):

  python3 app/fetch.py search "middlemarch" [--count N]       → JSON list of books
  python3 app/fetch.py author "George Eliot" [--count N]      → JSON list of books
  python3 app/fetch.py get '<one book, as JSON>' --out <dir>  → {"path": ..., "source": ..., "url": ...}

search and author answer from the local catalogue (app/catalogue.py); get downloads from Standard Ebooks or Project Gutenberg.
A book: {id, title, author, year, extension, cover, source, can_get, pick}. `get` wants the object back whole.
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import catalogue, providers  # noqa: E402


def book(b):
    return dict(id=b["key"], title=b["title"], author=b["author"], year=b["year"], extension="epub" if b["file"] else "", cover=b["cover"],
                source=b["file"], can_get=bool(b["file"]), mark=b["mark"], pick=b["pick"])


def get(b, out):
    pick = b.get("pick") or {"title": b.get("title", ""), "author": b.get("author", "")}
    pathlib.Path(out).mkdir(parents=True, exist_ok=True)
    r = providers.Free().get(pick, out)
    return {"path": r["path"], "source": r.get("note", ""), "url": r.get("url", "")} if r.get("status") == "saved" else {"error": r.get("note", "no free source has it")}


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda name, d=None: a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else d
    n = int(opt("--count", 12))
    if a[:1] == ["search"] and len(a) > 1:
        out = [book(b) for b in catalogue.search(a[1], limit=n)["results"]]
    elif a[:1] == ["author"] and len(a) > 1:
        out = [book(b) for b in catalogue.author(a[1])["results"]][:n]
    elif a[:1] == ["get"] and len(a) > 1 and opt("--out"):
        out = get(json.loads(a[1]) if a[1].lstrip().startswith("{") else {"title": a[1]}, opt("--out"))
    else:
        out = {"error": "usage: search <q> | author <name> | get '<book json>' --out <dir>"}
    print(json.dumps(out, ensure_ascii=False))
