How Librarian finds things you do not have yet, and where you put them. Written before it was built; kept true since.

## What a person comes for
1. **Something to read tonight.** A few good things and a reason for each. Then it should stop
2. **Follow a thread.** From a book to an essay to a painting, without starting again
3. **The thing I half remember.** One word of it, a wrong spelling, a passage
4. **Keep a list.** For a trip, a friend, an argument. In an order, with a line on why

## What others do
From their own pages and help, and the survey in `../design/market.md`; none was used for long.
| | Worth taking | Not for us |
|---|---|---|
| Are.na | A channel holds anything: text, picture, link, another channel | Everything looks equally important |
| Letterboxd | A list has an order, a note on each film, and its cover is its posters | Followers, likes, public by default |
| Literal, Goodreads | A shelf shown as a stack of its covers | Books only; the feed is other people |
| StoryGraph | Says why it suggests a book, in a few tags | A questionnaire first |
| Readwise Reader | Any feed can be followed; everything lands in one place | The feed is a second inbox that never empties |
| Sublime | "Related" from any card is how people wander | Needs their server and other people's cards |
| Matter | Follow a writer by pasting an address | Articles only |
| Marginalia | Search that prefers small, wordy sites | Its open key is for development and shared by all |
| Open Library | A free catalogue that answers questions | Pages of facets |

## The model
**Everything is a piece**: a book, an essay, a picture, a paper or a link. A piece has a title, somebody who made it, a place it came from. It looks the same wherever it turns up, and there are only three things to do with it: open it, put it on a list (`l`), and for a book, Get.

**Three places**, in the order things travel:
- **Discover**: what you do not have. Two short handfuls a day and one picture. It ends
- **Lists**: what you mean to come back to. The wanted list, once called the Bookshop, is the first of them: a list that fetches
- **Shelves**: what you have. Unchanged

**One box** over all three. As you type: your shelves, books you do not have, essays from what you follow. All of that is on this machine or was asked before. `Enter` on "Everything" asks further afield. One line under the box says where: Books, Essays, Pictures, Papers, Links

**Getting in**: paste or drop anything anywhere. It says what it understood and where each thing would go. Nothing moves until you say so.

## Why this for you
Every suggestion carries its reason, worked out here from words you could check: *mentions George Eliot*, *near Walden: solitude, nature*. Likes are what you starred, made a favourite or put on a list; where there is none of that, what you finished. No profile leaves the machine. An essay is never suggested because others read it.

## Sources
Each is one small file in `app/sources/` with the same shape: `NAME`, `KIND`, `search(words, n) → [piece]`, and a `parse` that is tested on a saved answer. A source gets eight seconds; one that is down says so in one quiet line and holds nobody up.

| Kind | Asked | On what terms |
|---|---|---|
| Essays | The feeds you follow, searched here. For a Substack you follow, also its public archive | Public feeds; nothing behind a login |
| Pictures | Art Institute of Chicago, The Met, Wikimedia Commons | No key. Only works marked public domain or openly licensed |
| Papers | arXiv | No key; one question every three seconds |
| Links | Hacker News (Algolia), Are.na channels | No key; public channels |

Left out, and why:
- **Marginalia**: its terms allow a shared `public` key for development only, and that key was over its limit when tried
- **OpenAlex**: has wanted a key since February 2026
- **Rijksmuseum**: no key now, but an answer is a list of numbers; one picture takes three more questions. Many of its works are in Commons

## Rules
- A list is a file here (`data/lists.json`). Nothing on it is written to Readwise
- What leaves the machine: the words you search for, when you ask for everything; the addresses you follow; the pictures you are shown. All from the server, never from your browser
- Discover never counts what you have not read
