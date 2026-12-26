#!/usr/bin/env bash
# Put the committed code on the homeserver.   tools/release.sh 0.2.0   (no number = the current VERSION again)
# Tests → tag v<version> → push → the server's own checkout (~/library) moves to that tag → restart → health check.
# Roll back: tools/release.sh --to 0.1.0. The server's data (~/library/data) is never touched.
set -euo pipefail
cd "$(dirname "$0")/.."
host=homeserver
if [ "${1:-}" = --to ]; then v=$2; else
  [ -z "$(git status --porcelain)" ] || { echo "commit first" >&2; exit 1; }
  v=${1:-$(cat VERSION)}
  python3 tests/test_app.py & a=$!; python3 tests/test_backend.py & b=$!; python3 tests/test_beyond.py & c=$!; wait $a; wait $b; wait $c
  for f in app box search sw window pick edits address piece look lists discover bring keys; do node --check app/$f.js; done; node tests/search.mjs; node --test tests/front.mjs; node tests/browser.mjs
  if [ "$v" != "$(cat VERSION)" ]; then echo "$v" > VERSION; git commit -qm "release $v" VERSION; fi
  git rev-parse -q --verify "refs/tags/v$v" >/dev/null || git tag -a "v$v" -m "Library $v"
  git push -q origin HEAD "refs/tags/v$v"
fi
# your own lists (data/, never in git): put there once, if the server has none
mine=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/data
for f in local.json tags.toml; do
  if [ -f "$mine/$f" ]; then ssh "$host" "mkdir -p ~/library/data; [ -e ~/library/data/$f ] || cat > ~/library/data/$f" < "$mine/$f"; fi
done
ssh "$host" "set -e
  [ -d ~/library/.git ] || git clone -q https://github.com/nazzacode/librarian.git ~/library
  cd ~/library && git fetch -q --tags origin && git checkout -q 'v$v'
  [ ! -f data/library.json ] || python3 app/build_data.py > /dev/null
  sudo systemctl restart library 2>/dev/null || echo 'no library service yet (nix-config modules/library.nix)'
  for i in 1 2 3 4 5 6 7 8 9 10; do curl -fs localhost:8823/api/health && exit 0; sleep 1; done; echo 'not answering' >&2; exit 1"
