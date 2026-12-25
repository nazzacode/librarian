A/B list: design choices that can be flipped live. Aa → More. Choices are kept in this browser. When one wins, tell me and I make it the default and delete the loser.

## There now
| Choice | Options | What to look at |
|---|---|---|
| Light | Flat · Lit | Lit: the middle book is brightest and the rest fall away into shade, with a soft glow behind the shelf |
| Books | Thin · Thick | Thick: each leaning book shows a page edge |
| When left alone | Stay · Fade | Fade: after 30 seconds without input everything but the shelf, title and quote fades out, like a screensaver; any movement brings it back |
| Quote | Italic · Large · Ruled | How the quote under the middle book is set, so it stands apart from the blurb |
| Position | Line · Count · None | The thin line with "9 / 279" under the shelf, the count alone, or nothing |

## Ideas for the Carousel as a showpiece (not built)
- A floor: a faint reflection or contact shadow line under the books, so they stand on something
- The section or era named large and faint behind the shelf as you move through it ("1850s", "Russia")
- Books with real depth (spine visible on the leaning side, drawn from the cover's edge colour)
- Slow drift: the whole shelf breathes a few pixels; the middle book tilts slightly towards the pointer
- Chrome only on demand: top bar and bottom bar appear when the pointer nears them
- Top left: wordmark only; the sidebar button appears on hover

## Proposed next tests (not built; say which you want)
1. **Sidebar or none.** A: floating sidebar (now). B: no sidebar; shelves live only in the names row and the bottom bar's type-to-jump.
2. **Names row as a tree.** A: one row (now). B: the row plus the level above and below it (Literature above; its subjects below), your idea.
3. **Controls.** A: the bracketed bar (now). B: one "Options" button opening a single panel. C: no bar; options only from the bottom bar ("sort by added", "books only").
4. **Shelves view rows.** A: fanned strips (now). B: flat spines-out rows, no fan, more books per row. C: two rows per section.
5. **Grid hover.** A: action strip on the cover (now). B: nothing on the cover; actions only in the book panel. C: a single "..." that opens a menu.
6. **Book panel.** A: floating at the side. B: centred (now default). C: the page slides left and the book takes the right half.
7. **Quote.** A: under the middle book only (now, Carousel). B: one line under the names row. C: off everywhere except the book panel.
8. **Bottom bar.** A: fixed at the bottom (now). B: directly under the shelf. C: hidden until you press `/`.
9. **Covers.** A: soft corners, thin outline (now). B: no outline, soft shadow. C: spine edge drawn on the left of each cover.
10. **Typography.** A: Newsreader titles, Inter labels (now). B: all serif (EB Garamond), small capitals for labels, after the Auden site. C: all Inter.
11. **Density on Home.** A: one shelf (now). B: shelf plus a second, smaller row of "next shelf" peeking below.
12. **Bookshop.** A: a list (now). B: the same Carousel and Grid as your own shelves, with unowned books outlined.

## Decided
- Controls: words, no icons · Sidebar: floats, pinned turns it into a pushing sidebar · Title: above the shelf by default, a Show switch
- Paper: warm by default, white as a setting under the sun button · Groups in Grid: run on
- Corners: soft (4px) · Controls: between brackets · Graph: words only · View names: Browser, Shelves, Grid, Table, Graph
- Flow glides on hover → no (wheel instead) · Generated titles on covers → off by default · Quote: one switch, stays in view · Progress: thin line by default
