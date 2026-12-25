Market + interface scan, 2026-12-22. Measured px = from live pages at 1440×900 (pitch = row top → next row top). `†` = from memory, not a page opened (see Not verified). Demo logins not used (no passwords entered) → self-hosted apps judged from docs/READMEs + their own screenshots. Second + third pass: 68 screenshots, not included here because they belong to their makers; "from screenshot" = px estimated off an image, not measured.

## Competition

| product | kind | OSS? | steal | weakness | URL |
|---|---|---|---|---|---|
| **Readwise Books** (launched 2026-10-30, public 12-17) | store + reader + tracker, same account as Reader | no; public API + MCP (13 tools, lists, shelves, EPUB upload) | rating badge on cover / stars under author in list; filter pills beside filter icon; Quick Shelve (step through imports one by one); optional shelves Interested / Paused / DNF | iOS + Android only, web "planned"; store US-only; no recommender ("use your own agent via MCP"); finishing a book archives it in Reader → state is coupled | https://readwise.io/books |
| Readwise Reader | read-later + epub reader | no; API, MCP, CLI | filtered views as saved queries; global Ghostreader = chat over whole library w/ citations + skills (`/find-similar`, triage) that tag/move docs | 113px rows, 7/screen (own measure, `reader-design.md`); no table, no cover grid for books | https://readwise.io/reader/update-aug2026 |
| Calibre 9 desktop | library manager | yes† GPL | one Layout button → list / cover grid / cover browser / **bookshelf (spines, thickness = page count, hover = cover, Group-by)**; tag browser click = include, click again = exclude, third = clear; search grammar (`date:>10daysago`, `tags:#>4`); virtual libraries as tabs; Quickview (Q on a cell → all books sharing that value) | desktop Qt, dated look, no home/shelves page, no discovery | https://calibre-ebook.com/new-in/eighteen |
| calibre-web | web UI on a Calibre db | GPL-3 | strip of 8 one-click sort buttons above the grid; left rail = browse-by (Hot, Top Rated, Read, Unread, Discover, Categories, Series, Authors, Publishers, Ratings, Formats); 6-col grid (from screenshot) | Bootstrap 3; sort icons unlabeled | https://github.com/janeczku/calibre-web |
| Calibre-Web-Automated | calibre-web fork | GPL-3 | Magic Shelves in sidebar with emoji icons; builder = name + emoji + rules (Add rule / Add group, AND/OR) + Preview; 8-col dark grid; metadata pills on detail page; batch edit; duplicate merge | long flat sidebar; full-text search still roadmap | https://github.com/crocodilestick/Calibre-Web-Automated |
| Kavita | self-host reader/server | GPL-3 | filter builder strip: match all/any · field · comparison · value chips · Limit · Sort · Name · Save → Smart Filter pinned to dashboard or side nav; detail page tinted from cover colours; sorts incl. Random, Last Read, Time To Read | comic/series-first; dropdown-heavy | https://wiki.kavitareader.com/guides/features/filtering/ |
| Komga | self-host comics/ebooks | MIT | per-library tabs Recommended / Browse; rows Recently Added Books · Recently Added Series (count badge on cover) · Recently Updated Series; collections + read lists | comic-first; 6 per row then whitespace | https://demo.komga.org |
| BookLore → Grimmory / BookOrbit | self-host library | AGPL-3 | **closest existing thing to the target app**: Grid / Table toggle · sort · Filter in one toolbar row; sidebar Libraries / Shelves / Magic Shelves with counts; table ≈26px rows (Title, Authors, Publisher, Published, Genres, ISBN, Language, Rating★, Pages, Reviews); facet panel w/ counts (Author, Category, Series, Award, Publisher); dashboard rows Last Read / Latest Added / Discover Random; Ctrl+K; light + dark (all from screenshots) | BookLore in maintenance mode; forks fragmenting; needs files on a server, not Readwise | https://grimmory.org/ |
| Audiobookshelf | self-host audiobooks | GPL-3 | toolbar = count · Collapse Series · filter dropdown · sort dropdown; left icon rail Home / Library / Series / Collections / Authors; 6-col grid or wooden-shelf view | skeuomorphic wood; cover-only shelf view, low density | https://github.com/advplyr/audiobookshelf |
| Zotero | reference manager | yes† | 3 panes; right-click header → column picker; drag to reorder; click header = sort, again = reverse; per-column secondary sort; tag selector greys out tags absent from current view; ≤9 coloured tags on number keys; saved searches = smart collections | no covers, no shelves | https://www.zotero.org/support/sorting |
| Airtable | database | no | row height Short / Medium / Tall / Extra Tall; "Hide fields" w/ find-a-field; Space = expand record; natural-language filter box ("show blog post tasks due next week", beta) that compiles to a normal filter | generic; no book metadata | https://www.airtable.com/platform/views |
| Notion | database | no | views as tabs over one dataset; gallery grouped by status w/ collapsible headers, card = cover · title · author · % bar · action button; table = Name · Author · Status pill · Date read · Genre pills · Rating★ · Year read · Notes; per-view property visibility, filter, sort, group + sub-group | rows wrap to 2 lines; 3 cards per row; slow†; generic | https://www.notion.com/help/views-filters-and-sorts |
| Plex / Jellyfin | media shelves | Plex no / Jellyfin yes† | admin picks which recommendation rows show; Continue row always on; poster-size slider; Jellyfin books: metadata from Google Books + Open Library | books second-class (Jellyfin doc is folder rules only) | https://jellyfin.org/docs/general/server/media/books/ |
| Matter | read-later | no; API + CLI | four list styles; Co-Reader Q&A while reading | articles, not books | https://www.getmatter.com/ |
| Apple Books | store + reader | no | search = "In Your Library" block first, then store "Top Results" (rows w/ stars + price) from the same box; Home: Today's Reading timer, Continue = wide chips tinted from cover (title · format · %), Top Picks, Want to Read row; sidebar Library (All, Want to Read, Finished, Books, Audiobooks, PDFs, Samples) + My Collections; grid ⇄ list; sort Most Recent / Title / Manual; "Hide Title & Author" toggle; status under cover (NEW · 18% · Finished) | 4 covers per row; store promos mixed into own shelves; only 3 sorts; list-with-columns view not found | https://support.apple.com/guide/books/welcome/mac |
| Kindle | store + reader | no | web (read.amazon.com): left rail Library (All Titles, Books, Comics, Samples) + Notes & Highlights, Filter / Sort / view controls top-right, covers w/ title + author. PC app: sidebar All 39 / Downloaded 10 / Collections, grid ⇄ list, % and NEW ribbons on covers. E-reader filter sheet: chips with counts — Status (Downloaded 61 / Unread 81 / Read 24), Type, Collections; tag row above grid (Dec 2026) | no status/progress in web grid; 4–5 covers per row; web shot is Amazon's own composite | https://read.amazon.com/kindle-library |
| Kobo | store + reader | no | iPad Home: Recent = wide cards (cover + title + % read), then Recommended rows. Desktop app: tabs Bookstore / Library / eReader / open book; store shelf w/ stars + price button | dated desktop chrome; web library, desktop library tab and store search not found (bot check) | https://apps.apple.com/us/app/id301259483 |
| Google Play Books | store + reader | no | web library: left rail Your books 327 / Ready to Read / Purchases / Wishlist / Uploads / Samples, then **Series as sidebar entries**, each with thumb + count; 5-col covers, Sample badge; app: tabs Books · Shelves · Series, explicit "Unshelved" bucket | prices on unowned items inside own library; no sort visible; web reader not found | https://www.gadgetany.com/news/google-play-books-gets-a-redesign-on-10th-anniversary-of-play-store/ |
| Barnes & Noble Nook | store + reader | no | library header reads as a sentence: "ALL TYPES by MOST RECENT (71)" = filter + sort + count; tabs Recent / All Titles / Shelves; grid ⇄ list; progress bar under title | ≈110px rows (from screenshot); B&N site search not reachable | https://apple.stackexchange.com/questions/375594/manually-adding-books-to-nook-app-on-ipad |
| Google Books | catalogue | no | classic My Library = ~11 small covers per row; Advanced Book Search form (title, author, publisher, subject, date range, ISBN, view availability) | only old captures found (2016, 2020); current results page bot-checked | https://www.creativedrama.com/2020/05/19/teaching-theatre-online-finding-scripts-on-google-books/ |
| Literal | social catalogue | no | shelf preview = fanned stack of covers + count; "What others are reading" | sparse, 4 items per screen; site bot-checked | https://uiland.design/web/screens/literal/ |
| Goodreads | catalogue + tracker | no | All / Title / Author radio; tabs Books · Groups · Quotes · People · Listopia; "Related Shelves" w/ counts as side facet | 262px pitch, no real facets, no sort | https://www.goodreads.com/search?q=dune |
| Hardcover | catalogue + tracker | †partly; public API† | **best search page seen**: left facets (Pages / Rating / Year ranges, Author, Genres, Moods, Content Warnings, Tags, Series, Series Position, Cover Color), tabs incl. Characters · Prompts · Lists, 125px rows w/ query match highlighted, series badge "#1 of 6"; book page: spoiler-hidden content warnings, series strip, Prompts (community questions → ranked book lists) | still 125px; login to act | https://hardcover.app/search?q=dune |
| StoryGraph | tracker + recs | no | mood + pace tags on every result (genre teal, mood pink); page count · format · year · editions in one line; "Mark as owned" | ~231px cards; no facets on plain search; AI preview criticised (below) | https://app.thestorygraph.com/browse?search_term=dune |
| Open Library | open catalogue | yes† AGPL | search modes as tabs (Books · Authors · Search Inside · Subjects · Lists & Series · Advanced); facets Language / Author / Subjects / First published / Publisher / People / Places / Times; edition thumbnails inside a work row | facets were down when opened; only Relevance sort shown | https://openlibrary.org/search?q=dune |
| Amazon Books | store | no | richest facets (Format, Author, Reviews, Series, Series Status, Language, New Releases…); 7 sorts incl. Publication Date; all formats + prices in one row | 228–515px rows (measured), ads, Rufus bolted on | https://www.amazon.com/s?k=dune&i=stripbooks |
| Bookshop.org | store | no | clean 5-col cover cards | one filter (Format) | https://bookshop.org/search?keywords=dune |
| Waterstones | store | no | "You might be looking for [author page]" shortcut above results; sort + category in left rail; 4-col cards | paged (100 pages), shallow facets | https://www.waterstones.com/books/search/term/dune |
| WorldCat | library union catalogue | no | scope dropdown inside search box; facets with counts incl. Format as a tree (Book › Print 69 / eBook 12), Author, Language; Retain Filters; Save search; "also available as" edition links in each card | ≈180px cards, no covers (from screenshot); ToS wall before results | https://search.worldcat.org/search?q=dune |
| LibraryThing + **Talpa** | catalogue; NL search | no | catalogue: List / Covers / Shelves switch; display styles A–E = five saved column sets as buttons; columns cover · Title · Author · Date · Tags · Rating · Entry date. Talpa: example-query scaffold ("What's that book?" / "Give me some…"), Search Covers ("it's red"), LLM proposes → checked against bibliographic records (via search summary) | dated chrome; ≈88px rows with cover (from screenshot) | https://www.librarything.com/catalog/timspalding · https://www.talpasearch.com/ |
| Libby | library lending | no | "Inspire Me" = mad-libs sentence built from chips ("Inspire me with [fiction] for [kids] that is [swashbuckling]…") → pick one of several generated premises → 5 numbered picks, each cover + why-paragraph + Borrow; biased to available-now | canned vocabulary; one book per screen; backlash from readers/librarians | https://company.overdrive.com/2025/08/26/libbys-new-discovery-tool-helps-patrons-explore-their-librarys-digital-collection/ |
| Fable | social reading | no | "Folios" = lists curated by a named tastemaker with a face; clubs, monthly recap | phone-only; pulled all gen-AI after offensive reader summaries (Jan 2025, via search) | https://fable.co/ |
| TasteDive | cross-media recs | no; API | Like / Meh / Dislike triple; "You might also like" cover cards w/ like count + rating + blurb, genre filter beside; same engine across books, films, music | heavy type, low density; book page is a hero banner | https://tastedive.com/books/like/Dune-Frank-Herbert |
| Literature-Map | author map | no | — | see Graph views | https://www.literature-map.com/frank+herbert |

Still not reached: Barnes & Noble search results, Google Books results page, Kobo web library + store search (see Not verified).

## Search patterns
- facet rail left, results right — Hardcover, Amazon, Waterstones, Open Library, WorldCat. Range inputs for pages / rating / year — Hardcover only
- facets nobody else has: Moods, Content Warnings, Cover Color, Series Position (Hardcover); Series Status (Amazon); People / Places / Times (Open Library)
- entity tabs over one query: Books · Authors · Series · Lists · Characters · Publishers (Hardcover); Books · Quotes · People · Listopia (Goodreads); Search Inside (Open Library)
- field scope next to the box: All / Title / Author radio (Goodreads); "Items" dropdown (WorldCat)
- result = row (Goodreads, Hardcover, StoryGraph, Amazon, Open Library) vs card grid (Bookshop 5-col, Waterstones 4-col). Stores → cards; catalogues → rows
- row pitch: Hardcover 125 · StoryGraph ~231 · Goodreads 262 · Amazon 228–515. Nothing under 100px
- always in a row: cover, title, author, series position, year, rating + count. Extras: mood/pace tags (StoryGraph), pages + format (StoryGraph), edition count (Goodreads, StoryGraph, Open Library), saves (Hardcover)
- primary action in the row = split button "Want to Read ▾" (Goodreads, Hardcover, StoryGraph); StoryGraph adds "Mark as owned"
- query term highlighted in title — Hardcover
- redirect hint when query = an entity ("author page") — Waterstones
- natural-language box with example queries grouped by intent — Talpa
- sorts offered: Amazon 7; Waterstones dropdown; WorldCat Best Match; Goodreads none; Open Library Relevance only
- shelf/tag counts as pseudo-facets ("Fiction 177m") — Goodreads
- Ctrl-K global search — Hardcover, Grimmory
- one box, two result blocks: "In Your Library" first, store "Top Results" second — Apple Books Mac. The only shipped example of mine + everything in one search
- format facet as a tree with counts (Book › Print / eBook / Thesis); "also available as" edition links — WorldCat
- advanced search as a field form (title, author, publisher, subject, date range, ISBN) — Google Books
- list ⇄ grid toggle on catalogue results; "Readable only" switch — Open Library
- header tint from cover; tab labels carry counts (Reviews 513 · Editions 233 · Lists 4,660); content warnings hidden until Reveal — Hardcover book page
- plain-English filter that becomes an ordinary filter — Airtable grid (beta)

## Library view patterns
- one switcher, many layouts over the same set — Calibre (list / grid / cover browser / bookshelf, each with a hotkey: Alt+Shift+G/B/H); Notion (tabs); BookLore (grid ⇄ table, selection survives)
- row density: Reader 113px (7/screen) · Airtable Short (default) → Extra Tall · Zotero single-line† ≈28px
- column picker = right-click header (Zotero) or "Hide fields" button w/ search (Airtable); drag to reorder; restore default
- sort = click header, click again to flip; secondary sort per column (Zotero); click more headers to sub-sort (Calibre)
- sort menu labels that say the direction: "Shortest → Longest", "0% → 100%" (Reader, Sep 2026)
- sorts worth having beyond the obvious: Random w/ reshuffle (Reader, Kavita), Last Read, Time To Read, My Rating (Kavita)
- tri-state filter chips: include → exclude → off (Calibre tag browser); match all/any toggle
- tag list greys what the current view lacks (Zotero)
- saved filter = shelf: Smart Filter pinned to home/side nav (Kavita); Magic Shelf (CWA, Grimmory); saved search (Zotero); virtual library tab (Calibre); filtered view (Reader)
- field shown under cover is configurable (Calibre grid); rating badge on cover (Readwise Books); progress on cover (Readwise Books)
- group-by on a visual layout — Calibre bookshelf (author / series), Notion (group + sub-group)
- spine view: thickness from page count, hover → cover (Calibre 9) — the one new idea in years
- cover-size control: slider (Plex), prefs (Calibre), adjustable in year gallery (Readwise Books)
- shelf rows on home: admin-chosen rows + always-on Continue (Plex); user-pinned smart filters (Kavita); store rows "Short Reads", "New Releases" ranked by how many readers shelved (Readwise Books)
- status vocab converging: Want to Read / Reading / Finished / DNF + optional Interested / Paused (Readwise Books); owned is separate from status (StoryGraph)
- import triage as a flow, one book at a time (Readwise Books Quick Shelve)
- toolbar order converging: view toggle · sort · filter, right-aligned above the grid — Grimmory, Audiobookshelf, Jellyfin, calibre-web (sort strip)
- table columns people actually ship: Title · Authors · Publisher · Published · Genres · Language · Rating★ · Pages (BookLore ≈26px rows, from screenshot); cover · Title · Author · Date · Tags · Rating · Entry date (LibraryThing ≈88px)
- saved column sets as one-click buttons A–E (LibraryThing)
- facet panel with counts beside a cover grid (BookLore: Author, Category, Series, Award, Publisher)
- grid densities seen (from screenshots): Apple Books Mac 4-col · Kindle iPad 4 · calibre-web 6 · Grimmory 6 · Audiobookshelf 6 · CWA 8
- status under the cover as text (NEW · 18% · Finished) — Apple Books; % read under cover — Kindle; series # badge on cover — Grimmory
- one screen, one row per status with count (Want to Read 238 · Reading 3 · Finished 52 · DNF 13) — Readwise Books
- Continue as small chips, not full covers (Apple Books); as wide cards with % (Kobo); different card shape from Latest (Jellyfin)
- "Discover random reads" row drawn from own library — BookLore
- sidebar = collections/shelves with counts — Kindle iPad, Grimmory, Apple Books Mac; tags as a horizontal row above the grid — Kindle e-reader
- A–Z jump rail on the right edge — Jellyfin
- "Unshelved" as an explicit bucket — Play Books, Grimmory
- filter + sort + count as one sentence in the header ("ALL TYPES by MOST RECENT (71)") — Nook
- filter chips that carry counts, zero-count chips greyed (Downloaded 61 · Unread 81 · Read 24) — Kindle e-reader; counts beside every sidebar bucket — Kindle PC, Play Books web, Grimmory
- Series as sidebar entries with thumb + count — Play Books web
- density switches: "Hide Title & Author" on a cover grid (Apple Books); Short / Medium / Tall / Extra Tall rows (Airtable); ~11 covers per row at the dense end (classic Google Books)
- toolbar buttons that state their own status ("1 hidden field", "Filtered by Author", "Sorted by 2 fields") — Airtable
- column picker = searchable toggle list with drag handles, Hide all / Show all — Airtable
- gallery grouped by status with collapsible headers; action button on the card — Notion
- cover flow as a strip above the table, same selection — Calibre main window
- Recommended / Browse as the two tabs of a library — Komga
- keyboard: `/` focus search, Esc clear, Q quickview (Calibre); Space expand row (Airtable); number keys toggle tags (Zotero)

## AI librarian
Exists
- Reader global Ghostreader — chat over every word of the library, cited, agentic (tags, moves, edits metadata), skills incl. find-similar. Text Q&A, not taste. Web/desktop only
- Readwise MCP / Books MCP — Readwise's own answer to recommendations: bring your agent. Hybrid (semantic + full-text) search tool already there
- Talpa — NL "what's that book" + "give me some…"; LLM output validated against bibliographic records; cover search by colour
- Libby Inspire Me — sentence built from chips → choose a generated premise → 5 numbered picks + reason each, constrained to what you can borrow now (screens in gallery)
- Airtable — natural-language filter over a grid; the answer is a filter, not prose
- StoryGraph Preview — per-book "will you like it" text from your history; can be turned off
- Kindle Ask this Book — in-book Q&A, spoiler-bounded to your position; iOS US only at launch; authors cannot opt out
- Amazon Rufus — shopping assistant over Amazon's catalogue; present on the books results page
- Matter Co-Reader — Q&A while reading (Perplexity)
- persona apps — small App Store apps ("The Librarian": personality sliders + memory; BookVerse "AI Librarian Chat"); a hackathon project with three critic personas each with an ElevenLabs voice; ElevenReader voice chat with a book. No established product does persona + voice

Copy
- ground twice: own library (API/MCP) + a real catalogue; never show a title that fails lookup (Talpa)
- small N with a one-line why each (Libby: 5)
- two modes in one box: "from my shelves" vs "from everything" — availability-first ordering is Libby's best idea, here = already-owned first
- example prompts grouped by intent under an empty box (Talpa)
- chips that assemble a sentence, for when the user has no query (Libby)
- NL → visible filter on the table/grid, editable afterwards (Airtable): cheapest useful "librarian"
- let it act: tag, shelve, build a list (Ghostreader, Books API lists)
- spoiler boundary = reading position (Kindle)
- off switch (StoryGraph)

Avoid
- always-positive blurbs: StoryGraph users report "good match" even for books rated 1.0 or flagged outside comfort zone
- generated commentary about the reader: Fable's "roast" summaries turned offensive → all gen-AI removed
- ungrounded chat: bestseller bias, stale on new books, invented titles, opaque sourcing (NoveList's case against chatbots)
- AI as the only way in: Libby backlash was about AI inserted into a reading app; keep the plain filter path first-class
- persona before substance — nothing found showing persona/voice improves picks; treat as skin, ship last

## Graph views
- Literature-Map: authors only, no edges, no covers, no info; distance = co-readership; click = recentre. Reviewed 3/5 (Book Riot, 2011): near ring good, outer ring noise, dead end once you find a name. Fun for 30 seconds
- TasteDive: no graph at all, just a similar list — the list is the useful part
- Hardcover / StoryGraph / Goodreads: none on the pages opened
- verdict: at ~315 books a node-link graph is decoration. If built: book-level, covers as nodes, own library only, click = filter the main view. A "similar to this" shelf row and group-by do the same job cheaper. Low priority

## Gaps
- (third pass) mine + everything in one box exists once: Apple Books Mac search. No filters, no density, store rows only — the gap stands
- table + cover grid + shelves over one query, on the web, with one-key switching — Calibre does all three on desktop; Grimmory/BookLore does grid + table + dashboard on the web but only for files on its own server
- catalogue search at library density: every search UI is 125–500px per row; none offers a ≤32px sortable table of results
- one box for "mine" and "everything": owned / on-shelf state shown inline in catalogue results. Readwise Books is closest but mobile-only, US store, no web
- a librarian that knows your shelves *and* is allowed to say no — grounded, cited, catalogue-validated, with reasons. Ghostreader has the library, Talpa the validation, Libby the format; nobody has all three
- books as first-class inside Reader's data: status / rating / favourite / publish-date sorts on EPUBs. Readwise's answer is a separate mobile app

## Not verified
- from memory, no page opened: Calibre / Zotero / Open Library / Jellyfin licences; Hardcover open-source status + API; Zotero ≈28px row; Notion speed; typeahead-with-covers (not tested anywhere — no typing done)
- search-result summaries only, source page not opened: Talpa internals (Claude + ChatGPT, validation sources); StoryGraph Preview complaints + local-processing claim; Fable AI removal; Kindle Ask this Book details; Plex poster slider / Recommended rows; BookOrbit as successor vs Grimmory fork; persona apps; Hardcover "match score 0–100%" and "AI librarian" (App Store listing)
- third pass, now seen as real web/desktop UI: Kindle web library + Kindle for PC + Cloud Reader reading view + e-reader filter sheet; Play Books web library; Apple Books Mac home, search, sort menu; Kobo Desktop (store tab only); Nook app library; Google Books (old My Library + Advanced Search); Notion gallery + table; Airtable hide-fields, views sidebar, row height, gallery; Komga home; WorldCat results; TasteDive similar list; Literal explore; Fable home; Bookshop.org (deals grid, not search)
- third-party captures (review sites, forum posts), several years old: Kindle Cloud Reader, Kindle for PC, Kobo Desktop, Nook, Google Books, Apple Books sort menu → layouts may have changed
- now seen (screenshot or doc), moved out: Apple Books Mac + iPad (Apple guide + store listing), Kindle iPad library, Kobo iPad home, Play Books shelves, Readwise Books library, BookLore grid/table/dashboard (README gif frames), Grimmory, calibre-web, CWA, Kavita filter UI, Audiobookshelf library, LibraryThing catalogue, Libby Inspire Me screens, Zotero 7 window, Jellyfin home/library
- seen only as store-listing or marketing art, not a raw app capture: Apple Books iPad, Kindle iPad, Kobo, Play Books, Readwise Books, Matter, Airtable NL filter, Plex. Kindle tags = one blog's photo of a device
- still no usable image: Barnes & Noble search results, Google Books current results page (bot check), Kobo web "My Books" + store search + desktop library tab, Apple Books Mac list view with columns, Play Books web reader, calibre content-server UI (9.10 redesign reported by 9to5linux; its image was a desktop shot), Plex support (403), Rufus critique (paywalled)
- Bookshop.org search results: seen live on the first pass, retake bot-blocked → gallery has a deals list page instead
- demos not entered (login needed): Kavita, Komga, Audiobookshelf → nothing measured live for self-hosted apps
- px figures: Amazon from DOM; Goodreads / Hardcover / StoryGraph / Waterstones off own 1440×900 captures (±5px); BookLore ≈26px, LibraryThing ≈88px and all grid column counts are estimates from downscaled screenshots
