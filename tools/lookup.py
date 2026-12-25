#!/usr/bin/env python3
"""Fuzzy book lookup: messy Reader title/author → Goodreads book → ranked genre slugs. Stdlib only.

usage: lookup.py TITLE [AUTHOR]
Search = Goodreads autocomplete JSON (no login). Genres = __NEXT_DATA__ on the book page,
ordered by reader votes. Uploaded epubs carry filename-ish titles and "Last, First" authors,
so: clean both, try several query variants, score every candidate, accept above ACCEPT.
"""
import difflib, functools, json, math, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
SEARCH = "https://www.goodreads.com/book/auto_complete?format=json&q="
BOOK = "https://www.goodreads.com/book/show/"
ACCEPT = 0.72
PAUSE = 0.6  # politeness, seconds between requests

EDITION = re.compile(
    r"\b(\d+(st|nd|rd|th) anniversary edition|(first|second|third|revised|complete|abridged|illustrated|new|kindle)"
    r" edition|abridged|unabridged|volume (one|two|three|\d+)|the sunday times bestsell\w+.*)\b", re.I)
JUNK = re.compile(r"\b(summary|study guide|sparknotes|cliffsnotes|analysis of|workbook|key takeaways|by .+ \| )\b", re.I)
HONORIFIC = re.compile(r"\b(professor|prof|sir|dr|lord)\b\.?", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def clean_title(title):
    s = (title or "").replace("þÿ", "").replace("__", " : ").replace("_", " ")
    s = re.sub(r"\.(epub|pdf|mobi)$", "", s, flags=re.I)
    s = re.sub(r"[\(\[][^\)\]]*[\)\]]?", " ", s)  # (series, #1) [edition]; also unterminated
    return " ".join(EDITION.sub(" ", s).split()).strip(" -:")


def title_variants(title):
    """Whole title, each ' - ' segment, and each one's part before the subtitle. Longest first."""
    full = clean_title(title)
    segments = [full] + [p for p in re.split(r"\s+-\s+", full) if p != full]
    mains = [re.split(r"\s*:\s+|\s+:\s*", s)[0] for s in segments]
    mains += [re.sub(r"\s+(series|trilogy|omnibus|collection)$", "", m, flags=re.I) for m in mains]
    seen = dict.fromkeys(v.strip() for v in segments + mains if len(norm(v)) >= 3)
    return sorted(seen, key=len, reverse=True)


def clean_author(author):
    """First author as 'First Last'. Handles 'Last, First', 'A; B', 'A, B', dates, honorifics."""
    s = HONORIFIC.sub(" ", (author or "").replace("þÿ", ""))
    s = re.sub(r"\d{4}\s*-\s*(\d{4})?|\d+", " ", s)
    s = re.split(r";|&|\band\b", s)[0].strip(" ,.")
    parts = [p.strip(" .") for p in s.split(",") if p.strip(" .")]
    if len(parts) >= 2 and len(parts[0].split()) == 1:  # 'Caro, Robert A' (one-word head = surname)
        return f"{parts[1]} {parts[0]}"
    return parts[0] if parts else ""


def ratio(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def title_sim(variants, cand_title):
    cand = [norm(clean_title(cand_title)), norm(re.split(r":\s", clean_title(cand_title))[0])]
    return max((ratio(norm(v), c) for v in variants for c in cand if c), default=0.0)  # non-Latin titles norm to ""


def author_sim(author, cand_author):
    a, c = norm(author), norm(cand_author)
    if not a or not c:
        return 0.0
    surname = a.split()[-1]
    squashed = a.replace(" ", ""), c.replace(" ", "")  # 'VonMises' vs 'von Mises'
    return 1.0 if surname in c.split() or squashed[0] in squashed[1] or squashed[1] in squashed[0] else ratio(a, c)


def score(variants, author, raw_title, cand):
    t = title_sim(variants, cand["title"])
    a = author_sim(author, cand["author"])
    # no author to confirm with → the title has to carry it alone
    s = t * (0.55 + 0.45 * a) if author else t - 0.15
    if t >= 0.95 and max(len(norm(v).split()) for v in variants) >= 4:
        s = max(s, 0.75)  # long exact title: trust it though the "author" is a translator, editor, pseudonym
    s += min(0.05, math.log10(cand["ratings"] + 1) / 100)  # prefer the canonical edition
    if JUNK.search(cand["title"]) and not JUNK.search(raw_title):
        s -= 0.3
    return round(s, 3)


def get(url, tries=3):
    for i in range(tries):
        try:
            time.sleep(PAUSE)
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read().decode("utf-8", "replace")
            if body.strip():
                return body
            err = RuntimeError(f"empty response ({r.status}) from {url}")  # Goodreads' way of throttling
        except (urllib.error.URLError, TimeoutError) as e:
            err = e
        if i == tries - 1:
            raise err
        time.sleep(15 * (i + 1))


@functools.lru_cache(maxsize=None)
def search(query):
    rows = json.loads(get(SEARCH + urllib.parse.quote_plus(query)) or "[]")
    return tuple(json.dumps({"id": r["bookId"], "title": r.get("bookTitleBare") or r["title"],
                             "author": (r.get("author") or {}).get("name", ""),
                             "ratings": r.get("ratingsCount") or 0}) for r in rows)


def queries(variants, author):
    surname = norm(author).split()[-1:]  # [] when no author
    for v in variants[:3]:
        if surname:
            yield f"{v} {surname[0]}"
        yield v


def candidates(title, author=""):
    """Goodreads candidates above ACCEPT, best first."""
    variants, author = title_variants(title), clean_author(author)
    found = {}
    for q in queries(variants, author):
        for cand in map(json.loads, search(q)):
            found[cand["id"]] = {**cand, "score": score(variants, author, title, cand)}
        # stop once a well-known edition matches; obscure reprints often carry no genres
        if any(c["score"] >= 0.9 and c["ratings"] >= 500 for c in found.values()):
            break
    return sorted((c for c in found.values() if c["score"] >= ACCEPT), key=lambda c: -c["score"])


def match(title, author=""):
    return next(iter(candidates(title, author)), None)


def slug(genre):
    url = genre.get("webUrl") or ""
    return url.rsplit("/genres/", 1)[1] if "/genres/" in url else norm(genre["name"]).replace(" ", "-")


def genres(book_id):
    """Ranked genre slugs for a Goodreads book id."""
    html = get(BOOK + str(book_id))
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if m:
        state = json.loads(m.group(1))["props"]["pageProps"].get("apolloState", {})
        ranked = [[slug(g["genre"]) for g in v["bookGenres"]]
                  for k, v in state.items() if k.startswith("Book:") and v.get("bookGenres")]
        if ranked:
            return max(ranked, key=len)
    return list(dict.fromkeys(re.findall(r"/genres/([a-z0-9-]+)", html)))  # old layout: page order


def lookup(title, author=""):
    """Best match that has genres (tries the top 3), else the best match with none, else None."""
    ranked = candidates(title, author)[:3]
    for book in ranked:
        book["genres"] = genres(book["id"])
        if book["genres"]:
            return book
    return ranked[0] if ranked else None


if __name__ == "__main__":
    print(json.dumps(lookup(*sys.argv[1:3]), ensure_ascii=False, indent=1))
