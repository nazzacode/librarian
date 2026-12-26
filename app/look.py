"""Asking further afield: one source at a time, each in its own request, so that a slow one holds nobody up (app/sources/).
An answer is kept for an hour. A source has PATIENCE seconds; after that it is left behind and the page says so in a few words."""
import threading, time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as Late

import follow, images
from sources import ALL, artic
from sources.common import Quiet, fetch

PATIENCE, HOUR = 8, 3600
KINDS = {"essay": ["followed", "substack"], "picture": ["artic", "met", "commons"], "paper": ["arxiv"], "link": ["hackernews", "arena"]}
KEPT = {}   # (source, words) → (when, answer)
pool, lock = ThreadPoolExecutor(12), threading.Lock()


def ask(source, q, n=8):
    """→ {from, name, kind, results, note}. Never raises: a source that is down is a note, not an error."""
    q = " ".join((q or "").split())[:120]
    if source == "followed":
        return {"from": source, "name": "What you follow", "kind": "essay", "results": follow.search(q, n), "note": ""}
    if source not in ALL or len(q) < 2:
        return {"from": source, "name": source, "kind": "", "results": [], "note": ""}
    S, k = ALL[source], (source, q.lower())
    out = {"from": source, "name": S.NAME, "kind": S.KIND, "results": [], "note": ""}
    with lock:
        at, was = KEPT.get(k, (0, None))
    if was and time.time() - at < HOUR:
        return was
    if source == "substack":
        homes = follow.homes()
        if not homes:
            return out
        job = pool.submit(S.search, q, n, homes=homes)
    else:
        job = pool.submit(S.search, q, n)
    try:
        out["results"] = job.result(timeout=PATIENCE)
    except Late:
        return {**out, "note": f"{S.NAME} did not answer"}
    except Quiet as e:
        return {**out, "note": f"{S.NAME} {e}"}
    except Exception as e:   # an answer in a shape nobody expected
        print("looking further:", source, type(e).__name__, e, flush=True)
        return {**out, "note": f"{S.NAME} gave an answer that could not be read"}
    follow.meet(out["results"])
    with lock:
        KEPT[k] = (time.time(), out)
        for old in sorted(KEPT, key=lambda x: KEPT[x][0])[:-300]:
            del KEPT[old]
    return out


def picture(url, w):
    """A piece's picture, small, through the same store as the covers. The browser itself asks nobody."""
    head = artic.HEADERS if "www.artic.edu/iiif/" in url else None
    return images.get(url, w, get=lambda u: fetch(u, timeout=20, headers=head, limit=25_000_000)[0])
