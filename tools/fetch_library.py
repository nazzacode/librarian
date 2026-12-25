#!/usr/bin/env python3
"""Snapshot the Reader library to data/library.json via the v3 list API. Stdlib only."""
import json, pathlib, time, urllib.error, urllib.parse, urllib.request

API = "https://readwise.io/api/v3/list/"
TOKEN_PATH = pathlib.Path.home() / ".config/readwise/token"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data/library.json"


def get_page(token, cursor=None, **params):
    query = urllib.parse.urlencode({**params, **({"pageCursor": cursor} if cursor else {})})
    req = urllib.request.Request(f"{API}?{query}", headers={"Authorization": f"Token {token}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            time.sleep(int(e.headers.get("Retry-After", 60)) + 1)
            return get_page(token, cursor, **params)
        raise


def fetch_all(token, log=print, **params):
    """All rows; params are v3 list filters (updatedAfter, category, location, id)."""
    docs, cursor = [], None
    while True:
        page = get_page(token, cursor, **params)
        docs += page["results"]
        cursor = page.get("nextPageCursor")
        log(f"{len(docs)}/{page.get('count')}", flush=True)
        if not cursor:
            return docs


if __name__ == "__main__":
    docs = fetch_all(TOKEN_PATH.read_text().strip())
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(docs, ensure_ascii=False))
    print(f"wrote {len(docs)} docs to {OUT}")
