#!/usr/bin/env python3
"""Once, to gather what the sample library follows and looks at: essays from Wikisource (all out of copyright, by writers dead before 1942) and
pictures the Art Institute of Chicago has given to the public domain (CC0).
  python3 demo/collect_more.py [cache folder]     → demo/follow.json, demo/pictures.json, demo/pictures/*.webp. Needs ImageMagick and the network."""
import html, json, pathlib, re, subprocess, sys, time, urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "app"))
from sources import artic  # noqa: E402
from sources.common import Quiet, ask, fetch, piece, short, words  # noqa: E402

CACHE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "data/collect"
SITE = "https://en.wikisource.org/wiki/"
FOLLOWED = [
    ("The Common Reader", 1925, "Virginia Woolf", "The Common Reader", ["George Eliot", "On Not Knowing Greek", "Jane Austen", "Modern Fiction", "The Russian Point of View", "Joseph Conrad", "Montaigne", "The Patron and the Crocus", '"Jane Eyre" and "Wuthering Heights"', "How It Strikes a Contemporary", "Defoe", "The Common Reader", "The Modern Essay"]),
    ("Tremendous Trifles", 1909, "G. K. Chesterton", "Tremendous Trifles", ["A Piece of Chalk", "On Lying in Bed", "What I Found In My Pocket", "The Secret of a Train", "The Twelve Men", "The Wind and the Trees", "The Perfect Game", "The Dragon's Grandmother"]),
    ("Virginibus Puerisque", 1881, "Robert Louis Stevenson", "Virginibus Puerisque and Other Papers", ["An Apology for Idlers", "Walking Tours", "El Dorado", "Æs Triplex", "A Plea for Gas Lamps", "Child's Play", "Crabbed Age and Youth"]),
    ("All Things Considered", 1908, "G. K. Chesterton", "All Things Considered", ["On Running after One's Hat", "The Fallacy of Success", "Fairy Tales", "An Essay on Two Cities", "Science and Religion", "The Worship of the Wealthy"]),
    ("Table-Talk", 1821, "William Hazlitt", "Table-Talk", ["Volume 1/Essay 1", "Volume 1/Essay 3", "Volume 1/Essay 4", "Volume 1/Essay 8", "Volume 1/Essay 10"]),
]
NAMED = {"Volume 1/Essay 1": "On the Pleasure of Painting", "Volume 1/Essay 3": "On the Past and Future", "Volume 1/Essay 4": "On Genius and Common Sense", "Volume 1/Essay 8": "On the Ignorance of the Learned", "Volume 1/Essay 10": "On Living to One’s-Self"}
PICTURES = json.loads((HERE / "pictures.ids.json").read_text())   # the museum's own numbers, chosen by eye


# what is on each list: a book of the sample library, an essay or a picture from above, or a piece written out. (what, why)
PAPER = {"kind": "paper", "title": "Power-law distributions in empirical data", "by": "Aaron Clauset, Cosma Rohilla Shalizi, M. E. J. Newman", "source": "arXiv", "url": "https://arxiv.org/abs/0706.1062", "date": "2007-06-07"}   # arXiv gives its records away (CC0)
LISTS = [
    ("On foot", "For the week in the hills. Short things first.", [("Walking Tours", "Go alone, he says, and I agree with him."), ("Walden", ""), (146701, ""), ("A Piece of Chalk", "He runs out of white and finds he is sitting on it."), ("On Running after One’s Hat", ""), ("Leaves of Grass", "Song of the Open Road, out loud.")]),
    ("The sea", "", [("Moby Dick", "The chapter on whiteness again."), (24645, "Count the boats: there are three."), ("Joseph Conrad", "Woolf, written the month he died."), ("Nostromo", ""), (83773, ""), (PAPER, "One of its tests is how often each word comes in Moby Dick."), (56905, "")]),
    ("What reading is for", "Notes towards a talk.", [("The Common Reader", "Two pages. Start here."), (14591, ""), ("An Apology for Idlers", ""), ("On the Ignorance of the Learned", "The case against."), ("Middlemarch", "Casaubon."), ("George Eliot", ""), ("Don Quixote", "")]),
]


def kept(name, get):
    f = CACHE / name
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        for wait in (90, 180, 300, 600, None):   # "asks us to wait": then we do
            try:
                f.write_bytes(get())
                break
            except Quiet:
                if wait is None:
                    raise
                time.sleep(wait)
        time.sleep(6)
    return f.read_bytes()


def essay(book, page):
    name = f"{book}/{page}"
    got = json.loads(kept(re.sub(r"\W+", "-", name) + ".json", lambda: fetch("https://en.wikisource.org/w/api.php?" + urllib.parse.urlencode({"action": "parse", "page": name, "prop": "text", "format": "json", "formatversion": 2, "disablelimitreport": 1}), timeout=30)[0]))
    page_ = got["parse"]["text"]
    page_ = re.sub(r"<(style|table)\b.*?</\1>|<span[^>]*pagenum.*?</span></span>|<sup\b.*?</sup>|<ol class=\"references\".*?</ol>", " ", page_, flags=re.S)
    paras = [re.sub(r"\s+", " ", words(p)) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", page_, re.S)]
    paras = [p for p in paras if len(p) > 80 and "nigger" not in p.lower()]   # one title of Conrad's: not in a sample
    if paras:   # the drop capital, the small capitals and the running head of the first line are the printer's, not the writer's
        first = re.sub(r"^Chapter [IVXL]+: " + re.escape(page).replace("'", "['’]") + " ", "", paras[0], flags=re.I)
        first = re.sub(r"^(?!I |A )([A-Z]) ([a-z])", r"\1\2", first)
        paras[0] = re.sub(r"^([A-Z])([A-Z]+)\b", lambda m: m[1] + m[2].lower(), first).replace("itis", "it is").replace("others beng", "others being")
    return SITE + urllib.parse.quote(name.replace(" ", "_")), paras


def main():
    out, n = [], 0
    for book, year, by, root, pages in FOLLOWED:
        pieces = []
        for k, page in enumerate(pages):
            url, paras = essay(root, page)
            title = page.replace('"', "“", 1).replace('"', "”", 1).replace('"', "“", 1).replace('"', "”", 1)
            title = NAMED.get(page, title)
            text, size = [], 0
            for p in paras:
                if size > 9000:
                    break
                text.append(p)
                size += len(p)
            pieces.append({"title": title.replace("'", "’"), "url": url, "by": by, "year": year, "ago": 1 + k * 5 + n, "words": sum(len(p.split()) for p in paras), "sum": short(paras[0], 280), "text": "\n\n".join(text)})
        n += 1
        out.append({"name": f"{book}, {year}", "home": SITE + urllib.parse.quote(root.replace(" ", "_")), "pieces": pieces})
        print(book, [(p["title"], p["words"]) for p in pieces], flush=True)
    (HERE / "follow.json").write_text(json.dumps({"from": "Wikisource; out of copyright", "sources": out}, indent=0, ensure_ascii=False) + "\n")
    (HERE / "pictures").mkdir(exist_ok=True)
    got = json.loads(kept("pictures.json", lambda: json.dumps(ask("https://api.artic.edu/api/v1/artworks", headers=artic.HEADERS, ids=",".join(map(str, PICTURES)), fields=artic.FIELDS, limit=50)).encode()))
    pics = {int(p["url"].rsplit("/", 1)[1]): p for p in artic.parse(got)}
    for i, p in pics.items():
        f = HERE / f"pictures/artic-{i}.webp"
        if not f.exists():
            raw = kept(f"artic-{i}.jpg", lambda: fetch(p["img"], headers=artic.HEADERS, timeout=30)[0])
            subprocess.run(["magick", "jpeg:-", "-resize", "760x760>", "-strip", "-quality", "76", str(f)], input=raw, check=True)
        p["img"] = f"demo:artic-{i}"
    (HERE / "pictures.json").write_text(json.dumps([pics[i] for i in PICTURES if i in pics], indent=0, ensure_ascii=False) + "\n")
    docs = [d for d in json.loads((HERE / "library.json").read_text()) if d.get("title") and d.get("author")]
    here = {**{d["title"].replace("'", "’"): {"key": "doc:" + d["id"], "doc": d["id"], "kind": "book", "title": d["title"], "by": d["author"]} for d in docs}, **{p["title"]: piece("essay", p["title"], p["url"], by=p["by"], source=s["name"], date=str(p["year"])) for s in out for p in s["pieces"]}, **pics}
    fields = ("key", "kind", "title", "by", "source", "url", "img", "date", "doc", "licence", "shape")
    made = [{"id": re.sub(r"\W", "", name.lower()), "name": name, "note": note, "rev": 0, "made": "2026-11-02", "items": [{**{k: v for k, v in (piece(what.pop("kind"), what.pop("title"), what.pop("url"), **what) if isinstance(what, dict) else here[what]).items() if k in fields and v}, "note": why, "added": "2026-11-02"} for what, why in items]} for name, note, items in LISTS]
    (HERE / "lists.json").write_text(json.dumps(made, indent=0, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
