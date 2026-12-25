#!/usr/bin/env python3
"""The demo library: books out of copyright, with an invented reader. Nobody's real shelves are in it.
  python3 demo/make.py     books.tsv + quotes.json + others.json → library.json (the shape Reader's API gives), enrich.json, library.js
Progress, dates and what is highlighted are made up, the same every time; the quotations are real (demo/collect.py checked them)."""
import datetime as dt, json, os, pathlib, random, re, subprocess, sys, unicodedata

HERE = pathlib.Path(__file__).resolve().parent
plain = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", plain(s)).strip("-")[:48].rstrip("-")
rnd = random.Random(1815)
day = lambda back: (dt.date(2026, 12, 20) - dt.timedelta(days=back)).isoformat()


def row(id, title, author, category, tags, progress, loc, summary, **more):
    saved = rnd.randint(20, 560)
    return dict(id=id, title=title, author=author, category=category, parent_id=None, location="archive" if progress == 100 and rnd.random() < .25 else loc,
                tags={t: {"name": t} for t in tags.split()}, reading_progress=progress / 100, saved_at=day(saved) + "T09:00:00Z", updated_at=day(0) + "T09:00:00Z",
                last_opened_at=day(rnd.randint(0, saved)) + "T20:00:00Z" if progress else None, summary=summary, notes="", published_date=None, **more)


def marks(parent, quotes):
    return [dict(id=f"{parent}-h{i}", parent_id=parent, category="highlight", content=q, highlight_offset=i, tags={}) for i, q in enumerate(quotes)]


WORDS = {t: int(n) for t, n in (x.rsplit(" ", 1) for x in """Candide 36;Flatland 33;The Time Machine 32;The Communist Manifesto 14;The Art of War 12;Notes from Underground 44;The Prince 40;The Prophet 14
Narrative of the Life of Frederick Douglass 37;Walden 115;War and Peace 565;The Count of Monte Cristo 460;Don Quixote 400;Moby Dick 210;Middlemarch 318;Bleak House 355;The Wealth of Nations 380;Ulysses 265
The Brothers Karamazov 350;Anna Karenina 350;Leviathan 210;The Great Gatsby 48;Hard Times 104;Meditations 52;Leaves of Grass 125;Paradise Lost 80;Frankenstein 75;Silas Marner 72;On Liberty 48;Three Men in a Boat 67""".replace("\n", ";").split(";"))}   # thousands, roughly; the rest are guessed


def main():
    quotes, out, enrich = json.loads((HERE / "quotes.json").read_text()), [], {}
    stars = {"Middlemarch": 5, "Moby Dick": 5, "Walden": 4, "Candide": 4, "Flatland": 4, "Emma": 5, "The Prince": 3, "Dracula": 3}
    for line in (HERE / "books.tsv").read_text().splitlines():
        title, author, year, born, tags, progress, loc, summary = line.split("\t")
        id = "demo-" + slug(title + " " + author)
        tags += (f" {stars[title]}-star" if title in stars else "") + (" fave" if stars.get(title) == 5 else "")
        out.append(row(id, title, author, "epub", tags, int(progress), loc, summary, word_count=WORDS.get(title, rnd.randrange(80, 190)) * 1000,
                       image_url="demo:" + slug(title + " " + author), url="https://standardebooks.org/ebooks?query=" + title.replace(" ", "+"), site_name="Standard Ebooks"))
        out += marks(id, quotes.get(title, []))
        enrich[id] = {"year": int(year), "born": int(born)}
    for o in json.loads((HERE / "others.json").read_text()):
        id = "demo-" + slug(o["title"])
        out.append({**row(id, o["title"], o["author"], o["category"], o["tags"], o["progress"], "later", o["summary"], word_count=o["words"], image_url="demo:" + slug(o["title"]) if o.get("image") else "", url=o["url"], site_name=o["site"])})
        out += marks(id, o.get("quotes", []))
        enrich[id] = {"year": o["year"], "born": o["born"]}
    for name, what in (("library", out), ("enrich", enrich)):
        (HERE / f"{name}.json").write_text(json.dumps(what, indent=0, ensure_ascii=False))
    subprocess.run([sys.executable, str(HERE.parent / "app/build_data.py")], check=True, env={**os.environ, "LIBRARY_DATA": str(HERE)})


main()
