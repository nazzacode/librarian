Names and logo marks for the app, 2026-12-23. Open `index.html` to choose by looking; this is the same content in text.

## Recommended, in order
1. **Librarian.** Names the one thing this app has that Reader does not: someone to ask. Carries the unlockable characters with no further invention. Warm without being a game title. No book product found under exactly this name.
2. **Stacks.** The best plain name. As short as Library, but it means the shelves you walk among, so it holds the wandering idea quietly. The present three-spines mark already draws it. Existing uses are small and stale.
3. **Carrel.** The best place name: short, unusual, handsome in a serif, and it gives the app a spot in a larger imagined library (carrel now; stacks, desk, bookshop as rooms later). Third because the word is obscure and an iPhone e-reader already uses it, which matters only if this is ever published.

Note for any name with "Readwise" or "Books" in it: Readwise launched its own app, Readwise Books, this month ([TechCrunch, 17 Dec 2026](https://techcrunch.com/2026/12/17/readwise-books-launches-its-all-in-one-alternative-to-kindle-and-goodreads)).

## The twelve
"Already used" = a product for books or reading turned up under that name in one web search on 2026-12-23. "None found" is that one search, not a trademark check.

### Plain and literal
| Name | As a small serif wordmark | Fits, or risks | Already used for books? |
|---|---|---|---|
| Library | Seven letters, three ascenders and a tail on the y. Even and quiet | Says what it is and nothing else. Also the name of a tab inside Reader, Kindle and Apple Books, so it names a part, not the thing | As a section label everywhere; no standalone product found. Not checked beyond reading-app round-ups |
| Shelves | Soft, all curves, one tall h and l. Reads slower than Library | The app already has shelves in it: a part standing for the whole | Yes: [Shelves, Home Library Manager](https://apps.apple.com/us/app/id6757828544); [Shelves, For Constant Readers](https://apps.apple.com/app/id985954273) |
| **Stacks** | Six letters, compact; t and k give it two posts. Holds at 13px | Plain, yet "the stacks" is where you wander. Present mark fits. Programmers may hear a data structure | Yes, small: [Stacks Reading List](https://apps.apple.com/us/app/stacks-reading-list/id734184669) (iPhone, not updated in years); Stacks Inc. makes public-library apps ([example](https://apps.apple.com/us/app/id6449469791)) |
| Reading Room | Two words, twelve characters. Too long beside a 16px mark; the double R is handsome large | Calm, and a place. But the app is for finding books more than reading them, and two words make a weak tab title | Yes: [The Reading Room: Home Library](https://apps.apple.com/app/id6818637233) |

### Character or role
| Name | As a small serif wordmark | Fits, or risks | Already used for books? |
|---|---|---|---|
| **Librarian** | Nine letters; L, b and the dotted i's make a clear outline. Long but legible at 13px | The bar is a librarian and the unlockable characters are librarians. Nathan said it was good | No exact match found. Near names: [eLibrarian](https://apps.apple.com/us/app/id1523729873), [theLibrarian](https://alternativeto.net/software/thelibrarian), [LazyLibrarian](https://apps.umbrel.com/app/lazylibrarian) |
| Bookkeeper | Ten letters with oo-kk-ee in a row: a curiosity, lumpy small | A nice pun, but the word belongs to accounts and will always need explaining | None found for books |
| Custodian | Nine letters, mostly round. Reads cleanly | Dignified, but in American English it is the janitor, and it sounds like software that guards things | None found |
| Archivist | Nine letters, thin strokes. Lighter on the page than Librarian | Suggests storing, not reading. Colder than Librarian with no gain | None found; nearest is [ArchiveList](https://apps.apple.com/dk/app/archivelist/id6449965443), a read-later app |

### Place or game world
| Name | As a small serif wordmark | Fits, or risks | Already used for books? |
|---|---|---|---|
| **Carrel** | Six letters, a double r and one tall l at the end. Short and distinctive | The desk in the stacks where you sit alone with a pile of books. Many people do not know the word | Yes: [Carrel, Focus Reader & Blocker](https://iphoneaddict.fr/apps/livres/carrel-focus-reader-blocker-890.html) (an iPhone e-reader); [Carrel Bookshelf](https://alternativeto.net/software/carrel-bookshelf/) |
| Athenaeum | Nine letters with the ae-eu knot in the middle. Grand large, hard to spell | The right world, but a mouthful and grander than a quiet page of covers | Yes: [athenaeum.quad4.io](https://athenaeum.quad4.io/), a self-hosted library server; [Athenaeum, The FictionBook Reader](https://sourceforge.net/projects/athenaeum/) |
| Alcove | Six letters, open and round. Pretty in Cormorant | A nook to read in. Leans cosy, and says nothing of books by itself | Yes: [Alcove](https://alcove-docs.pages.dev/library/), an ebook library manager for Mac and iPad (developer's own pages only) |
| Scriptorium | Eleven letters. Too long for the header | The most game-like. But a scriptorium is where books are copied, not read, and it tips towards costume | None found |

## Marks
Generated with `codex exec` (single colour, near-black on white, flat, no text), then trimmed, squared and given a transparent ground with ImageMagick so they sit on any swatch. 512×512 PNG. Each one was looked at full size and at 16 and 32px. None contains stray text.

| File | Name | Verdict |
|---|---|---|
| `librarian-3-bell.png` | Librarian | Keep, my pick. Desk bell: you ring, someone comes. Solid at 16px |
| `librarian-1-spectacles.png` | Librarian | Keep. Clear at 32px; thin and pale at 16px |
| `librarian-2-lamp.png` | Librarian | Keep, with doubt. At 16px it can be taken for a mushroom or a table |
| `stacks-0-current-spines.png` | Stacks | Keep. The present mark (from `design/logo/logo-2.png`, not newly generated). Best at 16px |
| `stacks-1-pile.png` | Stacks | Keep. Good at 32px; page edges fill in a little at 16px |
| `stacks-3-ladder.png` | Stacks | Rejected: the ladder is lost at 16px |
| `stacks-2-aisle.png` | Stacks | Rejected: turns to grey at 16px |
| `carrel-1-desk.png` | Carrel | Keep, my pick. Sturdy at 16px; could be read as a table under an arch |
| `carrel-2-alcove.png` | Carrel | Keep. The open book survives at 16px as a notch |
| `carrel-3-book-lamp.png` | Carrel | Rejected: the lamp becomes a blot at 16px |

## Notes
- `index.html` loads EB Garamond and Cormorant Garamond from Google Fonts, as the app loads its own fonts; offline it falls back to Georgia.
- On dark swatches the marks are the same files, inverted in CSS.
