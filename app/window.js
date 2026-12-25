/* Only what is near the screen is in the page. A grid or a table of any length is a list of items; the rows a screen above and
   below what you see exist, the rest is empty space of the right height.
     const w = windowed({ box, per, height, space });   w.set(items); w.draw()
   item = { key, make() → node, head? }.  per() = items on a line · height(item) = pixels a line takes · space(above, below) = leave this much empty.
   start = the element that holds the space above, when that is not the box itself: the list begins there, not at the first row drawn.
   A node is kept while its key is on screen or near it, so a change to one book touches one node. */
function windowed({ box, per, height, space, start = box }) {
  let items = [], cols = 1, tops = [0], kept = new Map(), from = -1, to = -1, raf = 0;
  const begins = () => (start.hidden ? box : start).getBoundingClientRect().top;
  const w = {
    box, get items() { return items }, get cols() { return cols },
    set(list, stale) { items = list; const old = new Set(stale); if (old.size) for (const [k, n] of kept) if (old.has(k.split('|')[0])) { n.remove(); kept.delete(k) } from = -1; return w },
    /* where every line begins; again after the window, the cover size or the list has changed */
    measure() { cols = Math.max(1, per()); tops = [0]; for (let i = 0; i < items.length; i += cols) tops.push(tops[tops.length - 1] + height(items[i])); from = -1; return w },
    top: i => tops[Math.floor(i / cols)] + begins() + scrollY,
    draw(at = scrollY) {
      const y = at - (begins() + scrollY), lines = tops.length - 1, line = v => { let a = 0, b = lines; while (a < b) { const m = (a + b) >> 1; if (tops[m + 1] <= v) a = m + 1; else b = m } return a };
      const a = Math.min(line(y - innerHeight * .75), Math.max(0, lines - 1)), b = Math.min(lines, line(y + innerHeight * 1.75) + 1);
      if (a === from && b === to) return w; from = a; to = b;
      const now = new Map();
      for (let i = a * cols; i < Math.min(items.length, b * cols); i++) { const it = items[i], n = kept.get(it.key) || it.make(); n.at = i; now.set(it.key, n) }
      for (const [k, n] of kept) if (!now.has(k)) n.remove();
      let next = box.firstChild; for (const n of now.values()) { if (n === next) next = n.nextSibling; else box.insertBefore(n, next) }
      kept = now; space(tops[a], tops[lines] - tops[b]); return w;
    },
    go(i) { scrollTo({ top: w.top(i) - parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--top')) - 74, behavior: 'smooth' }) },
  };
  const onScroll = () => { if (!box.isConnected) return removeEventListener('scroll', onScroll); if (!raf) raf = requestAnimationFrame(() => { raf = 0; w.draw() }) };
  addEventListener('scroll', onScroll, { passive: true });
  return w;
}
