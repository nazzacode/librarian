#!/usr/bin/env python3
"""Near-live Readwise → vault: poll a cheap fingerprint, run full sync + pulls on change.

Fingerprint (3 requests): total highlight count (catches deletes), books updated since
last sync (Readwise-side tags), Reader docs/highlights updated since last sync (new,
edited, Reader tags). Webhooks exist (readwise.io/webhook) but only cover
highlight.created + doc events, no edits/deletes, and need a public endpoint; so poll.

usage: watch.py [INTERVAL_S=60]
"""
import datetime as dt, json, subprocess, sys, time, urllib.parse as up, urllib.request
from pathlib import Path

TOKEN = Path("~/.config/readwise/token").expanduser().read_text().strip()
TOOLS = Path(__file__).parent
LOCAL = TOOLS.parent / "data/local.json"   # {"pulls": [scripts to run after each sync]}: yours, not in git
PULLS = [Path(p).expanduser() for p in (json.loads(LOCAL.read_text()) if LOCAL.exists() else {}).get("pulls", [])]
FULL_EVERY = 6 * 3600  # unconditional rebuild, belt and braces


def count(url):
    r = urllib.request.Request(url, headers={"Authorization": f"Token {TOKEN}"})
    with urllib.request.urlopen(r, timeout=60) as resp:
        return json.loads(resp.read())["count"]


def fingerprint(since):
    q = up.quote(since.isoformat())
    return (count("https://readwise.io/api/v2/highlights/?page_size=1"),
            count(f"https://readwise.io/api/v2/books/?page_size=1&updated__gt={q}"),
            count(f"https://readwise.io/api/v3/list/?updatedAfter={q}"))


def autotag():
    # tags new docs; a failure here (Goodreads, claude) must not stop the vault sync
    subprocess.run([sys.executable, TOOLS / "autotag.py", "--apply"], check=False)


def sync():
    subprocess.run([sys.executable, TOOLS / "obsidian_sync.py"], check=True)
    for p in PULLS:
        if not p.exists():  # folder renamed: say so and go on, or every tick would export the whole vault again
            print(f"missing, skipped: {p}", file=sys.stderr, flush=True)
            continue
        subprocess.run([sys.executable, p], check=True, stdout=subprocess.DEVNULL)


def main(interval):
    last_fp, last_full, since = None, 0.0, dt.datetime.now(dt.timezone.utc)
    while True:
        try:
            fp = fingerprint(since)
            due = time.time() - last_full > FULL_EVERY
            if due or fp[0] != (last_fp or fp)[0] or fp[1] or fp[2]:
                if fp[2] or due:  # due: also at start-up, so docs added while the watcher was down get tagged
                    autotag()  # before `start`, so its own tag writes don't trigger a second sync
                start = dt.datetime.now(dt.timezone.utc)
                print(f"{start:%F %T} sync fp={fp} due={due}", flush=True)
                sync()
                since, last_full = start, time.time()
                fp = fingerprint(since)
            last_fp = fp
        except Exception as e:  # network blips, export failures: retry next tick
            print(f"error: {e}", file=sys.stderr, flush=True)
        time.sleep(interval)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
