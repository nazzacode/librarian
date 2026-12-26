Librarian is a front end for a [Readwise Reader](https://readwise.io/read) library: your books as covers on shelves, a search that forgives spelling and knows your highlights, and one button that fetches a free edition of a book you do not have. Plain JavaScript and the Python standard library; nothing to install or build. A personal project, not connected with Readwise.

![The carousel](docs/screenshots/carousel.webp)

## Try it in a minute
You need Python 3.11 or later. No Readwise account.

```bash
git clone https://github.com/nazzacode/librarian.git
cd librarian
python3 app/server.py --demo      # → http://127.0.0.1:8824
```

If the port is taken, name another: `python3 app/server.py --demo 8840`.

The sample library is 73 books out of copyright and twelve short pieces, with an invented reader. Press `/` and try `dostoyevski`, `quiet desperation`, `philosophy i started but never finished`, or `jane austen` and then Get.

| | |
|---|---|
| ![Search](docs/screenshots/search.webp) | ![A book you do not have](docs/screenshots/get.webp) |
| ![An author's page](docs/screenshots/author.webp) | ![In the dark](docs/screenshots/dark.webp) |

## Your own library
1. Get a token at https://readwise.io/access_token and put it in `~/.config/readwise/token`
2. `python3 app/server.py` → http://127.0.0.1:8823. The first read takes a minute or so; after that it asks every five minutes for what changed

It only reads. Changes you make in the page (read, tags, ratings, titles) are kept in `data/waiting.json` and shown over your library; they are not sent to Readwise unless you start it with `LIBRARIAN_LIVE=1`, a switch that has not been tried on a large library. Books you fetch stay in `data/inbox/` unless you set `LIBRARIAN_UPLOAD=1`, which sends them on to Reader.

Better with, but works without:
- ImageMagick (`magick`): small copies of covers, so the shelves load quickly
- The [Claude command line](https://claude.com/claude-code), signed in: the librarian, who answers requests in plain English

## Getting books
Get looks in Standard Ebooks, Project Gutenberg, and Wikisource at once, then in the Internet Archive's library scans, for works out of copyright. It opens the file and checks that it is the right book before keeping it. When nobody gives the book away it says who was asked, links to shops and libraries, and keeps the book on your wanted list. What is out of copyright differs between countries: check yours.

You can add a source of your own: [docs/backend.md](docs/backend.md).

## What leaves your machine
- To Readwise: your token, to read your library
- To Open Library: titles and authors you search for that the local catalogue does not know, and the covers of what it finds
- Opening a book sends nothing. "Near this, not on your shelves" and an author's other books are looked up at Open Library when you click the line, or by themselves if you say so under Aa
- To the four sources above: the title and author of a book you ask for
- To Claude, only when you ask the librarian: your question and a list of your books
- To Google Fonts: the page loads its typefaces from there (Hanken Grotesk, by the Norwegian foundry Hanken, and Newsreader)

Everything kept is in `data/` and `app/data/`, which git ignores. The server answers only on this machine unless you say otherwise.

## More
- How it is built, keys, commands: [app/README.md](app/README.md) · the catalogue, wanted list and sources: [docs/backend.md](docs/backend.md)
- Highlights: [docs/highlights.md](docs/highlights.md) · the map of books: [docs/map.md](docs/map.md) · running it on a home server and a phone: [docs/release.md](docs/release.md)
- What it looked at and why it looks as it does: [design/market.md](design/market.md), [design/review.md](design/review.md), [design/minimal](design/minimal/README.md)
- What is open: [BACKLOG.md](BACKLOG.md) · what shipped: [LOG.md](LOG.md)

Covers and texts in the sample library come from [Standard Ebooks](https://standardebooks.org), who dedicate their work to the public domain; its articles are listed with their addresses, and five of them are invented.
