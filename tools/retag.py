#!/usr/bin/env python3
"""Apply a retag plan (data/plans/*.json: [{id, add, remove, ...}]) to Reader. Dry-run unless --apply.

usage: retag.py PLAN [--apply]
Adds/removes are applied to the tags in data/library.json, which must be fresh
(<15 min): run fetch_library.py first. Per-doc GET would hit the 20/min list limit.
"""
import json, pathlib, sys, time, urllib.error, urllib.request

API = "https://readwise.io/api/v3"
ROOT = pathlib.Path(__file__).resolve().parent.parent
LIB = ROOT / "data/library.json"
TOKEN_PATH = pathlib.Path.home() / ".config/readwise/token"
MAX_AGE = 15 * 60


def patch_tags(token, doc_id, tags):
    req = urllib.request.Request(
        f"{API}/update/{doc_id}/", method="PATCH", data=json.dumps({"tags": tags}).encode(),
        headers={"Authorization": f"Token {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status
    except urllib.error.HTTPError as e:
        if e.code == 429:
            time.sleep(int(e.headers.get("Retry-After", 60)) + 1)
            return patch_tags(token, doc_id, tags)
        raise


def retagged(tags, add, remove):
    return sorted((set(tags) - set(remove)) | set(add))


def main(plan_path, apply=False):
    plan = json.loads(pathlib.Path(plan_path).read_text())
    if apply and time.time() - LIB.stat().st_mtime > MAX_AGE:
        sys.exit("data/library.json is stale: run tools/fetch_library.py first")
    live = {d["id"]: sorted(d.get("tags") or {}) for d in json.loads(LIB.read_text())}
    token = TOKEN_PATH.read_text().strip()
    done = 0
    for p in plan:
        if p["id"] not in live:
            print(f"SKIP gone: {p['title'][:60]}")
            continue
        before = live[p["id"]]
        after = retagged(before, p["add"], p["remove"])
        if after == before:
            continue
        print(f"{p['title'][:50]:50} +{p['add']} -{p['remove']}", flush=True)
        if apply:
            patch_tags(token, p["id"], after)
            time.sleep(1.3)  # update endpoint: 50/min
        done += 1
    print(f"{done}/{len(plan)} docs {'patched' if apply else 'would change (dry run)'}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--apply"]
    main(*args, apply="--apply" in sys.argv)
