#!/usr/bin/env python3
"""One-way Readwise → markdown sync, no Obsidian.

Replays the official Obsidian plugin's protocol (plugins/readwise-official/main.js):
  GET  /api/obsidian/init?parentPageDeleted=true   → full export, rendered with the
                                                    account's Obsidian template
  GET  /api/get_export_status?exportStatusId=N     → poll; artifactIds
  GET  /api/v2/download_artifact/<id>              → zip of JSON entries
  POST /api/obsidian/sync_ack
Every entry's `full_content` is written verbatim into a fresh dir, which then replaces
DEST wholesale. Local edits are never merged (the plugin's append mess); files are
chmod 444 so the vault copy stays read-only.

usage: obsidian_sync.py [DEST]   (default ~/Documents/readwise)
"""
import io, json, shutil, stat, sys, time, urllib.request, zipfile
from pathlib import Path

BASE = "https://readwise.io"
TOKEN = Path("~/.config/readwise/token").expanduser().read_text().strip()
HEADERS = {"Authorization": f"Token {TOKEN}", "Obsidian-Client": "claude-oneway-sync",
           "Readwise-Client-Version": "3.0.1"}
PLUGIN = Path("~/Documents/.obsidian/plugins/readwise-official/data.json").expanduser()
DEFAULT = Path("~/Documents/readwise")
SYNC_LOG = "Readwise Syncs.json"  # plugin's append-only sync notification; skipped


def req(path, method="GET"):
    r = urllib.request.Request(BASE + path, headers=HEADERS, method=method)
    with urllib.request.urlopen(r, timeout=120) as resp:
        return resp.status, resp.read()


def export_artifacts():
    status, body = req("/api/obsidian/init?parentPageDeleted=true")
    sid = json.loads(body)["latest_id"]
    seen = []
    while True:
        d = json.loads(req(f"/api/get_export_status?exportStatusId={sid}")[1])
        new = [a for a in d.get("artifactIds", []) if a not in seen]
        for a in new:
            seen.append(a)
            yield req(f"/api/v2/download_artifact/{a}")[1]
        if d["taskStatus"] == "SUCCESS":
            break
        if d["taskStatus"] not in ("PENDING", "RECEIVED", "STARTED", "RETRY"):
            sys.exit(f"export failed: {d}")
        print(f"  {d.get('booksExported')}/{d.get('totalBooks')}", file=sys.stderr)
        time.sleep(2)
    req("/api/obsidian/sync_ack", "POST")
    print(f"export {sid}: {len(seen)} artifacts", file=sys.stderr)
    return sid


def entries(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            if not name.endswith(SYNC_LOG):
                yield name, json.loads(z.read(name))


def files(entry):
    """(relpath, text) pairs for one zip entry; paths start 'Readwise/'."""
    name, d = entry
    strip = lambda p: p.split("/", 1)[1]
    if d.get("full_content"):
        yield strip(name)[: -len(".json")] + ".md", d["full_content"]
    if d.get("full_document_text") and d.get("full_document_text_path"):
        yield strip(d["full_document_text_path"]), d["full_document_text"]


def write_tree(root, pairs):
    n = 0
    for rel, text in pairs:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        p.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        n += 1
    return n


def swap(tmp, dest):
    old = dest.with_name(dest.name + ".old")
    rm_ro(old)
    if dest.exists():
        dest.rename(old)
    tmp.rename(dest)
    rm_ro(old)


def rm_ro(path):
    if path.exists():
        for p in path.rglob("*"):
            if p.is_file():
                p.chmod(0o644)
        shutil.rmtree(path)


def park_plugin(sid):
    """Stop the Obsidian plugin re-appending into DEST on next launch."""
    if not PLUGIN.exists():
        return
    s = json.loads(PLUGIN.read_text())
    s.update(lastSavedStatusID=max(sid, s.get("lastSavedStatusID", 0)),
             triggerOnLoad=False, frequency="0", refreshBooks=False,
             booksToRefresh=[], failedBooks=[])
    PLUGIN.write_text(json.dumps(s, indent=2))


def main(dest):
    dest = Path(dest).expanduser()
    tmp = dest.with_name(dest.name + ".new")
    rm_ro(tmp)
    tmp.mkdir()
    gen = export_artifacts()
    n = 0
    try:
        while True:
            blob = next(gen)
            n += write_tree(tmp, (f for e in entries(blob) for f in files(e)))
    except StopIteration as e:
        sid = e.value
    if n == 0:
        sys.exit("empty export; DEST untouched")
    swap(tmp, dest)
    if dest == DEFAULT.expanduser():
        park_plugin(sid)
    print(f"{n} files → {dest}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)
