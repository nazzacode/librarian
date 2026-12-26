"""The Art Institute of Chicago (https://api.artic.edu/docs): no key. Only works they mark as public domain (CC0). They ask programs
to name themselves in a header of their own, for the pictures too: app/look.py sends it."""
import re
from .common import ask, piece

NAME, KIND = "Art Institute of Chicago", "picture"
HEADERS = {"AIC-User-Agent": "Librarian (a reader's own library tool)"}
FIELDS = "id,title,artist_title,date_display,image_id,medium_display,is_public_domain,thumbnail"


def search(q, n=8):
    return parse(ask("https://api.artic.edu/api/v1/artworks/search", headers=HEADERS, **{"q": q, "query[term][is_public_domain]": "true", "limit": n, "fields": FIELDS}))


def name(title):
    """Under the Wave off Kanagawa (Kanagawa oki nami ura), also known as The Great Wave, from the series "…" → what people call it."""
    return re.sub(r",? from the series .*$", "", re.sub(r" \([^)]*\)", "", title), flags=re.S).strip() or title


def parse(got):
    out = []
    for a in got.get("data", []):
        if a.get("image_id") and a.get("is_public_domain"):
            t = a.get("thumbnail") or {}
            out.append(piece(KIND, name(a["title"]), f"https://www.artic.edu/artworks/{a['id']}", a.get("artist_title") or "", NAME, f"https://www.artic.edu/iiif/2/{a['image_id']}/full/843,/0/default.jpg", a.get("date_display") or "",
                             a.get("medium_display") or "", licence="Public domain", shape=round(t["width"] / t["height"], 3) if t.get("width") and t.get("height") else None))
    return out
