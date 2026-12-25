Design review, 2026-12-23, after pass 9. My opinions, from looking at screenshots of each view at 1440×900. Ordered by how much each hurts.

## What is working
- Home as one flow: one upright book, the rest leaning away, a title under it. It is the only screen that feels calm
- Covers with nothing printed under them
- Find books: one input, one list. The plainest page and the best

## What is not right, and what I would do
1. **Too many type sizes and greys.** Headings 38px, quotes 17px italic, captions 13/14/15/16px, three greys. The reference sites use three or four sizes and two inks. → One scale: 13 / 15 / 24 / 38. Two inks plus one faint.
2. **Section pages carry four stacked bars**: heading + controls, subject row, quote, then books. → Subjects move into the Filter menu; the quote goes under the middle book only. Leaves heading + books.
3. **Controls read as loose words.** Five words of the same weight as everything else. → Either one "Options" button that opens a single panel (view, filter, sort, show, size), or keep the bar but set it in small capitals-free 12px with the current values darker. I would do the single panel.
4. **Book page is a form.** Title, links, tags, a paragraph, eight facts in a row, thumbnails, then highlights. → Three blocks with space between: who and what (cover, title, author, year, kind); the blurb; the notebook. Facts shrink to one faint line. Tags and nearby books go behind "More".
5. **Sidebar and content have no relationship.** Same white, no edge, different left margins from the top bar. → Either a faint tint for the sidebar or drop it and put shelves in the Home carousel only.
6. **Grid looks like a shop.** Even rows of same-size covers with shadows. → Smaller covers, more space between rows, no shadow at rest (shadow only on hover), or remove Grid and let Flow and Table carry it.
7. **Covers without art** (12 articles): a tinted board with a title band. Acceptable, not good. → Fetch the article's first screen as an image, or draw a consistent typographic cover in one ink.
8. **Three kinds of motion** (fly-in, slide, turn-over) with three timings. → One easing and two durations everywhere; fly-in only for search results.
9. **Top bar is nearly empty** (two words, two icons) yet takes 68px. → Fold Library / Find books into the sidebar head and remove the bar, or shrink it to 48px.
10. **Dark mode and sans mode are untested by eye.** Sizes shift in sans.

## If I could only do three
2 (strip the section pages), 3 (one options panel), 4 (book page in three blocks).

## Home: options
1. One shelf at a time with the fading row of names (now). 2. Stacked strips (Show → One shelf off). 3. Flow only: quote off, sidebar hidden.

## Calibre's cover browser, from memory
One row; the plain wheel and arrow keys move it; click brings a side cover to the middle; nothing moves on hover; title under the middle cover.

## Animation list
Done: books fly in on a new set; shelves slide sideways; idle leafing; book turns over. Next: covers travel on re-sort; one easing everywhere.
