The back end behind the wanted list and Get: a local catalogue, the wanted list, the fetcher contract, and the step that sends a fetched file to Reader and tags it.

## The catalogue (`app/catalogue.py`, `data/catalogue.sqlite`)
One SQLite file, full-text index (FTS5) over title and author. One row per work: title, author, first-publication year, cover, Open Library work, Standard Ebooks path, Project Gutenberg number, edition count (ranks results), sources.

A new store starts with the Standard Ebooks listing that ships with the app (`app/standardebooks.tsv`), your library (books only) and the wanted list. `build --authors` adds Open Library's list for every author on your shelves and wanted list. Anything looked up later is kept.

```bash
python3 app/catalogue.py stats
python3 app/catalogue.py search "war and peace"      # --local = never ask Open Library
python3 app/catalogue.py author "Patrick Radden Keefe"
python3 app/catalogue.py build --se --authors         # re-seed; --fresh to ask again
```

Owned / wanted / in inbox / not interested / not owned is worked out at query time from `app/data/library.js` and the wanted list, so it is never stale. `read` is true when the book is archived or at 95% or more.

Known weak points:
- Open Library years are unreliable. Your library's hand-checked years win; placeholder years (three works by one author all dated 1800) are blanked; the rest are shown as given.
- Standard Ebooks' listing has no year; it is filled only when Open Library knows the same work.
- A work is matched by title (subtitle dropped) and author surname. Two different books with the same short title by authors of the same surname would merge.
- Open Library's author lists carry strays (anthologies the author introduced, variant titles). Works published once only, other-script titles and box sets are dropped.

## Endpoints (`app/server.py`)
| Call | Answers |
|---|---|
| `GET /api/search?q=&remote=0&limit=` | `{q, source, ms, results}` from the store. A misspelt word is read as the nearest ones the store has. With `remote` left on, fewer than 5 hits sends the query to Open Library once and keeps the answer |
| `GET /api/author?name=&fresh=1` | The author's works, oldest first. Open Library is asked the first time, then once a month |
| `GET /api/similar?title=&author=` | Books near one book. Here, for `author` and for `cover`, `kept=1` answers from what is stored and asks nobody |
| `GET /api/changes` | What Readwise does not have yet |
| `GET /api/file?id=` | A fetched book, from the inbox |
| `GET /api/stats` | Store size and sources |
| `GET /api/cover?k=` | A cover kept in `data/covers/` (Standard Ebooks will not serve covers into another site's page) |
| `GET /api/wanted` | The list without rejected rows; `?all=1` for everything |
| `POST /api/wanted` | `{add:[…], fetch?:true}` · `{author:"Name"}` (everything by them not owned) · `{reject:[ids or {title, author}]}` · `{restore:[ids]}` · `{fetch:[ids]}` · `{remove:[ids]}` · `{stop:[ids]}` · `{text}` |
| `GET /api/look?from=&q=&n=` | One source, `followed` or a file in `app/sources/`: `{name, kind, results: [piece], note}`. Down or slow = a note, never an error |
| `GET /api/essays?q=` | As you type: three from what is followed, asked of nobody |
| `GET /api/discover` | `{day, new, near, picture, books, sources, suggestions}`. `POST {pass}` · `{unpass}` · `{opened}` a key · `{more: true}` · `{ask: true}` books from Open Library · `{picture: true}` |
| `POST /api/follow` | `{address, name?}` · `{all: true}` · `{drop: id}` · `{refresh: true}` |
| `GET /api/piece?k=` | A piece by its key, with its first paragraphs when they are here. `GET /api/pic?k=&w=` its picture, small |
| `GET /api/lists` | All of them. `POST` one change: `app/lists.py`, `handle()`. `GET /api/lists/file?id=&as=md` or `html` |
| `POST /api/understand` | `{text}` or `{name, data: base64}` → `{things, search?, say?}`; changes nothing |
| `POST /api/import` | `{name, data: base64}`: an epub or pdf from this computer → the inbox, and on to Reader when uploads are on |
| `GET /api/upload` | What would be sent to Reader for each inbox file |
| `POST /api/upload` | `{ids?}` send what is waiting in the inbox (dry run unless `LIBRARIAN_UPLOAD=1`) |

A result: `{key, title, author, year, cover, sources, file, pick, mark, read?, doc?, row?, status?}`. `mark` is `owned` · `wanted` · `inbox` · `sent` · `rejected` · `none`. `file` is `standardebooks`, `gutenberg` or empty; `pick` is the edition a fetch will use.

## The wanted list = the reading list for books not owned
Statuses: listed → queued → searching → fetching → inbox → sending → sent (in Reader), or wish (no free source), unreached (nobody answered: try again), missing (choose an edition), failed. `interested: false` marks a book you passed on: it stays in the file, the app hides it, and a suggestion will not add it again. A deliberate Want brings it back.

## The fetcher contract (`app/providers.py` `Command`, `app/fetch.py`)
Shaped like a search → download-to-file tool (`search_books`, `search_by_author`, `download_book_to_file`), so a thin wrapper round such a tool drops in with no change here:

```bash
<cmd> search "<query>" [--count N] [--ext epub,pdf] [--lang english] [--from-year Y] [--to-year Y] [--exact]
<cmd> author "<name>"
<cmd> get '<one book from search, as JSON>' --out <dir>     # → {"path": "..."} or {"error": "..."}
```
Fields read from a book: `title`, `author` or `authors[]`, `year`, `extension` or `format`, `size` or `filesize`, `cover`, `id` or `md5`, `source`. Everything else is kept and handed back whole on `get`, as `download_book_to_file` takes the whole `bookDetails`.

- The free sources, asked in this order until one hands over the right book: Standard Ebooks, Project Gutenberg, Wikisource (its epub export), Internet Archive (library scans of books at least 96 years old; machine-read, so expect misread words). Each file is opened and its title and author checked before it is kept. What every source said is stored on the row as `tried`.
- To add a source: a class in `providers.py` with `find(title, author)` and `get(item, inbox_dir)`, and a line in `Free.SOURCES`. Call `tell(name, done, total)` as bytes arrive and the page shows the progress.
- OAPEN and the Directory of Open Access Books were tried and refuse automated requests (403), so they are not in.
- `LIBRARIAN_FETCH_CMD="<cmd>"` → free sources are tried first, then the command (`chain`). `LIBRARIAN_PROVIDER=command` for the command alone.
- `app/fetch.py` speaks the contract for the free sources (the reference). `tools/fake_fetcher.py` speaks it with invented results.

## Inbox → Reader (`app/upload.py`)
Sends only when `LIBRARIAN_UPLOAD=1` is set (its own switch: `LIBRARIAN_LIVE`, which governs edits made in the app, stays off and does not affect it). With the switch on, Fetch goes all the way: file → inbox → Reader → tagged, and the row's status becomes `sent` ("In Reader"). Without the switch each call appends `{op: "upload", sent: false, why: "dry run"}` to `data/outbox.jsonl` (the book's text is logged as a size, not copied). The token is read only on the live path, and never for a server that is not readwise.io. `tests/test_backend.py` proves both against a local stand-in.

What the Reader API has (https://readwise.io/reader_api, read 2026-12-23): one way to add a document, `POST /api/v3/save/`, JSON only, 50 a minute. No file upload.

| Field | Sent |
|---|---|
| `url` | Required. The epub's public address (Project Gutenberg), or a made-up stable one `https://librarian.invalid/book/<hash>` |
| `html` | The book's chapters joined, when there is no public address |
| `title`, `author` | From the wanted row, else the epub |
| `category` | `epub` |
| `location` | `later` (`LIBRARIAN_UPLOAD_LOCATION`) |
| `image_url`, `published_date`, `language` | Cover, year, the epub's language |
| `saved_using` | `librarian` |

Two modes (`LIBRARIAN_UPLOAD_MODE=auto|url|html`):
- `url`: Reader fetches the address itself. Only Project Gutenberg files have a direct address (Standard Ebooks' download link is a web page).
- `html`: always possible.

Found by trying it on one book (2 MB of text): the whole text, title, author and cover arrive. It comes in as an article whatever `category` says, so `upload.py` sends `PATCH {category: "epub"}` straight after, and that holds. Pictures are dropped in `html` mode. Address mode is untried.

Tagging: after each live send, `upload.py` runs the existing tagger on the new document (`tools/autotag.py --doc <id> --apply`: Goodreads genres → the approved vocabulary in `tools/tags.toml`; only adds). Goodreads sometimes answers with nothing when asked in quick succession, so it retries twice; `LIBRARIAN_AUTOTAG=0` turns this off. The homeserver watcher tags new documents as well.

## "Mark as read" in Reader
Can be stored (`PATCH /api/v3/update/<id>/`, also `bulk_update`): `location: "archive"`, `seen: true` (sets first and last opened), `reading_progress: 1` (not for PDFs), tags, a note. The comment in `server.py` that progress is not in the update API is out of date.
Cannot be stored: a "read" status separate from archive, a finished date (only `last_opened_at`, set by Reader), a rating, a number of readings, or read / unread for a book you do not have in Reader. Those would be tags (`read-2026`, `4-star`) or stay local.

## Test
```bash
python3 tests/test_backend.py     # 29 tests, stand-in servers, scratch files; nothing leaves the machine
```
Scratch-file switches: `LIBRARIAN_WANTED`, `LIBRARIAN_OUTBOX`, `LIBRARIAN_CATALOGUE`, `LIBRARIAN_INBOX`, `LIBRARIAN_OPENLIBRARY`, `LIBRARIAN_READWISE_API`, `LIBRARIAN_TOKEN_FILE`.

## Numbers (one library of 208 books, 2026-12-23)
- Store: 8,678 works, 9.5 MB. Open Library 7,288 · Standard Ebooks 1,555 · library 208 · wanted 79. Free file for 1,720 (Standard Ebooks 1,555, Gutenberg 165). 228 authors asked.
- Search over HTTP, 50 runs each: "war and peace" 1.3 ms median · "weber" 2.2 ms · "keefe" 1.6 ms · worst single call 12 ms. From the command line about 12 ms (most of it starting Python).
- First time a thin query goes to Open Library: about 3 s, once.
