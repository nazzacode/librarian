"""Hacker News, through Algolia's public search (https://hn.algolia.com/api): no key, 10,000 questions an hour."""
from .common import ask, piece

NAME, KIND = "Hacker News", "link"
TALK = "https://news.ycombinator.com/item?id="


def search(q, n=8):
    return parse(ask("https://hn.algolia.com/api/v1/search", query=q, tags="story", hitsPerPage=n, numericFilters="points>9"))


def parse(got):
    return [piece(KIND, h["title"], h.get("url") or TALK + h["objectID"], source=NAME, date=h.get("created_at", ""), note=f"{h.get('points') or 0} points", talk=TALK + h["objectID"], said=h.get("num_comments") or 0)
            for h in got.get("hits", []) if h.get("title")]
