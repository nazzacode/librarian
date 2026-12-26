"""Lists: anything, in an order, with a line on why. One file here, data/lists.json; nothing on a list is written to Readwise.

  {id, name, note, rev, made, changed, items: [{key, kind, title, by, source, url, img, date, note, added, doc?, pick?}]}
doc = it is on your shelves; pick = the edition Get would fetch. An item is a copy, so it outlives the feed it came from.
Every change goes through handle(): on disk whole or not at all. A change made to an older state of a list (another device was quicker) is
refused, and the newer list comes back; adding never clashes."""
import base64, html, json, os, pathlib, re, secrets, threading, time

import images, paths, sync
from sources.common import web

FILE = pathlib.Path(os.environ.get("LIBRARIAN_LISTS") or paths.DATA / "lists.json")
FIELDS = ("key", "kind", "title", "by", "source", "url", "img", "date", "note", "doc", "pick", "file", "licence", "shape")
lock = threading.RLock()


def load():
    if not FILE.exists() and paths.DEMO:
        return json.loads((paths.ROOT / "demo/lists.json").read_text())
    return json.loads(FILE.read_text()) if FILE.exists() else []


def save(ls):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    sync.replace(FILE, json.dumps(ls, indent=1, ensure_ascii=False))
    return ls


def item(p):
    """What is kept of a piece, and nothing else a page may have sent along."""
    it = {k: p[k] for k in FIELDS if p.get(k) not in (None, "")}
    if not it.get("key") or not it.get("title"):
        raise ValueError("a thing on a list needs a title")
    it["title"], it["note"] = str(it["title"])[:300], str(p.get("note") or "")[:2000]
    if it.get("url"):
        it["url"] = web(it["url"])
    if it.get("img") and not re.match(r"/api/(cover|img|pic)\?|https?://|demo:", it["img"]):
        it["img"] = ""
    return {**it, "added": p.get("added") or time.strftime("%Y-%m-%d")}


def handle(b):
    """{make: name, add?: [pieces]} · {list, add: [pieces], at?} · {list, rev, remove: [keys] | order: [keys] | key, note | name | note}
    · {drop: id} · {back: a whole list} puts one back as it was. → {lists, list?: the one changed, stale?: true}"""
    with lock:
        ls = load()
        one = next((l for l in ls if l["id"] == b.get("list")), None)
        if b.get("make") is not None:
            one = {"id": secrets.token_hex(4), "name": str(b["make"]).strip()[:120] or "A new list", "note": "", "rev": 0, "made": time.strftime("%Y-%m-%d"), "items": []}
            ls.insert(0, one)
        elif b.get("back"):
            was = b["back"]
            one = {"id": re.sub(r"\W", "", str(was["id"]))[:16], "name": str(was["name"])[:120], "note": str(was.get("note") or "")[:4000], "rev": int(was.get("rev") or 0) + 100, "made": str(was.get("made") or ""), "items": [item(i) for i in was["items"]]}
            ls = [one, *(l for l in ls if l["id"] != one["id"])]
        elif b.get("drop"):
            return {"lists": save([l for l in ls if l["id"] != b["drop"]])}
        elif not one:
            raise ValueError("that list is gone")
        elif not b.get("add") and b.get("rev") is not None and b["rev"] != one["rev"]:
            return {"lists": ls, "list": one["id"], "stale": True}
        if b.get("add"):
            have = {i["key"] for i in one["items"]}
            new = [it for p in b["add"] if (it := item(p))["key"] not in have and not have.add(it["key"])]
            at = b["at"] if isinstance(b.get("at"), int) else len(one["items"])
            one["items"][at:at] = new
        if b.get("remove"):
            one["items"] = [i for i in one["items"] if i["key"] not in b["remove"]]
        if b.get("order"):
            by = {i["key"]: i for i in one["items"]}
            one["items"] = [by.pop(k) for k in b["order"] if k in by] + list(by.values())
        if b.get("key"):
            for i in one["items"]:
                if i["key"] == b["key"]:
                    i["note"] = str(b.get("note") or "").strip()[:2000]
        elif isinstance(b.get("note"), str):
            one["note"] = b["note"].strip()[:4000]
        if b.get("name"):
            one["name"] = str(b["name"]).strip()[:120] or one["name"]
        one["rev"] += 1
        one["changed"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        ls.sort(key=lambda l: l is not one)   # the one last touched comes first
        return {"lists": save(ls), "list": one["id"]}


# ---------- taking a list elsewhere ----------

KIND = {"book": "book", "essay": "essay", "picture": "picture", "paper": "paper", "link": "link"}
year = lambda i: (re.search(r"-?\b\d{3,4}\b", str(i.get("date") or "")) or [""])[0]
line = lambda i: ", ".join(x for x in (i.get("by"), year(i), i.get("source") if i.get("source") != i.get("by") else "") if x)
address = lambda i: "" if (i.get("url") or "").startswith("https://read.readwise.io") else i.get("url") or ""   # yours alone: no use to anyone else


def markdown(l):
    esc = lambda s: re.sub(r"([\[\]*_`<>])", r"\\\1", s)
    out = [f"# {l['name']}", ""] + ([l["note"], ""] if l.get("note") else [])
    for n, i in enumerate(l["items"], 1):
        out.append(f"{n}. " + (f"[{esc(i['title'])}](<{address(i)}>)" if address(i) else f"**{esc(i['title'])}**") + (f", {esc(line(i))}" if line(i) else ""))
        out += [f"   {x}" for x in (i.get("note") or "").splitlines() if x.strip()]
    return "\n".join(out) + "\n"


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%(name)s</title>
<style>
:root{--bg:#fcfaf5;--fg:#1d1a16;--soft:#6b645a;--line:#e6e0d4}@media(prefers-color-scheme:dark){:root{--bg:#1b1916;--fg:#efebe3;--soft:#a59d90;--line:#37322b}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 "Hanken Grotesk",system-ui,sans-serif}main{max-width:680px;margin:0 auto;padding:72px 24px 96px}
h1,h2,.n{font-family:Newsreader,Georgia,serif;font-weight:400}h1{font-size:44px;line-height:1.1;letter-spacing:-.02em;margin:0 0 12px}.about{color:var(--soft);margin:0 0 48px;white-space:pre-line}
ol{list-style:none;margin:0;padding:0}li{display:grid;grid-template-columns:72px 1fr;gap:0 24px;padding:24px 0;border-top:1px solid var(--line)}li img{width:72px;border-radius:3px;display:block}.n{font-size:28px;line-height:1;color:var(--soft)}
h2{font-size:23px;line-height:1.25;margin:0}a{color:inherit;text-decoration-color:var(--line);text-underline-offset:4px}a:hover{text-decoration-color:currentColor}li p{margin:4px 0 0;color:var(--soft);font-size:14px}li .why{color:var(--fg);font:italic 18px/1.45 Newsreader,Georgia,serif;margin-top:10px;white-space:pre-line}
</style><main><h1>%(name)s</h1><p class="about">%(note)s</p><ol>
%(items)s
</ol></main></html>
"""


def page(l, picture):
    """One file with everything in it, pictures too. picture(item) → path of a small copy, or None"""
    esc, rows = html.escape, []
    for n, i in enumerate(l["items"], 1):
        path = picture(i)
        side = f'<img alt="" src="data:image/webp;base64,{base64.b64encode(path.read_bytes()).decode()}">' if path else f'<span class="n">{n}</span>'
        title = f'<a href="{esc(address(i))}" rel="noopener">{esc(i["title"])}</a>' if address(i) else esc(i["title"])
        rows.append(f'<li>{side}<div><h2>{title}</h2><p>{esc(line(i) or KIND.get(i["kind"], ""))}{". " + esc(i["licence"]) if i.get("licence") else ""}</p>' + (f'<p class="why">{esc(i["note"])}</p>' if i.get("note") else "") + "</div></li>")
    return PAGE % {"name": esc(l["name"]), "note": esc(l.get("note") or ""), "items": "\n".join(rows)}


def filename(l, ext):
    return (re.sub(r"[^\w\- ]", "", l["name"]).strip()[:80] or "list") + "." + ext
