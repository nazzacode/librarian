/* The page's address: #shelf/History?view=grid&stat=unread&book=<id>. Every shelf, view, filter, search and open book has one, so Back
   goes back, a reload stays and a link opens the same thing. No DOM in the first part; tests/front.mjs loads it in node. */
(root => {
const PLAIN = { sec: 'all', view: 'shelves', q: '', tagf: null, kind: '', stat: '', group: 'none' };
const NAMES = { shelves: 'carousel', stack: 'shelves', grid: 'grid', table: 'table', map: 'graph' }, VIEWS = Object.fromEntries(Object.entries(NAMES).map(([k, v]) => [v, k]));
const PAGES = { find: 'wanted', review: 'highlights', discover: 'discover', lists: 'lists' }, OLD = { bookshop: 'find' }, own = s => !s.q && (!!PAGES[s.sec] || /^(list|discover):/.test(s.sec));   // pages with nothing to filter or sort
const enc = s => encodeURIComponent(s).replace(/%20/g, '+'), dec = s => decodeURIComponent(String(s).replace(/\+/g, ' '));
/* state → '#…'. s.fresh = the open page of a book that is not on the shelves */
function write(s) {
  const [k, v] = s.sec.split(/:(.*)/), page = s.q ? '' : PAGES[s.sec] || (s.sec === 'all' ? '' : v == null ? k : `${k}/${enc(v)}`), some = [];
  const add = (name, x) => { if (x) some.push(`${name}=${enc(x)}`) };
  add('q', s.q); if (!own(s)) { if (s.view !== PLAIN.view) add('view', NAMES[s.view]); add('subject', s.tagf); add('kind', s.kind); add('stat', s.stat); if (s.group !== 'none') add('group', s.group) }
  if (!own(s) && s.sort && !(s.sort === 'pub' && s.dir === 1) && s.sort !== 'rel') add('sort', (s.dir < 0 ? '-' : '') + s.sort);
  add('book', s.peek); if (s.fresh) s.fresh.kind ? add('piece', s.fresh.key) : add('new', [s.fresh.title, s.fresh.author || ''].join(' / '));
  return page || some.length ? '#' + page + (some.length ? '?' + some.join('&') : '') : '';
}
/* '#…' → the whole state it stands for, or null when it is not one of ours */
function read(hash) {
  try {
    const [page, query = ''] = hash.replace(/^#/, '').split('?'), [k, v] = page.split('/'), got = Object.fromEntries(query.split('&').filter(Boolean).map(p => { const i = p.indexOf('='); return [p.slice(0, i), dec(p.slice(i + 1))] }));
    const sec = !page ? 'all' : Object.keys(PAGES).find(p => PAGES[p] === page) || OLD[page] || (v ? `${k}:${dec(v)}` : k === 'new' || k === 'fetched' ? k : null); if (!sec) return null;
    const cut = (got.new || '').lastIndexOf(' / '), sort = got.sort || '';
    return { ...PLAIN, sec, view: VIEWS[got.view] || PLAIN.view, q: got.q || '', tagf: got.subject || null, kind: got.kind || '', stat: got.stat || '', group: got.group || 'none', peek: got.book || null,
      fresh: got.piece ? { key: got.piece, kind: 'unknown', title: '' } : got.new ? { title: cut < 0 ? got.new : got.new.slice(0, cut), author: cut < 0 ? '' : got.new.slice(cut + 3), year: '' } : null, ...(sort && { sort: sort.replace(/^-/, ''), dir: sort[0] === '-' ? -1 : 1 }) };
  } catch { return null }
}
const api = { write, read, PLAIN };
if (typeof module !== 'undefined' && module.exports) { module.exports = api; return }

/* ---------- the browser's own history ----------
   Each entry remembers how many books deep it is ({ deep }), so that closing a book goes back past all of them, and how far down the page was */
const here = () => history.state || {}, bare = s => write({ ...s, peek: null, fresh: null });
let quiet = false;
api.show = s => {   // called after every drawing: the address follows what is on screen
  if (quiet) return; const to = write(s), at = here(), open = s.peek || s.fresh; if (to === location.hash || (!to && !location.hash && !at.box)) return;
  const url = to || location.pathname, page = bare(s) === at.page;
  if (at.box) return history.replaceState({ page: bare(s), deep: open ? 1 : 0, fresh: s.fresh }, '', url);
  history.replaceState({ ...at, y: scrollY }, '');
  history.pushState({ page: bare(s), deep: open ? (page ? at.deep || 0 : 0) + 1 : 0, fresh: s.fresh }, '', url);
};
/* close the open book: back to the page it was opened from */
api.close = () => { const n = here().deep; if (!n) return false; history.go(-n); return true };
/* the search box is a step too, so that Back on a phone shuts it */
api.box = on => { if (on) { if (!here().box) { history.replaceState({ ...here(), y: scrollY }, ''); history.pushState({ ...here(), box: true }, '') } } else if (here().box) setTimeout(() => { if (here().box) history.back() }) };
/* at the start: a link straight to a book gets the page behind it as a step of its own, so Back closes the book and stays here */
api.start = (s, redraw) => {
  history.scrollRestoration = 'manual';
  if (here().box) history.replaceState({ ...here(), box: false }, '');
  if (here().page == null) { const open = s.peek || s.fresh; history.replaceState({ page: bare(s), deep: 0 }, '', bare(s) || location.pathname); if (open) history.pushState({ page: bare(s), deep: 1, fresh: s.fresh }, '', write(s)) }
  addEventListener('popstate', e => { const to = read(location.hash) || { ...PLAIN, peek: null, fresh: null }; if (to.fresh && e.state && e.state.fresh) to.fresh = e.state.fresh; quiet = true; try { redraw(to, (e.state || {}).y || 0) } finally { quiet = false } });
};
root.Address = api;
})(globalThis);
