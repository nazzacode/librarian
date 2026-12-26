Librarian is a front end for a [Readwise Reader](https://readwise.io/read) library: your books as covers on shelves, a search that forgives spelling and knows your highlights, and one button that fetches a free edition of a book you do not have. Around it, a few essays and pictures a day from places you choose, and lists that hold anything. Plain JavaScript and the Python standard library; nothing to install or build. A personal project, not connected with Readwise.

![The carousel](docs/screenshots/carousel.webp)

## Try it in a minute
You need Python 3.11 or later. No Readwise account.

```bash
git clone https://github.com/nazzacode/librarian.git
cd librarian
python3 app/server.py --demo      # → http://127.0.0.1:8824
```

If the port is taken, name another: `python3 app/server.py --demo 8840`.

The sample library is 73 books out of copyright and twelve short pieces, with an invented reader who follows five books of essays and keeps three lists. Press `/` and try `dostoyevski`, `quiet desperation`, `philosophy i started but never finished`, or `jane austen` and then Get. Press `g` `d` for Discover, `l` on anything to put it on a list, `?` for the keys.

| | |
|---|---|
| ![Search](docs/screenshots/search.webp) | ![A book you do not have](docs/screenshots/get.webp) |
| ![Discover: a few a day, each with its reason](docs/screenshots/discover.webp) | ![Lists hold anything](docs/screenshots/lists.webp) |
| ![An author's page](docs/screenshots/author.webp) | ![In the dark](docs/screenshots/dark.webp) |

## Finding things
- **Discover** (`g` `d`): up to five new pieces from what you follow, a few near what you liked, each with its reason, and one picture. Then it stops. Follow a site, newsletter or Substack by pasting its address
- **The box** (`/`): your shelves, books you do not have, and essays you follow, as you type. *Everything on "…"* asks further: public-domain and openly licensed pictures (Art Institute of Chicago, The Met, Wikimedia Commons), papers (arXiv), links (Hacker News, Are.na), the archives of the Substacks you follow. Books, Essays, Pictures, Papers and Links can each be switched off
- **Lists** (`g` `l`): `l` puts a book, essay, picture, paper or link on a list. Drag to order, say why, take it with you as Markdown or one web page
- **Paste or drop** an address, a list of titles, a Goodreads export, an OPML file, an epub: it shows what it understood and where each thing would go, before anything happens

Why it is made this way: [docs/discovery.md](docs/discovery.md).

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
- To the places you follow: one request an hour each, for their feed. To the sources under Finding things: the words you search for, only when you ask for everything; to the Art Institute once a day for a picture, when you open Discover. Pictures come through the server, not your browser
- To an address you paste: one request, to see what is there
- To the four sources above: the title and author of a book you ask for
- To Claude, only when you ask the librarian: your question and a list of your books
- To Google Fonts: the page loads its typefaces from there (Hanken Grotesk and Newsreader)

Everything kept is in `data/` and `app/data/`, which git ignores. The server answers only on this machine unless you say otherwise.

## More
- How it is built, keys, commands: [app/README.md](app/README.md) · the catalogue, wanted list and sources: [docs/backend.md](docs/backend.md)
- Highlights: [docs/highlights.md](docs/highlights.md) · the map of books: [docs/map.md](docs/map.md) · running it on a home server and a phone: [docs/release.md](docs/release.md)
- What it looked at and why it looks as it does: [design/market.md](design/market.md), [design/review.md](design/review.md), [design/minimal](design/minimal/README.md)
- What is open: [BACKLOG.md](BACKLOG.md) · what shipped: [LOG.md](LOG.md)

Covers and texts in the sample library come from [Standard Ebooks](https://standardebooks.org), who dedicate their work to the public domain; its articles are listed with their addresses, and five of them are invented. The essays it follows come from [Wikisource](https://en.wikisource.org), by writers whose work is out of copyright; its pictures from the [Art Institute of Chicago](https://www.artic.edu/open-access), which has given them to the public domain.
