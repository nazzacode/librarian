How the app is put together, for whoever changes it.

## Run
```bash
python3 app/server.py --demo     # the sample library → :8824, its state in data/demo
python3 app/server.py --dev      # your own books → :8831, to work on it: a saved file is on the screen within a second; nothing is sent, nothing re-read
python3 app/server.py --dev --demo   # the same with the sample library
python3 app/build_data.py        # rebuild app/data/library.js from data/library.json
python3 tools/fetch_library.py   # re-read Readwise (read-only) → data/library.json
```
`LIBRARIAN_LIVE=1` sends changes to Readwise. Not yet run against the real library; leave off until checked on one test document.

## Parts
- `sync.py`: Reader → `data/library.json` → `app/data/library.js`; changes every `LIBRARY_SYNC_MIN` (5) minutes, everything once a day. `images.py`: small covers in `data/thumbs/`. `sw.js`, `manifest.webmanifest`, `icons/`: the installable app
- `moved.py`: the old desktop address, :8823 → the homeserver, handing over the browser's settings once
- `search.js`: the search over your own library, no network, no page (also loaded by `tests/search.mjs`). `window.js`: only the rows near the screen are in the page (grid, table). `pick.js`: ticks in the table and what is done to several books at once. `box.js`: the box you type in, and Get wherever a book you do not own appears
- `edits.js`: changes laid over the library as it was last read. `address.js`: every shelf, view, filter and open book as an address, and what Back does
- `changes.py`: `data/waiting.json`, the changes Readwise does not have yet; sent one by one when `LIBRARIAN_LIVE=1`, picked up again after a restart
- `paths.py`: where state lives; `LIBRARY_DATA` moves it
- `index.html` · `app.css` · `app.js`: plain JS, no build step. State in `S`; every change goes through `write()` or, for several books, `change()` → outbox; `refresh()` redraws only the books that changed
- `server.py`: static files + `/api/` → `health` · `write` · `ask` (librarian) · `suggest` (book list for a request) · `wanted` · `search` · `author` · `similar` · `stats` · `cover` · `upload` · `catalogue` · `get` · `sync` · `outbox`. Librarian calls = `claude -p` on the CLI login, model `LIBRARIAN_MODEL`
- `catalogue.py`: the local store of books to search (`data/catalogue.sqlite`), an author's whole list, owned / wanted marks. Detail: `../docs/backend.md`
- `similar.py`: books near one book, by the subjects Open Library gives them; kept in the catalogue
- `sources/`: where essays, pictures, papers and links come from. One small file each, one shape: `NAME`, `KIND`, `search(words, n) → [piece]`, `parse(answer)`. `common.py` = the one way out to the network (whole-answer time limit, never an address on this machine's own network) and the shape of a piece; `feed.py` = RSS, Atom, and finding a site's feed
- `follow.py`: who is followed and what they published, searched here (`data/follow.sqlite`); asks each once an hour, `LIBRARIAN_FOLLOW_MIN=0` stops it. `look.py`: asks one source, eight seconds at most, answer kept for an hour. `discover.py`: the few of the day (`data/today.json`). `lists.py`: `data/lists.json`, and a list as Markdown or a page. `bring.py`: what a pasted or dropped thing is
- In the page: `piece.js` a piece as a line and as a page · `look.js` results by kind · `discover.js` · `lists.js` · `bring.js` · `keys.js` the keys and `?` · `beyond.css` all of their drawing
- `upload.py`: inbox → Reader, then the auto-tagger. On with `LIBRARIAN_UPLOAD=1` (separate from `LIBRARIAN_LIVE`)
- `fetch.py`: the fetcher contract spoken by the free sources
- `wanted.py`: the wanted list + fetch queue, one file `data/wanted.json`. Row status: listed → queued → searching → fetching → inbox | wish | missing | failed. `interested: false` = passed on
- `providers.py`: where files come from. Contract: `search(query) → [item]`, `get(item, inbox_dir) → {status, path}`. Default (`free`) = Standard Ebooks, Project Gutenberg, Wikisource, asked at once, then the Internet Archive's scans; Open Library for metadata and covers. Add a class, select with `LIBRARIAN_PROVIDER`
- `data/` (gitignored): `library.js` (built), `data/outbox.jsonl` (every change the UI asked for), `data/wanted.json`, `data/inbox/` (fetched files; `LIBRARIAN_INBOX` to move it, e.g. to a watcher's folder)

## Find books
Lists → Wanted (`F`, or `g` `w`). The search box takes a title, a request in plain words (the librarian drafts a list), or a pasted list, one `Title - Author` per line, shown before it is added. Rows land on the wanted list; tick → Fetch. Click a row for the editions found and `Fetch this one`.
```bash
python3 app/wanted.py list
python3 app/wanted.py add "Scoop" "Evelyn Waugh"
python3 app/wanted.py add - < list.txt      # one per line
python3 app/wanted.py run                   # fetch everything not fetched yet
python3 app/catalogue.py search "weber"     # the local catalogue; also: author "<name>", stats, build --se --authors
python3 app/upload.py plan                  # what would be sent to Reader for each inbox file
python3 app/follow.py add https://…            # follow; also: refresh, search "<words>", nothing = who is followed
python3 tests/test_beyond.py                # sources, feeds, lists, bringing in; saved answers, nothing leaves the machine
python3 tests/test_backend.py               # back-end tests, nothing leaves the machine
python3 tests/big.py 3000 data/big3000      # a library of any size, to measure with tests/speed.js
node tests/search.mjs                       # the search, scored on 46 queries typed the way people type
node --test tests/front.mjs                 # changes, addresses, contrast
node tests/browser.mjs                      # the app in headless Chrome, by keys and clicks; no packages
```
Fetcher: `LIBRARIAN_FETCH_CMD="<cmd>"` → free sources first, then `<cmd> search "<q>"` → JSON list of books and `<cmd> get '<the book, as JSON>' --out <dir>` → `{"path": ...}` (full contract: `../docs/backend.md`). `tools/fake_fetcher.py` = stand-in with invented results. Without it: the four free sources (public domain only; the rest → `wish`, with links to buy or borrow).

## Keys
`/` or `Ctrl K` the box: your shelves as you type, then books you do not have, then the librarian; `↑` `↓` `Enter`, `Ctrl Enter` asks the librarian · `1` carousel · `2` shelves · `3` grid · `4` table · `5` graph (when Experiments is on) · `F` wanted books · `[` sidebar · `A` librarian · `g` then `d` `l` `s` `w` Discover, Lists, Shelves, Wanted · `j` `k` next, previous · `l` onto the last list, `Shift L` choose · on a list `J` `K` move, `n` why, `x` off · `?` all keys · `+` `−` or Ctrl+scroll cover size · `←` `→` turn the flow (Shelves, Flow), else the quote · `↑` `↓` switch shelf on Home · `Esc` close. In Highlights: `←` `→` · `C` cloze · `Space` reveal.

## Data
- `tools/enrich.py` → `data/enrich.json` (first-publication year, author birth year; from Claude's memory, 13 hand-corrected 2026-12-23)
- `tools/periods.py` → `data/periods.json` (span of history a book covers) → Sort / Group "Period covered"
- `tools/check_years.py` → `data/years_check.json` (Open Library second opinion; its years are worse, do not trust)
- `data/bad_covers.json`: Reader images that are dead or blank (found by fetching each and measuring it); `data/covers.json`: replacements from Open Library
- all merged by `app/build_data.py`; local only, nothing written to Readwise
- shown tags: `app.js` `ALIAS` (british→britain, french→france…) + `OFFSHELF` (series, clubs) = display only
