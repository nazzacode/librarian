How long drawing takes, and why. Measured 2026-12-25 in a headless browser at 1440 × 900, on libraries made by repeating the sample one: `python3 tests/big.py 3000 data/big3000`, then `tests/speed.js` in the console. Milliseconds of script and layout, the middle of five; before → after. A change = a tag added to one book.

| | One change, 300 | One change, 3,000 | Elements in the page, 3,000 |
|---|---|---|---|
| Carousel | 26 → 8 | 166 → 11 | 10,788 → 245 |
| Shelves | 42 → 13 | 283 → 13 | 22,971 → 1,593 |
| Grid | 33 → 3 | 253 → 13 | 19,355 → 409 |
| Grid by author | 36 → 4 | 247 → 5 | 19,470 → 398 |
| Table | 67 → 4 | 620 → 7 | 42,185 → 528 |

Before and after were run one after the other on a machine busy with other work; on a quiet one both are about half.

## How
- `app/window.js`: the grid and the table are lists of items. The lines from three quarters of a screen above to three quarters below exist; the rest is empty space of the right height. The Carousel and the rows of Shelves make a cover when it comes near the middle and drop it when it leaves
- `refresh()` in `app/app.js`: a change to a book makes that book's line again, and the counts. The page is not redrawn, so scroll and the open shelf stay where they are
- Titles are prepared for sorting once each

## Still slow with thousands
- The whole library is one file, read at the start: 2.2 MB for 3,000 items with one highlight each, more with many
- The graph shows the first 240 books only
