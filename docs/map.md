How the Map decides what is joined to what.

- Every pair of books gets a closeness score: for each subject they share, add a weight that is higher the rarer the subject is in the library (a shared `fabian` counts for much more than a shared `politics`); add 2.5 if they have the same author. Ratings and personal tags (todo, shortlist, fave) count for nothing.
- Each book is joined to its three closest books, if the score is above 2.2. Those are the lines.
- Books start near others from the same shelf and then settle: joined books pull together, all books push apart a little.
- Hover a book: it and everything joined to it are named, the rest fade. Click: the graph gathers round it. Click it again: it opens.
- "Near this on your shelves" on a book page uses the same score (top seven above 2).
- Code: `kin()`, `related()` and `map()` in `app/app.js`.

Known weak points: books with few tags float alone; nothing shows unjoined-but-nearby books beyond their position; no clusters or labels for regions.
