#!/usr/bin/env python3
"""Keep data/library.json and app/data/library.js in step with Reader. Read-only towards Readwise.

  python3 app/sync.py           what changed since last time (a second or two)
  python3 app/sync.py --full    everything again (about a minute); the only way to notice deletions

The server runs loop(): changes every LIBRARY_SYNC_MIN minutes (default 5, 0 = off), a full read once a day.
"""
import datetime as dt, json, os, pathlib, subprocess, sys, threading, time

APP = pathlib.Path(__file__).resolve().parent
ROOT = APP.parent
sys.path[:0] = [str(APP), str(ROOT / "tools")]
import fetch_library  # noqa: E402
import paths  # noqa: E402

SNAP = paths.DATA / "library.json"
STATE = paths.DATA / "sync.json"
BUILT = paths.BUILT
DAY = 24 * 3600
lock = threading.Lock()


def state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def replace(path, text):
    """Whole file or nothing: a reader never sees half of it."""
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(text)
    tmp.replace(path)


def merge(rows, changed):
    """Newer copies replace older ones by id; new ones go on the end. dict → dict order kept."""
    return list({**{r["id"]: r for r in rows}, **{r["id"]: r for r in changed}}.values())


def now(full=False):
    """One pass. → {changed, full, docs}. Overlapping calls wait for each other."""
    with lock:
        s, started = state(), time.time()
        full = full or not SNAP.exists() or "since" not in s or started - s.get("full", 0) > DAY
        token = fetch_library.TOKEN_PATH.read_text().strip()
        since = {} if full else {"updatedAfter": dt.datetime.fromtimestamp(s["since"] - 120, dt.timezone.utc).isoformat()}
        got = fetch_library.fetch_all(token, log=lambda *a, **k: None, **since)
        old = json.loads(SNAP.read_text()) if SNAP.exists() else []
        if full and len(got) < len(old) * .5:   # a short answer is a fault at the other end, not half a library deleted
            raise RuntimeError(f"Reader returned {len(got)} rows, we hold {len(old)}: kept ours")
        rows = got if full else merge(old, got)
        if rows != old or not BUILT.exists():
            replace(SNAP, json.dumps(rows, ensure_ascii=False))
            build()
        replace(STATE, json.dumps({"since": started, "full": started if full else s.get("full", 0)}))
        return {"changed": len(got), "full": full, "docs": sum(1 for r in rows if not r.get("parent_id"))}


def build():
    subprocess.run([sys.executable, str(APP / "build_data.py")], check=True, capture_output=True, timeout=300)


def enrich():
    """Years, periods and leanings for books that have none yet. These ask Claude; known books are skipped."""
    if not paths.OWN:
        return
    before = [(ROOT / f"data/{f}.json").read_bytes() if (ROOT / f"data/{f}.json").exists() else b"" for f in ("enrich", "periods", "leaning")]
    for tool in ("enrich", "periods", "leaning"):
        subprocess.run([sys.executable, str(ROOT / f"tools/{tool}.py")], capture_output=True, timeout=900)
    after = [(ROOT / f"data/{f}.json").read_bytes() if (ROOT / f"data/{f}.json").exists() else b"" for f in ("enrich", "periods", "leaning")]
    if before != after:
        with lock:
            build()


def loop(after=lambda: None):
    minutes = float(os.environ.get("LIBRARY_SYNC_MIN", "5"))
    if not minutes:
        return
    seen, tried = None, 0
    while True:
        try:
            now()
            stamp = BUILT.stat().st_mtime
            if stamp != seen:
                after()
                if time.time() - tried > 6 * 3600 or seen is None:   # a failed Claude login must not be retried every five minutes
                    tried = time.time()
                    enrich()
                seen = BUILT.stat().st_mtime
        except Exception as e:
            print("sync:", type(e).__name__, str(e)[:200], flush=True)
        time.sleep(minutes * 60)


if __name__ == "__main__":
    print(now("--full" in sys.argv))
