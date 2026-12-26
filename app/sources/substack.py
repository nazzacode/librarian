"""The public archive of the Substacks you follow. A feed holds the last twenty posts; the archive, which any reader sees at /archive, holds
all of them and can be searched. No login, nothing behind a paywall: a post for subscribers shows as its title and says so."""
from concurrent.futures import ThreadPoolExecutor
from .common import Quiet, ask, piece

NAME, KIND = "Substack", "essay"


def search(q, n=8, homes=()):
    """homes = [(address, name)] of the ones followed (app/follow.py)."""
    def one(home):
        try:
            return parse(ask(home[0].rstrip("/") + "/api/v1/archive", sort="new", search=q, limit=4), home[1])
        except Quiet as e:
            return e
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(one, homes[:12]))
    if got and all(isinstance(g, Quiet) for g in got):
        raise got[0]
    rows = [g for g in got if not isinstance(g, Quiet)]
    return [r[i] for i in range(4) for r in rows if i < len(r)][:n]   # one from each before a second from any


def parse(got, name=""):
    posts = got if isinstance(got, list) else got.get("posts", [])
    return [piece(KIND, p["title"], p["canonical_url"], ", ".join(b["name"] for b in (p.get("publishedBylines") or [])[:2] if b.get("name") and b["name"].lower() not in name.lower()), name or NAME, p.get("cover_image") or "", p.get("post_date") or "",
                  p.get("description") or p.get("subtitle") or p.get("truncated_body_text") or "", words=p.get("wordcount"), note="for subscribers" if p.get("audience") == "only_paid" else None)
            for p in posts if p.get("title") and p.get("canonical_url")]
