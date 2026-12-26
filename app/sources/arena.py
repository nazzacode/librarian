"""Are.na: public channels by name (https://dev.are.na, version 2, read as a guest). Their channels are other people's lists."""
from .common import ask, piece

NAME, KIND = "Are.na", "link"


def search(q, n=6):
    return parse(ask("https://api.are.na/v2/search/channels", q=q, per=n))


def parse(got):
    out = []
    for c in got.get("channels") or []:
        who = (c.get("user") or {})
        if c.get("title") and c.get("slug") and (c.get("length") or 0) > 4 and c.get("status") != "private":
            out.append(piece(KIND, c["title"], f"https://www.are.na/{who.get('slug') or 'channel'}/{c['slug']}", who.get("full_name") or who.get("username") or "", NAME, date=c.get("updated_at", ""), note=f"a channel of {c['length']}"))
    return out
