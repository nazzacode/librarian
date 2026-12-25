#!/usr/bin/env python3
"""Rename/merge a tag across the Reader library. Dry-run unless --apply.

usage: rename_tag.py OLD NEW [--apply]
Reads data/library.json for candidates, re-fetches each doc live before patching.
"""
import json, pathlib, sys, time, urllib.request

API = "https://readwise.io/api/v3"
TOKEN = (pathlib.Path.home() / ".config/readwise/token").read_text().strip()
LIB = pathlib.Path(__file__).resolve().parent.parent / "data/library.json"


def call(method, path, body=None):
    req = urllib.request.Request(
        f"{API}{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Token {TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def live_tags(doc_id):
    return list(call("GET", f"/list/?id={doc_id}")["results"][0].get("tags") or {})


def renamed(tags, old, new):
    return sorted({new if t == old else t for t in tags})


def main(old, new, apply=False):
    docs = [d for d in json.loads(LIB.read_text()) if old in (d.get("tags") or {})]
    for d in docs:
        tags = live_tags(d["id"]) if apply else list(d["tags"])
        after = renamed(tags, old, new)
        print(f"{d['title'][:60]:60} {sorted(tags)} → {after}")
        if apply:
            call("PATCH", f"/update/{d['id']}/", {"tags": after})
            time.sleep(1.2)  # update endpoint: 50/min
    print(f"{len(docs)} docs {'patched' if apply else '(dry run)'}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--apply"]
    main(*args, apply="--apply" in sys.argv)
