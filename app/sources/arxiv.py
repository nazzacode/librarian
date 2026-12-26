"""arXiv (https://info.arxiv.org/help/api): no key. They ask for one question every three seconds, so questions wait their turn."""
import re, threading, time, urllib.parse
from .common import fetch, piece, short, words
from .feed import day, local, tree

NAME, KIND = "arXiv", "paper"
turn, last = threading.Lock(), [0.0]


def search(q, n=6):
    terms = [t for t in re.findall(r"\w+", q) if len(t) > 1][:8]
    if not terms:
        return []
    with turn:
        time.sleep(max(0, last[0] + 3 - time.monotonic()))
        last[0] = time.monotonic()
    return parse(fetch("https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": " AND ".join(f"all:{t}" for t in terms), "max_results": n, "sortBy": "relevance"}))[0])


def parse(data):
    out = []
    for e in tree(data).iter():
        if local(e) != "entry":
            continue
        text = lambda n: words(next((c.text for c in e if local(c) == n), "") or "")
        who = [words("".join(a.itertext())) for a in e if local(a) == "author"]
        if "/abs/" in text("id"):
            out.append(piece(KIND, text("title"), re.sub(r"v\d+$", "", text("id")).replace("http:", "https:"), ", ".join(who[:2]) + (" and others" if len(who) > 2 else ""), NAME, date=day(text("published")), sum=short(text("summary"))))
    return out
