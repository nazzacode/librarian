"""Getting things in: whatever was pasted or dropped → what it is, and where it could go. Nothing is changed here; the page shows the
answer and asks. (Then: /api/follow, /api/lists, /api/wanted, /api/import.)

Each thing: {is, title, by, says, to: [places it could go, the likeliest first], …}
  to   follow · list · wanted · inbox (a file) · none (it is on your shelves already)"""
import base64, csv, html, io, json, pathlib, re, urllib.parse
from concurrent.futures import ThreadPoolExecutor

import catalogue, follow, providers, wanted
from sources import arxiv, feed
from sources.common import Quiet, fetch, piece, web, words

LINK = re.compile(r"https?://[^\s<>\"']+|(?:www\.)[^\s<>\"']+\.[^\s<>\"']+")
SITE = re.compile(r"^(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?$", re.I)
BOOKS = re.compile(r"(^|\.)(openlibrary\.org|goodreads\.com|gutenberg\.org|standardebooks\.org|bookshop\.org|literal\.club|thestorygraph\.com)$")
PICTURES = re.compile(r"(^|\.)(artic\.edu|metmuseum\.org|rijksmuseum\.nl|commons\.wikimedia\.org|nationalgallery\.org\.uk|tate\.org\.uk|artsandculture\.google\.com)$")
MOST = 200


def trim(url):
    """A sentence's full stop is not part of the address."""
    url = url.rstrip(".,;:!?”’\"'")
    while url.endswith(")") and url.count(")") > url.count("("):
        url = url[:-1]
    return url if "://" in url else "https://" + url


def book(title, author="", **more):
    """A title, checked against what the catalogue here knows; it asks nobody."""
    title, author = title.strip(), author.strip()
    hits = catalogue.search(f"{title} {author}", remote=False, limit=5)["results"]
    hit = next((b for b in hits if providers.same_book(title, author, b["title"], b["author"])), None)
    if hit:
        own = hit["mark"] == "owned"
        return {"is": "book", "title": hit["title"], "by": hit["author"], "year": hit["year"], "cover": hit["cover"], "pick": hit["pick"], "file": hit["file"], "doc": hit.get("doc"),
                "says": "on your shelves already" if own else "on your wanted list already" if hit["mark"] == "wanted" else "", "to": ["none", "list"] if own or hit["mark"] == "wanted" else ["wanted", "list"], **more}
    return {"is": "book", "title": title, "by": author, "says": "" if author else "a title, by the look of it", "to": ["wanted", "list"], **more}


def meta(page):
    """What a page says about itself, in the tags made for that."""
    out = {}
    for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
        at = {k.lower(): html.unescape(v) for k, _, v in re.findall(r"([\w-]+)\s*=\s*([\"'])(.*?)\2", tag, re.S)}
        name = (at.get("property") or at.get("name") or "").lower()
        if name and at.get("content"):
            out.setdefault(name, at["content"].strip())
    out["title"] = words((re.search(r"<title\b[^>]*>(.*?)</title>", page, re.S | re.I) or ["", ""])[1])
    return out


def untail(title, site, host):
    """'Defoe - A Site, its motto' → 'Defoe', when the tail names the site."""
    head, _, tail = title.rpartition(next((d for d in (" | ", " – ", " — ", " - ") if d in title), " | "))
    tail = tail.lower()
    return head if head and (site.lower() in tail or any(w in tail for w in host.split(".") if len(w) > 3)) else title


def link(url, said=""):
    """One address → what is there."""
    url = trim(url)
    host = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    was = next((p for k in ("essay", "paper", "link") if (p := follow.known(piece(k, "", url)["key"]))), None)
    if was:   # met before: nobody need be asked
        return {**thing(was["kind"], was), "says": was["source"]}
    try:
        if m := re.search(r"arxiv\.org/(?:abs|pdf|html)/([\w.\-/]+?)(?:v\d+)?(?:\.pdf)?$", url):
            got = arxiv.parse(fetch("https://export.arxiv.org/api/query?id_list=" + urllib.parse.quote(m.group(1)))[0])
            if got:
                return thing("paper", got[0])
        got = fetch(url)
        data, at, _ = got
        if feed.is_feed(data):
            f = feed.parse(data, at)
            return {"is": "feed", "title": f["name"] or host, "by": "", "address": url, "says": f"{len(f['pieces'])} pieces", "to": ["follow"]}
        page = data[:800_000].decode("utf-8", "replace")
        m = meta(page)
        title = words(said or m.get("og:title") or m.get("title") or "") or host
        if BOOKS.search(host) and urllib.parse.urlsplit(url).path.strip("/"):
            t = re.match(r"^(.+?),? by (.+?)(?: \||,? [-–|] | \(|$)", m["title"]) or re.match(r"^(.+?),? by (.+?)$", title)
            return book(*(t.groups() if t else (re.split(r" [|–-] ", title)[0], "")))
        site = words(m.get("og:site_name", "")) or host
        p = piece("picture" if PICTURES.search(host) else "essay", untail(title, site, host), at, m.get("article:author", "") if not m.get("article:author", "").startswith("http") else m.get("author", ""),
                  site, m.get("og:image", ""), m.get("article:published_time", "")[:10], words(m.get("og:description") or m.get("description") or ""))
        p["by"] = p["by"] or words(m.get("author", ""))
        home = not urllib.parse.urlsplit(at).path.strip("/") or bool(re.fullmatch(r"/@?[\w.-]+/?", urllib.parse.urlsplit(at).path) and not m.get("article:published_time") and m.get("og:type", "website") != "article")
        feeds = feed.links(page, at)
        if home and (feeds or feed.find(at, got)[0]):
            return {"is": "site", "title": p["title"], "by": "", "address": at, "says": "it has a feed", "to": ["follow", "list"], "piece": p}
        return {**thing(p["kind"], p), **({"to": ["list", "follow"], "address": at, "site": site} if feeds else {})}
    except Quiet as e:
        name = said or re.sub(r"[-_]+", " ", urllib.parse.unquote(urllib.parse.urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1])).strip() or host
        return {**thing("link", piece("link", name, url, source=host)), "says": f"the page {e}, so only its address is known"}


def thing(kind, p):
    return {"is": kind, "title": p["title"], "by": p["by"], "says": p["source"], "to": ["list"], "piece": p}


def text(s):
    """Pasted words: addresses, titles one to a line, a shared list in Markdown, or something to search for."""
    lines, out, titles = [l.strip() for l in s.replace("\r", "").split("\n") if l.strip()], [], []
    links = []
    for l in lines[:MOST]:
        md = re.search(r"\[([^\]]+)\]\(<?(https?://[^)>\s]+)>?\)", l)
        found = [(md.group(2), md.group(1))] if md else [(u, "") for u in LINK.findall(l)] or ([(l, "")] if SITE.match(l) and " " not in l else [])
        if found:
            links += found
        elif not l.startswith("#") and len(l) <= 160:
            titles.append(l)
    if titles and not links and len(lines) == 1:
        return {"things": [], "search": titles[0]}
    if links:
        with ThreadPoolExecutor(6) as pool:
            out += pool.map(lambda x: link(*x), list(dict.fromkeys(links))[:30])
        titles = [t for t in titles if re.search(r" by | [-–—] |\t|^\s*(\d+[.)]|[-*•]) ", t)]   # beside addresses, only what looks like a book
    out += [book(*wanted.parse_line(t)) for t in titles]
    return {"things": out, "left": max(0, len(lines) - MOST)}


def table(s):
    """A spreadsheet with a Title column: Goodreads, StoryGraph and Literal all export one."""
    rows = list(csv.reader(io.StringIO(s), delimiter="\t" if s.split("\n")[0].count("\t") > s.split("\n")[0].count(",") else ","))
    head = [h.strip().lower() for h in rows[0]] if rows else []
    if "title" not in head:
        return None
    t, a = head.index("title"), next((head.index(h) for h in ("author", "authors", "by") if h in head), None)
    some = [r for r in rows[1:] if len(r) > t and r[t].strip()]
    return {"things": [book(re.sub(r"\s*\([^)]*#\d+[^)]*\)$", "", r[t]), r[a] if a is not None and len(r) > a else "") for r in some[:MOST]], "left": max(0, len(some) - MOST)}


def file(name, data):
    """One dropped file."""
    end = pathlib.PurePath(name).suffix.lower()
    if data.startswith(b"PK") and end == ".epub":
        try:
            b = providers.look_inside(data)
        except Exception:
            return {"things": [], "say": f"{name} is not a book that can be opened"}
        t = book(b["title"] or pathlib.PurePath(name).stem, " and ".join(b["authors"][:2]))
        return {"things": [{**t, "title": b["title"] or t["title"], "to": ["inbox", "none"], "upload": name, "says": t["says"] or "an epub"}]}
    if data.startswith(b"%PDF"):
        return {"things": [{"is": "book", "title": pathlib.PurePath(name).stem.replace("_", " "), "by": "", "to": ["inbox", "none"], "upload": name, "says": "a pdf"}]}
    if end in (".opml", ".xml") or b"<opml" in data[:600]:
        found = [{k.lower(): html.unescape(v) for k, _, v in re.findall(r"([\w-]+)\s*=\s*([\"'])(.*?)\2", tag, re.S)} for tag in re.findall(r"<outline\b[^>]*>", data.decode("utf-8", "replace"), re.S)]
        feeds = [{"is": "feed", "title": f.get("title") or f.get("text") or f["xmlurl"], "by": "", "address": web(f["xmlurl"]), "says": "from your other reader", "to": ["follow"]} for f in found if web(f.get("xmlurl"))]
        return {"things": feeds[:MOST], "left": max(0, len(feeds) - MOST)} if feeds else {"things": [], "say": f"{name} names no feeds"}
    if end in (".txt", ".md", ".csv", ".tsv", ".markdown", ".webloc", ".url") and b"\0" not in data[:2000]:
        s = data[:2_000_000].decode("utf-8-sig", "replace")
        return (table(s) if end in (".csv", ".tsv") else None) or text(s if end not in (".webloc", ".url") else "\n".join(LINK.findall(s)[-1:]))
    return {"things": [], "say": f"{name} is not something this can use. It takes epub, pdf, a text or csv list, and OPML"}


def understand(b):
    """{text} or {name, data: base64}"""
    return file(pathlib.PurePath(b.get("name") or "").name, base64.b64decode(b["data"])) if b.get("data") else text(b.get("text") or "")
