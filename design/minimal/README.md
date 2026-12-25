Minimal interfaces outside book sites: what they measure as, and the rules they share.

Captured 2026-12-23 in headless Chrome at 1440x900. Numbers come from computed styles read with page JS over the whole document, not from eyeballing. The screenshots belong to the sites and are not included.

How to read the numbers:

- "Text colours" counts distinct computed colours on visible text, weighted by character count. White text on dark tiles is counted, so a site with dark promo tiles scores higher than it looks. I list the colours that carry most of the text.
- "Borders / shadows / fills" are counts of visible elements that have one, next to the total number of visible elements, so 5/607 means 5 of 607 elements have a visible border.
- "Controls" is the count of visible buttons, inputs and selects in the whole page.
- Hover was measured two ways: by reading `:hover` rules out of the stylesheets, and by moving the mouse over one element and diffing computed styles. Where the live test showed no change and the stylesheet was unreadable, it says not measured.

## (a) Sites

### Type and colour

| Site (page) | Body font, size | Sizes carrying most text | Weights | Text colours | Largest heading |
|---|---|---|---|---|---|
| jackandjill.ai (home) | Diatype sans, 16px/24px; headline in a serif (Marist) | 16, 12, 24, 14 | 400, 500 | One ink `#100f0f`, used at 100% and about 62%. 7 computed values, all the same ink at different alpha | 72px, weight 400, serif, letter-spacing -1.8px |
| are.na (explore, editorial) | Areal sans, 12.5px on explore, 16px on editorial | 12.5, 16, 19.2, 24 | 400, 700 | `#696969`, `#333`, black. 3 on explore | 32px; page title is 24px |
| teenage.engineering (store) | te-20 sans, 19.1px, weight 300 | 19.1 for nearly everything, 9 and 13 for small labels | 300, 100 | Black and one grey `#767676` | none; product names are 19.1px like everything else |
| ia.net (blog index, Writer) | iA Sans, 22px/36px base, 16.5px in tiles | 16.5, 16, 20.8, 24.4 | 400, 700 | Ink `#1a1a1a` plus white on dark tiles. 10 computed on blog page | 57px, weight 700 |
| press.stripe.com (home) | Serif display 52px, mono 11px labels, sans 14px | 52.6, 11, 14, 35 | 400, 500 | Ink `rgb(25,23,21)` at 100% and 78%, cream on dark. 4 total | 137px, weight 300 |
| culturedcode.com/things | System sans, 18px/25px | 18, 20.25, 15.2 | 400, 700 | Ink `#303336`, `#44474b`, then a run of blue-greys. 14 computed | 36px, weight 700 |
| kinfolk.com (home) | Sans 15px for labels, serif 32px for decks | 15, 32, 13, 60 | 400 only | Black and white. 2 total | 50px, weight 400, serif |
| vercel.com/geist (intro, table) | Geist Sans, 14px in UI, 16px in prose | 14, 16, 20, 24 | 400, 500, 600 | `#4d4d4d` (most text), `#171717` (headings), `#8f8f8f` (hints). 3 greys | 40px, weight 600, letter-spacing -2.4px |
| rauno.me (home, /craft) | Custom sans, 13px and 14px on /craft | 13, 14 | 400, 500 | `#171717` and black at 56% on light cards; light equivalents on dark cards. 4 computed | none on /craft |
| paco.me (home) | Sohne sans, 16px/28px | 16, 14, 17 | 400, 500 | `#3a3a3a` and black. 2 total | 16px, weight 500. Headings are body size |
| mymind.com (home) | Inter 20px, serif headline | 20, 42, 54, 96 | 400 | 19 computed. Not restrained | 140px, weight 400, serif |
| cosmos.so (explore) | One custom sans, 14px and 16px | 14, 16, 20 | 400, 500 | Near-black, a mid grey and a darker grey (given as lab values). 3 that matter | 20px, weight 400 |
| cosmos.so/public-work | Same system | 14, 16 | 400, 500 | Same 3 | 20px |
| linear.app (/now, /changelog) | Inter Variable, 15px in lists, 17px/27px in articles | 15, 13, 14, 20 | 400, 510, 590 | Dark theme: `#f7f8f8`, `#8a8f98`, `#62666d`, and `#d0d6e0` for article body. 3 greys per page | 48px, weight 510 |
| apple.com/store | SF Pro Text, 17px/25px | 12, 14, 17, 28 | 400, 600 | `#1d1d1f` and `#6e6e73` carry almost everything; 21 computed, the rest seasonal colour | 80px, weight 600 |

### Layout and chrome

| Site | Content width | Collection grid | Borders / shadows / fills (of visible elements) | Corner radius | Controls |
|---|---|---|---|---|---|
| jackandjill.ai | Text spans 41 to 1397px; prose column 624px | Card row 48px gap; logo row 16px gap | 5 / 6 / 50 of 607. Fills are one warm off-white `rgb(235,233,225)` and black buttons | Full pill on buttons, 4px elsewhere | 19 |
| are.na | 1310px grid, 65px side margins | Explore: 4 across, item 316px, column gap 15px, row gap 45px. Editorial: 2 across, 65px both ways | 6 / 0 / 19 of 241. One fill `#f7f7f7` | 3px | 1 (explore) |
| teenage.engineering | 1308px, 66px side margins | 2 across, item 647px, column gap 15px, row gap 33px. 149 items on one page | 0 / 0 / 155 of 2002. The only fill is the `#f5f5f5` tile behind each product photo | 0 on tiles | 133 (one "add to cart" per tile) |
| ia.net | Nav 1136px; mosaic runs full width | 2 across mosaic, 15px gap both ways | 7 / 13 / 69 of 446 | 12px tiles, 6px small, pill buttons | 17 |
| press.stripe.com | Full bleed, 9px side margins | Horizontal title strip, 72px gap between titles | 36 / 1 / 13 of 890. Borders are 1px at 52% ink | 8px on the stage, 40px on pills | 38 |
| Things | 900px grid, text spans 980px | 2 across quotes, 18px gap; 4 across product cards, 18px gap | 2 / 10 / 17 of 458 | 18px cards, 3 to 6px small | 3 |
| kinfolk.com | Full bleed | Blocks stack full width, 20px column gap where there are columns | 12 / 0 / 57 of 978. Borders are 1px and 2px solid black rules | 2px, on 3 elements only | 7 |
| Geist | 1220px frame, 862px prose column, 219px sidebar | Not a collection page. Table: header row 36px, body rows 40px, cell padding 10px 8px | 25 / 10 / 22 of 482. Border `#ebebeb` 1px | 6px | 10 |
| rauno.me/craft | Full bleed, 13px side margins | 3 column masonry of cards. Gap not measured (absolute layout); about 8px by eye | 85 / 0 / 108 of 654. Every card: white fill, 1px `#e8e8e8` border | 12px cards, 8px inner | 0 |
| paco.me | 640px column, centred | No grid. Three text columns of links | 0 / 0 / 3 of 82 | none | 0 |
| mymind.com | 1244px | Marketing page, no real grid measured | 15 / 4 / 33 of 852 | 100px pills, 16px cards | 0 |
| cosmos.so/explore | 1378px, 32px side margins | 5 column masonry, item 246px, column pitch 280px so about 33px gap. Vertical gap not measured. Featured row 32px gap | 43 / 11 / 78 of 946. Borders 1px at 12% ink | 3px on images, pill on chips | 85 |
| cosmos.so/public-work | Full bleed | Wall of images, no captions. Gap not measured | 8 / 5 / 70 of 853 | 3px | 106 (each image is a button) |
| linear.app/now | 1280px, about 78px side margins | 3 across, item 384px, 64px gap both ways | 19 / 6 / 6 of 452 | 5px on images | 6 |
| apple.com/store | Full bleed scrollers, 980px footer text | Horizontal card rows, 420px cards | 7 / 159 / 178 of 2679 | 28px cards, pill buttons | 41 |

### Navigation, current item, hover, and what to steal

| Site | Navigation | Current item | Hover | Worth stealing |
|---|---|---|---|---|
| jackandjill.ai | Fixed top bar 68px, transparent, no bottom border. Five plain text links at 16px, weight 400, in 62% ink. Two buttons at the far right | Full ink instead of 62% ink. Same weight | Colour only, 0.15s. Stylesheet hover rules touch border-color, background-color, color | One ink at two strengths. One serif headline against a plain sans. All colour sits inside the product shots, none in the chrome |
| are.na | Fixed bar 55px: logo mark, a search field that is just placeholder text, two small buttons. Filters are two short text lists under tiny "View" and "Sort" labels | Weight 700 plus a small bullet before the word. No background | Link goes `#333` to black and a `#dedede` border appears. No transitions at all on the page | Filters as plain word lists. Row gap three times the column gap, so the caption belongs to the image above it. Captions 12.5px grey, centred, one line |
| teenage.engineering | Top row of words with pictograms, weight 100. Category filter is one row of words | Black; the other categories are `#767676`. Same size, same weight | Stylesheet: underline and opacity. Live test showed no change (not confirmed) | One type size for the whole grid. Image on a pale tile, two short lines under it, nothing else. Count ("149 products") right-aligned in the filter row |
| ia.net | Breadcrumb at left ("iA / Blog"), two dropdown words and a menu icon at right. 17px | Weight 700 plus the one accent colour (cyan `rgb(0,195,255)`) | Colour 0.2s. Stylesheets not readable, rules not measured | Breadcrumb as the whole header. A single accent colour used only for "you are here" |
| press.stripe.com | Mono 11px uppercase labels in the corners, bracketed like `[ CART 0 ]`. Book titles themselves are the navigation | Not distinguishable by computed style on the nav list; the current title is the one centred in the strip | Opacity only, 0.14s | Tiny mono uppercase for all chrome so it recedes behind the covers. Hairlines at about half ink strength instead of grey |
| Things | Static bar 88px, three links at 15px weight 600 | Full ink; others are the same ink at 50% | Background colour on buttons | Narrow 900px column. Current vs other done by alpha of one ink |
| kinfolk.com | Wordmark at left, a two-line menu icon at right. Everything else is behind the icon | Not measured | Opacity 1 to 0.4, about 0.4s | Black, white, one weight. Section heads are a serif line with a single black rule under it and "View All" at the right end |
| Geist | Sticky top bar with search, left sidebar 219px of 40px rows, group labels in darker ink | A light grey fill behind the row (seen on the Introduction row). Weight unchanged at 400 | border-color and background-color, 0.15 to 0.2s. Table row hover: no change measured | The table: 14px, header weight 500 with one rule under it, no row lines, no zebra by default, last column right-aligned. Sidebar with no icons, no counts, no chips |
| rauno.me | None. A strip of small tick marks at the top stands in for sections | The current tick is filled yellow | Card footer goes `#f3f3f3` to `#ededed` | Card with title at top-left and date at top-right in 13px, content below, one optional full-width text button at the bottom |
| paco.me | None. The page is the index | n/a | Underline colour fades, 0.24s | Lists of links with a one-line description under each. Section labels at 14px in the same grey as body. Headings at body size |
| mymind.com | Fixed bar, three words with coloured dots | Not distinguishable | Colour and background | Little, for this project. It is the counter-example: coloured outline pills, 19 text colours. It reads as "soft" rather than minimal |
| cosmos.so/explore | Sticky bar 92px: three words, a wide rounded search field, log in / sign up. Category row of words under it | Top nav: near-black vs grey, same weight 500. Category row: pale grey pill behind the current word | Stylesheet: background-color, color, opacity, scale. Live test showed no change (not confirmed) | Images with no captions at all in the main grid; text appears only on the curated row. 3px radius. Search field with no border, just a pale fill |
| cosmos.so/public-work | Floating search pill over the wall | n/a | Opacity fade, 0.2s | The extreme case: images only, edge to edge, zero metadata until you click |
| linear.app/now | Fixed bar 73px with 1px bottom border at 8% white. Links 13px weight 400 grey. Filter row of words under the page title | Lighter colour only (`#f7f8f8` vs `#8a8f98`). Same weight, no underline, no pill | Nav: colour lightens and an 8% white fill appears. Card: a small arrow fades in and slides 2px | Card anatomy: image, 20px title, two lines of grey description, one line of dimmer meta, 64px between cards. Filter row and search share one line under the title |
| apple.com/store | Bar 44px, 12px links at 80% black | Not measured | Colour 0.3s. Stylesheets not readable, rules not measured | Category row: object photo with a 12px label under it, no box. Two greys carry all the copy |

Not captured: mubi.com (returned 503 to the headless browser). read.cv, things app screens, readymag examples: not attempted. `public.work` now redirects to `cosmos.so/public-work`, so it is the same design system as Cosmos.

## (b) Rules they share

Each rule is written so it can be applied directly in CSS. "Supports" lists the sites where the measurement backs it.

1. **One ink, two strengths, and at most one more.** Define `--ink` and use it at 100% for titles and at roughly 60% for everything secondary. A third, dimmer step (about 40 to 45%) is allowed for meta only. No fourth. Supports: jackandjill (100% / 62%), Things nav (100% / 50%), Stripe Press (100% / 78%), paco (2 colours), Kinfolk (2), teenage.engineering (2), Geist (3), Linear (3), Cosmos (3), are.na (3).

2. **No hue in the chrome.** Text, lines, fills and controls are neutral. Colour comes only from the content images (covers). If you need one accent, use exactly one and only for "you are here". Supports: jackandjill (all colour is inside product shots), are.na, teenage.engineering, Kinfolk, Linear, Cosmos, paco; iA uses a single cyan for the current item only. Counter-example: mymind's coloured pills.

3. **Two weights: 400 and 500.** Never 700 for emphasis in lists or nav; 600 or more only on a page title, if at all. Supports: jackandjill (400/500), Cosmos (400/500), rauno (400/500), paco (400/500), Linear (400/510), Kinfolk (400 only), teenage.engineering (300/100). Exceptions: are.na uses 700 for the current filter; iA and Things use 700 headings.

4. **Three or four font sizes for the working UI, and item titles are not bigger than body.** A typical set: 13 or 14px for meta, 15 or 16px for body and item titles, one size around 20 to 24px for section heads, one large size for the page title. Supports: teenage.engineering (19.1px for name, price and nav alike), paco (headings are 16px), rauno (13/14 only), Cosmos (14/16/20), Geist (14/16/20/24), Linear lists (13/14/15/20), are.na explore (12.5px for all metadata).

5. **Mark the current nav item by ink strength only.** `color: var(--ink)` for current, `color: var(--ink-60)` for the rest. Same weight, no underline, no background, no border. Supports: jackandjill, Linear (top nav and filter row), teenage.engineering (category row), Things, Cosmos top nav. Variants: are.na adds weight 700 and a bullet; iA adds weight and its accent; Geist and Cosmos's category row use one pale grey fill. Nobody uses a coloured pill.

6. **Filters and views are a row of plain words, not chips or buttons.** Inline text links, 16 to 24px apart, current one darker. Put the count at the right end of the same row if you need it. Supports: are.na (View / Sort word lists), teenage.engineering (category row plus "149 products"), Linear (All / Changelog / ...), Cosmos (category row), Kinfolk (section labels).

7. **No shadows on items in a collection.** `box-shadow: none` on covers, cards, rows. Supports: are.na (0 shadows on the page), teenage.engineering (0), Kinfolk (0), rauno (0), paco (0); jackandjill (6 of 607 elements), Linear (6 of 452), Stripe Press (1). Exceptions: Things and Apple use soft shadows on product cards, and both read as heavier.

8. **Separate with space first; if a line is needed, one 1px hairline in a single colour.** Use the ink at 8 to 12% alpha, or one light grey (`#ebebeb` on white). Do not box things on four sides unless the box is the item. Supports: Geist (`#ebebeb`), Cosmos (12% ink), Linear (8% white), jackandjill (12% ink), are.na (`#dedede`, `#ededed`), Stripe Press (52% ink, on a tinted background). Fewest lines: paco (0), teenage.engineering (0).

9. **At most one fill colour, a couple of percent off the page.** For image tiles, search fields or a hovered row: `#f5f5f5` to `#f7f7f7` on white, or a warm equivalent. Nothing darker, nothing tinted. Supports: teenage.engineering (`#f5f5f5` tiles, the only fill), are.na (`#f7f7f7`), Geist (`#fafafa`), jackandjill (one warm off-white), rauno (`#f3f3f3`), Cosmos (one pale grey).

10. **Grid: tight columns, loose rows, caption directly under the image.** Column gap about 15 to 32px; row gap two to three times that when there is a caption (are.na 15 / 45, teenage.engineering 15 / 33), or equal and large when the card is self-contained (Linear 64 / 64, are.na editorial 65 / 65). Caption is one or two lines in the small size and the secondary ink. Supports: are.na, teenage.engineering, Linear, Cosmos (about 33px columns).

11. **Small radius or none on images.** 0 to 5px. Covers should keep square corners or 2 to 3px. Supports: teenage.engineering (0), Kinfolk (0 to 2), are.na (3), Cosmos (3), Linear (5). Larger radii (rauno 12, iA 12, Things 18, Apple 28) appear only on sites that put content inside cards, which is the look to move away from here.

12. **Side margins are generous and fixed; prose is narrow.** Page padding of 32 to 78px at 1440 wide (Cosmos 32, jackandjill 41, are.na 65, teenage.engineering 66, Linear 78). Any running text is capped at about 620 to 640px (jackandjill 624, Linear 624, paco 640), with Geist the widest at 862.

13. **Hover changes one property, quickly, and never moves the layout.** Either colour (ink-60 to ink) or opacity, 0.1 to 0.2s. No lift, no shadow, no scale on the item. Extra controls may fade in on hover instead of being visible all the time. Supports: Stripe Press (opacity, 0.14s), Kinfolk (opacity to 0.4), Linear (colour 0.1s; an arrow fades in on cards), jackandjill (colour 0.15s), paco (underline colour 0.24s), rauno (one fill step), are.na (colour, no transition at all).

14. **Few persistent controls; search is a quiet field, not a toolbar.** Counted visible controls: paco 0, rauno 0, are.na explore 1, Things 3, Linear 6, Kinfolk 7. Search is placeholder text with no border (are.na) or a pale borderless field (Cosmos, Linear). Secondary actions sit behind a single menu icon (Kinfolk, iA) or appear on hover (Linear).

15. **Tables: one rule under the header, nothing between rows.** 14px text, header weight 500 in the same grey as the cells, rows about 40px, cell padding about 10px 8px, numeric or last column right-aligned, no zebra, no vertical lines. Supports: Geist table (measured). Only one site had a real table, so treat this as one good example rather than a consensus.

## (c) What they never do

- Coloured tag chips or coloured category labels. Where tags exist they are plain grey words. (mymind is the one exception and it looks busier for it.)
- A filled or coloured pill for the current nav item. The strongest marker seen is one pale grey fill (Geist, Cosmos).
- Icons beside every sidebar or nav item. Geist shows icons only for brand logos; the rest are words.
- Counts or badges next to nav items. The one count seen (teenage.engineering, "149 products") is plain text at the far right.
- Drop shadows, lift or scale on grid items at rest or on hover.
- More than one accent colour, or any gradient, in the chrome.
- Bold (700) inside lists, captions or table cells.
- Uppercase letter-spaced labels as a general style. Stripe Press uses them, but for every piece of chrome consistently and at 11px; nobody mixes them with normal-case labels.
- Vertical divider lines between columns, or a visible border on the sidebar. Geist is the only one with a sidebar rule, at `#ebebeb`.
- Zebra striping or row borders by default in tables.
- Star ratings, progress bars or status dots on collection items. Items show an image and one or two lines of text.
- Toolbars of small icon buttons above a collection. View and sort are words (are.na) or absent.
- Text over images in the grid. Captions sit below, or are missing entirely (Cosmos, Public Work).
- Tinted backgrounds per section. One page background throughout; Stripe Press and jackandjill use a single warm off-white and hold it.

## Added 2026-12-23: Fate and the Individual (auden-english-135.netlify.app)
The site remembered (Auden's 1941 Michigan course). Measured: page `#fcfaf5` (cream), ink `#2a2722` (brown-black) with two lighter steps `#4a453c`, `#6f675a`; body EB Garamond 17.5–18px / 26px; display Cormorant Garamond 88px, weight 400; small capitals for navigation; a thin rule under each line of verse marking its metre. Taken into the app: Lab → Paper → Warm uses these page and ink colours (and a brown dark mode); Aa offers EB Garamond and Cormorant Garamond.
