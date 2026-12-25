#!/usr/bin/env python3
"""Inbox → Readwise Reader. Sends only when LIBRARIAN_UPLOAD=1 (its own switch; LIBRARIAN_LIVE, which governs edits made
in the app, does not turn it on). Otherwise every call writes what it would have sent to data/outbox.jsonl and touches
nothing. With the switch on, the fetch queue sends each book as it lands in the inbox, then tags it. Stdlib only.

  python3 app/upload.py plan                 what would be sent for each file in the inbox (reads nothing but local files)
  python3 app/upload.py send <wanted-id>     one book (dry run unless both switches are on)
  python3 app/upload.py send --all           every inbox row not sent yet

What the Reader API offers (https://readwise.io/reader_api, read 2026-12-23): one way to add a document,
POST /api/v3/save/ with JSON. There is no file upload. So an epub can go in two ways, and neither is confirmed for books:
  url   {url: <public address of the epub>, category: "epub", ...}   Reader fetches the address itself. Works only for a file
        with a public address (Standard Ebooks, Project Gutenberg). The docs do not say that an epub address is parsed as a book.
  html  {url: <made-up, stable>, html: <the book's text, chapters joined>, ...}   Always possible. Arrives as one long web
        document: no pictures, and whether it keeps category "epub" is not stated. The docs give no size limit.
Mode: LIBRARIAN_UPLOAD_MODE = auto (url if the row has one, else html) | url | html.
docs/backend.md has the open questions and the one-book test to run before switching on.
"""
import hashlib, json, os, pathlib, re, subprocess, sys, time, urllib.error, urllib.request, zipfile
from xml.etree import ElementTree as ET

APP = pathlib.Path(__file__).resolve().parent
ROOT = APP.parent
sys.path.insert(0, str(APP))
import paths, wanted  # noqa: E402

REAL = "https://readwise.io"
DC = "{http://purl.org/dc/elements/1.1/}"


def api():
    return os.environ.get("LIBRARIAN_READWISE_API", REAL).rstrip("/")


def outbox():
    return pathlib.Path(os.environ.get("LIBRARIAN_OUTBOX") or paths.DATA / "outbox.jsonl")


def live():
    """The upload switch, read at the moment of sending. LIBRARIAN_LIVE (tags, moves made in the app) is separate."""
    return os.environ.get("LIBRARIAN_UPLOAD") == "1"


def token():
    """The Readwise token, read only on the live path. A server that is not readwise.io never sees the real one."""
    override = os.environ.get("LIBRARIAN_TOKEN_FILE")
    if api() != REAL and not override:
        return "mock-token"
    return pathlib.Path(override or pathlib.Path.home() / ".config/readwise/token").read_text().strip()


def log(entry):
    f = outbox()
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a") as o:
        o.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **entry}, ensure_ascii=False) + "\n")


def read_epub(path):
    """An epub → {title, author, language, html}: its own metadata, and the chapters in reading order joined into one document."""
    with zipfile.ZipFile(path) as z:
        opf_path = ET.fromstring(z.read("META-INF/container.xml")).find(".//{*}rootfile").get("full-path")
        opf = ET.fromstring(z.read(opf_path))
        text = lambda tag: (opf.findtext(f".//{DC}{tag}") or "").strip()
        base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
        files = {i.get("id"): i.get("href") for i in opf.findall(".//{*}item")}
        parts = []
        for ref in opf.findall(".//{*}itemref"):
            href = files.get(ref.get("idref"))
            if not href:
                continue
            try:
                page = z.read(base + urllib.request.unquote(href.split("#")[0])).decode("utf-8", "replace")
            except KeyError:
                continue
            body = re.search(r"<body[^>]*>(.*)</body>", page, re.S | re.I)
            parts.append(re.sub(r"<(script|style)\b.*?</\1>|<img\b[^>]*>|<image\b[^>]*>", "", body.group(1) if body else "", flags=re.S | re.I))
    return dict(title=text("title"), author=text("creator"), language=text("language"), html="<div>" + "\n".join(parts) + "</div>")


def payload(path, row=None, mode=None):
    """The JSON body for POST /api/v3/save/ for one inbox file. row = its wanted-list row (title, author, year, cover, source_url)."""
    row = row or {}
    path = pathlib.Path(path)
    mode = mode or os.environ.get("LIBRARIAN_UPLOAD_MODE", "auto")
    book = read_epub(path) if path.suffix.lower() == ".epub" else {}
    year = str(row.get("year") or "")
    body = {"title": row.get("title") or book.get("title") or path.stem, "author": row.get("author") or book.get("author") or "",
            "category": "epub", "location": os.environ.get("LIBRARIAN_UPLOAD_LOCATION", "later"), "saved_using": "librarian"}
    if row.get("cover"):
        body["image_url"] = row["cover"]
    if re.fullmatch(r"\d{4}", year):
        body["published_date"] = f"{year}-01-01T00:00:00+00:00"
    if book.get("language"):
        body["language"] = book["language"]
    if mode != "html" and row.get("source_url"):
        return {**body, "url": row["source_url"]}
    if mode == "url" or not book:
        raise ValueError("no public address for this file, and it is not an epub that can be sent as text")
    return {**body, "url": "https://librarian.invalid/book/" + hashlib.sha1(path.read_bytes()).hexdigest()[:16], "html": book["html"], "should_clean_html": False}


def brief(body):
    """A payload small enough to log: the book's text is replaced by its size."""
    return {k: (f"<{len(v):,} characters>" if k == "html" else v) for k, v in body.items()}


def send(path, row=None, mode=None):
    """Send one file to Reader, or (the default) only record what would be sent. → {sent, mode, ...}."""
    row = row or {}
    try:
        body = payload(path, row, mode)
    except Exception as e:
        log({"op": "upload", "title": row.get("title") or pathlib.Path(path).name, "sent": False, "why": f"cannot build the request: {e}"})
        return {"sent": False, "mode": "live" if live() else "dry-run", "error": str(e)}
    entry = {"op": "upload", "title": body["title"], "file": str(path), "via": "html" if "html" in body else "url", "value": brief(body)}
    if not live():
        log({**entry, "sent": False, "why": "dry run"})
        return {"sent": False, "mode": "dry-run", "would_send": brief(body)}
    req = urllib.request.Request(api() + "/api/v3/save/", method="POST", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Token {token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            status, answer = r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        log({**entry, "sent": False, "why": f"Reader answered {e.code}: {e.read()[:200].decode('utf-8', 'replace')}"})
        return {"sent": False, "mode": "live", "error": f"Reader answered {e.code}"}
    booked = False
    if "html" in body and answer.get("id"):   # found 2026-12-23: text sent with category "epub" arrives as an article; setting it afterwards holds
        try:
            fix = urllib.request.Request(f"{api()}/api/v3/update/{answer['id']}/", method="PATCH", data=json.dumps({"category": "epub"}).encode(),
                                         headers={"Authorization": f"Token {token()}", "Content-Type": "application/json"})
            with urllib.request.urlopen(fix, timeout=60) as r:
                booked = r.status < 300
        except urllib.error.HTTPError:
            pass
    entry["set_as_book"] = booked
    log({**entry, "sent": True, "status": status, "reader_id": answer.get("id"), "reader_url": answer.get("url")})
    if row.get("id"):
        wanted.patch(row["id"], status="sent", reader_id=answer.get("id", ""), reader_url=answer.get("url", ""), note="in Reader" + (" (was already there)" if status == 200 else ""))
    tags = autotag(answer["id"]) if answer.get("id") else None
    if tags is not None:
        log({"op": "autotag", "id": answer["id"], "title": body["title"], "value": tags, "sent": True})
        if row.get("id"):
            wanted.patch(row["id"], tags=tags)
    return {"sent": True, "mode": "live", "status": status, "id": answer.get("id"), "url": answer.get("url"), "tags": tags}


def public_url(row):
    """Where the file came from, for rows fetched before that was recorded: the catalogue knows the Gutenberg number.
    Standard Ebooks has no direct file address (its download link is a web page), so those books go as text."""
    if row.get("source_url"):
        return row["source_url"]
    try:
        import catalogue
        w = catalogue.connect().execute("select pg from works where key = ?", (wanted.key(row["title"], row.get("author")),)).fetchone()
    except Exception:
        return ""
    if w and w["pg"] and "Gutenberg" in (row.get("note") or ""):
        return f"https://www.gutenberg.org/ebooks/{w['pg']}.epub3.images"
    return ""


def autotag(doc_id):
    """Tag a document that has just arrived, with the existing tagger (tools/autotag.py: Goodreads genres → the approved
    vocabulary in tools/tags.toml, Claude when that is thin; only adds). Live only, and only against the real Reader."""
    if not live() or api() != REAL or os.environ.get("LIBRARIAN_AUTOTAG") == "0":
        return None
    for wait in (0, 45, 120):   # Goodreads sometimes answers with nothing when asked twice in quick succession
        time.sleep(wait)
        try:
            out = subprocess.run([sys.executable, str(ROOT / "tools/autotag.py"), "--doc", doc_id, "--apply"], capture_output=True, text=True, timeout=300)
        except Exception:
            continue
        added = re.search(r"\+\[(.*)\]\s*$", out.stdout.strip())
        if out.returncode == 0 and added:
            return re.findall(r"'([^']+)'", added.group(1))
    return None   # not tagged: the homeserver watcher tags new documents too, or run tools/autotag.py --doc <id> --apply


def pending():
    """Inbox rows whose file exists and has not been sent."""
    rows = [r for r in wanted.visible(wanted.load()) if r["status"] == "inbox" and r.get("path") and pathlib.Path(r["path"]).exists() and not r.get("reader_id")]
    return [{**r, "source_url": public_url(r)} for r in rows]


def plan():
    out = []
    for r in pending():
        try:
            out.append({"id": r["id"], "title": r["title"], "file": r["path"], "would_send": brief(payload(r["path"], r))})
        except Exception as e:
            out.append({"id": r["id"], "title": r["title"], "file": r["path"], "error": str(e)})
    return {"mode": "live" if live() else "dry-run", "books": out}


def send_rows(ids=None):
    """POST /api/upload: {ids:[...]} or everything pending. One at a time; the API allows 50 a minute."""
    out = []
    for r in pending():
        if ids is None or r["id"] in ids:
            out.append({**send(r["path"], r), "row": r["id"], "title": r["title"]})
            if live():
                time.sleep(1.5)
    return {"mode": "live" if live() else "dry-run", "books": out}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["plan"]:
        print(json.dumps(plan(), indent=1, ensure_ascii=False))
    elif a[:1] == ["send"] and len(a) > 1:
        print(json.dumps(send_rows(None if a[1] == "--all" else a[1:]), indent=1, ensure_ascii=False))
    else:
        print(__doc__)
