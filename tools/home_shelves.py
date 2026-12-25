#!/usr/bin/env python3
"""Reader Home + sidebar as shelves: one filtered view per shelf. Idempotent; dry-run unless --apply.
Edit SHELVES / ROWS / PINS, run, read the diff, then --apply. Nothing is ever deleted, only unpinned."""
import json, pathlib, re, sys, time
import reader_web as r

LIVE = "in:inbox OR in:later OR in:shortlist"   # not archived, not feed
tags = lambda *ts: " OR ".join(f'tag:"{t}"' for t in ts)

# No emoji in names. Leading symbols are stripped from every view; plus:
RENAMES = {"#revolution": "Revolution"}
# existing views: name → fields to set
EDITS = {
    "Continue reading": dict(query=f"progress__gt:1 AND progress__lt:95 AND ({LIVE})",
                             description="Started, not finished · most recently opened first"),
    "Recently added": dict(query=LIVE, description="Newest saves first"),
    "Recently highlighted": dict(query="has:highlights", description="Has highlights · most recently opened first"),
    "Shortlist": dict(description=""),
}
SORTS = {"Most highlighted": ("childrenCount", "desc"), "Books · finished": ("lastOpenedAt", "desc")}
# shelves: name → (query, description). Created if missing, synced if changed. All document types
SCI = ("science", "technology", "engineering", "computing", "artificial-intelligence")
SHELVES = {
    "Inbox": ("in:inbox", "Not yet triaged"),
    "Latest articles": (f"category:article AND ({LIVE})", "Web saves, newest first"),
    "Reference": (tags("reference", "textbooks"), ""),
    "Fiction": (tags("fiction"), ""),
    "Classics": (tags("classics"), ""),
    "Poetry": (tags("poetry"), ""),
    "Essays": (tags("essays"), ""),
    "History": (f'tag:"history" AND tag__not:"biography" AND tag__not:"memoir"', "Biographies have their own shelf"),
    "Biography & memoir": (tags("biography", "memoir"), ""),
    "Politics": (tags("politics"), ""),
    "Philosophy": (tags("philosophy"), ""),
    "Religion": (tags("religion"), ""),
    "Psychology & self-help": (tags("psychology", "cognitive-science", "productivity"), ""),
    "Culture & society": (tags("culture", "society"), ""),
    "Economics": (tags("economics", "finance"), ""),
    "Business & startups": (tags("business", "startups"), ""),
    "Science & technology": (tags(*SCI), ""),
    "Design": (tags("design"), ""),
    "Design, science & technology": (tags("design", *SCI), ""),   # Home only: merged small shelves
    "Urbanism & architecture": (tags("urbanism", "architecture"), ""),
}
GENRES = ["Reference", "Fiction", "Classics", "Poetry", "Essays", "History", "Biography & memoir", "Politics",
          "Philosophy", "Religion", "Psychology & self-help", "Culture & society", "Economics",
          "Business & startups", "Science & technology", "Design", "Urbanism & architecture"]
MERGED = {"Science & technology": "Design, science & technology", "Design": None}   # Home: merge / drop
# Home rows, top → bottom (bookshop order: reference, literature, then non-fiction)
ROWS = (["Continue reading", "Shortlist", "Inbox", "Recently added", "Latest articles"]
        + [MERGED.get(g, g) for g in GENRES if MERGED.get(g, g)]
        + ["Rediscover", "Recently highlighted", "Most highlighted", "Books · finished"])
# Sidebar pins, top → bottom: every shelf separate. Any other pinned view gets unpinned
PINS = (["Continue reading", "Shortlist", "Recently added", "Revolution"] + GENRES
        + ["Rediscover", "Recently highlighted", "Most highlighted", "Books · unread", "Books · finished"])
SYSTEM = {"pdfs", "epubs", "emails", "tweets", "videos", "articles", "podcasts", "todays-digest"}   # Library section, leave

clean = lambda name: RENAMES.get(name) or re.sub(r"^[^\w#]+", "", name)


def main(apply):
    local = pathlib.Path(__file__).resolve().parent.parent / "data/local.json"   # shelves of your own, not in git: {"shelves": {name: {tags, about}}}
    for name, x in (json.loads(local.read_text()) if local.exists() else {}).get("shelves", {}).items():
        SHELVES[name] = (tags(*x["tags"]), x.get("about", ""))
        PINS.insert(3, name)
    s = r.state()
    views = s["filteredViews"]
    backup = pathlib.Path(__file__).resolve().parent.parent / f"data/plans/{time.strftime('%Y-%m-%d')}-views-before.json"
    if apply and not backup.exists():
        backup.parent.mkdir(exist_ok=True)
        backup.write_text(json.dumps({"home": s.get("home"), "filteredViews": views}, ensure_ascii=False, indent=1))

    def update(v, **fields):
        diff = {k: x for k, x in fields.items() if v.get(k) != x}
        if diff:
            print("edit", v["name"], "→", diff)
            apply and r.update_view(v, **diff)
            v.update(diff)

    for v in views.values():
        v["id"] not in SYSTEM and update(v, name=clean(v["name"]))
    by_name = {v["name"]: v for v in views.values() if v["id"] not in SYSTEM}
    for name, fields in EDITS.items():
        update(by_name[name], **{k: x for k, x in fields.items() if by_name[name].get(k, "") != x})
    for name, (key, order) in SORTS.items():
        v = by_name[name]
        update(v, sortRules=[{**v["sortRules"][0], "key": key, "order": order}])
    for name, (query, desc) in SHELVES.items():
        if name in by_name:
            update(by_name[name], **{k: x for k, x in (("query", query), ("description", desc)) if by_name[name].get(k, "") != x})
        else:
            print("create", name, "|", query)
            by_name[name] = {"id": r.create_view(name, query, desc) if apply else f"<new:{name}>", "name": name, "isUnpinned": True}
    for order, name in enumerate(PINS):
        v = by_name[name]
        if v.get("order") != order or v.get("isUnpinned"):
            print("pin", order, name)
            apply and r.update_view(views.get(v["id"]) or r.state()["filteredViews"][v["id"]], order=order, isUnpinned=False)
    for v in by_name.values():
        if v["name"] not in PINS and not v.get("isUnpinned"):
            print("unpin", v["name"])
            apply and r.update_view(v, isUnpinned=True)
    rows = [by_name[x]["id"] for x in ROWS]
    if rows != (s.get("home") or {}).get("views"):
        print("home", ROWS)
        apply and r.set_home(rows)


if __name__ == "__main__":
    main("--apply" in sys.argv)
