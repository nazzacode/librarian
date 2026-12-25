#!/usr/bin/env python3
"""Once, to gather the demo library's raw material: covers and checked quotations from Standard Ebooks (public domain).
  python3 demo/collect.py <quotes.py>     → demo/covers/*.webp, demo/quotes.json. Needs ImageMagick and the network.
A quotation is kept only when it is found word for word in the book's own text; the text around it is not kept."""
import html, json, pathlib, re, subprocess, sys, time, unicodedata, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "app"))
import catalogue as c  # noqa: E402

CACHE = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else HERE.parent / "data/collect"
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", c.plain(s)).strip("-")[:48].rstrip("-")
loose = lambda s: re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", s).lower()).strip()


def get(url, name):
    f = CACHE / name
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_bytes(c.fetch(url, timeout=90))
        time.sleep(1.2)
    return f


def main():
    ns = {}
    exec(pathlib.Path(sys.argv[1]).read_text(), ns)
    works = {}
    for line in (HERE.parent / "app/standardebooks.tsv").read_text().splitlines():
        title, author, se, cover = line.split("\t")
        works.setdefault((c.plain(title), (c.plain(author).split() or [""])[-1]), {"se": se, "cover": c.SE + se + "/downloads/cover.jpg"})
    quotes, lost = {}, []
    for line in (HERE / "books.tsv").read_text().splitlines():
        title, author = line.split("\t")[:2]
        w = works[(c.plain(title), c.plain(author).split()[-1])]
        out = HERE / f"covers/{slug(title + ' ' + author)}.webp"
        if not out.exists():
            subprocess.run(["magick", str(get(w["cover"], slug(title + author) + ".jpg")), "-resize", "800x", "-strip", "-quality", "82", str(out)], check=True)
        if title in ns["Q"]:
            page = get(c.SE + w["se"] + "/text/single-page", slug(title + author) + ".html").read_text("utf8", "replace")
            text = loose(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(sup|a)[^>]*epub:type=\"noteref\".*?</\1>", "", page))))
            for q in ns["Q"][title]:
                quotes.setdefault(title, []).append(q) if loose(q) in text else lost.append((title, q[:70]))
    (HERE / "quotes.json").write_text(json.dumps(quotes, indent=1, ensure_ascii=False))
    print(sum(map(len, quotes.values())), "quotations kept; not in the text:", *lost, sep="\n  ")


main()
