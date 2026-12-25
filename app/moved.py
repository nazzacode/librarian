"""The library's old address on the desktop. http://localhost:8823 → the homeserver, carrying this browser's settings the first time.
  python3 app/moved.py [port] [address]      without one: "address" in data/local.json
Settings live in the browser (localStorage 'lib.*'), one set per address, so the page itself has to hand them over: it puts them after
the # of the new address, which is never sent over the network. app.js there takes them once ("handed over") and drops them from the address."""
import http.server, json, pathlib, sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8823
LOCAL = pathlib.Path(__file__).resolve().parent.parent / "data/local.json"
TO = sys.argv[2] if len(sys.argv) > 2 else (json.loads(LOCAL.read_text()) if LOCAL.exists() else {}).get("address", "https://library.example")
PAGE = """<!doctype html><meta charset="utf-8"><meta name="referrer" content="origin"><title>Library</title>
<p style="font:15px system-ui;margin:40vh auto;text-align:center"><a href="%s/">The library has moved</a></p>
<script>
(async () => {
  const has = {};
  try { for (const k of Object.keys(localStorage)) if (k.startsWith('lib.')) has[k] = localStorage.getItem(k) } catch {}
  // the old app kept a copy of itself here for use without a connection; it would come back if left. The settings stay, untouched
  try { for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister(); for (const k of await caches.keys()) await caches.delete(k) } catch {}
  location.replace(%s + '/' + (Object.keys(has).length ? '#lib=' + encodeURIComponent(JSON.stringify(has)) : ''));
})();
</script>""" % (TO, json.dumps(TO))


class Moved(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        # a page of the old app still open here asks for this every 10 s; a changed build makes it reload, and so move
        kind, body = ("application/json", '{"ok": true, "build": "moved", "library": "moved", "synced": 9999999999}') if path == "/api/health" else ("text/html; charset=utf-8", PAGE)
        gone = path != "/api/health" and path not in ("/", "/index.html")
        self.send_response(404 if gone else 200)
        data = b"" if gone else body.encode()
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Cache-Control", "no-store")): self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a): pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Moved).serve_forever()
