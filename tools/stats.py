#!/usr/bin/env python3
"""Summarise data/library.json: what's in the library and how well it's organised."""
import json, pathlib
from collections import Counter

LIB = pathlib.Path(__file__).resolve().parent.parent / "data/library.json"


def top(counter, n=25):
    return ", ".join(f"{k}:{v}" for k, v in counter.most_common(n))


def main():
    all_docs = json.loads(LIB.read_text())
    docs = [d for d in all_docs if not d.get("parent_id")]  # drop highlights/notes
    tags = Counter(t for d in docs for t in (d.get("tags") or {}))
    untagged = [d for d in docs if not d.get("tags")]
    print(f"total rows {len(all_docs)}, documents {len(docs)}, highlights/notes {len(all_docs) - len(docs)}")
    print("category:", top(Counter(d["category"] for d in docs)))
    print("location:", top(Counter(d["location"] for d in docs)))
    print("progress:", top(Counter(
        "unread" if not d.get("reading_progress") else "done" if d["reading_progress"] > 0.95 else "started"
        for d in docs)))
    print(f"untagged: {len(untagged)}/{len(docs)}")
    print(f"distinct tags {len(tags)}:", top(tags, 60))
    print("site:", top(Counter(d.get("site_name") for d in docs), 20))
    print("source:", top(Counter(d.get("source") for d in docs), 15))
    print("added by year:", sorted(Counter((d.get("created_at") or "")[:4] for d in docs).items()))
    print("no summary:", sum(not d.get("summary") for d in docs), "| no author:", sum(not d.get("author") for d in docs))
    print("doc fields:", sorted(docs[0].keys()))


if __name__ == "__main__":
    main()
