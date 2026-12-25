Reader's design language, pulled from the live web app (read.readwise.io, 2026-12-22, light theme, 1440×900). Raw: `reader-tokens.json` (553 CSS variables + 252 dark overrides, 9 font faces). Shot: `reader-library-light.png`.

## In one line
Linear-style neutral UI: Inter on a cool blue-grey ramp, one blue accent, hairline dividers, almost no borders or shadows, 4px radii. Calm and well made; the problem is spacing, not style.

## Type
| role | face | notes |
|---|---|---|
| UI | Inter VF (100–900) | everything outside the reading pane |
| reading | Source Serif 4 VF | default body + titles in a document, 20px / 1.6 |
| mono | Roboto Mono VF | code |
| alt | Public Sans VF | loaded; where it is used not checked |

Scale (root 16px): xs 11 · sm 12 · base 14 · lg 16 · xl 20. Line heights 16 · 18 · 20 · 24 · 25. Weights 300 / 400 / 500 / 600 (bold = 600, never 700 except count badges). Tracking tightens with size: −0.017em … +0.005em (`--ls-6…11`).

| element | size / weight | colour |
|---|---|---|
| row title | 16 / 600, lh 20 | text-primary |
| row description, author, time | 14 / 400, lh 20 | text-secondary |
| row date | 12 / 400 | text-secondary |
| tag chip | 13 / 500, h 20, pad 0 6, r 4 | text-primary on alpha-200 |
| sidebar item | 14 / 400 (450 bottom nav), h 28, r 4 | active = alpha-200 fill |
| sidebar count | 10 / 700 | neutral-60 |
| header tab (LATER / ARCHIVE) | 12 / 600 uppercase | active tab underlined |
| panel subheading (SUMMARY) | 12 / 500 uppercase | text-secondary |
| metadata row | 14 / 400, h 32 | name secondary, value primary |

## Colour
Neutral ramp, cool (hue ≈ 210°), 23 steps `--neutral-00…100`:
`#000000 · 05 #0c1117 · 10 #151c23 · 15 #1f272f · 20 #28313b · 25 #333c46 · 30 #3e4853 · 40 #545f6b · 45 #616c77 · 50 #6e7883 · 60 #88929c · 65 #959faa · 70 #a2acb7 · 80 #c1c7ce · 85 #d1d5d9 · 90 #e0e3e6 · 95 #f0f1f2 · 97 #f8f9fa · 100 #ffffff`

| semantic | light | dark |
|---|---|---|
| background-primary (list, reader) | neutral-100 `#fff` | neutral-10 `#151c23` |
| background-canvas (sidebars) | neutral-97 `#f8f9fa` | neutral-07 `#10161d` |
| background-elevated | neutral-100 | neutral-20 `#28313b` |
| text-primary | neutral-20 `#28313b` | neutral-90 `#e0e3e6` |
| text-secondary | neutral-45 `#616c77` | neutral-65 `#959faa` |
| text-tertiary | neutral-60 `#88929c` | neutral-50 `#6e7883` |
| border-primary / secondary | neutral-80 / 90 | neutral-65 / 20 |
| interactive (links, unread dot, focus) | blue-50 `#2d75e5` | blue-70 `#76b2ed` |
| hover / active fills | `rgba(40,49,59, .03 .06 .09 .12 .15)` = `--u-alpha-100…500` | `rgba(110,120,131, .10…30)` |
| highlight | `hsl(50 100% 50% / 15%)`, underline at 100% | same |

Hues, 10 steps each (10–90 + 97), 50 = base: red `#d8403a` · orange `#c74e1e` · yellow `#a4780e` · green `#318835` · teal `#008692` · blue `#2d75e5` · indigo `#8059e4` · purple `#b543d0`. Only blue, red (danger), green (success) and yellow (highlight) show up in the library; progress bar is a blue → purple gradient.

## Space, shape, depth
- Spacers (`--spacer-1…10`): 2 · 4 · 8 · 12 · 16 · 20 · 24 · 32 · 40 · 48
- Radius: 4 (chips, nav items, list thumbnails) · 6 (toast) · 8 (cards) · 30 pill (count, action buttons)
- Shadows `--shadow-100…400`: 1px ring `rgba(60,64,67,.05)` + soft drop (1 / 1.5 / 3 / 5px). Used on floating things only; the layout itself is flat
- Dividers: 1px `neutral-90`, and in the list the progress bar doubles as the row divider
- Motion: panels 0.2s; theme switch instant

## Layout (the density problem, in numbers)
- 3 panes: left nav 240 · list (flex) · right info 400 default (mine is dragged to 666), min 296
- Header 65 high
- List row: **113px high**, pad 17 top/bottom, 32 left; thumbnail 62×62; 3 text lines (title · description · meta + tags)
- At 900px tall → **7 documents on screen**. Zotero/Airtable row ≈ 28px → ~28 in the same space; a Calibre cover grid at 120px covers → ~40
- Home cards: 208 wide (`--document-card-width`), radius 8
- List is 534px wide of 1440 → 37% of the window shows the library; the rest is nav and one document's metadata

## What to keep / change for my front-end
Keep: Inter + Source Serif pairing, the neutral ramp, alpha fills for hover, 4px radii, flat layout, tag chips.
Change: row height 113 → 28–32 (one line: title · author · tags · progress · date), cover grid mode, list takes the full width, columns sortable, filter bar always visible, right pane on demand only.
Class hooks for a CSS density experiment (GEN-168): `_listRoot_`, `_row_`, `_previewImage_`, `_titleRow_`, `_contentRow_`, `_infoRow_`, `_description_`, `_tags_`; row height is also set in JS (`--document-list-item-height_js: 113px`) → list is virtualised, so CSS alone will likely leave gaps.
