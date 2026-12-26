What shipped, newest first.

## 2026-12-26
- Three places: Shelves, Discover, Lists. The Bookshop is now Wanted, the first of the lists; its old address still opens it
- Discover: a few new pieces a day from what you follow, a few near what you liked with the reason, one picture, and an end. Follow any address
- Lists hold books, essays, pictures, papers and links: `l`, an order, a line on why, a cover made of what is on them, out as Markdown or a page
- Search goes on beyond books, by kind: Art Institute of Chicago, The Met, Wikimedia Commons, arXiv, Hacker News, Are.na, the Substacks and feeds you follow. Each kind can be off
- Paste or drop anything: it says what it is and where it would go first. A pasted list used to go straight onto the wanted list
- `?` shows the keys. `j` `k`, `g` then a letter. `l` was the librarian; that is `a` now
- `tests/test_beyond.py`, four more browser tests
- Wanted: books without a cover are looked up when the list is opened, one after another; what has none is a bound book with its title
- Discover with nothing followed yet: the picture of the day and three of your own you have not opened
- No library file: the page says so and what to run

## 2026-12-25
- The views stand in the toolbar by name, also with the other controls hidden; keys `1` to `4` follow their order. In the table, Show is called Columns
- The dark page is a softer dark; pure black is under Aa
- `python3 app/server.py --dev`: a saved file is on the screen within a second
- Changes last: kept in `data/waiting.json`, shown over the library after a reload or a restart, listed in plain words with Undo
- Every shelf, view, filter and open book has an address; Back closes a book. Keyboard alone reaches a book from every view and comes back
- Ticks in the grid as in the table. A fetched book is on the shelves and opens. Get can be stopped, and tells "nobody has it" from "nobody answered"
- Opening a book asks nobody; a click looks up what is near it. Highlights are a group of their own in search
- One search box: at the bottom under the carousel, in the top bar elsewhere. Text at least 4.5:1, touch areas 44 px
- Graph, typefaces and the Lab are behind Aa → Experiments, off by default
- Large libraries: only what is near the screen is in the page, and a change to one book redraws that book (`design/performance.md`)
- Table: tick books (shift for a run) and mark read, shortlist, archive, favourite or tag them together, with Undo
- The free sources are asked at once; the slow scans only when the others have nothing
- Book page: books near it that you do not have, with Get where a free copy is known
- A tweet is shown as its words. Long titles under a cover are no longer cut off. Tablet: larger shelf, narrower search box. Shelves: the row under the pointer stays put while you zoom, and a sideways swipe stays sideways
- Gone: the Lab button (now Aa → More), the "More like this" link
- One box (`/`, `Ctrl K`): your shelves as you type, then books you do not have, then the librarian. Titles, authors, subjects and highlights; misspellings; everyday phrases such as "started but never finished", "unread", "19th century". `tests/search.mjs`: 40 queries on the sample library, 7 found by the old search, 40 now (36 on the first run; two faults fixed, three queries reworded because they asked for the wrong thing)
- Get, the same everywhere a book you do not own appears: which source is being asked, how much has arrived, where the book is now. No free copy → who was asked, shops, libraries, wanted list
- Two more sources: Wikisource, Internet Archive library scans. Every file opened and checked before it is kept
- Author pages and search results list what is not on your shelves
- The catalogue reads a misspelt word as the nearest one it knows, and starts with 1,555 Standard Ebooks titles
- Import a file does it (it only wrote a note before). Pinch to zoom the grid. `/` in the Bookshop. The librarian's answer opens at its first line, and its picks are no longer squashed
- Sample library: `python3 app/server.py --demo`
- Personal files, screenshots and addresses taken out of the repository; your own lists live in `data/`

## 2026-12-24
- 0.1.1: one library. The old desktop address leads to the server, settings carried over (`app/moved.py`)
- 0.1.0: syncs by itself, small covers, column-at-a-time zoom, phone layout, installable, opens offline (`docs/release.md`)

## 2026-12-23
- Local catalogue (`app/catalogue.py`, SQLite FTS5): search in 1 to 2 ms, author lists, owned and wanted marks. Wanted list, fetch queue, fetcher contract, inbox → Reader (`docs/backend.md`)
- Librarian: plain-English request → picks from your shelves and books you do not own, each with a reason
- Views: carousel, shelves, grid, table, graph. Quotes, highlights page, book page with notebook first
- Minimal pass from 14 reference sites (`design/minimal/README.md`)

## 2026-12-22
- Measured Reader's own web design (`design/reader-design.md`); shelves on Reader's Home (`tools/home_shelves.py`)

## 2026-11
- Tags new documents by itself from an approved list: Goodreads genres first, Claude for the rest (`tools/autotag.py`)
- Near-live sync into an Obsidian vault (`tools/watch.py`, `tools/obsidian_sync.py`)
