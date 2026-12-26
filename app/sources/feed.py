"""Any RSS or Atom feed, and finding the feed of any address. NAME and KIND belong to whoever is followed (app/follow.py)."""
import datetime as dt, email.utils, html, re, urllib.parse
import xml.etree.ElementTree as ET
from .common import Quiet, fetch, piece, web, words

GUESSES = ("feed", "rss.xml", "feed.xml", "atom.xml", "index.xml", "rss")
local = lambda e: e.tag.rsplit("}", 1)[-1].lower() if isinstance(e.tag, str) else ""


def day(s):
    """Any of the ways feeds write a date → 2026-12-26T09:00:00Z, or nothing."""
    s = (s or "").strip()
    for read in (lambda: dt.datetime.fromisoformat(s.replace("Z", "+00:00")), lambda: email.utils.parsedate_to_datetime(s)):
        try:
            d = read()
            return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (ValueError, TypeError, IndexError, OverflowError):
            pass
    return ""


def is_feed(data):
    return bool(re.match(rb"\s*(<\?xml[^>]*>\s*)?(<\?[^>]*>\s*|<!--.*?-->\s*)*<(rss|feed|rdf:RDF)\b", data[:4000].lstrip(b"\xef\xbb\xbf"), re.S | re.I))


def tree(data):
    if re.search(rb"<!(ENTITY|DOCTYPE[^>]*\[)", data[:20000]):   # nothing honest in a feed needs these
        raise Quiet("that feed could not be read")
    try:
        return ET.fromstring(data)
    except ET.ParseError:   # stray control characters and bare ampersands are the usual trouble
        mended = re.sub(r"&(?!#?\w+;)", "&amp;", re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", data.decode("utf-8", "replace")))
        mended = re.sub(r"&(?!(amp|lt|gt|quot|apos|#\w+);)(\w+);", lambda m: html.unescape(m.group(0)), re.sub(r"^\s*<\?xml[^>]*>", "", mended))
        try:
            return ET.fromstring(mended)
        except ET.ParseError:
            raise Quiet("that feed could not be read") from None


def parse(data, base="", kind="essay", source=""):
    """→ {name, home, says, substack, pieces}. Newest first is the feed's own business; the order is kept."""
    root = tree(data)
    top = next((e for e in root.iter() if local(e) == "channel"), root)
    first = lambda e, *names: next((c for n in names for c in e if local(c) == n), None)
    text = lambda e, *names: next((t for n in names for c in e if local(c) == n and (t := "".join(c.itertext()).strip())), "")

    def link(e):
        for c in e:
            if local(c) == "link" and c.get("href") and c.get("rel", "alternate") == "alternate":
                return c.get("href")
        return text(e, "link")
    name, home = words(text(top, "title")), web(link(top), base)
    out = []
    for e in root.iter():
        if local(e) not in ("item", "entry"):
            continue
        body = text(e, "encoded", "content", "description", "summary")
        who = first(e, "creator", "author")
        by = (text(who, "name") if who is not None and len(who) else words(who.text if who is not None else "")) if who is not None else ""
        url = web(link(e), base) or (web(text(e, "guid", "id")) if text(e, "guid", "id").startswith("http") else "")
        plain = words(body, keep_lines=True)
        title = words(html.unescape(text(e, "title"))) or " ".join(plain.split()[:12])
        if not url or not title:
            continue
        img = next((c.get("url") for c in e.iter() if (local(c) in ("content", "thumbnail") and c.get("url") and (c.get("medium") == "image" or local(c) == "thumbnail" or "image" in c.get("type", "")))
                    or (local(c) == "enclosure" and "image" in c.get("type", ""))), "") or (re.search(r"<img[^>]+src=[\"'](https?:[^\"']+)", body) or ["", ""])[1]
        lead = words(text(e, "description", "summary")) if text(e, "encoded", "content") else ""
        said = lead if len(lead) > 40 else re.sub(r"\s+", " ", plain)
        by = re.sub(r"^\S+@\S+ \((.*)\)$", r"\1", by)
        out.append({**piece(kind, title, url, "" if "@" in by or by.lower() == name.lower() else by, source or name, img, day(text(e, "pubdate", "published", "updated", "date")), said if said.lower() not in ("comments", title.lower()) else ""),
                    "text": plain[:40000], "words": len(plain.split()) if text(e, "encoded", "content") or len(plain) > 1500 else 0})
    return {"name": name, "home": home, "says": words(text(top, "description", "subtitle"))[:200], "substack": b"<generator>Substack</generator>" in data[:6000], "pieces": out}


def links(page, base):
    """The feeds a page says it has, comments left out."""
    out = []
    for tag in re.findall(r"<(?:link|a)\b[^>]*>", page, re.I):
        at = {k.lower(): html.unescape(v) for k, _, v in re.findall(r"([\w-]+)\s*=\s*([\"'])(.*?)\2", tag, re.S)}
        if re.search(r"application/(rss|atom)\+xml", at.get("type", ""), re.I) and web(at.get("href"), base) and not re.search(r"comments?\b", at.get("title", "") + at.get("href", ""), re.I):
            out.append(web(at["href"], base))
    return out


def find(address, got=None):
    """Any address → (feed address, its bytes), or (None, None) when the site has none. got = the page, when it has been read already."""
    data, url, _ = got or fetch(address)
    if is_feed(data):
        return url, data
    page, at = data[:600_000].decode("utf-8", "replace"), urllib.parse.urlsplit(url)
    tries = links(page, url)
    if not tries:
        root = f"{at.scheme}://{at.netloc}/"
        here = [url.rstrip("/") + "/feed/rss"] if at.hostname and at.hostname.endswith("are.na") else []   # a channel's own feed
        tries = here + [root + g for g in GUESSES]
    for t in list(dict.fromkeys(tries))[:7]:
        try:
            data, url, _ = fetch(t, timeout=6)
            if is_feed(data):
                return url, data
        except Quiet:
            pass
    return None, None
