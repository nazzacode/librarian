How the author runs it: on a home server, reached only by his own devices over Tailscale. Nothing is on the public internet. To run it elsewhere, change `host` in `tools/release.sh` and the service it restarts.

## Use it
Open the server's address (Tailscale gives it one with https, which installing needs).
- **iPhone**: Tailscale on → open in Safari → Share → Add to Home Screen
- **Laptop or desktop**: open it and bookmark it; Chrome, Edge or Vivaldi also offer Install in the address bar
- Without a connection it still opens, with the books and the covers already seen on that device
- If you had it on your own machine first: `app/moved.py` answers at the old address, leads to the new one and hands over the settings, once
- Settings (view, typeface, shelves you made) are kept per device

## Yours, not in git (`data/`)
- `local.json`: `{"offshelf": [tags to keep off the shelves; a final - means every tag beginning so], "shelves": {name: {"tags": […], "about": ""}}, "pulls": [scripts to run after a sync], "address": "where moved.py leads"}`
- `tags.toml`: your own copy of `tools/tags.toml`, used instead of it

## Release
```bash
tools/release.sh 0.2.0        # tests, tag, push, move the server to it, restart, health check
tools/release.sh --to 0.1.0   # go back
```
The first time, your `local.json` and `tags.toml` are copied to the server if it has none. To see a change before releasing it: `python3 app/server.py --dev`.

Server: code in `~/library` (a checkout at a tag), state in `~/library/data`, copied nightly to `~/Documents/.backups/library/<weekday>`. Service: `ssh homeserver journalctl -u library`.

## Syncing with Reader
`app/sync.py`, read-only. Asks for what changed every 5 minutes and when you return to the page (under a second); reads everything once a day, which is how deletions are noticed (about a minute). An open page reloads itself, in the same place, once you have been still for a minute.

## Covers
`app/images.py` fetches each original once and keeps 320 px and 800 px copies in `data/thumbs/`. A dead or blank original leaves a `.bad` file; the app then draws a first page. To try one again, delete its `.bad` file.

## Access
Any device on the tailnet can use it, without a further password. It answers only to the names in `LIBRARY_HOSTS`, and changes are accepted only from its own pages.
