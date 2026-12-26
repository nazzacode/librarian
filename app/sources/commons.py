"""Wikimedia Commons (https://commons.wikimedia.org/w/api.php): no key. Paintings, photographs and prints; the licence of each is shown."""
import re, time
from .common import Quiet, ask, piece, words

NAME, KIND = "Wikimedia Commons", "picture"
FREE = re.compile(r"public domain|^cc0|^pd\b|^cc by(-sa)? \d", re.I)


def search(q, n=8):
    for wait in (.8, 1.6, None):   # its search is often busy for a moment
        got = look(q, n)
        if not got.get("error") or wait is None:
            return parse(got)[:n]
        time.sleep(wait)


def look(q, n):
    return ask("https://commons.wikimedia.org/w/api.php", action="query", format="json", generator="search", gsrnamespace=6, gsrlimit=n + 6, gsrsearch=f"{q} filetype:bitmap", prop="imageinfo",
                     iiprop="url|size|extmetadata", iiurlwidth=960, iiextmetadatafilter="LicenseShortName|Artist|DateTimeOriginal|ImageDescription")


def year(said):
    """'Taken on 2 October 2018', '1665 date QS:P571…', 'circa 1658' → the year, and whether it is a guess."""
    m = re.search(r"\b(c(?:irca|a)?\.? ?)?(1\d{3}|20\d\d)\b", said)
    return ("c. " if m.group(1) else "") + m.group(2) if m else ""


def parse(got):
    if got.get("error"):   # said with a 200
        raise Quiet("is too busy just now")
    out = []
    for p in sorted((got.get("query", {}).get("pages") or {}).values(), key=lambda p: p.get("index", 99)):
        i = (p.get("imageinfo") or [{}])[0]
        about = lambda k: words(re.sub(r"<div style=\"display: ?none;?\">.*?</div>", "", ((i.get("extmetadata") or {}).get(k) or {}).get("value", ""), flags=re.S))
        licence = about("LicenseShortName")
        if not i.get("thumburl") or not FREE.search(licence) or i.get("width", 0) < 500:
            continue
        title = re.sub(r"\s+", " ", re.sub(r"^File:|\.\w{3,4}$", "", p["title"]).replace("_", " ")).strip()
        who = re.split(r" ?[(\n]", about("Artist"))[0][:60]
        out.append(piece(KIND, title, i.get("descriptionurl"), "" if re.search(r"unknown|user:", who, re.I) else who, NAME, i["thumburl"], year(about("DateTimeOriginal")), about("ImageDescription"), licence=licence,
                         shape=round(i["width"] / i["height"], 3) if i.get("height") else None))
    return out
