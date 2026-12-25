"""Changes made in the app, kept on disk: data/waiting.json, beside the outbox log. Closing the page or the server loses none.

The page lays them over the library when it opens (app/edits.js), so a change stays seen while it is not in Readwise. One entry is
  {id, title, op, value, at}   and one of:  off: made while the switch was off, so never sent by itself
                                            here: Readwise has no field for it, so it stays here
                                            sent: when Readwise took it; kept until the next read of the library shows it
                                            refused: what Readwise said
A later change to the same thing replaces the earlier one. A change put back to what the library says is no change."""
import json, os, pathlib, threading, time
import paths, sync

FILE = pathlib.Path(os.environ.get("LIBRARIAN_OUTBOX") or paths.DATA / "outbox.jsonl").with_name("waiting.json")
AT = {"progress": "p", "tags": "tags", "location": "loc", "title": "t", "author": "a", "year": "y"}   # op → where the library keeps it
lock = threading.RLock()
shelf = {"at": None, "docs": {}}
worker = None


def key(e):
    return (e.get("id"), e["op"], str(e.get("value")).removeprefix("undo: ") if e["op"].startswith("highlight") else "")


def load():
    return json.loads(FILE.read_text()) if FILE.exists() else []


def save(entries):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    sync.replace(FILE, json.dumps(entries, indent=1, ensure_ascii=False))


def says(e):
    """The library's own value for what an entry changes."""
    at = paths.BUILT.stat().st_mtime_ns if paths.BUILT.exists() else 0
    if shelf["at"] != at:
        shelf.update(at=at, docs={d["id"]: d for d in paths.books()["docs"]} if at else {})
    d = shelf["docs"].get(e.get("id"))
    return d.get(AT.get(e["op"])) if d and e["op"] in AT else Ellipsis


def idle(e):
    """Nothing left to show or send: the library already says so, or it has been read again since."""
    return (e.get("sent") or e.get("off") or e.get("here")) and (says(e) == e.get("value") or e.get("sent", 1e18) < sync.state().get("since", 0))


def current():
    with lock:
        entries = load()
        left = [e for e in entries if not idle(e)]
        if left != entries:
            save(left)
        return left


def take(entries, live, fields):
    """Put changes down on disk, before anything else is done with them. → everything that is kept"""
    with lock:
        kept = {key(e): e for e in load()}
        for e in entries:
            e = {k: e[k] for k in ("id", "title", "op", "value") if k in e} | {"at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            state = {"off": True} if not live else {"here": True} if e["op"] not in fields else {}
            kept.pop(key(e), None)
            if not (e["op"].startswith("highlight") and str(e.get("value")).startswith("undo: ")):
                kept[key(e)] = {**e, **state}
        save(list(kept.values()))
        return current()


def release():
    """The person says: send what was changed while the switch was off."""
    with lock:
        save([{k: v for k, v in e.items() if k not in ("off", "refused")} for e in load()])


def over(docs):
    """The library with the changes laid over it, for whoever reads it here (the librarian)."""
    by = {}
    for e in current():
        if e["op"] in AT:
            by.setdefault(e["id"], {})[AT[e["op"]]] = e["value"]
    return [{**d, **by[d["id"]]} if d["id"] in by else d for d in docs]


def drain(send, rest=time.sleep):
    """Send what is waiting, oldest first. send(entry) → (what happened: sent | again | refused, why, seconds to wait if known).
    An entry changed while it was on its way is still waiting."""
    pause = 2
    while True:
        with lock:
            e = next((e for e in load() if not any(k in e for k in ("off", "here", "sent", "refused"))), None)
        if not e:
            return
        said, why, wait = send(e)
        if said == "again":
            rest(pause if wait is None else wait)
            pause = min(pause * 2, 300)
            continue
        pause = 2
        with lock:
            save([({**x, "sent": time.time()} if said == "sent" else {**x, "refused": why}) if x == e else x for x in load()])


def start(send):
    global worker
    with lock:
        if not (worker and worker.is_alive()):
            worker = threading.Thread(target=drain, args=(send,), daemon=True)
            worker.start()
