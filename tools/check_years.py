#!/usr/bin/env python3
"""Second opinion on data/enrich.json years: Open Library first_publish_year per book → data/years_check.json.
{id: {title, author, claude, openlibrary, reader, verdict}}; verdict = agree (within 2 years) | differ | no-match. Read-only."""
import json, pathlib, re, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/years_check.json"


def ol_year(title, surname):
    q = urllib.parse.urlencode({"title": re.sub(r"[:(\[].*", "", title).strip(), "author": surname, "limit": 5, "fields": "title,first_publish_year,edition_count"})
    with urllib.request.urlopen(urllib.request.Request(f"https://openlibrary.org/search.json?{q}", headers={"User-Agent": "librarian-personal/0.1"}), timeout=30) as r:
        docs = [d for d in json.load(r)["docs"] if d.get("first_publish_year")]
    return max(docs, key=lambda d: d.get("edition_count", 0))["first_publish_year"] if docs else None


def main():
    docs = json.loads((ROOT / "app/data/library.js").read_text()[len("window.LIB = "):-2])["docs"]
    enrich = json.loads((ROOT / "data/enrich.json").read_text())
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = [d for d in docs if d["kind"] == "book" and d["id"] in enrich and d["id"] not in out]
    for n, d in enumerate(todo):
        c = enrich[d["id"]].get("year")
        try:
            o = ol_year(d["t"], d["sn"]) if d["sn"] else None
        except Exception:
            o = None
        verdict = "no-match" if o is None or c is None else "agree" if abs(o - c) <= 2 else "differ"
        out[d["id"]] = {"title": d["t"], "author": d["a"], "claude": c, "openlibrary": o, "reader": d.get("pub", ""), "verdict": verdict}
        if n % 20 == 0:
            OUT.write_text(json.dumps(out, indent=0, ensure_ascii=False)); print(n, len(todo), flush=True)
        time.sleep(.4)
    OUT.write_text(json.dumps(out, indent=0, ensure_ascii=False))
    from collections import Counter
    print(Counter(v["verdict"] for v in out.values()))


if __name__ == "__main__":
    main()
