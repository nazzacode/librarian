"""Reader's internal web API (cookie auth from agent-browser state). Undocumented; may break."""
import json, os, pathlib, shutil, sqlite3, tempfile, time, urllib.request

STATE = pathlib.Path.home() / ".local/share/agent-browser/state.json"
ZEN = pathlib.Path.home() / ".var/app/app.zen_browser.zen/.zen"
BASE = "https://readwise.io/reader/api"


def zen_cookies():
    """Fallback: readwise.io cookies from the main Zen profile (snapshot copy; Zen holds a lock)."""
    profile = ZEN / next(l.split("=", 1)[1] for l in (ZEN / "installs.ini").read_text().splitlines()
                         if l.startswith("Default="))
    with tempfile.TemporaryDirectory() as tmp:
        for f in profile.glob("cookies.sqlite*"):
            shutil.copy(f, tmp)
        db = sqlite3.connect(f"{tmp}/cookies.sqlite")
        rows = db.execute("select name, value from moz_cookies where host like '%readwise.io'").fetchall()
        db.close()
    return dict(rows)


def cookies():
    s = json.loads(STATE.read_text()) if STATE.exists() else {"cookies": []}
    jar = {c["name"]: c["value"] for c in s["cookies"] if c["domain"].endswith("readwise.io")}
    return jar if "rwsessionid" in jar else zen_cookies()


def call(method, path, body=None):
    jar = cookies()
    req = urllib.request.Request(
        f"{BASE}{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Cookie": "; ".join(f"{k}={v}" for k, v in jar.items()),
            "X-CSRFToken": jar.get("csrftoken", ""),
            "Referer": "https://read.readwise.io/",
            "Origin": "https://read.readwise.io",
            "Content-Type": "application/json",
        })
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def ulid():
    abc = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
    t, rnd = int(time.time() * 1000), int.from_bytes(os.urandom(10), "big")
    return "".join(abc[(t >> 5 * i) & 31] for i in reversed(range(10))) + \
           "".join(abc[(rnd >> 5 * i) & 31] for i in reversed(range(16)))


def patch_state(event_name, forward, reverse, items):
    """Apply JSON patches to user state, the way the web app does (POST /state/update/)."""
    eid = ulid()
    event = {
        "id": eid, "correlationId": eid, "name": event_name,
        "timestamp": int(time.time() * 1000), "timezone": "Europe/London",
        "dataUpdates": {"forwardPatch": forward, "reversePatch": reverse, "itemsUpdated": items},
    }
    return call("POST", "/state/update/", {"events": [event], "schemaVersion": 10})


def rename_view(view_id, old, new):
    path = f"/filteredViews/{view_id}/name"
    return patch_state("filtered-view-updated",
                       [{"op": "replace", "path": path, "value": new}],
                       [{"op": "replace", "path": path, "value": old}],
                       [{"id": view_id, "type": "filteredViews"}])


def create_view(name, query, description="", sort=("saved_at", "desc"), pinned=False):
    """New filtered view, same shape the web app writes. Returns its id."""
    vid = ulid().lower()
    view = {"id": vid, "name": name, "description": description, "query": query,
            "created": int(time.time() * 1000),
            "sortRules": [{"id": ulid().lower(), "key": sort[0], "order": sort[1]}],
            **({} if pinned else {"isUnpinned": True})}
    path = f"/filteredViews/{vid}"
    patch_state("filtered-view-saved", [{"op": "add", "path": path, "value": view}],
                [{"op": "remove", "path": path}], [{"id": vid, "type": "filteredViews"}])
    return vid


def update_view(view, **fields):
    """Replace fields on a view (dict from state()); reverse patch restores the old values."""
    fwd, rev = [], []
    for k, new in fields.items():
        path = f"/filteredViews/{view['id']}/{k}"
        if k in view:
            fwd.append({"op": "replace", "path": path, "value": new})
            rev.append({"op": "replace", "path": path, "value": view[k]})
        else:
            fwd.append({"op": "add", "path": path, "value": new})
            rev.append({"op": "remove", "path": path})
    return patch_state("filtered-view-updated", fwd, rev, [{"id": view["id"], "type": "filteredViews"}])


def set_home(view_ids):
    """Home rows = ordered filtered-view ids (state home.views). Returns the previous list."""
    old = (state().get("home") or {}).get("views", [])
    patch_state("view-added-to-home", [{"op": "replace", "path": "/home/views", "value": view_ids}],
                [{"op": "replace", "path": "/home/views", "value": old}], [{"id": "views", "type": "home"}])
    return old


def state():
    return call("GET", "/state/")


def set_default_page(page):
    """page: library | home | search | feed | currentlyReading (enum in the web bundle)."""
    old = state()["settings"].get("defaultPage", "library")
    path = "/settings/defaultPage"
    return old, patch_state("default-page-setting-updated",
                            [{"op": "replace", "path": path, "value": page}],
                            [{"op": "replace", "path": path, "value": old}],
                            [{"id": "defaultPage", "type": "settings"}])


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["default-page"]:
        if len(sys.argv) > 2:
            print("was:", set_default_page(sys.argv[2])[0])
        print("now:", state()["settings"].get("defaultPage"))
