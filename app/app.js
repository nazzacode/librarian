/* Librarian front end. Plain JS, no build step. Data: window.LIB (app/build_data.py).
   Every change goes through change(): on screen, then on the server's disk (app/changes.py), then to Readwise when that is switched on. */
const LIB = window.LIB || { docs: [], hl: {}, shelves: [] };
const $ = (s, r = document) => r.querySelector(s);
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? (e[k] = v) : e.setAttribute(k, v);
  e.append(...kids.flat(Infinity).filter(k => k != null && k !== false && k !== ''));
  return e;
};
const put = (node, ...kids) => node.replaceChildren(...kids.flat(Infinity).filter(k => k != null && k !== false && k !== ''));
const store = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem('lib.' + k)) ?? d } catch { return d } },
  set: (k, v) => { try { localStorage.setItem('lib.' + k, JSON.stringify(v)) } catch {} },
};
/* settings handed over by the old address on the desktop (app/moved.py): taken once, only from there, then dropped from the address */
if (location.hash.startsWith('#lib=')) {
  try {
    const was = JSON.parse(decodeURIComponent(location.hash.slice(5)));
    if (/^http:\/\/(localhost|127\.0\.0\.1):\d+\/?$/.test(document.referrer) && !store.get('handed', false)) {
      const old = k => { try { return JSON.parse(was['lib.' + k]) } catch { return null } }, made = store.get('made', []), outbox = store.get('outbox', []), hs = store.get('hs', {});
      Object.entries(was).forEach(([k, v]) => { if (k.startsWith('lib.') && typeof v === 'string') { JSON.parse(v); localStorage.setItem(k, v) } });
      store.set('made', [...(old('made') || []), ...made].slice(0, 8)); store.set('outbox', [...(old('outbox') || []), ...outbox]); store.set('hs', { ...hs, ...(old('hs') || {}) });
      store.set('handed', true);
    }
  } catch {}
  history.replaceState(null, '', location.pathname);
}
const byId = Object.fromEntries(LIB.docs.map(d => [d.id, d]));
const EDITS = window.EDITS || { changes: [], rows: [] };   // what the server keeps that is not in the library yet
const hash = s => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);

/* ---------- derived fields ---------- */
const STAR = /^[1-5]-star$/;
const PERSONAL = new Set(['todo', 'shortlist', 'fave', 'to-highlight']);
const rating = d => { const t = d.tags.find(t => STAR.test(t)); return t ? +t[0] : 0 };
const status = d => d.p >= .95 ? 'finished' : d.p > .01 && d.loc !== 'archive' ? 'reading' : d.loc === 'new' ? 'inbox' : 'unread';
const KIND = { book: 'Books', article: 'Articles', paper: 'Papers', tweet: 'Tweets', video: 'Videos', podcast: 'Podcasts', email: 'Emails' };
const STATUS = { reading: 'In progress', shortlist: 'Shortlist', unread: 'Unread', finished: 'Finished', archive: 'Archive' };
const inStatus = (d, s) => s === 'shortlist' ? d.loc === 'shortlist' : s === 'archive' ? d.loc === 'archive' : status(d) === s;
const titleKey = d => d.t.replace(/^(the|a|an)\s+/i, '').toLowerCase();
const COLL = new Intl.Collator(), KEYS = new Map(), sortTitle = d => { let k = KEYS.get(d.t); if (k == null) KEYS.set(d.t, k = titleKey(d)); return k };
const fmtYear = y => y == null ? '' : y < 0 ? `${-y} BC` : String(y);
const era = y => y == null ? 'Undated' : y < 0 ? 'Antiquity' : y < 1500 ? 'Before 1500' : y < 1900 ? `${Math.floor(y / 100) * 100}s` : `${Math.floor(y / 10) * 10}s`;
const cmpTitle = (a, b) => COLL.compare(sortTitle(a), sortTitle(b)), newer = (a, b) => a < b ? 1 : a > b ? -1 : 0;
const last = v => v == null ? Infinity : v;

/* ---------- tags as shown: one name per subject; clubs, series and housekeeping tags stay off the shelves (the tags themselves are untouched) ---------- */
const ALIAS = { british: 'britain', american: 'america', french: 'france', scottish: 'scotland', italian: 'italy', german: 'germany', russian: 'russia', greek: 'greece', judaism: 'jewish', memoir: 'biography', startups: 'business' };
/* a tag ending in - stands for every tag that begins so; your own go in data/local.json */
const OFFSHELF = new RegExp('^(' + ['s\\d+-', 'club-', 'reference', 'textbooks', ...(LIB.offshelf || [])].map(t => t.endsWith('-') ? t : t + '$').join('|') + ')');
const NAMES = { 'world-war-ii': 'World War II', 'world-war-i': 'World War I', ui: 'Interfaces', 'nick-land': 'Nick Land', 'israel-palestine': 'Israel and Palestine', 'middle-east': 'Middle East', 'artificial-intelligence': 'AI', adhd: 'ADHD', bci: 'BCI' };
const label = t => NAMES[t] || (t[0].toUpperCase() + t.slice(1)).replace(/-/g, ' ');
const topics = d => d.topics || (d.topics = [...new Set([...d.tags.filter(t => !STAR.test(t) && !PERSONAL.has(t) && !OFFSHELF.test(t)).map(t => ALIAS[t] || t), ...(d.lean ? [d.lean] : [])])]);
/* the stretch of history a book is about (tools/periods.py) */
const span = d => d.from == null ? '' : d.from === d.to ? fmtYear(d.from) : `${fmtYear(d.from)} – ${fmtYear(d.to)}`;
const PERIODS = ['Antiquity', 'Middle Ages', 'Early modern, 1500 – 1789', 'Nineteenth century, 1789 – 1914', 'World wars, 1914 – 1945', 'Since 1945', 'Long surveys', 'Not about a period'];
const periodOf = d => { if (d.from == null) return PERIODS[7]; if (d.to - d.from > 400) return PERIODS[6]; const m = (d.from + d.to) / 2; return PERIODS[m < 500 ? 0 : m < 1500 ? 1 : m < 1789 ? 2 : m < 1914 ? 3 : m < 1945 ? 4 : 5] };

/* ---------- state ---------- */
const S = {
  view: store.get('view', 'shelves') === 'flow' ? 'shelves' : store.get('view', 'shelves'), sec: 'all', sort: store.get('sort', 'pub'), dir: store.get('dir', 1), group: 'none',
  q: '', tagf: null, kind: '', cw: store.get('cw', 140), rail: store.get('rail', 250), railOpen: innerWidth > 900 && store.get('railOpen', false), railPin: store.get('railPin', false), fold: store.get('fold', {}),
  cols: store.get('cols2', ['t', 'y', 'tags', 'p', 'nh']), 
  under: store.get('under4', []), prog: store.get('prog3', 'line'), gt: store.get('gt', false), exp: store.get('exp', false), auto: store.get('auto', false), lab: store.get('lab', {}), sorts: store.get('sorts', {}), gsort: store.get('gsort', ['pub', 1]), fq: store.get('fq', true), fb: store.get('fb', false), one: store.get('one', true), hi: store.get('hi', 0), stat: '', quote: store.get('quote', true), ctl: store.get('ctl', true), ft: store.get('ft', false), tabove: store.get('tabove', true), fh: store.get('fh', false), cloze: store.get('cloze', false),
  hs: store.get('hs', {}), rf: 'all', ri: 0, made: store.get('made', []),
  peek: null, wide: store.get('wide', true), from: null, outbox: [], chat: [], desk: false,
};
const sortKey = () => S.sec === 'all' ? 'home:' + S.hi : S.sec;
const DEFSORT = { 'status:reading': ['last', 1], new: ['saved', 1], fetched: ['saved', 1] };
const sortFor = () => { if (S.q) { S.sort = 'rel'; S.dir = 1; return } const [k, d] = S.sorts[sortKey()] || DEFSORT[S.sec] || S.gsort; S.sort = SORTS[k] ? k : 'pub'; S.dir = d };
const ROWSECS = () => new Set(['new', 'fetched', 'status:reading', 'status:shortlist', 'area:Literature', ...HOME.filter(h => h[0] !== 'Literature').map(h => 'shelf:' + h[1][0])]);
/* the Browser's own pages: no page heading, the names row says where you are */
const isHome = () => !S.q && S.view === 'shelves' && !S.tagf && (S.sec === 'all' || ROWSECS().has(S.sec));
const LAB = {
  light: ['Light', ['Flat', 'Lit']], books: ['Books', ['Thin', 'Thick']], idle: ['When left alone', ['Stay', 'Fade']],
  quote: ['Quote', ['Italic', 'Large', 'Ruled']],
  pos: ['Position', ['Line', 'Count', 'None']] };
const lab = k => S.lab[k] ?? LAB[k][1][0];
const applyLab = () => Object.keys(LAB).forEach(k => { document.documentElement.dataset['lab' + k] = lab(k).toLowerCase() });
Object.defineProperty(S, 'tall', { get: () => S.cw >= 100 });   // table rows: the size slider decides between one line and cover rows
const SORTS = {
  rel: ['Best match', (a, b) => (found.at?.get(a.id) ?? 1e9) - (found.at?.get(b.id) ?? 1e9)],
  pub: ['Published', (a, b) => last(a.y) - last(b.y) || cmpTitle(a, b)],
  author: ['Author', (a, b) => (a.sn || '￿').localeCompare(b.sn || '￿') || last(a.y) - last(b.y)],
  born: ['Author’s birth', (a, b) => last(a.born) - last(b.born) || (a.sn || '').localeCompare(b.sn || '') || last(a.y) - last(b.y)],
  period: ['Period covered', (a, b) => last(a.from) - last(b.from) || last(a.to) - last(b.to) || cmpTitle(a, b)],
  title: ['Title', cmpTitle],
  saved: ['Added', (a, b) => newer(a.saved, b.saved)],
  last: ['Last read', (a, b) => newer(a.last || '', b.last || '')],
  p: ['Progress', (a, b) => b.p - a.p],
  nh: ['Highlights', (a, b) => b.nh - a.nh || cmpTitle(a, b)],
};
/* scrubber label for a doc under the current sort */
const MARK = {
  author: d => (d.sn[0] || '#').toUpperCase(),
  title: d => (/[a-z]/.test(titleKey(d)[0]) ? titleKey(d)[0].toUpperCase() : '#'),
  pub: d => era(d.y), born: d => era(d.born), saved: d => d.saved.slice(0, 4), period: d => periodOf(d).split(',')[0],
};
/* the few big areas the shelves fall into: Home shows one flow per area, the sidebar folds the shelves under them */
const AREAS = [['Literature', ['Fiction', 'Classics', 'Poetry', 'Essays']],
  ['Non-fiction', ['History', 'Biography & memoir', 'Politics', 'Philosophy', 'Religion', 'Economics', 'Culture & society', 'Psychology & self-help', 'Science & technology', 'Business & startups', 'Design', 'Urbanism & architecture']]];
const areaOf = sec => AREAS.find(a => sec === 'area:' + a[0] || a[1].some(s => sec === 'shelf:' + s));
const SHELFNAME = { 'Urbanism & architecture': 'Architecture & urbanism', 'Business & startups': 'Business' };
/* Home: the sections of an ordinary library */
const HOME = [['Literature', ['Fiction', 'Classics', 'Poetry', 'Essays']], ['History', ['History']], ['Biography', ['Biography & memoir']], ['Politics', ['Politics', 'Culture & society']], ['Philosophy', ['Philosophy', 'Religion']],
  ['Economics', ['Economics']], ['Science & technology', ['Science & technology']], ['Business', ['Business & startups']], ['Art & design', ['Design']], ['Architecture & cities', ['Urbanism & architecture']]];
const shelfIds = names => new Set(names.flatMap(s => (LIB.shelves.find(x => x.name === s) || { ids: [] }).ids));
const shelfOf = d => (LIB.shelves.find(s => s.ids.includes(d.id)) || { name: 'Unshelved' }).name;
/* name, key, and (optionally) the order the groups come in */
const GROUPS = {
  none: ['None'], topic: ['Topic'], author: ['Author', d => d.a || 'Unknown'], shelf: ['Shelf', shelfOf], kind: ['Kind', d => KIND[d.kind] || d.kind],
  status: ['Status', d => STATUS[status(d)] || 'Inbox'],
  era: ['When published', d => era(d.y), docs => Math.min(...docs.map(d => last(d.y)))],
  period: ['Period covered', periodOf, docs => PERIODS.indexOf(periodOf(docs[0]))],
};

/* ---------- selection ---------- */
const secTest = sec => {
  const [k, v] = sec.split(/:(.*)/);
  if (k === 'kind') return d => d.kind === v && d.loc !== 'archive';
  if (k === 'status') return d => inStatus(d, v);
  if (k === 'shelf') { const ids = new Set((LIB.shelves.find(s => s.name === v) || { ids: [] }).ids); return d => ids.has(d.id) && d.loc !== 'archive' }
  if (k === 'area') { const ids = new Set((AREAS.find(a => a[0] === v) || [0, []])[1].flatMap(s => (LIB.shelves.find(x => x.name === s) || { ids: [] }).ids)); return d => ids.has(d.id) && d.loc !== 'archive' }
  if (k === 'new') { const ids = new Set(LIB.docs.filter(d => d.loc !== 'archive').sort((a, b) => newer(a.saved, b.saved)).slice(0, 40).map(d => d.id)); return d => ids.has(d.id) }
  if (k === 'fetched') return d => !!d.file;
  if (k === 'author') return d => d.a === v;
  if (k === 'tag') return d => d.tags.includes(v) || topics(d).includes(v);
  return d => d.loc !== 'archive';
};
const secTitle = sec => { const [k, v] = sec.split(/:(.*)/); return k === 'kind' ? KIND[v] : k === 'status' ? STATUS[v] : k === 'all' ? 'Library' : k === 'new' ? 'New' : k === 'fetched' ? 'Just fetched' : k === 'find' ? 'Wanted' : k === 'discover' ? 'Discover' : k === 'lists' ? 'Lists' : k === 'list' ? (listOf(v) || { name: 'List' }).name : k === 'tag' ? label(v) : SHELFNAME[v] || v };
/* a search: the books that match, best first (search.js). Asked for several times in one redraw, so kept */
const found = q => { if (found.q !== q || found.for !== engine.it) { found.list = engine().query(q).hits.map(h => h.d); found.q = q; found.for = engine.it; found.at = new Map(found.list.map((d, i) => [d.id, i])) } return found.list };
const sorted = list => { const l = list.slice().sort(SORTS[S.sort][1]); return S.dir < 0 ? l.reverse() : l };
const special = () => !S.q && (['review', 'find', 'discover', 'discover:following', 'lists'].includes(S.sec) || S.sec.startsWith('list:'));   // pages of their own, not a set of books
const scope = () => { const q = S.q.trim(), only = d => (!S.kind || d.kind === S.kind) && (!S.stat || (S.stat === 'unread' ? d.p <= .01 : status(d) === S.stat)); return (q ? found(q) : LIB.docs.filter(secTest(S.sec))).filter(only) };
const current = () => sorted(scope().filter(d => !S.tagf || topics(d).includes(S.tagf)));
/* the subjects that divide a set of books: common, but not on everything, and not the shelf's own name */
function topTags(list, min = 2, max = 16) {
  const n = {}; for (const d of list) for (const t of topics(d)) n[t] = (n[t] || 0) + 1;
  const own = S.sec.split(':')[1] || '', mine = t => t === own || own.toLowerCase().split(/\W+/).includes(t);
  return Object.entries(n).filter(([t, c]) => c >= min && c < list.length && !mine(t)).sort((a, b) => b[1] - a[1]).slice(0, max);
}
/* each book once: filed under its most specific subject that at least three books here share → [[name, docs, topic]] */
function partition(list) {
  const cand = new Map(topTags(list, 3, 60));
  const assign = () => { const g = new Map(); for (const d of list) { const k = topics(d).filter(t => cand.has(t)).sort((a, b) => cand.get(a) - cand.get(b))[0] || ''; g.has(k) || g.set(k, []); g.get(k).push(d) } return g };
  let g = assign();
  for (let i = 0; i < 60; i++) {
    const named = [...g].filter(x => x[0]).sort((a, b) => a[1].length - b[1].length);
    const drop = named.filter(x => x[1].length < 3).map(x => x[0]);
    if (!drop.length && named.length > 9) drop.push(named[0][0]);
    if (!drop.length) break;
    drop.forEach(k => cand.delete(k)); g = assign();
  }
  return [...g].sort((a, b) => !a[0] - !b[0] || b[1].length - a[1].length).map(([k, docs]) => [k ? label(k) : 'Everything else', docs, k]);
}

/* ---------- writes ---------- */
const api = (path, body) => fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
  .then(async r => { const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || r.statusText); return j });
/* S.outbox = every change that Readwise does not have. lib.unsent = those the server has not put on its disk yet: sent again when it answers */
const live = () => !!S.server && S.server.mode === 'live', waiting = () => S.outbox.filter(e => !e.sent);
function queue(...entries) {
  const at = new Date().toISOString().slice(0, 19), more = entries.map(e => ({ at, ...e }));
  S.outbox = Edits.merge(S.outbox, more, live()); store.set('unsent', [...store.get('unsent', []), ...more]); hand();
}
async function hand() {
  const some = store.get('unsent', []); if (!S.server || hand.on || !some.length) return; hand.on = true; let ok = false;
  try {
    const r = await api('/api/write', { many: some }), left = store.get('unsent', []).slice(some.length);
    store.set('unsent', left); S.outbox = Edits.merge(r.waiting, left, live()); chrome(); ok = true;
  } catch {} finally { hand.on = false }
  if (ok) hand();
}
/* what happened, and where it is now */
const say = (text, undo) => toast(live() ? text : `${text}. Saved here, not sent to Readwise`, undo);
/* one book or several at once: [[book, { p, tags, loc, t, a, y }]] → a way back */
const OPS = Object.fromEntries(Object.entries(Edits.AT).map(([op, k]) => [k, op]));
function change(some) {
  if (!some.length) return null;
  const back = some.map(([d, to]) => [d, Object.fromEntries(Object.keys(to).map(k => [k, d[k]]))]);
  queue(...some.flatMap(([d, to]) => Object.entries(to).map(([k, v]) => { Edits.lay(d, k, k === 'tags' ? [...new Set(v)].sort() : v); return { id: d.id, title: d.t, op: OPS[k], value: d[k] } })));
  engine.it = null; OWNED.clear(); refresh(...some.map(x => x[0]));
  return () => { change(back); toast('Undone') };
}
const edit = (d, to, text) => say(text, change([[d, to]]));
/* one book has changed: its own place on the page, the counts, and the open book page. The rest stays as it is */
function refresh(...ds) {
  if (special() || S.view === 'map') return render();
  const list = current(), same = refresh.ids === list.map(x => x.id).join();
  if (VIEW) VIEW.set(list, ds.map(d => d.id));
  else if (same && S.view === 'shelves') flow.live.forEach(f => ds.forEach(f.redo));
  else return render();
  if (!same) { head(list, isHome()); guide(isHome()); scrub(list); refresh.ids = list.map(x => x.id).join() }
  rail(); chrome(); peek();
}
const setTags = (d, tags, text) => edit(d, { tags }, text);
const markRead = (d, on = true) => edit(d, { p: on ? 1 : 0 }, on ? 'Marked as read' : 'Marked as unread');
const setRating = (d, n) => setTags(d, [...d.tags.filter(t => !STAR.test(t)), ...(n ? [`${n}-star`] : [])], n ? `Rated ${n} of 5` : 'Rating cleared');
const setLoc = (d, loc) => edit(d, { loc }, { shortlist: 'On the shortlist', archive: 'Archived', later: d.loc === 'shortlist' ? 'Off the shortlist' : 'Out of the archive' }[loc] || `Moved to ${loc}`);
function setField(d, k, v, name) {
  if (k === 'y') { v = v.trim() === '' ? null : parseInt(v.replace(/\s*bc/i, ''), 10) * (/bc/i.test(v) ? -1 : 1); if (Number.isNaN(v)) return render() }
  if (d[k] !== v) edit(d, { [k]: v }, `${name[0].toUpperCase() + name.slice(1)} changed`);
}
const allTags = () => { if (!$('#tags')) document.body.append(el('datalist', { id: 'tags' })); put($('#tags'), [...new Set(LIB.docs.flatMap(d => d.tags))].filter(t => !STAR.test(t)).sort().map(t => el('option', { value: t }))); return 'tags' };

/* a fetched book is on the shelves from the moment its file is here (server: app/wanted.py), until Reader has it → did anything change */
function shelve(rows) {
  const here = rows.filter(r => r.path && ['inbox', 'sending', 'sent'].includes(r.status)), ids = new Set(here.map(r => r.id)), n = LIB.docs.length; let moved = false;
  LIB.docs = LIB.docs.filter(d => !d.file || ids.has(d.id)); if (LIB.docs.length !== n) { moved = true; OWNED.clear() }
  for (const r of here) if (!byId[r.id] && !owned(r)) {
    const d = { id: r.id, t: r.title, a: r.author || '', sn: Edits.surname(r.author), kind: 'book', loc: 'new', tags: [], w: 0, p: 0, img: `/api/file/cover?id=${r.id}`, saved: r.fetched || r.added || '', pub: '', last: '', sum: '', url: '', site: '', note: '', nh: 0, y: r.year === '' || r.year == null ? null : +r.year, born: null, file: `/api/file?id=${r.id}` };
    LIB.docs.push(d); byId[d.id] = d; moved = true; OWNED.clear();
  }
  if (moved) engine.it = null; return moved;
}

/* ---------- pieces ---------- */
const BAD = new Set();    // cover images that failed to load
const SEEN = new Set();   // cover images that have loaded once this visit
/* covers come from the server at about the size they are drawn (app/images.py); hash = a new picture is a new address */
const pic = (d, w) => d.file ? d.img : `/api/img?id=${d.id}&w=${w * (devicePixelRatio || 1) > 340 ? 800 : 320}&v=${hash(d.img).toString(36)}`;
/* o.w = how wide it will be drawn */
function cover(d, o = {}) {
  const c = el('div', { className: 'cover' });
  const extras = () => [S.prog !== 'off' && d.p > .01 && d.p < .95 && el('i', { className: 'prog ' + S.prog, title: `${Math.round(d.p * 100)}% read` }, el('i', { style: `width:${Math.round(d.p * 100)}%` })), S.prog !== 'off' && d.p >= .95 && el('i', { className: 'prog done ' + S.prog, title: 'Finished' }, el('i', { style: 'width:100%' }))].filter(Boolean);
  /* a cover or a lead picture is shown as it is. Without one, or with Show → Titles on articles, the thing is drawn as a first page:
     its picture if it has one, where it is from, its title, who wrote it, how it opens. A tweet is only its words, never its author's face.
     A picture that fails to load adds the page; it never replaces the cover's classes: on a shelf they also carry its place */
  const src = pic(d, o.w || S.cw), has = d.img && !BAD.has(d.img), tweet = d.kind === 'tweet';
  const photo = failed => { const img = el('img', { loading: 'lazy', decoding: 'async', alt: '' }); img.onload = () => { SEEN.add(d.img); img.classList.add('in') }; img.onerror = () => { BAD.add(d.img); img.remove(); failed() }; if (SEEN.has(d.img)) img.className = 'in now'; img.src = src; return img };
  const page = img => { c.classList.add('plain'); c.prepend(tweet ? el('div', { className: 'cpage said' }, el('p', {}, tidy(d.sum || d.t)), el('span', {}, d.a))
    : el('div', { className: 'cpage' + (img ? ' pictured' : '') }, img, el('span', { className: 'k' }, d.kind === 'book' ? '' : d.site || d.kind), el('b', {}, d.t), d.a && el('span', {}, d.a), d.sum && el('p', {}, d.sum))) };
  if (has && !tweet && (d.kind === 'book' || !S.gt)) c.append(photo(() => page())); else page(has && !tweet && photo(() => {}));
  c.append(...extras());
  return c;
}
const toGrid = () => S.view;
const authorBtn = d => { const b = el('button', {}, d.a || d.site || ''); b.onclick = e => { e.stopPropagation(); if (d.a) go({ sec: 'author:' + d.a, q: '', tagf: null, view: toGrid() }) }; return b };
function caption(d) {
  const has = k => S.under.includes(k), who = has('a') && (d.a || d.site), year = has('year') && d.y != null && fmtYear(d.y);
  return el('div', { className: 'cap' }, has('t') && el('b', {}, d.t),
    (who || year) && el('span', {}, who && authorBtn(d), who && year && ' · ', year && el('i', { className: 'val' }, year)));
}
const ICON = {
  read: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.500l3.200 3.200L13 5"/></svg>',
  keep: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.500 2.500h7v11L8 10.800l-3.500 2.700z"/></svg>',
  fave: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 13.200S2.700 10 2.700 6.300A2.800 2.800 0 0 1 8 5a2.800 2.800 0 0 1 5.300 1.300C13.300 10 8 13.200 8 13.200z"/></svg>',
  open: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.500h6.500V10M12.500 3.500 4 12"/></svg>',
  side: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="3" width="12" height="10" rx="2"/><path d="M10 3v10"/></svg>',
  mid: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="3" width="12" height="10" rx="2"/><path d="M5.500 6h5M5.500 8h5M5.500 10h3"/></svg>',
  x: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"/></svg>',
  dots: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.500 5h11M2.500 8h11M2.500 11h7"/></svg>',
  chev: '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M4.500 2.500 8 6l-3.500 3.500"/></svg>',
};
function acts(d) {
  const act = (icon, name, fn) => { const b = el('button', { 'aria-label': name, 'data-tip': name, innerHTML: ICON[icon] }); b.onclick = e => { e.stopPropagation(); fn() }; return b };
  return el('div', { className: 'acts' },
    d.p < .95 ? act('read', 'Mark as read', () => markRead(d)) : act('read', 'Mark as unread', () => markRead(d, false)),
    d.loc !== 'shortlist' && act('keep', 'Shortlist', () => setLoc(d, 'shortlist')),
    act('fave', d.tags.includes('fave') ? 'Unfavourite' : 'Favourite', () => d.tags.includes('fave') ? setTags(d, d.tags.filter(t => t !== 'fave'), 'Removed from favourites') : setTags(d, [...d.tags, 'fave'], 'Added to favourites')),
    act('open', d.file ? 'Open the file' : 'Open in Reader', () => window.open(d.file || d.url, '_blank')));
}
/* the four buttons on a cover are made when it is first pointed at: on every cover they were most of the page */
const lateActs = (c, d) => { if (!c.querySelector('.acts')) c.append(acts(d)) };
function book(d) {
  const c = cover(d), tick = () => tickbox(Pick.ids.has(d.id), e => pickOne(d, e), `Tick ${d.t}`);
  const b = el('article', { className: 'book' + (Pick.ids.has(d.id) ? ' picked' : ''), tabIndex: 0, 'data-id': d.id }, c, !S.under.includes('t') && el('div', { className: 'hov' }, d.t), caption(d)), late = () => { lateActs(c, d); if (S.view === 'grid' && !$('.tickbox', b)) b.append(tick()) };
  if (Pick.ids.has(d.id)) b.append(tick());
  b.onclick = e => pickClick(d, e) || openPeek(d.id, c);
  b.onkeydown = e => { if (e.target !== b) return; if (e.key === 'Enter') openPeek(d.id, c); if (e.key === ' ' && S.view === 'grid') { e.preventDefault(); pickOne(d, e) } };
  b.oncontextmenu = e => { if (S.view === 'grid' && matchMedia('(pointer:coarse)').matches) { e.preventDefault(); pickOne(d, e) } };   // a long press
  b.onpointerenter = () => { late(); quoteHover(d) }; b.onfocus = late; b.onpointerleave = () => quoteHover(null);
  return holds(b, d);
}
const anchor = m => 'm-' + String(m).replace(/\W/g, '');
function grouped(list) {
  if (S.group === 'topic') { const parts = partition(list); return parts.length > 1 ? parts.map(([name, docs]) => [name, docs]) : null }
  const G = GROUPS[S.group]; if (S.group === 'none' || !G) return null;
  const map = new Map();
  for (const d of list) { const k = G[1](d); map.has(k) || map.set(k, []); map.get(k).push(d) }
  const out = [...map.entries()];
  return G[2] ? out.sort((a, b) => G[2](a[1]) - G[2](b[1])) : out;
}

/* ---------- views ---------- */
/* what is on screen now, so that a change to one book can go to that book alone: { set(list, id) } */
let VIEW = null;
/* the books of a grid in order, each with the tab it carries when it is the first of its group; marks = where the right-hand list leads */
function gridItems(list) {
  const groups = grouped(list), mark = MARK[S.sort], marks = new Map(), items = [];
  const add = (d, tab) => items.push({ key: d.id + '|' + (tab ? tab.join() : ''), make: () => { const b = book(d); if (tab) b.append(el('span', { className: 'tab' }, tab[0], el('i', {}, String(tab[1])))); return b } });
  if (groups) for (const [name, docs] of groups) { const m = S.group === 'author' ? MARK.author(docs[0]) : name; marks.has(m) || marks.set(m, items.length); docs.forEach((d, k) => add(d, k ? null : [name, docs.length])) }
  else for (const d of list) { if (mark) { const m = mark(d); marks.has(m) || marks.set(m, items.length) } add(d) }
  return Object.assign(items, { marks, grouped: !!groups });
}
function grid(list) {
  const box = el('div', { className: 'grid' });
  /* every line is as high as a cover and the words under it */
  const size = () => { const W = box.clientWidth, n = colsAt(S.cw, W), gap = S.cw * .24, words = (S.under.includes('t') ? 20 : 0) + (S.under.includes('a') || S.under.includes('year') ? 18 : 0); return { n, line: (W - gap * (n - 1)) / n * 1.5 + (words && words + 9), gap: w.items.grouped ? gap + 28 : S.cw * .3 } };
  const w = windowed({ box, per: () => { const z = size(); box.style.gridTemplateColumns = `repeat(${z.n},minmax(0,1fr))`; box.style.gridAutoRows = z.line + 'px'; w.pitch = z.line + z.gap; return z.n }, height: () => w.pitch,
    space: (a, b) => { box.style.paddingTop = a + (w.items.grouped ? 28 : 0) + 'px'; box.style.paddingBottom = b + 'px' } });
  const set = (l, id) => { w.set(gridItems(l), id); box.classList.toggle('snake', w.items.grouped); if (box.isConnected) w.measure().draw() };
  set(list); box.win = w; box.onkeydown = e => arrows(e, box, w.cols); VIEW = { set, ready: () => w.measure().draw(), marks: () => w.items.marks, go: i => w.go(i) };
  return box;
}
/* arrow keys go from book to book: n = how many on a line */
function arrows(e, box, n) {
  const by = { ArrowRight: n > 1 && 1, ArrowLeft: n > 1 && -1, ArrowDown: n, ArrowUp: -n }[e.key], at = e.target.at; if (!by || at == null) return;
  const to = [...box.children].find(x => x.at === at + by || (n === 1 && x.at === at + 2 * by && x.previousSibling?.classList.contains('grouprow'))); if (!to || to.tabIndex < 0) return;
  e.preventDefault(); e.stopPropagation(); to.focus({ preventScroll: true }); to.scrollIntoView({ block: 'nearest' });
}
/* a shelf made from a description: the librarian's picks from your shelves, then books you do not own yet (dashed), each with Want */
function ghost(b) {
  const have = owned(b); if (have) return book(have);
  const n = el('article', { className: 'book', tabIndex: 0, title: b.why || '' }, el('div', { className: 'cover type ghost' }, el('b', {}, b.title), el('span', {}, b.author), getBtn(b)), el('div', { className: 'cap' }, el('span', {}, b.why || 'Not on your shelves')));
  n.onclick = () => openNew(b); n.onkeydown = e => { if (e.key === 'Enter' && e.target === n) openNew(b) }; return holds(n, b);
}
function pickNav(names, i, pick) {
  const nav = el('nav', { className: 'pick' }, names.map(([name, count], k) => { const b = el('button', { 'aria-pressed': String(k === i) }, name, el('i', {}, String(count))); b.onclick = () => pick(k); return b }));
  let last = 0;
  nav.addEventListener('wheel', e => { e.preventDefault(); if (Date.now() - last < 260) return; last = Date.now(); pick(i + Math.sign(e.deltaY || e.deltaX)) }, { passive: false });
  requestAnimationFrame(() => { const b = nav.children[Math.max(i, 0)]; if (!b) return; const to = b.offsetLeft - (nav.clientWidth - b.offsetWidth) / 2; nav.scrollLeft = pickNav.x ?? to; nav.scrollTo({ left: to, behavior: 'smooth' }); pickNav.x = to });
  return el('div', { className: 'pickwrap' }, nav);
}
function madeRow(m) {
  const x = el('button', { className: 'quiet', title: 'Remove this shelf' }, 'Remove'); x.onclick = () => { S.made = S.made.filter(o => o !== m); store.set('made', S.made.filter(o => !o.wait)); render() };
  const books = [(m.picks || []).map(p => byId[p.id] && book(byId[p.id])), (m.elsewhere || []).map(ghost)];
  return el('section', { className: 'shelf made' }, el('h2', {}, m.q, el('span', { className: 'sp' }), !m.wait && x),
    m.wait ? el('p', { className: 'say' }, el('span', { className: 'dots' }, el('i'), el('i'), el('i')), ' Putting the shelf together') : m.say && el('p', { className: 'say' }, m.say),
    !m.wait && el('div', { className: 'board' }, el('div', { className: 'row' }, el('div', { className: 'run' }, books))));
}
/* the sections of the whole library → [[name, books, where its name leads]] */
function homeRows(list) {
  return [['All', list, { sec: 'all' }], ['New', list.filter(secTest('new')), { sec: 'new' }], ['Just fetched', list.filter(d => d.file), { sec: 'fetched' }], ['Reading now', list.filter(d => status(d) === 'reading').sort(SORTS.last[1]), { sec: 'status:reading' }],
      ['Shortlist', list.filter(d => d.loc === 'shortlist'), { sec: 'status:shortlist' }],
      ...HOME.map(([name, shelves]) => { const ids = shelfIds(shelves); return [name, list.filter(d => ids.has(d.id)), { sec: shelves.length > 1 && name === 'Literature' ? 'area:Literature' : 'shelf:' + shelves[0] }] }),
      ].filter(r => r[1].length);
}
/* Shelves: the bookcase. Every section of the library (or every subject of one shelf) as its own row, stacked */
function stack(list) {
  const rows = S.sec === 'all' && !S.tagf ? homeRows(list).slice(2) : partition(list).map(([name, docs, t]) => [name, docs, t ? { tagf: t } : {}]);
  flow.step = null;
  if (rows.length < 2) return flow(list);
  return el('div', { className: 'home' }, rows.map(([name, docs, sec]) => {
    const h = el('button', {}, name); h.onclick = () => go({ tagf: null, ...sec, view: 'shelves' });
    return el('section', { className: 'shelf', id: anchor(name) }, el('h2', {}, h, el('i', {}, String(docs.length))), flow(docs, { small: true, key: 'stack|' + S.sec + name + S.sort }));
  }));
}
/* Shelf: one shelf at a time, centred */
function shelves(list) {
  if (S.sec === 'all' && !S.tagf) {
    const rows = homeRows(list);
    flow.step = null; setTimeout(() => { flow.slide = 0 }, 0);
    /* Home, calm: one shelf at a time. Its name among the others; up and down change shelf */
    const i = Math.min(S.hi, rows.length - 1), [name, docs] = rows[i];
    const pickShelf = k => { k = (k + rows.length) % rows.length; flow.slide = k > i ? 1 : -1; if (k === 0) { S.hi = 0; store.set('hi', 0); sortFor(); return render() } go({ sec: rows[k][2].sec, tagf: null }) };
    flow.shelf = d => pickShelf(i + d);
    return el('div', { className: 'home one' }, S.made.map(madeRow),
      pickNav(rows.map(r => [r[0], r[1].length]), i, pickShelf),
      flow(docs, { key: 'home|' + name + S.sort, idle: true, slide: flow.slide, start: ['Reading now', 'Shortlist'].includes(name) ? 0 : undefined }));
  }
  /* inside a section: the same shelf, under the same row of names (none lit unless this section is one of them) */
  const rows = homeRows(sorted(LIB.docs.filter(d => d.loc !== 'archive'))), at = rows.findIndex(r => r[2].sec === S.sec);
  const jump = k => { const r = rows[(k + rows.length) % rows.length]; flow.slide = k > at ? 1 : -1; r[2].sec === 'all' ? (S.hi = 0, go({ sec: 'all', tagf: null })) : go({ sec: r[2].sec, tagf: null }) };
  flow.step = null; flow.shelf = d => jump(Math.max(at, 0) + d); setTimeout(() => { flow.slide = 0 }, 0);
  return el('div', { className: 'home one' }, pickNav(rows.map(r => [r[0], r[1].length]), at, jump), flow(list, { slide: flow.slide }));
}

/* cover flow: one book faces you with room around it; the rest lean away, closing up towards the edges.
   The wheel turns the shelf while the pointer is over it (the page scrolls everywhere else); click a side book to bring it round,
   the middle one to open it; arrow keys and the bar also work. o.small = a strip in the stacked Shelves view */
function flow(list, o = {}) {
  if (!list.length) return el('p', { className: 'empty' }, 'Nothing here yet.');
  const small = !!o.small, n = list.length, key = o.key || S.sec + S.sort + S.q;
  let W = 0, reach = 16;
  const split = !small && S.tabove, capTop = el('div', { className: 'flowcap above' }), above = false, kw = Math.max(4, 100 / n), knob = el('i', { style: `width:${kw}%` }), count = el('span', { className: 'poscount' });
  const bar = el('div', { className: 'posline', role: 'slider', 'aria-label': 'Position on the shelf' }, knob), cap = el('div', { className: 'flowcap' + (small ? ' small' : '') + (above ? ' above' : '') });
  const stage = el('div', { className: 'stage', tabIndex: 0, role: 'group', 'aria-label': 'Covers. Left and right to move, Enter to open' });
  /* size: the slider, but never taller than the window allows or so wide that fewer than about seven books show */
  const gap = n <= 10 ? .56 : n <= 22 ? .38 : small ? .3 : .25;   // few books: spread them out
  const fit = () => { const w = stage.clientWidth || innerWidth; W = small ? Math.round(S.cw * .9) : Math.round(Math.max(80, Math.min(S.cw * 2.2, (innerHeight - 440) / 1.5, w / (w < 600 ? 2 : w < 1100 ? 3.6 : 5.4)))); reach = Math.ceil((w / 2 - W * .86) / (W * gap)) + 2; stage.style.height = W * 1.5 + 30 + 'px'; stage.style.setProperty('--fw', W + 'px') };
  fit();
  let cur = Math.min((flow.at || {})[key] ?? (o.start === 0 ? 0 : Math.min(reach - 1, Math.floor((n - 1) / 2))), n - 1), target = cur, raf = 0, shown = -1, over = false, swiped = false;
  /* a cover is made when it comes near and taken away when it is far off: the shelf may hold thousands */
  const items = new Map(), make = i => { const d = list[i], c = cover(d, { w: W }), im = c.querySelector('img'); if (im) im.loading = 'eager'; c.classList.add('fl'); c.onpointerenter = () => lateActs(c, d); c.onclick = () => swiped ? 0 : i === Math.round(target) ? openPeek(d.id, c) : to(i); holds(c, d); items.set(i, c); stage.append(c); return c };
  const x = a => a <= 1 ? a * W * .86 : W * .86 + (a - 1) * W * gap;   // room round the middle, then an even fan
  const lit = lab('light') === 'Lit';
  const place = () => {
    for (const [i, node] of items) if (Math.abs(i - cur) > reach) { node.remove(); items.delete(i) }
    for (let i = Math.max(0, Math.ceil(cur - reach)); i <= Math.min(n - 1, cur + reach); i++) {
      const off = i - cur, a = Math.abs(off), node = items.get(i) || make(i), t = Math.min(a, 1), s = Math.sign(off);
      node.style.zIndex = String(100 - Math.round(a * 2)); node.style.opacity = a > reach - 2 ? String(Math.max(0, reach - a) / 2) : '1';
      node.classList.toggle('mid', a < .5); node.dataset.side = a < .5 ? '' : s < 0 ? 'l' : 'r';
      node.style.filter = lit ? `brightness(${(1 - Math.min(a, 7) * .075).toFixed(3)})` : '';
      node.style.transform = `translateX(${s * x(a)}px) translateZ(${-t * 150}px) rotateY(${-s * t * 60}deg)`;
    }
    const c = Math.round(cur); knob.style.left = (n > 1 ? cur / (n - 1) * (100 - kw) : 0) + '%';
    if (c === shown) return; shown = c; flow.at = { ...flow.at, [key]: c }; count.textContent = `${c + 1} / ${n}`;
    const d = list[c], q = !small && S.fq ? shortQuote(d) : '';
    const rest = [fmtYear(d.y), d.kind !== 'book' && d.kind, !small && S.fh && `${d.nh} highlight${d.nh === 1 ? '' : 's'}`].filter(Boolean).join(' · ');
    const who = d.a && el('button', { className: 'who', title: 'Everything by ' + d.a }, d.a); if (who) who.onclick = e => { e.stopPropagation(); go({ sec: 'author:' + d.a, q: '', tagf: null }) };
    const head = [el('b', {}, d.t), el('span', {}, who, who && rest && ' · ', rest)]; if (split) put(capTop, head);
    put(cap, !split && head, !small && S.ft && topics(d).length ? el('span', { className: 'subj' }, topics(d).slice(0, 5).map(label).join(' · ')) : null,
      q ? el('p', { className: 'q' }, `“${q.replace(/^[“"]|[”"]$/g, '')}”`) : null, !small && S.fb && d.sum ? el('p', { className: 'blurb' }, d.sum) : null);
  };
  const tick = () => { cur += (target - cur) * .18; if (Math.abs(target - cur) < .003) cur = target; place(); if (cur !== target && document.contains(stage)) raf = requestAnimationFrame(tick) };
  const to = i => { target = Math.max(0, Math.min(n - 1, i)); cancelAnimationFrame(raf); raf = requestAnimationFrame(tick) };
  const step = d => to(Math.round(target) + d), open = () => { const i = Math.round(target); openPeek(list[i].id, items.get(i)) };
  stage.onkeydown = e => { if (e.target !== stage) return; const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (by) step(by); else if (e.key === 'Enter' || e.key === ' ') open(); else return; e.preventDefault(); e.stopPropagation() };
  stage.onpointerenter = () => { over = true; flow.step = step; flow.open = open }; stage.onpointerleave = () => { over = false };
  let rest = 0, along = 0;   // the wheel moves the shelf smoothly, a little at a time, and it settles on a book when you stop
  stage.addEventListener('wheel', e => { const across = e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY) || e.timeStamp - along < 200; if (e.ctrlKey || (small && !across)) return; along = e.timeStamp; e.preventDefault(); const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY; to(target + Math.sign(d) * Math.min(1.2, Math.abs(d) / 110)); clearTimeout(rest); rest = setTimeout(() => to(Math.round(target)), 160) }, { passive: false });
  /* touch: the shelf follows the finger, and a flick carries on */
  stage.addEventListener('pointerdown', e => {
    if (e.pointerType === 'mouse') return;
    const x0 = e.clientX, t0 = target; let v = 0, px = x0, pt = e.timeStamp; swiped = false;
    const move = m => { if (Math.abs(m.clientX - x0) > 8) swiped = true; if (!swiped) return; v = (m.clientX - px) / Math.max(1, m.timeStamp - pt); px = m.clientX; pt = m.timeStamp; to(t0 - (m.clientX - x0) / (W * .6)) };
    const end = () => { removeEventListener('pointermove', move); removeEventListener('pointerup', end); removeEventListener('pointercancel', end); if (swiped) to(Math.round(target - v * 2.5)); setTimeout(() => { swiped = false }, 60) };
    addEventListener('pointermove', move); addEventListener('pointerup', end); addEventListener('pointercancel', end);
  });
  const at = e => { const r = bar.getBoundingClientRect(); to(Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (n - 1))) };
  bar.onpointerdown = e => { bar.setPointerCapture(e.pointerId); at(e); bar.onpointermove = at }; bar.onpointerup = () => { bar.onpointermove = null };
  if (!small || !flow.step) { flow.step = step; flow.open = open }
  let dirn = 1;
  if (o.idle) { const leaf = setInterval(() => { if (!document.contains(stage)) return clearInterval(leaf); if (!over && !S.peek && !document.hidden && document.activeElement === document.body) { const t = Math.round(target); if (t >= n - 1) dirn = -1; if (t <= 0) dirn = 1; to(t + dirn) } }, 7500) }
  /* a new set of books flies in from all over and settles */
  flow.live.push(Object.assign(() => { fit(); place() }, { redo: d => { for (const [i, node] of items) if (list[i] === d) { node.remove(); items.delete(i) } shown = -1; place() } }));
  if (o.slide) stage.classList.add(o.slide > 0 ? 'slidel' : 'slider');
  const fresh = !o.slide && !!S.q && flow.seen !== key + n && !matchMedia('(prefers-reduced-motion: reduce)').matches; if (!small || o.first) flow.seen = key + n;
  if (fresh) for (let i = Math.max(0, cur - 12); i <= Math.min(n - 1, cur + 12); i++) { const node = make(i); node.style.transform = `translate(${(Math.random() - .5) * 1500}px,${(Math.random() - .5) * 700}px) rotate(${(Math.random() - .5) * 80}deg) scale(.5)`; node.style.opacity = '0'; node.style.transitionDelay = Math.round(Math.random() * 260) + 'ms' }
  requestAnimationFrame(() => requestAnimationFrame(() => {
    fit();
    if (fresh) { stage.classList.add('fly'); setTimeout(() => { stage.classList.remove('fly'); items.forEach(node => { node.style.transitionDelay = '' }) }, 1300) }
    place();
  }));
  const pos = !small && lab('pos') !== 'None' && el('div', { className: 'posrow' }, lab('pos') === 'Line' && bar, count);
  return el('section', { className: 'flow' + (small ? ' small' : '') }, above && cap, split && capTop, stage, pos, !above && cap);
}
const COLS = {
  cover: ['', d => cover(d), null, '52px'],
  t: ['Title', d => S.tall ? [el('b', {}, d.t), el('span', {}, d.a)] : d.t, 'title', '32%'], a: ['Author', d => d.a, 'author', '16%'], y: ['Year', d => fmtYear(d.y), 'pub', '76px'],
  born: ['Born', d => fmtYear(d.born), 'born', '76px'], kind: ['Kind', d => d.kind, null, '76px'],
  tags: ['Subjects', d => topics(d).map(label).join(' · '), null, 'auto'], span: ['Period', span, 'period', '120px'],
  p: ['Progress', d => el('span', { className: 'bar', title: `${Math.round(d.p * 100)}%` }, el('i', { style: `width:${d.p >= .95 ? 100 : Math.round(d.p * 100)}%` })), 'p', '96px'],
  nh: ['Notes', d => d.nh || '', 'nh', '70px'], rating: ['Rating', d => '★'.repeat(rating(d)), null, '80px'],
  w: ['Words', d => d.w ? d.w.toLocaleString() : '', null, '90px'],
  saved: ['Added', d => d.saved, 'saved', '112px'], last: ['Last read', d => d.last, 'last', '112px'], loc: ['Where', d => d.loc, null, '90px'],
};
function table(list) {
  const small = innerWidth <= 600, cols = (S.tall && !small ? ['cover'] : []).concat(small ? ['t', 'p'] : S.cols.filter(k => COLS[k] && k !== 'cover'));   // a phone has room for the title and how far you are
  let dragging = null;
  const head = el('tr', {}, el('th', { className: 'c' }, tickbox(false, pickAll, 'Tick them all')), cols.map(k => {
    const [name, , sort, w0] = COLS[k], w = small && k === 't' ? 'auto' : w0;
    const th = el('th', { className: sort && sort === S.sort ? 'on' : '', style: `width:${w}`, draggable: k !== 'cover' }, name + (sort && sort === S.sort ? (S.dir > 0 ? ' ↓' : ' ↑') : ''));
    th.onclick = () => sort && go({ sort, dir: S.sort === sort ? -S.dir : 1 });
    th.oncontextmenu = e => { e.preventDefault(); showMenu(e) };
    th.ondragstart = e => { dragging = k; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', k) };
    th.ondragover = e => { if (dragging && dragging !== k && k !== 'cover') { e.preventDefault(); th.classList.add('over') } };
    th.ondragleave = () => th.classList.remove('over');
    th.ondrop = e => { e.preventDefault(); const from = S.cols.indexOf(dragging), to = S.cols.indexOf(k); if (from < 0 || to < 0) return; S.cols.splice(to, 0, S.cols.splice(from, 1)[0]); store.set('cols2', S.cols); render() };
    return th;
  }));
  const row = d => {
    const tr = el('tr', { className: (d.id === S.peek ? 'sel' : '') + (Pick.ids.has(d.id) ? ' picked' : ''), 'data-id': d.id, tabIndex: 0 }, el('td', { className: 'c' }, tickbox(Pick.ids.has(d.id), e => pickOne(d, e), `Tick ${d.t}`)), cols.map(k => {
      const v = small && k === 't' ? [el('b', {}, d.t), el('span', {}, d.a)] : COLS[k][1](d);
      return el('td', { className: k === 'cover' ? 'thumb' : k === 't' ? 't' : ['nh', 'w', 'y', 'born', 'saved', 'last', 'span'].includes(k) ? 'num' : '', title: typeof v === 'string' ? v : '' }, v);
    }));
    tr.onclick = e => pickClick(d, e) || openPeek(d.id, tr); tr.onkeydown = e => { if (e.target !== tr) return; if (e.key === 'Enter') openPeek(d.id, tr); if (e.key === ' ') { e.preventDefault(); pickOne(d, e) } }; tr.ondblclick = () => window.open(d.file || d.url, '_blank');
    return tr;
  };
  const items = l => { const groups = grouped(l), one = d => ({ key: d.id, make: () => row(d) }); return groups ? groups.flatMap(([name, docs]) => [{ key: 'group|' + name + docs.length, head: true, make: () => el('tr', { className: 'grouprow' }, el('td', { colSpan: cols.length + 1 }, name, el('i', {}, String(docs.length)))) }, ...docs.map(one)]) : l.map(one) };
  const gap = () => el('tbody', { className: 'gap' }, el('tr', {}, el('td', { colSpan: cols.length + 1 }))), above = gap(), below = gap(), box = el('tbody');
  const h = { row: S.tall || small ? 60 : 32, head: 40 };
  const w = windowed({ box, start: above, per: () => 1, height: it => it.head ? h.head : h.row, space: (a, b) => { above.firstChild.firstChild.style.height = a + 'px'; below.firstChild.firstChild.style.height = b + 'px'; above.hidden = !a; below.hidden = !b } });
  /* the lines are drawn, then measured: borders and typefaces decide the last pixel */
  const fit = () => { w.measure().draw(); const a = box.querySelector('tr:not(.grouprow)'), b = box.querySelector('.grouprow'), was = h.row + h.head; if (a) h.row = a.getBoundingClientRect().height; if (b) h.head = b.getBoundingClientRect().height; if (h.row + h.head !== was) w.measure().draw() };
  const set = (l, id) => { w.set(items(l), id); if (box.isConnected) w.measure().draw() };
  box.onkeydown = e => arrows(e, box, 1);
  set(list); VIEW = { set, ready: fit };
  return el('div', { className: 'tablewrap' }, el('table', { className: S.tall || small ? 'tall' : '' }, el('thead', {}, head), above, box, below));
}

/* ---------- kinship: which books sit near which ---------- */
const tagN = {}; for (const d of LIB.docs) for (const t of d.tags) tagN[t] = (tagN[t] || 0) + 1;
const idf = t => STAR.test(t) || PERSONAL.has(t) ? 0 : Math.log(LIB.docs.length / tagN[t]);
function kin(a, b) { let s = a.a && a.a === b.a ? 2.500 : 0; for (const t of a.tags) if (b.tags.includes(t)) s += idf(t); return s }
const related = (d, n = 8) => LIB.docs.filter(o => o !== d).map(o => [kin(d, o), o]).filter(x => x[0] > 2).sort((x, y) => y[0] - x[0]).slice(0, n).map(x => x[1]);

/* ---------- map: the current books as a web of kinship ---------- */
let mapLoop = 0;
function map(list) {
  cancelAnimationFrame(mapLoop);
  const docs = list.slice(0, 240), css = getComputedStyle(document.documentElement), ink = css.getPropertyValue('--fg').trim(), paper = css.getPropertyValue('--paper2').trim();
  const cv = el('canvas', { className: 'map' }), wrap = el('div', { className: 'mapwrap' }, cv, el('p', { className: 'maphint' }, docs.length < list.length ? `First ${docs.length} of ${list.length} · ` : '', 'Lines join books that share subjects or an author · click a book to gather its neighbours, click it again to open it · drag to move, scroll to zoom'));
  const shelfIx = d => Math.max(0, LIB.shelves.findIndex(s => s.ids.includes(d.id)));
  const N = docs.map((d, i) => { const a = shelfIx(d) / LIB.shelves.length * 6.283 + (hash(d.id) % 100) / 160, r = 240 + hash(d.t) % 160; const img = new Image(); if (d.kind === 'book' && d.img) img.src = pic(d, 100); return { d, i, x: Math.cos(a) * r, y: Math.sin(a) * r, vx: 0, vy: 0, img, e: [] } });
  const E = [];
  for (const n of N) { const best = N.filter(m => m !== n).map(m => [kin(n.d, m.d), m]).filter(x => x[0] > 2.200).sort((x, y) => y[0] - x[0]).slice(0, 3); for (const [w, m] of best) if (!E.some(e => e[0] === m && e[1] === n)) { E.push([n, m, w]); n.e.push(m); m.e.push(n) } }
  let k = .8, ox = 0, oy = 0, hot = null, sel = null, tx = null, ty = null, alpha = 1, W = 0, H = 0, drag = null, moved = false;
  const size = () => { const dpr = devicePixelRatio || 1; W = wrap.clientWidth; H = Math.max(420, innerHeight - 250); cv.width = W * dpr; cv.height = H * dpr; cv.style.height = H + 'px'; cv.getContext('2d').setTransform(dpr, 0, 0, dpr, 0, 0) };
  const sx = n => W / 2 + ox + n.x * k, sy = n => H / 2 + oy + n.y * k;
  function tick() {
    for (let i = 0; i < N.length; i++) for (let j = i + 1; j < N.length; j++) { const a = N[i], b = N[j]; let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy + 40; const f = 9000 / d2 * alpha; dx *= f / Math.sqrt(d2); dy *= f / Math.sqrt(d2); a.vx += dx; a.vy += dy; b.vx -= dx; b.vy -= dy }
    for (const [a, b, w] of E) { const dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, f = (d - 130) * .012 * Math.min(w, 6) / 3 * alpha; a.vx += dx / d * f; a.vy += dy / d * f; b.vx -= dx / d * f; b.vy -= dy / d * f }
    for (const n of N) { n.vx -= n.x * .0016 * alpha; n.vy -= n.y * .0016 * alpha; n.x += n.vx; n.y += n.vy; n.vx *= .82; n.vy *= .82 }
    alpha *= .992;
  }
  function draw() {
    const c = cv.getContext('2d'); c.clearRect(0, 0, W, H);
    const focus = hot || sel, near = focus && new Set([focus, ...focus.e]);
    c.lineWidth = 1; for (const [a, b] of E) { const on = focus && (a === focus || b === focus); c.globalAlpha = focus ? (on ? .35 : .03) : .08; c.strokeStyle = ink; c.beginPath(); c.moveTo(sx(a), sy(a)); c.lineTo(sx(b), sy(b)); c.stroke() }
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = ink;
    for (const n of N) {   // every book is its title; the one in hand and its neighbours are darker
      const main = n === focus, on = !near || near.has(n), t = n.d.t.replace(/\s*[:(].*/, '');
      c.globalAlpha = on ? (main ? 1 : near ? .9 : .6) : .1;
      c.font = main ? '500 16px Newsreader, Georgia, serif' : `${Math.max(9, Math.min(13, 11 * Math.sqrt(k / .7)))}px "Hanken Grotesk", Inter, sans-serif`;
      c.fillText(t.length > 26 && !main ? t.slice(0, 24) + '…' : t, sx(n), sy(n));
    }
    c.globalAlpha = 1;
  }
  const loop = () => { if (!document.contains(cv)) return; if (alpha > .02) { tick(); tick() } if (tx != null) { ox += (tx - ox) * .14; oy += (ty - oy) * .14; if (Math.abs(tx - ox) + Math.abs(ty - oy) < 1) tx = null } draw(); mapLoop = requestAnimationFrame(loop) };
  const at = e => { const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; let best = null, bd = 26 * 26; for (const n of N) { const d = (sx(n) - x) ** 2 + (sy(n) - y) ** 2; if (d < bd) { bd = d; best = n } } return best };
  cv.onpointerdown = e => { tx = null; drag = [e.clientX, e.clientY, ox, oy]; moved = false; cv.setPointerCapture(e.pointerId) };
  cv.onpointermove = e => { if (drag) { ox = drag[2] + e.clientX - drag[0]; oy = drag[3] + e.clientY - drag[1]; if (Math.abs(e.clientX - drag[0]) + Math.abs(e.clientY - drag[1]) > 5) moved = true } else { hot = at(e); cv.style.cursor = hot ? 'pointer' : 'grab' } };
  cv.onpointerup = e => { const n = !moved && at(e); drag = null; if (n && n === sel) openPeek(n.d.id); else if (n) { sel = n; tx = -n.x * k; ty = -n.y * k } else if (!moved) sel = null };
  cv.onpointerleave = () => { hot = null };
  cv.addEventListener('wheel', e => { if (e.ctrlKey) return; e.preventDefault(); const r = cv.getBoundingClientRect(), mx = e.clientX - r.left - W / 2, my = e.clientY - r.top - H / 2, k2 = Math.max(.3, Math.min(5, k * (e.deltaY < 0 ? 1.12 : .89))); ox = mx - (mx - ox) * k2 / k; oy = my - (my - oy) * k2 / k; k = k2 }, { passive: false });
  requestAnimationFrame(() => { size(); loop() });
  return wrap;
}

/* ---------- highlights: the quote strip and the review ---------- */
/* a highlight reads as a quotation when it starts a sentence and ends one */
const whole = x => /^[“"'‘(]?[A-Z]/.test(x) && /[.!?”"’)]$/.test(x);
const tidy = x => x.replace(/\s+/g, ' ').replace(/ ([.,;:!?])/g, '$1').trim();
const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]] } return a };
const hkey = h => hash(h.x).toString(36);
const hstate = h => S.hs[hkey(h)] || {};
const cards = (d, strict) => (LIB.hl[d.id] || []).map(h => ({ d, x: tidy(h.x), n: h.n }))
  .filter(h => !hstate(h).hide && (strict ? h.x.length > 70 && h.x.length < 380 && whole(h.x) : h.x.length > 60 && h.x.length < 900));
/* a fresh order on every load; one from each book before any book comes round again */
function deck(docs, strict) {
  const per = shuffle(docs.map(d => shuffle(cards(d, strict))).filter(a => a.length)), out = [];
  for (let i = 0; per.some(a => a[i]); i++) for (const a of per) if (a[i]) out.push(a[i]);
  return out;
}
/* keep / memorise / hide: remembered here and queued as pending; not yet written to Readwise */
function markHl(h, k, done) {
  const s = S.hs[hkey(h)] || (S.hs[hkey(h)] = {}); s[k] = !s[k]; store.set('hs', S.hs);
  queue({ id: h.d.id, title: h.d.t, op: `highlight ${k}`, value: (s[k] ? '' : 'undo: ') + h.x.slice(0, 90) }); chrome(); toast(s[k] ? done : 'Undone');
}
function hlActions(h, again) {
  const s = hstate(h), b = (name, k, done) => { const x = el('button', { className: 'quiet', 'aria-pressed': String(!!s[k]) }, name); x.onclick = e => { e.stopPropagation(); markHl(h, k, done); again(k) }; return x };
  return [b('Keep', 'keep', 'Kept as a favourite'), b('Memorise', 'mem', 'Added to memorise'), b('Hide', 'hide', 'You will not see that one again')];
}
/* a quotation of at most max characters from this book: a whole one if there is one, else the shortest, cut cleanly */
/* highlights carry the page's line breaks and marks with them: "prob- lem", "_really_" */
const mend = x => x.replace(/(\p{Ll})[-‐] (?!(?:and|or|to|und|et)\b)(?=\p{Ll})/gu, '$1').replace(/(^|\W)_([^_\n]+)_(?=\W|$)/g, '$1$2');
function shortQuote(d, max = 230) { return mend(shortest(d, max)) }
function shortest(d, max) {
  const all = [...cards(d, true), ...cards(d)], fit = all.filter(h => h.x.length <= max);
  if (fit.length) return fit[hash(d.id) % fit.length].x;
  if (!all.length) return '';
  const x = all.sort((a, b) => a.x.length - b.x.length)[0].x, cut = x.slice(0, max), stop = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('; '), cut.lastIndexOf(', '));
  return (stop > max * .5 ? cut.slice(0, stop + 1) : cut.slice(0, cut.lastIndexOf(' '))).replace(/[,;:]$/, '') + '…';
}
function quoteText(h, long) {
  const p = el('p', { className: long ? 'long' : '' });
  if (!S.cloze) { p.textContent = mend(h.x); return p }
  const words = h.x.split(/(\s+)/), cand = words.map((w, i) => [w.replace(/[^\p{L}]/gu, ''), i]).filter(([w]) => w.length >= 7).sort((a, b) => hash(a[0]) - hash(b[0])).slice(0, 2).map(c => c[1]);
  words.forEach((w, i) => { if (cand.includes(i)) { const s = el('span', { className: 'blank', title: 'Reveal' }, w); s.onclick = e => { e.stopPropagation(); s.classList.add('shown') }; p.append(s) } else p.append(w) });
  return p;
}
/* the strip: one quotation from the books in view, turning over on a timer; rest the pointer on a book to hear from that book */
const Q = { cards: [], i: 0, key: '', t: 0, dwell: 0, held: null }, QSECS = 14;
const CHEVRON = { '‹': '<svg viewBox="0 0 20 44" aria-hidden="true"><path d="M15 4 5 22l10 18"/></svg>', '›': '<svg viewBox="0 0 20 44" aria-hidden="true"><path d="M5 4l10 18L5 40"/></svg>' };
function quote(list) {
  const box = $('#quote'), on = S.quote && !S.q && !special() && !['table', 'map', 'shelves'].includes(S.view) && S.group !== 'author';
  clearTimeout(Q.t);
  const key = on ? [S.sec, S.tagf, list.length].join('|') : '';
  if (key !== Q.key) { Q.cards = on ? deck(list, true) : []; Q.i = 0; Q.key = key; Q.held = null }
  box.className = on && Q.cards.length ? 'pinned' : '';
  quoteShow();
}
function quoteShow() {
  const box = $('#quote'), n = Q.cards.length, h = Q.held || (n ? Q.cards[((Q.i % n) + n) % n] : null);
  clearTimeout(Q.t);
  if (!h) return put(box);
  const step = d => { Q.held = null; Q.i += d; quoteShow() };
  const p = quoteText(h); p.onclick = () => p.classList.toggle('open');
  const src = el('button', { className: 'src' }, `${h.d.t}${h.d.a ? ' · ' + h.d.a : ''}`); src.onclick = () => openPeek(h.d.id);
  const arrow = (glyph, d, name) => { const a = el('button', { className: 'qa', 'aria-label': name, title: name, innerHTML: CHEVRON[glyph] }); a.onclick = () => step(d); return a };
  const sec = el('section', { className: 'quote' },
    el('div', { className: 'qb' }, p, el('footer', {}, src, el('span', { className: 'qc' },
      hlActions(h, k => { if (k === 'hide') { Q.cards = Q.cards.filter(c => c.x !== h.x); Q.held = null } quoteShow() }).filter((b, i) => i !== 1)))),
    arrow('‹', -1, 'Previous'), arrow('›', 1, 'Next'), el('i', { className: 'qt' }));
  put(box, sec);
  const run = () => { clearTimeout(Q.t); Q.t = setTimeout(() => step(1), QSECS * 1000) };
  sec.onpointerenter = () => { clearTimeout(Q.t); sec.classList.add('hold') };
  sec.onpointerleave = () => { sec.classList.remove('hold'); sec.querySelector('.qt').replaceWith(el('i', { className: 'qt' })); run() };
  run();
}
function quoteHover(d) {
  if (d && Date.now() - scrolled < 400) return;   // books sliding under a still pointer are not being pointed at
  clearTimeout(Q.dwell);
  if (!d || !Q.key) return;
  Q.dwell = setTimeout(() => { const c = shuffle(cards(d, true))[0] || shuffle(cards(d))[0]; if (c && $('#quote .quote') && !(Q.held && Q.held.d === d)) { Q.held = c; quoteShow() } }, 900);
}
function review() {
  if (review.key !== S.rf || !review.cards) { review.cards = deck(LIB.docs).filter(h => S.rf === 'all' || hstate(h)[S.rf]); review.key = S.rf; S.ri = 0 }
  const cs = review.cards, tabs = el('div', { className: 'rtabs' }, [['all', 'All'], ['keep', 'Kept'], ['mem', 'To memorise']].map(([k, name]) => { const t = el('button', { className: 'quiet', 'aria-pressed': String(S.rf === k) }, name); t.onclick = () => { S.rf = k; render() }; return t }));
  review.step = review.reveal = () => {};
  if (!cs.length) return el('section', { className: 'review' }, tabs, el('p', { className: 'empty' }, S.rf === 'all' ? 'No highlights yet.' : 'Nothing marked yet. Use Keep or Memorise on a highlight.'));
  const i = ((S.ri % cs.length) + cs.length) % cs.length, h = cs[i];
  const step = n => { S.ri = i + n; render() };
  const src = el('button', { className: 'src' }, cover(h.d), el('span', {}, `${h.d.t}${h.d.a ? ' · ' + h.d.a : ''}`)); src.onclick = () => openPeek(h.d.id);
  const b = (name, key, fn, on) => { const x = el('button', { className: 'quiet', 'aria-pressed': String(!!on) }, name, key && el('kbd', {}, key)); x.onclick = fn; return x };
  const arrow = (glyph, d, name, side) => { const a = el('button', { className: 'qa ' + side, 'aria-label': name, title: name, innerHTML: CHEVRON[glyph] }); a.onclick = () => step(d); return a };
  review.step = step; review.reveal = () => document.querySelectorAll('.review .blank').forEach(s => s.classList.add('shown'));
  return el('section', { className: 'review' }, tabs, arrow('‹', -1, 'Previous', 'l'), arrow('›', 1, 'Next', 'r'), quoteText(h, h.x.length > 380), h.n && el('div', { className: 'note' }, h.n),
    el('footer', {}, src, el('span', { className: 'sp' }), hlActions(h, k => { if (k === 'hide') review.cards = cs.filter(c => c !== h); render() }),
      b('Cloze', 'C', () => { S.cloze = !S.cloze; store.set('cloze', S.cloze); render() }, S.cloze), S.cloze && b('Reveal', 'Space', review.reveal),
      el('span', {}, `${i + 1} of ${cs.length}`)));
}

/* ---------- chrome ---------- */
/* a hidden sidebar is out of the keyboard's way */
rail.shut = () => { $('#rail').inert = !S.railOpen };
function rail() {
  const n = t => LIB.docs.filter(t).length;
  const item = (name, patch, count, on) => { const b = el('button', { 'aria-current': String(on), title: name }, el('span', {}, name), count != null && el('i', {}, String(count))); b.onclick = () => go({ q: '', tagf: null, ...patch }); return b };
  const sec = (name, s, count) => item(name, { sec: s, view: toGrid(), ...(S.group === 'author' ? { group: 'none' } : {}) }, count, S.sec === s && !S.q && S.group !== 'author');
  const live = ids => ids.filter(i => byId[i] && byId[i].loc !== 'archive').length;
  /* a heading with an arrow on its left; shut unless you opened it or you are inside it. patch = where the name itself takes you */
  const fold = (name, kids, patch, holds) => {
    const open = S.fold[name] ?? !!holds, arrow = el('button', { className: 'chev', 'aria-expanded': String(open), 'aria-label': open ? 'Close' : 'Open', innerHTML: ICON.chev });
    arrow.onclick = e => { e.stopPropagation(); S.fold[name] = !open; store.set('fold', S.fold); rail() };
    const head = patch ? item(name, patch, null, S.sec === patch.sec && !S.q) : el('button', {}, el('span', {}, name)); if (!patch) head.onclick = arrow.onclick;
    return [el('div', { className: 'fold' }, arrow, head), open && el('div', { className: 'kids' }, kids)];
  };
  const shelf = s => { const x = LIB.shelves.find(o => o.name === s); return x && sec(SHELFNAME[s] || s, 'shelf:' + s, live(x.ids)) };
  const here = areaOf(S.sec), imp = item('Bring something in', {}, null, false); imp.onclick = () => bringOpen();
  const pin = el('button', { className: 'pin', 'aria-pressed': String(S.railPin), title: S.railPin ? 'Let it close when you click away' : 'Keep it open' }, S.railPin ? 'Pinned' : 'Pin'); pin.onclick = () => { S.railPin = !S.railPin; store.set('railPin', S.railPin); render() };
  put($('#railList'), pin,
    AREAS.map(a => fold(a[0], a[1].map(shelf), { sec: 'area:' + a[0], view: toGrid() }, here === a || a[0] === 'Literature')), el('hr'),
    fold('Status', [['reading', 'In progress'], ['shortlist', 'Shortlist'], ['unread', 'Unread'], ['finished', 'Finished'], ['archive', 'Archive']].map(([s, name]) => sec(name, 'status:' + s, n(d => inStatus(d, s)))), null, S.sec.startsWith('status:')),
    fold('Type', Object.keys(KIND).filter(k => n(d => d.kind === k)).map(k => { const b = el('button', { 'aria-current': String(S.kind === k), title: 'Show only ' + KIND[k].toLowerCase() + ', on every shelf' }, el('span', {}, KIND[k]), el('i', {}, String(n(d => d.kind === k && d.loc !== 'archive')))); b.onclick = () => go({ kind: S.kind === k ? '' : k }); return b }), null, !!S.kind),
    fold('More', [item('Authors', { sec: 'kind:book', view: 'grid', group: 'author', sort: 'author', dir: 1 }, null, S.sec === 'kind:book' && S.group === 'author' && S.view === 'grid' && !S.q),
      ...(LIB.mine || []).map(shelf), shelf('Reference'), item('Highlights', { sec: 'review' }, null, S.sec === 'review' && !S.q)], null, ['review', 'shelf:Reference', ...(LIB.mine || []).map(m => 'shelf:' + m)].includes(S.sec)),
    el('span', { className: 'sp' }), sample(), imp);
}
/* the sample library says that it is one */
const sample = () => S.server && S.server.demo ? el('a', { className: 'sample', href: 'https://github.com/nazzacode/librarian#your-own-library', target: '_blank', rel: 'noopener' }, 'Sample library · use your own') : null;
const ZMIN = 52, ZMAX = 240;
let scrolled = 0; addEventListener('scroll', () => { scrolled = Date.now() }, { passive: true });
/* zoom in the grid goes a column at a time. Books on screen glide from where they were to where they now belong, around the
   book under the pointer, which keeps its height on the page; one that changes rows fades in rather than crossing the screen */
const colsAt = (cw, W) => Math.max(1, Math.floor((W + cw * .24 + .5) / (cw * 1.24)));
const cwAt = (cols, W) => Math.floor((W / (cols * 1.24 - .24) - .02) * 100) / 100;
function gridTo(cols, at) {
  const g = $('#content .grid'), w = g.win, W = g.clientWidth, now = colsAt(S.cw, W);
  cols = Math.max(colsAt(ZMAX, W), Math.min(colsAt(ZMIN, W), cols)); if (cols === now) return;
  const was = new Map([...g.children].map(k => [k.at, k.getBoundingClientRect()])), px = at ? at.x : innerWidth / 2, py = at ? at.y : innerHeight / 2;
  let a = 0, near = Infinity; for (const [i, r] of was) { const d = Math.hypot(r.left + r.width / 2 - px, r.top + r.height / 2 - py); if (d < near) { near = d; a = i } }
  for (const k of g.children) if (k.glide) { k.glide.cancel(); k.glide = null }
  const held = was.get(a); zoom(cwAt(cols, W)); w.measure();
  const y = Math.max(0, w.top(a) + (parseFloat(g.style.gridAutoRows) - held.height) / 2 - held.top); w.draw(y); scrollTo({ top: y, behavior: 'instant' });
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const seen = r => r && r.bottom > 0 && r.top < innerHeight;
  for (const k of g.children) {
    const is = k.getBoundingClientRect(), r = was.get(k.at); if (!seen(is)) continue;
    const s = r ? r.width / is.width : .9, dx = r ? r.left - is.left : 0, dy = r ? r.top - is.top : 0, far = !seen(r) || Math.abs(dx) > W * .4;
    k.glide = k.animate(far ? [{ opacity: 0, transform: `scale(${s})` }, { opacity: 1, transform: 'none' }] : [{ transformOrigin: '0 0', transform: `translate(${dx}px,${dy}px) scale(${s})` }, { transformOrigin: '0 0', transform: 'none' }], { duration: 300, easing: 'cubic-bezier(.2,.7,.2,1)' });
  }
}
const gridOn = () => $('#content .grid') && !special();
/* a step of zoom, from the wheel or the keys: dir > 0 = bigger */
function zoomStep(dir, at) {
  if (gridOn()) { const W = $('#content .grid').clientWidth, n = colsAt(S.cw, W); return gridTo(n - dir * Math.max(1, Math.round(n * .1)), at) }
  zoomStep.to = Math.max(ZMIN, Math.min(ZMAX, (zoomStep.on ? zoomStep.to : S.cw) + dir * 14)); zoomStep.at = at;
  if (zoomStep.on) return; zoomStep.on = true;
  const f = () => { const d = zoomStep.to - S.cw, end = Math.abs(d) < 1; hold(() => zoom(end ? zoomStep.to : S.cw + d * .28), zoomStep.at); if (end) zoomStep.on = false; else requestAnimationFrame(f) }; requestAnimationFrame(f);
}
/* Shelves: the row under the pointer (or in the middle of the window) stays where it is while every row changes height */
function hold(f, at) {
  const y = at ? at.y : innerHeight / 2, row = [...document.querySelectorAll('#content section.shelf')].find(x => x.getBoundingClientRect().bottom > y), was = row && row.getBoundingClientRect(), k = was && (y - was.top) / was.height;
  f(); if (row) { const now = row.getBoundingClientRect(); scrollBy({ top: now.top + k * now.height - y, behavior: 'instant' }) }
}
function zoom(v) { S.cw = Math.max(ZMIN, Math.min(ZMAX, v)); store.set('cw', S.cw); document.documentElement.style.setProperty('--cw', S.cw + 'px'); const k = $('.ctl .slider i'); if (k) k.style.left = ((S.cw - ZMIN) / (ZMAX - ZMIN) * 100) + '%'; if (special()) return; if (S.view === 'shelves' || S.view === 'stack') (flow.live || []).forEach(f => f()); else if (S.view === 'table') { clearTimeout(zoom.t); zoom.t = setTimeout(render, 120) } }
function slider() {
  const s = el('div', { className: 'slider', tabIndex: 0, role: 'slider', 'aria-label': 'Cover size', title: 'Ctrl + scroll' }, el('i', { style: `left:${(S.cw - ZMIN) / (ZMAX - ZMIN) * 100}%` }));
  const at = e => { const r = s.getBoundingClientRect(), v = ZMIN + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (ZMAX - ZMIN); if (gridOn()) gridTo(colsAt(v, $('#content .grid').clientWidth)); else hold(() => zoom(v)) };
  s.onpointerdown = e => { s.setPointerCapture(e.pointerId); at(e); s.onpointermove = at };
  s.onpointerup = () => { s.onpointermove = null };
  s.onkeydown = e => { if (e.key === 'ArrowRight') zoomStep(1); if (e.key === 'ArrowLeft') zoomStep(-1) };
  return s;
}
function menuOf(e, title, items) {
  const m = $('#menu'), at = e.currentTarget && e.currentTarget.getBoundingClientRect ? e.currentTarget.getBoundingClientRect() : (menuOf.at || { left: e.clientX, bottom: e.clientY });
  menuOf.at = { left: at.left, bottom: at.bottom };
  put(m, title && el('h6', {}, title), items.map(it => { if (it === '-') return el('hr'); if (it.head) return el('h6', {}, it.head); const b = el('button', {}, el('span', { className: 'ck' }, it.on ? '•' : ''), it.icon && el('span', { className: 'ci', innerHTML: it.icon }), it.label, it.right && el('span', { className: 'r' }, it.right)); b.onclick = ev => { if (!it.keep) m.hidden = true; it.do(ev) }; return b }));
  m.hidden = false; m.style.left = Math.max(8, Math.min(at.left, innerWidth - m.offsetWidth - 12)) + 'px'; m.style.top = Math.max(8, Math.min(at.bottom + 8, innerHeight - m.offsetHeight - 12)) + 'px';
}
const toggle = (arr, k, key) => { const i = arr.indexOf(k); i < 0 ? arr.push(k) : arr.splice(i, 1); store.set(key, arr); render() };
function showMenu(e) {
  const again = () => showMenu({});
  const sw = (name, k) => ({ label: name, on: S[k], keep: true, do: () => { S[k] = !S[k]; store.set(k, S[k]); render(); again() } });
  const prog = (k, name) => ({ label: name, on: S.prog === k, keep: true, do: () => { S.prog = S.exp || S.prog !== k ? k : 'off'; store.set('prog3', S.prog); render(); again() } });
  const progress = S.exp ? ['-', { head: 'Progress' }, prog('bar', 'Bar'), prog('line', 'Line'), prog('off', 'None')] : [{ ...prog('line', 'Progress'), on: S.prog !== 'off', do: () => { S.prog = S.prog === 'off' ? 'line' : 'off'; store.set('prog3', S.prog); render(); again() } }];
  if (S.view === 'table') return menuOf(e, 'Columns', Object.entries(COLS).filter(([k]) => k !== 'cover').map(([k, v]) => ({ label: v[0], on: S.cols.includes(k), keep: true, do: () => { toggle(S.cols, k, 'cols2'); again() } })));
  const under = ([k, name]) => ({ label: name, on: S.under.includes(k), keep: true, do: () => { toggle(S.under, k, 'under4'); again() } });
  if (S.view === 'grid') return menuOf(e, '', [...[['t', 'Title'], ['a', 'Author'], ['year', 'Year']].map(under), sw('Quote', 'quote'), ...(S.exp ? [sw('Titles on articles', 'gt')] : []), ...progress]);
  menuOf(e, '', [sw('Quote', 'fq'), sw('Subjects', 'ft'), ...(S.exp ? [sw('Blurb', 'fb'), sw('Highlights', 'fh'), sw('Title above', 'tabove'), sw('Titles on articles', 'gt')] : []), ...progress]);
}
const VKEY = { shelves: '1', stack: '2', grid: '3', table: '4', map: '5' };   // in the order they are named
const VICON = {
  shelves: '<svg viewBox="0 0 16 16"><rect x="5.500" y="3" width="5" height="10" rx="1"/><path d="M3 4.500v7M13 4.500v7M1 6v4M15 6v4"/></svg>',
  stack: '<svg viewBox="0 0 16 16"><path d="M2 4h12M2 8h12M2 12h12"/><path d="M4 2v2M7 2v2M5 6v2M9 6v2M11 6v2M4 10v2M8 10v2"/></svg>',
  grid: '<svg viewBox="0 0 16 16"><rect x="2.500" y="2.500" width="4.500" height="4.500" rx="1"/><rect x="9" y="2.500" width="4.500" height="4.500" rx="1"/><rect x="2.500" y="9" width="4.500" height="4.500" rx="1"/><rect x="9" y="9" width="4.500" height="4.500" rx="1"/></svg>',
  table: '<svg viewBox="0 0 16 16"><path d="M2 4h12M2 8h12M2 12h12"/></svg>',
  map: '<svg viewBox="0 0 16 16"><circle cx="4" cy="4.500" r="1.500"/><circle cx="12" cy="6" r="1.500"/><circle cx="7" cy="12" r="1.500"/><path d="M5.400 5 10.600 5.800M11 7.300 8 10.700M4.600 6l1.800 4.600"/></svg>',
};
const CICON = {
  View: '<svg viewBox="0 0 16 16"><rect x="2.500" y="2.500" width="4.500" height="4.500" rx="1"/><rect x="9" y="2.500" width="4.500" height="4.500" rx="1"/><rect x="2.500" y="9" width="4.500" height="4.500" rx="1"/><rect x="9" y="9" width="4.500" height="4.500" rx="1"/></svg>',
  Filter: '<svg viewBox="0 0 16 16"><path d="M2.500 4h11M4.500 8h7M6.500 12h3"/></svg>',
  Group: '<svg viewBox="0 0 16 16"><rect x="2.500" y="3" width="11" height="4" rx="1"/><rect x="2.500" y="9" width="11" height="4" rx="1"/></svg>',
  Sort: '<svg viewBox="0 0 16 16"><path d="M5 3v10M5 13l-2.500-2.500M5 13l2.500-2.500M11 13V3M11 3 8.500 5.500M11 3l2.500 2.500"/></svg>',
};
function controls() {
  const ctl = (label, value, fn) => { const b = el('button', { className: 'quiet' }, label, value && [' ', el('b', {}, value)]); b.onclick = fn; return b };
  const own = !S.q && !!S.sorts[sortKey()], std = (S.sort === 'pub' || S.sort === 'rel') && S.dir === 1;
  const sortBtn = ctl('Sort', std ? '' : `${SORTS[S.sort][0]} ${S.dir < 0 ? '↑' : '↓'}`, e => menuOf(e, '', [{ head: own ? 'This shelf only' : 'Every shelf' }, ...Object.entries(SORTS).filter(([k]) => k !== 'rel' || S.q).map(([k, [name]]) => ({ label: name, on: S.sort === k, right: S.sort === k && S.dir < 0 ? 'reversed' : '', do: () => go({ sort: k, dir: S.sort === k ? -S.dir : 1 }) })), '-',
    ...(S.q ? [] : [{ label: 'Only this shelf', on: own, do: () => { if (own) delete S.sorts[sortKey()]; else S.sorts[sortKey()] = [S.sort, S.dir]; store.set('sorts', S.sorts); sortFor(); render() } }])]));
  const groupBtn = ctl('Group', S.group !== 'none' && GROUPS[S.group] ? GROUPS[S.group][0] : '', e => menuOf(e, '', Object.entries(GROUPS).map(([k, [name]]) => ({ label: name, on: S.group === k, do: () => go({ group: k }) }))));
  const show = el('button', { className: 'quiet', title: S.view === 'table' ? 'Which columns' : 'What is shown with the books' }, S.view === 'table' ? 'Columns' : 'Show'); show.onclick = showMenu;
  const STAT = { '': 'Everything', unread: 'Unread', reading: 'Started', finished: 'Finished' };
  const filterBtn = ctl('Filter', [S.kind && KIND[S.kind], S.stat && STAT[S.stat]].filter(Boolean).join(', '), e => menuOf(e, '', [
    { label: 'All kinds', on: !S.kind, do: () => go({ kind: '' }) }, ...Object.keys(KIND).filter(k => LIB.docs.some(d => d.kind === k)).map(k => ({ label: KIND[k], on: S.kind === k, do: () => go({ kind: k }) })), '-',
    ...Object.entries(STAT).map(([k, name]) => ({ label: name, on: S.stat === k, do: () => go({ stat: k }) }))]));
  const VIEWS = { shelves: 'Carousel', stack: 'Shelves', grid: 'Grid', table: 'Table', ...(S.exp && { map: 'Graph' }) };
  const names = Object.entries(VIEWS), views = el('div', { className: 'vsw', role: 'group', 'aria-label': 'View' }, names.map(([v, name], i) => { const b = el('button', { className: 'quiet', 'aria-pressed': String(S.view === v), title: `${name} · ${VKEY[v]}` }, name); b.onclick = () => go({ view: v }); return b }));
  const viewBtn = innerWidth > 900 ? views : ctl('View', VIEWS[S.view], e => menuOf(e, '', Object.entries(VIEWS).map(([v, name]) => ({ label: name, icon: VICON[v], on: S.view === v, do: () => go({ view: v }) }))));
  const BR = { l: '<svg viewBox="0 0 8 22" aria-hidden="true"><path d="M6 4 2 11l4 7"/></svg>', r: '<svg viewBox="0 0 8 22" aria-hidden="true"><path d="M2 4l4 7-4 7"/></svg>' };
  const tog = side => { const b = el('button', { className: 'quiet ctltog', 'aria-expanded': String(S.ctl), 'aria-label': S.ctl ? 'Hide the controls' : 'Show the controls', innerHTML: BR[side] });
    b.onclick = () => { S.ctl = !S.ctl; store.set('ctl', S.ctl); controls.opening = S.ctl; head(current(), isHome()); controls.opening = false }; return b };
  return el('div', { className: 'ctl' + (controls.opening ? ' opening' : '') + (S.ctl ? '' : ' shut') }, viewBtn, tog('l'), S.ctl && [filterBtn, (S.view === 'grid' || S.view === 'table') && groupBtn, S.view !== 'map' && sortBtn, S.view !== 'map' && show, S.view !== 'map' && slider()], S.ctl && tog('r'));
}
function head(list, home) {
  const crumb = !S.q && S.sec !== 'all' && el('button', { className: 'crumb' }, 'Library', el('i', {}, '/')); if (crumb) crumb.onclick = () => go({ sec: 'all', tagf: null, view: 'shelves' });
  const title = S.q ? `“${S.q}”` : S.sec === 'kind:book' && S.group === 'author' && S.view === 'grid' ? 'Authors' : secTitle(S.sec);
  const clear = S.q && el('button', { className: 'quiet' }, 'Clear'); if (clear) clear.onclick = () => go({ q: '' });
  const born = !S.q && S.sec.startsWith('author:') ? (list.find(d => d.born != null) || {}).born : null;
  put($('#head'), !home && el('h1', {}, crumb, title, el('small', {}, S.q ? `${list.length} on your shelves` : born != null ? `born ${fmtYear(born)} · ${list.length} here` : String(list.length))), clear, el('span', { className: 'sp' }), pickBar() || controls());
}
function guide(home) {
  const g = $('#guide'), link = (name, patch, count, on) => { const b = el('button', { 'aria-pressed': String(!!on) }, name, count != null && el('i', {}, String(count))); b.onclick = () => go(patch); return b };
  if (S.q || home || S.group === 'author') return put(g);
  if (S.sec === 'all') return put(g, S.view === 'shelves' || S.view === 'stack' ? [] : AREAS.map(([name]) => link(name, { sec: 'area:' + name, tagf: null }, LIB.docs.filter(secTest('area:' + name)).length)));
  if (S.sec.startsWith('area:')) return put(g, areaOf(S.sec)[1].map(s => link(SHELFNAME[s] || s, { sec: 'shelf:' + s, tagf: null })));
  put(g, topTags(scope()).map(([t, c]) => link(label(t), { tagf: S.tagf === t ? null : t }, c, S.tagf === t)));
}
function scrub(list) {
  let marks = [];
  if (S.view === 'stack' && !S.q) marks = [...document.querySelectorAll('#content section.shelf[id]')].map(s => [s.querySelector('h2 button').textContent, s.id]);
  else if (S.view === 'grid' && VIEW && list.length >= 30) {
    marks = [...VIEW.marks()];
  }
  put($('#scrub'), marks.length > 40 ? [] : marks.map(([label, id]) => { const b = el('button', { title: label }, String(label).length > 11 ? String(label).slice(0, 10) + '…' : label); b.onclick = () => typeof id === 'number' ? VIEW.go(id) : document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }); return b }));
}
/* a message with things to do about it: [[name, do]] */
function toastDo(text, some) { toast(text); const t = $('#toast'); some.forEach(([name, fn]) => { const b = el('button', {}, name); b.onclick = () => { t.hidden = true; fn() }; t.append(b) }); clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, some.length ? 7000 : 2600) }
function toast(text, undo) { const t = $('#toast'), b = undo && el('button', {}, 'Undo'); if (b) b.onclick = undo; put(t, text, b); t.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => t.hidden = true, undo ? 8000 : 2600) }

/* ---------- book panel: one page, notebook and all ---------- */
const closePeek = () => { if (S.peek || S.fresh) Address.close() || (S.peek = S.fresh = null, peek()) };
function openPeek(id, from) {
  const r = from && from.getBoundingClientRect ? from.getBoundingClientRect() : null;
  S.fresh = null; S.from = r && r.width ? { r, img: (from.querySelector('img') || {}).src } : null; S.peek = id; peek();
}
/* the book leaves the shelf, turns over, and its back is the notebook */
function flip(p, from) {
  const r = p.getBoundingClientRect(), f = from.r, s = f.height / r.height, dx = f.left + f.width / 2 - (r.left + r.width / 2), dy = f.top + f.height / 2 - (r.top + r.height / 2);
  const face = el('div', { className: 'flipface', style: `left:${f.left}px;top:${f.top}px;width:${f.width}px;height:${f.height}px` }, from.img && el('img', { src: from.img, alt: '' }));
  document.body.append(face);
  const o = { duration: 620, easing: 'cubic-bezier(.3,.1,.2,1)' }, P = 'perspective(2200px) ';
  face.animate([{ transform: P + 'translate(0,0) scale(1) rotateY(0deg)' }, { transform: P + `translate(${-dx}px,${-dy}px) scale(${1 / s}) rotateY(180deg)` }], { ...o, fill: 'forwards' }).onfinish = () => face.remove();
  p.animate([{ transform: P + `translate(${dx}px,${dy}px) scale(${s}) rotateY(-180deg)` }, { transform: P + 'translate(0,0) scale(1) rotateY(0deg)' }], o);
}
function editable(node, d, key, name) {
  node.contentEditable = 'plaintext-only'; node.spellcheck = false;
  node.onfocus = () => { node.dataset.was = node.textContent };
  node.onblur = () => setField(d, key, node.textContent.trim(), name);
  node.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); node.blur() } if (e.key === 'Escape') { e.stopPropagation(); node.textContent = node.dataset.was ?? ''; node.blur() } };
  return node;
}
/* what is known about books you do not have, near a book or by an author. What is kept here shows at once; asking further afield sends a
   title or a name out, so it waits for a click, unless the settings say to look by itself */
const kept = got => { const own = l => l.map(b => ({ ...b, cover: b.cover && b.cover + '&kept=1' })); return Array.isArray(got) ? own(got) : { ...got, results: own(got.results) } };   // nor is a cover sent for
function quietly(box, name, path, rows) {
  const show = got => { const l = rows(got); put(box, l.length ? [el('h3', {}, name), l] : el('p', { className: 'hint' }, `${name}: nothing found.`)) };
  const look = () => { put(box, el('p', { className: 'hint' }, 'Looking')); api(path).then(show).catch(() => put(box, el('p', { className: 'hint' }, 'Open Library did not answer. '), again('Try again'))) };
  const again = text => { const b = el('button', { className: 'quiet lookup' }, text); b.onclick = look; return b };
  if (!S.server) return box;
  if (S.auto) look(); else api(path + '&kept=1').then(got => { if (got && (Array.isArray(got) || got.known)) show(kept(got)); else put(box, again(name)) }).catch(() => {});
  return box;
}
function kinRow(d) {
  const r = related(d, 7), far = kinRow.of === d.id ? kinRow.box : el('div', { className: 'morebooks' });
  if (kinRow.of !== d.id && d.kind === 'book' && d.a) { kinRow.of = d.id; kinRow.box = quietly(far, 'Near this, not on your shelves', `/api/similar?title=${encodeURIComponent(d.t)}&author=${encodeURIComponent(d.a)}`, got => got.filter(b => !owned(b) && !PASSED.has(bookKey(b))).slice(0, 5).map(b => newRow(b, true))) }
  return [r.length ? [el('h3', {}, 'Near this on your shelves'), el('div', { className: 'kin' }, r.map(o => { const b = el('button', { title: `${o.t} · ${o.a}`, 'aria-label': `${o.t} by ${o.a}` }, cover(o)); b.onclick = () => openPeek(o.id); return b }))] : null, far];
}
/* while a book is open in the middle, the page behind it is out of reach; the keyboard goes into the book, and back to where it was */
const BEHIND = () => [$('.top'), $('.frame'), $('#dock'), $('.skip')];
function held(p, on) {
  p.tabIndex = -1; p.setAttribute('role', 'dialog'); p.setAttribute('aria-modal', String(on && S.wide)); BEHIND().forEach(x => { x.inert = on && !$('#veil').hidden });
}
function into(p) { if (!into.from) into.from = document.activeElement === document.body ? { id: S.peek } : { node: document.activeElement, id: S.peek }; p.focus({ preventScroll: true }) }
function out() {
  const f = into.from; into.from = null; BEHIND().forEach(x => { x.inert = false }); rail.shut(); if (!f) return;
  const same = f.node && f.node.isConnected && f.node !== $('#say') ? f.node : [...document.querySelectorAll('#content [data-id]')].find(x => x.dataset.id === f.id) || $('#content .stage');
  if (same) same.focus({ preventScroll: true });
}
const peek = () => { drawPeek(); Address.show(S) };
function drawPeek() {
  const p = $('#peek'), d = byId[S.peek], b = !d && S.fresh;
  $('#veil').hidden = !(b || (d && S.wide));
  if (b && b.kind === 'unknown') { S.fresh = { ...b, kind: 'waiting' }; api('/api/piece?k=' + encodeURIComponent(b.key)).then(got => { if (S.fresh && S.fresh.key === b.key) { S.fresh = null; if (got.key) openPiece(got); else peek() } }).catch(() => {}); return }   // a reload, or a link
  if (b && b.kind === 'waiting') return;
  if (b) { const at = 'new:' + (b.key || '') + b.title; if (p.dataset.id !== at) { p.className = 'peek wide' + (b.kind ? ' piece is-' + b.kind : ''); p.dataset.id = at; p.setAttribute('aria-label', b.title); (b.kind ? piecePage : newBook)(p, b); held(p, true); into(p) } return }
  if (!d) { if (!p.hidden) { p.hidden = true; p.dataset.id = ''; kinRow.of = null; out() } return }
  const fresh = p.dataset.id !== d.id, keep = fresh ? 0 : p.scrollTop;
  p.className = 'peek' + (S.wide ? ' wide' : '') + (fresh ? '' : ' still'); p.dataset.id = d.id; p.setAttribute('aria-label', d.t);
  const f = document.activeElement, name = x => x.tagName + (x.getAttribute('aria-label') || x.textContent), at = !fresh && p.contains(f) && f !== p ? { name: name(f), i: [...$('.do', p).children].indexOf(f) } : null;
  const tool = (icon, name, fn) => { const b = el('button', { title: name, 'aria-label': name, innerHTML: ICON[icon] }); b.onclick = fn; return b };
  const stars = el('div', { className: 'stars', title: 'Rating' }, [1, 2, 3, 4, 5].map(n => { const b = el('button', { className: n <= rating(d) ? 'on' : '', 'aria-label': `${n} of 5` }, n <= rating(d) ? '★' : '☆'); b.onclick = () => setRating(d, rating(d) === n ? 0 : n); return b }));
  const btn = (name, fn) => { const b = el('button', { className: 'pill o' }, name); b.onclick = fn; return b };
  const link = (name, fn) => { const b = el('button', { className: 'quiet' }, name); b.onclick = fn; return b };
  const chips = el('div', { className: 'chips' }, d.tags.filter(t => !STAR.test(t)).map(t => {
    const name = el('button', {}, t); name.onclick = () => go({ sec: 'tag:' + t, q: '', tagf: null, peek: null, view: toGrid() });
    const rm = el('button', { className: 'rm', 'aria-label': `Remove ${t}` }, '×'); rm.onclick = () => setTags(d, d.tags.filter(o => o !== t), `Removed ${t}`);
    return el('span', { className: 'chip' }, name, rm);
  }));
  const add = el('input', { placeholder: 'Add tag', 'aria-label': 'Add tag', list: 'tags' }); add.onfocus = allTags;
  add.onkeydown = e => { const v = add.value.trim().toLowerCase().replace(/\s+/g, '-'); if (e.key === 'Enter' && v) setTags(d, [...d.tags, v], `Tagged ${v}`) };
  chips.append(add);
  const by = editable(el('div', { className: 'by' }, d.a), d, 'a', 'author');
  const fact = (name, node) => el('span', {}, name + ' ', node);
  const facts = el('div', { className: 'facts' },
    fact('First published', editable(el('b', {}, fmtYear(d.y)), d, 'y', 'year')), d.born != null && fact('Author born', el('b', {}, fmtYear(d.born))),
    d.from != null && fact('Covers', el('b', {}, span(d))),
    fact('Kind', el('b', {}, d.kind)), d.w ? fact('Length', el('b', {}, `${d.w.toLocaleString()} words`)) : null,
    fact('Read', el('b', {}, `${Math.round(d.p * 100)}%`)), fact('Added', el('b', {}, d.saved)), d.last && fact('Last opened', el('b', {}, d.last)), fact('In', el('b', {}, d.file ? 'your inbox folder' : d.loc)));
  const hl = (LIB.hl[d.id] || []), others = d.a ? LIB.docs.filter(o => o.a === d.a).length : 0;
  put(p, el('div', { className: 'tools' }, tool(S.wide ? 'side' : 'mid', S.wide ? 'Move to the side' : 'Open in the middle', () => { S.wide = !S.wide; store.set('wide', S.wide); peek() }), tool('x', 'Close', closePeek)),
    el('div', { className: 'hero' }, cover(d), el('div', {}, d.kind !== 'book' && el('div', { className: 'kindtag' }, d.kind), editable(el('h2', {}, d.t), d, 't', 'title'), by, stars)),
    el('div', { className: 'do' }, el('a', { className: 'pill', href: d.file || d.url, target: '_blank', rel: 'noopener' }, d.file ? 'Open the file' : 'Open in Reader'), btn(d.p < .95 ? 'Mark as read' : 'Mark as unread', () => markRead(d, d.p < .95)), el('span', { className: 'sp' }),
      d.loc !== 'shortlist' ? link('Shortlist', () => setLoc(d, 'shortlist')) : link('Unshortlist', () => setLoc(d, 'later')),
      listBtn(docPiece(d)), d.loc !== 'archive' ? link('Archive', () => setLoc(d, 'archive')) : link('Unarchive', () => setLoc(d, 'later')),
      d.a && link(others > 1 ? `All ${others} by ${d.a.split(',')[0]}` : 'Author', () => go({ sec: 'author:' + d.a, q: '', tagf: null, peek: null, view: toGrid() }))),
    chips, d.sum && el('p', { className: 'sum' }, d.sum), facts,
    kinRow(d),
    el('h3', {}, hl.length ? `Notebook · ${hl.length}` : 'Notebook'), d.note && el('p', { className: 'hl' }, d.note),
    hl.map(h => el('p', { className: 'hl' }, mend(tidy(h.x)), h.n && el('small', {}, h.n))), !hl.length && !d.note && el('p', { className: 'sum' }, 'No highlights or notes yet.'));
  p.hidden = false; p.scrollTop = keep; held(p, true);
  if (fresh) into(p); else if (at) (($('.do', p).children[at.i] || [...p.querySelectorAll('button,a,input')].find(x => name(x) === at.name)) || p).focus({ preventScroll: true });   // the same button again, now that the page is new
  if (S.mark) { const h = [...p.querySelectorAll('.hl')].find(x => x.firstChild.textContent === mend(tidy(S.mark))); S.mark = null; if (h) { h.scrollIntoView({ block: 'center' }); h.classList.add('here') } }
  S.from = null;
}

/* ---------- find: bring books in. A request, a title or a pasted list → the wanted list → the fetch queue (server: app/wanted.py) ---------- */
const tkey = t => titleKey({ t: String(t).replace(/\s*[:(\[].*/, '') }).replace(/[^\p{L}\p{N} ]/gu, '');
const W = { rows: [], sel: new Set(), filter: 'all', busy: '', say: '', open: null, poll: 0 };
const WSTAT = { listed: '', queued: 'Queued', searching: 'Searching', fetching: 'Fetching', sending: 'Sending to Reader', inbox: 'In the inbox', sent: 'In Reader', wish: 'No free copy', unreached: 'Could not reach the libraries', missing: 'Not found', failed: 'Failed' };
const wActive = r => ['queued', 'searching', 'fetching', 'sending'].includes(r.status);
/* a cover comes through the server, which keeps it: the browser asks nobody */
const keptCover = u => /^https:\/\/covers\.openlibrary\.org\/b\/id\/\d+-[SML]\.jpg$/.test(u || '') ? '/api/cover?u=' + encodeURIComponent(u) : u || '';
const wantSet = rows => {
  rows = Array.isArray(rows) ? rows : [];
  for (const r of rows) { const was = W.rows.find(o => o.id === r.id); if (was && was.status !== r.status && ['inbox', 'sent', 'wish', 'unreached', 'missing', 'failed'].includes(r.status)) toast(r.status === 'inbox' ? `${r.title} is on your shelves` : `${r.title}: ${WSTAT[r.status].toLowerCase()}`) }
  rows = rows.map(r => ({ ...r, cover: keptCover(r.cover) })); W.rows = rows; if (shelve(rows) && !special()) { render(); if (Box.open) boxPaint(true) } else if (S.sec === 'lists' && !S.q) render(); wantPaint(); liveGets(); wantPoll(); chrome();
};
const wantPost = body => api('/api/wanted', body).then(wantSet).catch(e => toast('The wanted list could not be saved: ' + e.message));
const wantLoad = opened => S.server ? api('/api/wanted' + (opened === true ? '?open=1' : '')).then(wantSet).catch(() => {}) : wantPaint();
function wantPoll() { clearTimeout(W.poll); if (W.rows.some(r => wActive(r) || (S.sec === 'find' && (r.looking || !r.looked)))) W.poll = setTimeout(wantLoad, W.rows.some(wActive) ? 700 : 1300) }
async function findAsk(q) {
  if (S.sec !== 'find' || S.q) go({ sec: 'find', q: '', tagf: null, peek: null });
  if (!S.server) { W.say = 'Start the server to look for books: python3 app/server.py'; return wantPaint() }
  if (q.split('\n').filter(l => l.trim()).length > 1) { W.say = ''; return wantPost({ text: q, ask: 'Pasted list' }) }
  W.busy = q; W.say = ''; wantPaint();
  try { const r = await api('/api/suggest', { q }); W.busy = ''; W.say = r.say; await wantPost({ add: r.books.map(b => ({ ...b, ask: q })) }) }
  catch (e) { W.busy = ''; W.say = 'I could not put a list together just now. ' + e.message; wantPaint() }
}
const FIND_IDEAS = ['The fifty novels every shelf should have', 'Short, readable histories of Japan', 'More like the books I rated five stars', 'The best three books on bureaucracy'];
const find = () => { setTimeout(() => wantLoad(true), 0); const crumb = el('button', { className: 'crumb' }, 'Lists', el('i', {}, '/')); crumb.onclick = () => go({ sec: 'lists' }); return el('section', { className: 'findpage' }, el('div', { className: 'bhead' }, el('h1', {}, crumb, 'Wanted')), el('div', { id: 'want' })) };
function wantPaint() {
  const box = $('#want'); if (!box) return;
  const rows = W.rows.map(r => ({ ...r, have: owned(r) }));
  const can = r => !r.have && !r.file && !wActive(r) && r.status !== 'inbox' && r.status !== 'sent';
  const F = { all: ['All', () => true], todo: ['To fetch', can], going: ['Fetching', wActive], inbox: ['In the inbox', r => r.status === 'inbox'], have: ['On your shelves', r => r.have] };
  W.sel = new Set([...W.sel].filter(id => rows.some(r => r.id === id && can(r))));
  const shown = rows.filter(F[W.filter][1]);
  const pick = (ids, on) => { ids.forEach(id => on ? W.sel.add(id) : W.sel.delete(id)); wantPaint() };
  const act = (name, fn, cls = 'quiet') => { const b = el('button', { className: cls }, name); b.onclick = e => { e.stopPropagation(); fn() }; return b };
  const editions = r => el('tr', { className: 'ed' }, el('td', { colSpan: 6 },
    (r.candidates || []).length ? [el('h6', {}, 'Editions found'), r.candidates.map(c => el('div', { className: 'edrow' }, el('span', {}, [c.title, c.author, c.year, c.format].filter(Boolean).join(' · ')), act('Fetch this one', () => wantPost({ fetch: [r.id], pick: c }))))] : null,
    el('div', { className: 'edrow' }, r.note && el('span', {}, r.note), el('span', { className: 'sp' }), can(r) && act('Fetch', () => wantPost({ fetch: [r.id] })), r.path && el('span', {}, r.path), act('Remove', () => wantPost({ remove: [r.id] })))));
  const line = r => {
    const tr = el('tr', { className: (r.have ? 'have' : '') + (wActive(r) ? ' going' : '') + (W.open === r.id ? ' open' : '') },
      el('td', { className: 'c' }, can(r) && tickbox(W.sel.has(r.id), () => pick([r.id], !W.sel.has(r.id)), 'Select')),
      el('td', { className: 'thumb' }, likeness(bookPiece({ ...r, author: r.author || '' }), 100)),
      el('td', { className: 't' }, el('b', {}, r.title), el('span', {}, r.author)),
      el('td', { className: 'num' }, r.year === '' || r.year == null ? '' : fmtYear(+r.year)),
      el('td', { className: 'why' }, r.why),
      el('td', { className: 'st', title: r.note || '' }, r.status === 'listed' || r.have ? (r.have ? 'On your shelves' : getBtn(r)) : getBtn(r)));
    tr.onclick = () => { if (r.have) return openPeek(r.have.id); W.open = W.open === r.id ? null : r.id; wantPaint() };
    return [tr, W.open === r.id && !r.have && editions(r)];
  };
  const groups = new Map(); for (const r of shown) { const k = r.ask || 'Added by hand'; groups.has(k) || groups.set(k, []); groups.get(k).push(r) }
  const body = [...groups].reverse().map(([name, rs]) => { const ids = rs.filter(can).map(r => r.id), all = ids.length && ids.every(id => W.sel.has(id));
    return [el('tr', { className: 'grouprow' }, el('td', { className: 'c' }, ids.length ? tickbox(all, () => pick(ids, !all), 'Select all of these') : null), el('td', { colSpan: 5 }, name, el('i', {}, String(rs.length)))), rs.map(line)] });
  const sel = [...W.sel], n = k => rows.filter(F[k][1]).length;
  const ideas = el('div', { className: 'ideas' }, FIND_IDEAS.map(t => act(t, () => findAsk(t))));
  put(box,
    W.busy && el('p', { className: 'say' }, el('span', { className: 'dots' }, el('i'), el('i'), el('i')), ` Putting a list together for “${W.busy}”. A long list can take a minute.`),
    !W.busy && W.say && el('p', { className: 'say' }, W.say),
    !rows.length && !W.busy && [el('p', { className: 'hint' }, 'Books you want go here. Search for a title, or paste a list of them into the search box, one per line. Get fetches a free copy where there is one, and shows who sells or lends it where there is not.' + (clerk() ? ' Or let the librarian draft a list:' : '')), clerk() && ideas],
    (rows.length || FOUND.name) ? [
      el('div', { className: 'wantbar' }, Object.entries(F).map(([k, [name]]) => (k === 'all' || n(k)) ? act(name + (k === 'all' ? '' : ' ' + n(k)), () => { W.filter = k; wantPaint() }, 'quiet' + (W.filter === k ? ' on' : '')) : null), el('span', { className: 'sp' }),
        sel.length ? [act(`Fetch ${sel.length}`, () => { wantPost({ fetch: sel }); W.sel.clear() }, 'pill'), act('Remove', () => { wantPost({ remove: sel }); W.sel.clear() })] : el('span', { className: 'mute' }, 'Tick several to fetch them together')),
      el('table', { className: 'want' }, el('colgroup', {}, ['30px', '52px', '32%', '72px', 'auto', '150px'].map(w => el('col', { style: `width:${w}` }))), el('tbody', {}, foundRows(act), body)),
      el('p', { className: 'hint' }, `Free copies from: ${(S.server && S.server.provider) || 'none'}. ${S.server && S.server.upload === 'live' ? 'Books go on to Reader and are tagged.' : `Files land in ${(S.server && S.server.inbox) || 'the inbox folder'}; nothing is sent to Readwise from here.`}`)] : null);
}
/* everything by an author, above the wanted list (/api/author; server: app/catalogue.py) */
const FOUND = { author: '', name: '', rows: [], seq: 0 };
const FMARK = { owned: 'On your shelves', wanted: 'On the list', inbox: 'In the inbox', sent: 'In Reader', rejected: 'Not interested', none: '' };
async function lookAuthor(name) {
  const seq = ++FOUND.seq;
  try { const r = await api(`/api/author?name=${encodeURIComponent(name)}`); if (seq === FOUND.seq) { Object.assign(FOUND, { author: name, name: `All of ${name}`, rows: r.results }); wantPaint() } } catch (e) { toast('Could not list that author') }
}
function foundRows(act) {
  if (!FOUND.name) return null;
  const again = () => lookAuthor(FOUND.author);
  const book = b => ({ title: b.title, author: b.author, year: b.year, cover: b.cover, pick: b.pick, interested: true, ask: FOUND.name });
  const line = b => {
    const by = el('span', { className: 'by', title: `All of ${b.author}` }, b.author); by.onclick = e => { e.stopPropagation(); lookAuthor(b.author) };
    const tr = el('tr', { className: 'found' + (b.mark === 'owned' ? ' have' : '') },
      el('td', { className: 'c' }), el('td', { className: 'thumb' }, el('div', { className: 'cover' }, b.cover && el('img', { src: b.cover, alt: '', loading: 'lazy', className: 'in' }))),
      el('td', { className: 't' }, el('b', {}, b.title), by), el('td', { className: 'num' }, b.year === '' ? '' : fmtYear(+b.year)),
      el('td', { className: 'why' }, { standardebooks: 'Standard Ebooks', gutenberg: 'Project Gutenberg' }[b.file] || ''),
      el('td', { className: 'st' }, b.mark !== 'none' ? b.mark === 'wanted' ? getBtn(b) : FMARK[b.mark] + (b.read ? ', read' : '') : el('span', { className: 'wacts' },
        getBtn(b), act('Later', () => wantPost({ add: [book(b)] }).then(again)), act('Pass', () => wantPost({ reject: [{ title: b.title, author: b.author }] }).then(again)))));
    tr.onclick = () => b.doc ? openPeek(b.doc) : openNew(b);
    return tr;
  };
  const todo = FOUND.rows.filter(b => b.mark === 'none');
  return [el('tr', { className: 'grouprow' }, el('td', { className: 'c' }), el('td', { colSpan: 5 }, FOUND.name, el('i', {}, String(FOUND.rows.length)),
    el('span', { className: 'wacts' }, FOUND.author && todo.length ? act(`Want all ${todo.length}`, () => wantPost({ author: FOUND.author }).then(again)) : null,
      act('Close', () => { Object.assign(FOUND, { author: '', name: '', rows: [] }); wantPaint() })))), FOUND.rows.map(line)];
}
/* a book the librarian names that is not on the shelves */
const wantRow = b => { const n = el('div', { className: 'catrow' }, el('div', { className: 'tx' }, el('b', {}, b.title), el('span', {}, [b.author, b.why].filter(Boolean).join(' · '))), getBtn(b)); n.onclick = () => openNew(b); return n };

/* ---------- the librarian ---------- */
/* is there one? Not without the server, nor while the Claude command line is missing or not signed in */
const clerk = () => !!S.server && S.server.librarian !== false;
const IDEAS = ['Something short for a train journey', 'What should I read next on cities?', 'Which books have I started and abandoned?', 'Three novels I do not own but would love'];
const hello = () => { const h = new Date().getHours(); return `Good ${h < 12 ? 'morning' : h < 18 ? 'afternoon' : 'evening'}. What are you in the mood for?` };
function desk() {
  const box = $('#desk'); if (!clerk()) S.desk = false; box.hidden = !S.desk;
  if (!S.desk) return;
  const close = el('button', { className: 'x', 'aria-label': 'Close', title: 'Close' }, '×'); close.onclick = () => { S.desk = false; desk() };
  const turn = c => [el('div', { className: 'me' }, c.q),
    c.wait ? el('div', { className: 'dots' }, el('i'), el('i'), el('i')) : [el('p', { className: 'said', innerHTML: String(c.say || '').replace(/[&<>]/g, x => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[x])).replace(/\*(.+?)\*/g, '<i>$1</i>') }),
      (c.picks || []).map(p => { const d = byId[p.id]; if (!d) return null; const b = el('button', { className: 'pick' }, cover(d), el('div', {}, el('b', {}, d.t), el('span', {}, p.why))); b.onclick = () => openPeek(d.id); return b }),
      (c.elsewhere || []).length ? [el('h4', {}, 'Not on your shelves'), c.elsewhere.map(wantRow)] : null,
      ((c.picks || []).length || (c.elsewhere || []).length) ? (() => { const b = el('button', { className: 'quiet asshelf' }, 'Put these on a shelf'); b.onclick = () => { S.made.unshift({ q: c.q, say: c.say, picks: c.picks, elsewhere: c.elsewhere }); S.made = S.made.slice(0, 8); store.set('made', S.made); S.desk = false; desk(); go({ sec: 'all', view: 'shelves', q: '', tagf: null }) }; return b })() : null]];
  const talk = el('div', { className: 'talk' }, S.chat.length ? S.chat.map(turn) : [el('p', { className: 'hello' }, hello()),
    el('div', { className: 'ideas' }, IDEAS.map(t => { const b = el('button', {}, t); b.onclick = () => ask(t); return b }))]);
  put(box, close, talk); const mine = talk.querySelectorAll('.me'), last = mine[mine.length - 1]; talk.scrollTop = last ? last.offsetTop - 24 : 0;   // the answer from its first line
}
async function ask(q) {
  S.desk = true;
  if (!S.server) { S.chat.push({ q, say: 'I need the server to think: run python3 app/server.py.' }); return desk() }
  const turn = { q, wait: true }, history = S.chat.filter(c => !c.wait).slice(-4).map(c => ({ q: c.q, say: c.say })), where = special() ? '' : whereNow();
  S.chat.push(turn); desk();
  try { Object.assign(turn, await api('/api/ask', { q, history, where }), { wait: false }) } catch (e) { Object.assign(turn, { wait: false, say: e.message }) }
  desk();
}

/* ---------- render + routing ---------- */
function chrome() {
  const inLists = !S.q && (listsPage() || S.sec === 'find'), inDiscover = !S.q && discovering(), going = W.rows.filter(wActive).length;
  $('#navLib').setAttribute('aria-pressed', String(!inLists && !inDiscover)); $('#navDiscover').setAttribute('aria-pressed', String(inDiscover)); $('#navLists').setAttribute('aria-pressed', String(inLists)); $('#navLists').textContent = going ? `Lists · fetching ${going}` : 'Lists';
  const o = $('#outboxBtn'), n = waiting().length; o.hidden = !n; put(o, `${n} ${live() ? 'on the way' : 'saved'}`, !live() && el('span', {}, ' here')); o.title = live() ? 'On the way to Readwise' : 'Changes kept here, not sent to Readwise';
}
function render() {
  flow.live = []; if (S.view === 'map' && !S.exp) S.view = 'shelves';
  const big = innerWidth > 900, root = document.documentElement;
  big ? root.style.setProperty('--cw', S.cw + 'px') : root.style.removeProperty('--cw');
  big ? root.style.setProperty('--rail', S.rail + 'px') : root.style.removeProperty('--rail');
  root.classList.toggle('norail', !S.railOpen); root.classList.toggle('low', S.view === 'shelves' && !S.q && !special()); root.dataset.labsidebar = S.railPin ? 'pushes' : 'floats';
  rail(); rail.shut(); chrome();
  if (special()) {
    quote([]); put($('#head')); put($('#guide')); put($('#scrub'));
    if (S.sec === 'find' && $('#want')) wantPaint(); else put($('#content'), S.sec === 'review' ? review() : S.sec === 'find' ? find() : S.sec === 'lists' ? listsIndex() : discovering() ? discoverPage() : listPage(listOf(S.sec.slice(5))));
    return peek();
  }
  const list = current(), view = S.q && S.view === 'shelves' ? 'grid' : S.view, home = isHome();
  head(list, home); guide(home); quote(list);
  VIEW = null; refresh.ids = list.map(d => d.id).join();
  put($('#content'), !list.length ? S.q && S.server ? null : nothing(S.q ? 'Nothing on your shelves matches.' : 'Nothing here yet.') : view === 'grid' ? grid(list) : view === 'shelves' ? shelves(list) : view === 'map' ? map(list) : view === 'stack' ? stack(list) : table(list));
  if (list.length && !S.q && S.server && S.server.missing) $('#content').prepend(nothing(''));   // a few fetched books are not the library
  if (VIEW) VIEW.ready();
  if (S.q) searchTail(list, view); else { const more = elsewhere(); if (more) $('#content').append(more) }
  scrub(list);
  peek();
}
/* an empty page says why, when the server knows: no library yet, and what to do about it */
const nothing = text => el('p', { className: 'empty' + (S.server && S.server.missing ? ' lost' : '') }, (S.server && S.server.missing) || text);
/* under a search: two lines of your own books, then what else there is, by kind (look.js) */
function searchTail(list, view) {
  const box = $('#content'), books = kindOn('book') && elsewhere(), more = further(S.q.trim());
  if (view === 'grid' && S.allof !== S.q && list.length) { const n = colsAt(S.cw, box.clientWidth) * 2; if (list.length > n + 2) { VIEW.set(list.slice(0, n)); box.append(el('p', { className: 'all' }, quietBtn(`All ${list.length} on your shelves`, () => { S.allof = S.q; render() }))) } }
  if (books) box.append(books); if (more) box.append(more);
}
function go(patch) {
  if (['sec', 'view', 'q', 'tagf'].some(k => k in patch && patch[k] !== S[k])) Pick.ids.clear();
  const moved = ['sec', 'view', 'q', 'tagf'].some(k => k in patch && patch[k] !== S[k]), resort = ['sort', 'dir', 'group'].some(k => k in patch && patch[k] !== S[k]);
  if ('view' in patch && special() && !('sec' in patch)) patch.sec = 'all';
  if ('sec' in patch && patch.sec !== S.sec && S.sort === 'period' && !('sort' in patch)) patch.sort = 'pub';
  const was = sortKey();
  if (patch.peek === null) patch.fresh = null;
  const asked = S.q; Object.assign(S, patch);
  if (S.q !== asked) sortFor();
  else if (S.q && ('sort' in patch || 'dir' in patch)) { /* the order of a search is not remembered */ }
  else if ('sort' in patch || 'dir' in patch) { if (S.sorts[sortKey()]) { S.sorts[sortKey()] = [S.sort, S.dir]; store.set('sorts', S.sorts) } else { S.gsort = [S.sort, S.dir]; store.set('gsort', S.gsort) } }
  else if (sortKey() !== was) sortFor();
  store.set('view', S.view); if (innerWidth <= 900) S.railOpen = false;   // on a phone the sidebar is a drawer
  if (moved && S.sec === 'discover' && !S.q) discoverLoad();
  const swap = () => { render(); if (moved) scrollTo(0, 0) };
  swap();
}

$('#navLib').onclick = $('#home').onclick = e => { e.preventDefault(); go({ sec: 'all', view: 'shelves', q: '', tagf: null, peek: null }) };
const toPage = sec => () => go({ sec, q: '', tagf: null, peek: null, fresh: null });
$('#navDiscover').onclick = toPage('discover'); $('#navLists').onclick = toPage('lists');
const railToggle = () => { S.railOpen = !S.railOpen; if (innerWidth > 900) store.set('railOpen', S.railOpen); render() };
$('#railBtn').onclick = railToggle;
$('#skip').onclick = () => $('#content [tabindex="0"]')?.focus();
/* the bar at the bottom: say what you are looking for → a shelf of books you own and books you do not */
const whereNow = () => { const list = current(); return `${S.q ? 'a search for ' + S.q : S.sec === 'all' ? 'my whole library' : 'my ' + secTitle(S.sec) + ' shelf'} (${list.length} items; e.g. ${list.slice(0, 40).map(d => d.t.slice(0, 40)).join('; ')})` };
$('#mic').onclick = () => {
  boxOpen();
  const R = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!R) return toast('Voice is not wired up in this browser yet');
  const r = new R(); r.lang = 'en-GB'; r.interimResults = true; $('#mic').classList.add('on');
  r.onresult = ev => { $('#say').value = [...ev.results].map(x => x[0].transcript).join(' '); boxInput() };
  r.onend = () => { $('#mic').classList.remove('on'); $('#say').focus() }; r.onerror = () => toast('I could not hear that'); r.start();
};
const SUN = '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="3.500"/><path d="M10 2.500v2M10 15.500v2M2.500 10h2M15.500 10h2M4.700 4.700l1.400 1.400M13.900 13.900l1.400 1.400M4.700 15.300l1.400-1.400M13.900 6.100l1.400-1.400"/></svg>', MOON = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M16 11.500A6.500 6.500 0 0 1 8.500 4a6.500 6.500 0 1 0 7.500 7.500z"/></svg>';
const paper = p => { document.documentElement.dataset.labpaper = p; store.set('paper', p) };   // tone: 'warm' (cream by day, deep brown by night) or 'white' (neutral)
const black = on => { document.documentElement.toggleAttribute('data-black', on); store.set('black', on) };   // the dark page: a soft dark, or pure black
const AUTO = '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="6.500"/><path d="M10 3.500a6.500 6.500 0 0 1 0 13z" fill="currentColor" stroke="none"/></svg>';
const mode = () => store.get('theme2', null) || 'system';
const dark = () => (mode() === 'system' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : mode()) === 'dark';
function theme() { const m = mode(), t = dark() ? 'dark' : 'light'; document.documentElement.dataset.theme = t; const b = $('#themeBtn'); b.innerHTML = m === 'system' ? AUTO : m === 'dark' ? MOON : SUN; b.title = m === 'system' ? 'Following the system' : m === 'dark' ? 'Dark' : 'Light' }
$('#themeBtn').onclick = () => { const next = { light: 'dark', dark: 'system', system: 'light' }[mode()]; if (next === 'system') { try { localStorage.removeItem('lib.theme2') } catch {} } else store.set('theme2', next); theme(); if (S.view === 'map') render() };
const setTheme = m => { if (m === 'system') { try { localStorage.removeItem('lib.theme2') } catch {} } else store.set('theme2', m); theme() };
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (mode() === 'system') theme() });
const FACES = { Newsreader: 'Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400', 'Source Serif 4': 'Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,500;1,8..60,400', 'EB Garamond': 'EB+Garamond:ital,wght@0,400;0,500;1,400',
  'Cormorant Garamond': 'Cormorant+Garamond:ital,wght@0,400;0,500;1,400', 'IM Fell English': 'IM+Fell+English:ital@0;1', 'Libre Caslon Text': 'Libre+Caslon+Text:ital,wght@0,400;1,400', Spectral: 'Spectral:ital,wght@0,400;0,500;1,400', Fraunces: 'Fraunces:ital,opsz,wght@0,9..144,400;1,9..144,400', 'Instrument Serif': 'Instrument+Serif:ital@0;1', Literata: 'Literata:ital,opsz,wght@0,7..72,400;1,7..72,400', 'Inter only': '' };
function face(name) {
  if (!(name in FACES)) name = 'Newsreader';
  if (FACES[name] && name !== 'Newsreader') { const l = $('#facelink') || document.head.appendChild(el('link', { id: 'facelink', rel: 'stylesheet' })); l.href = `https://fonts.googleapis.com/css2?family=${FACES[name]}&display=swap` }
  document.documentElement.style.setProperty('--serif', FACES[name] ? `"${name}", Georgia, serif` : 'var(--ui)'); store.set('face', name);
}
const settings = e => {
  const on = (label, is, fn, keep) => ({ label, on: is, keep, do: () => { fn(); if (keep) settings({}) } }), tone = store.get('paper', 'warm');
  menuOf(e, '', [on('Light', mode() === 'light', () => setTheme('light'), true), on('Dark', mode() === 'dark', () => setTheme('dark'), true), on('As the system', mode() === 'system', () => setTheme('system'), true), '-',
    on('Warm paper', tone === 'warm', () => paper(tone === 'warm' ? 'white' : 'warm'), true), ...(dark() ? [on('Pure black', !!store.get('black', false), () => black(!store.get('black', false)), true)] : []), on('Look up other books by itself', S.auto, () => { S.auto = !S.auto; store.set('auto', S.auto) }, true), on('Experiments', S.exp, () => { S.exp = !S.exp; store.set('exp', S.exp); render() }, true),
    ...(S.exp ? ['-', { label: 'Titles in', do: () => faceMenu() }, { label: 'More to try', do: () => labMenu() }] : []),
    ...(S.server && !clerk() ? ['-', { head: 'The librarian is off' }, { label: 'How to turn it on', do: () => window.open('https://github.com/nazzacode/librarian#your-own-library', '_blank', 'noopener') }] : [])]);
};
$('#typeBtn').onclick = settings;
const faceMenu = () => menuOf({}, 'Titles in', Object.keys(FACES).map(name => ({ label: name, on: store.get('face', 'Newsreader') === name, keep: true, do: () => { face(name); faceMenu() } })));
const labMenu = () => menuOf({}, '', Object.entries(LAB).flatMap(([k, [name, opts]]) => [{ head: name }, ...opts.map(o => ({ label: o, on: lab(k) === o, keep: true, do: () => { S.lab[k] = o; store.set('lab', S.lab); applyLab(); render(); labMenu() } }))]));
$('#file').onchange = e => { const files = [...e.target.files]; e.target.value = ''; if (files.length) bringFiles(files) };   // files from this computer: what they are is shown first (bring.js)
/* the changes that are not in Readwise, in words, each with a way back */
$('#outboxBtn').onclick = e => {
  const m = $('#menu'), at = e.currentTarget, list = waiting().slice().reverse(), off = list.filter(x => x.off).length;
  const back = x => { const d = byId[x.id], k = Edits.AT[x.op], w = Edits.was.get(x.id); if (!d || !k || !w || !(k in w)) return null; const b = el('button', { className: 'back' }, 'Undo'); b.onclick = ev => { ev.stopPropagation(); change([[d, { [k]: w[k] }]]); waiting().length ? at.onclick({ currentTarget: at }) : m.hidden = true }; return b };
  const send = live() && off && el('button', {}, el('span', { className: 'ck' }), `Send these ${off} to Readwise`); if (send) send.onclick = () => api('/api/write', { send: true }).then(r => { S.outbox = r.waiting; m.hidden = true; chrome() }).catch(x => toast(x.message));
  put(m, el('h6', {}, live() ? 'On the way to Readwise' : 'Saved here, not sent to Readwise'), list.slice(0, 60).map(x => el('div', { className: 'chg' }, el('div', {}, el('b', {}, x.title), el('span', {}, Edits.words(x) + (x.refused ? `. Readwise did not take it (${x.refused})` : x.here && live() ? '. Readwise has no place for this' : ''))), back(x))), send && el('hr'), send);
  const r = at.getBoundingClientRect(); m.hidden = false; m.style.left = Math.max(8, Math.min(r.right - m.offsetWidth, innerWidth - m.offsetWidth - 8)) + 'px'; m.style.top = r.bottom + 8 + 'px';
};
$('#veil').onclick = closePeek;
/* sidebar width: drag its edge */
$('#grip').onpointerdown = e => {
  const g = e.currentTarget; g.setPointerCapture(e.pointerId); g.classList.add('on');
  g.onpointermove = m => { S.rail = Math.max(150, Math.min(380, m.clientX)); document.documentElement.style.setProperty('--rail', S.rail + 'px') };
  g.onpointerup = () => { g.onpointermove = null; g.classList.remove('on'); store.set('rail', S.rail) };
};
/* two fingers on a phone: the same steps as the wheel */
let pinch = 0; const spread = e => Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
addEventListener('touchstart', e => { pinch = e.touches.length === 2 && !special() && S.view !== 'table' && S.view !== 'map' ? spread(e) : 0 }, { passive: true });
addEventListener('touchmove', e => { if (!pinch || e.touches.length !== 2) return; e.preventDefault(); const now = spread(e), k = now / pinch; if (k > 1.2 || k < .83) { pinch = now; zoomStep(k > 1 ? 1 : -1, { x: (e.touches[0].clientX + e.touches[1].clientX) / 2, y: (e.touches[0].clientY + e.touches[1].clientY) / 2 }) } }, { passive: false });
let wheelSum = 0, wheelAt = 0;   // a trackpad pinch sends dozens of small events: add them up into steps
addEventListener('wheel', e => { if (!e.ctrlKey || S.view === 'table' || special()) return; e.preventDefault(); wheelSum = Math.sign(wheelSum) === Math.sign(e.deltaY) ? wheelSum + e.deltaY : e.deltaY; if (Math.abs(wheelSum) < 30 || e.timeStamp - wheelAt < 70) return; wheelAt = e.timeStamp; wheelSum = 0; zoomStep(-Math.sign(e.deltaY), { x: e.clientX, y: e.clientY }) }, { passive: false });
addEventListener('click', e => {
  if (!document.contains(e.target)) return;
  const m = $('#menu'); if (!m.hidden && !m.contains(e.target) && !e.target.closest('.quiet,th,#outboxBtn,.tog,#toast')) m.hidden = true;
  if (S.railOpen && !S.railPin && !e.target.closest('#rail,#railBtn,#menu')) { S.railOpen = false; store.set('railOpen', false); document.documentElement.classList.add('norail'); rail.shut() }
  if (S.desk && document.contains(e.target) && !e.target.closest('#desk,.prompt,#dock,#peek,#menu')) { S.desk = false; desk() }
});
addEventListener('keydown', e => {
  const typing = /INPUT|TEXTAREA/.test(document.activeElement.tagName) || document.activeElement.isContentEditable;
  if (e.key === 'Escape') {
    if (!$('#help').hidden) return helpShow(false); if (!$('#bring').hidden) return bringShut();
    if (!$('#menu').hidden) $('#menu').hidden = true; else if (S.peek || S.fresh) return closePeek(); else if (Pick.ids.size) pickNone(); else if (S.desk) { S.desk = false; desk() } else if (S.q) go({ q: '' }); else if (S.tagf) go({ tagf: null }); else if (S.stat || S.kind) go({ stat: '', kind: '' });
    document.activeElement.blur(); return;
  }
  if (e.key === 'k' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); return boxOpen() }
  if (Box.open && !typing && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey && e.key !== ' ') return $('#say').focus();   // letters go to the open search box, never to the shortcuts below
  if (typing || Box.open || e.metaKey || e.ctrlKey || e.altKey) return;
  if (moreKeys(e)) return e.preventDefault();
  if ((e.key === 'Enter' || e.key === ' ') && document.activeElement === document.body && !S.peek && !S.fresh && !special() && $('#content .stage') && flow.open) { e.preventDefault(); return flow.open() }
  if (e.key === '/') { e.preventDefault(); boxOpen() }
  const view = Object.keys(VKEY).find(v => VKEY[v] === e.key); if (view && (view !== 'map' || S.exp)) go({ view });
  if (e.key === 'f') { e.preventDefault(); go({ sec: 'find', q: '', tagf: null, peek: null }) }
  if (e.key === '[') railToggle();
  if (e.key === '=' || e.key === '+') zoomStep(1); if (e.key === '-') zoomStep(-1);
  if (e.key === 'a' && clerk()) { S.desk = !S.desk; desk() }
  if (S.sec === 'review') { if (e.key === 'ArrowRight') review.step(1); if (e.key === 'ArrowLeft') review.step(-1); if (e.key === 'c') { S.cloze = !S.cloze; store.set('cloze', S.cloze); render() } if (e.key === ' ') { e.preventDefault(); review.reveal() } }
  else if (['shelves', 'stack'].includes(S.view) && !special() && !S.peek && flow.step) { if (e.key === 'ArrowRight') flow.step(1); if (e.key === 'ArrowLeft') flow.step(-1); if (S.view === 'shelves' && !S.q && flow.shelf && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { e.preventDefault(); flow.shelf(e.key === 'ArrowDown' ? 1 : -1) } }
  else if ($('#quote .quote')) { if (e.key === 'ArrowRight') { Q.held = null; Q.i++; quoteShow() } if (e.key === 'ArrowLeft') { Q.held = null; Q.i--; quoteShow() } }
});
let idleT = 0;
/* left alone: only the book, its title and its quotation, larger and in the middle of the window */
const alone = () => {
  const root = document.documentElement, home = $('.home.one'), f = home && $('.home.one .flow'), last = f && [...f.querySelectorAll('.stage,.flowcap > *')].pop();
  if (f && !root.classList.contains('idle')) {
    const y0 = home.getBoundingClientRect().top, top = f.getBoundingClientRect().top, cap = $('.home.one .flowcap:not(.above)').getBoundingClientRect(),
      end = Math.max(last.getBoundingClientRect().bottom, cap.top + 10 + 3 * 29);   // always room for three lines of quotation: the books must not move from one to the next
    const grow = Math.max(1, Math.min(1.45, innerHeight * .8 / (end - top), (innerWidth - 48) / cap.width));
    root.style.setProperty('--grow', grow.toFixed(3));
    root.style.setProperty('--mid', Math.round(innerHeight / 2 - y0 - ((top + end) / 2 - y0) * grow) + 'px');
  }
  root.classList.add('idle');
};
const wake = () => { document.documentElement.classList.remove('idle'); clearTimeout(idleT); if (lab('idle') === 'Fade') idleT = setTimeout(() => { if (!S.peek && !S.desk && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) alone() }, 30000) };
['pointermove', 'keydown', 'wheel', 'pointerdown'].forEach(ev => addEventListener(ev, wake, { passive: true })); wake();
let wide0 = innerWidth;   // a phone changes its height as you scroll; only a change of width redraws there
addEventListener('resize', () => { if (matchMedia('(pointer:coarse)').matches && innerWidth === wide0) return; wide0 = innerWidth; clearTimeout(render.t); render.t = setTimeout(render, 150) });
api('/api/health').then(h => { S.server = h; chrome(); rail(); sampleLine(); wantLoad(S.sec === 'find'); hand(); listsLoad(); discoverLoad(); if (special() || h.missing) render(); if (S.peek) { kinRow.of = null; peek() } if (S.fresh) { $('#peek').dataset.id = ''; peek() } if (elsewhere.about() && $('#content') && !special()) render() }).catch(() => { S.server = null });
/* new app files or new books: reload, holding your place. Only when you are not in the middle of something: new files must have stopped
   changing (two checks running); new books wait until you have been still for a minute, or have just come back to the page */
let pending = 0, stirred = Date.now(), checking = false;
['pointermove', 'keydown', 'wheel', 'pointerdown', 'scroll'].forEach(ev => addEventListener(ev, () => { stirred = Date.now() }, { passive: true }));
const busyNow = () => /INPUT|TEXTAREA/.test(document.activeElement.tagName) || document.activeElement.isContentEditable || S.chat.some(c => c.wait) || S.made.some(m => m.wait) || S.peek || S.desk || S.sec === 'review' || !$('#menu').hidden || !$('#bring').hidden || !$('#help').hidden;
const again = () => { try { sessionStorage.setItem('lib.place', JSON.stringify({ at: flow.at, y: scrollY })) } catch {} location.reload() };   // the rest is in the address
async function check(back) {
  if (document.hidden || checking) return; checking = true;
  try {
    let h = await api('/api/health'); if (!S.server) { S.server = h; chrome(); wantLoad() } S.server.librarian = h.librarian; hand();
    if (back && Date.now() / 1000 - h.synced > 60) { await api('/api/sync', {}).catch(() => {}); h = await api('/api/health') }   // back from Reader: ask it what is new
    if (h.build !== S.server.build) { if (pending === h.build && !busyNow()) return again(); pending = h.build } else pending = 0;
    if (h.library !== S.server.library && !busyNow() && (back || Date.now() - stirred > 60000)) again();
  } catch {} finally { checking = false }
}
setInterval(check, 10000);
/* python3 app/server.py --dev: a saved file is on the screen within a second */
const dev = async () => { try { const h = await api('/api/health'); if (!h.dev) return; if (h.build !== S.server.build) return again() } catch {} setTimeout(dev, 500) };
setTimeout(dev, 1500);
document.addEventListener('visibilitychange', () => { if (!document.hidden) check(true) });
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
const sampleLine = () => put($('#sample'), sample());
/* what the server keeps, then what never reached it, over the library */
const older = store.get('outbox', []);   // before 2026-12-25 changes were only kept here
if (older.length && EDITS.live === false) { store.set('unsent', [...older.map(({ id, title, op, value, at }) => ({ id, title, op, value, at })), ...store.get('unsent', [])]); store.set('outbox', []) }
shelve(EDITS.rows); Edits.replay(byId, EDITS.changes); Edits.replay(byId, store.get('unsent', []));
S.outbox = Edits.merge(EDITS.changes, store.get('unsent', []));
/* Back, Forward, a reload, a link */
function arrive(to, y) {
  if (Box.open) boxClose();
  const page = s => Address.write({ ...s, peek: null, fresh: null }), moved = page(S) !== page({ sort: S.sort, dir: S.dir, ...to });
  Object.assign(S, to); if (!byId[S.peek]) S.peek = null; $('#menu').hidden = true;
  if (!moved) return peek(); if (!to.sort) sortFor(); Pick.ids.clear(); render(); scrollTo({ top: y, behavior: 'instant' });
}
let top0 = (history.state || {}).y || 0; try { const p = JSON.parse(sessionStorage.getItem('lib.place')); sessionStorage.removeItem('lib.place'); if (p) { flow.at = p.at; top0 = p.y } } catch {}
const first = Address.read(location.hash); if (first && location.hash) { Object.assign(S, first); if (!byId[S.peek]) S.peek = null }
boxStart(); bringStart(); theme(); face(store.get('face', 'Newsreader')); applyLab(); paper(store.get('paper', 'warm')); black(!!store.get('black', false)); if (!(first && first.sort)) sortFor();
Address.start(S, arrive); render(); if (top0) requestAnimationFrame(() => scrollTo({ top: top0, behavior: 'instant' }));
addEventListener('pagehide', () => { if (history.state) history.replaceState({ ...history.state, y: scrollY }, '') });
