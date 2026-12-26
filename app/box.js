/* The one box (/), and getting a book that is not on the shelves. Loaded before app.js and shares its names; nothing here runs
   until app.js calls it.
   Box: your library as you type (search.js, no network) → books you do not have (/api/search) → the librarian.
   Get: one action, wherever a book you do not own appears. It says what it is doing, and what happened. */
const Box = { open: false, sel: 0, key: '', rows: [], q: '', far: [], farFor: '', busy: false, seq: 0, timer: 0 };
const engine = () => engine.it || (engine.it = Search.make(LIB, { topics, label }));
const PASSED = new Set();   // books passed on this visit
const surnameOf = a => Search.plain(String(a || '').split(/ and | & |;/)[0].replace(/^([^,]+),.*/, '$1')).split(' ').pop() || '';
const bookKey = b => tkey(b.title) + '|' + surnameOf(b.author);
const OWNED = new Map(); const owned = b => { if (!OWNED.size) for (const d of LIB.docs) if (d.kind === 'book') { OWNED.set(bookKey({ title: d.t, author: d.a }), d); if (!d.a) OWNED.set(tkey(d.t) + '|', d) } return OWNED.get(bookKey(b)) || (b.author ? null : LIB.docs.find(d => d.kind === 'book' && tkey(d.t) === tkey(b.title))) || null };
const rowOf = b => W.rows.find(r => bookKey(r) === bookKey(b));

/* ---------- get ---------- */
const HAS = { standardebooks: 'Free from Standard Ebooks', gutenberg: 'Free from Project Gutenberg' };
const LIVE = new Set();   // [node, paint] of every Get on the page
const liveGets = () => LIVE.forEach(x => x[0].isConnected || !x[2] ? (x[2] = x[2] || x[0].isConnected, x[1]()) : LIVE.delete(x));
const asRow = (b, ask) => ({ title: b.title, author: b.author, year: b.year, cover: b.cover, why: b.why, pick: b.pick, interested: true, ask: ask || b.ask || 'Found by searching' });
const getIt = b => S.server ? wantPost({ add: [asRow(b)], fetch: true }) : Promise.resolve(toast('Start the server to fetch books'));
/* where a book stands, in words → [text, state]; state: '' (can be asked for) · going · done · none · failed */
function standing(b) {
  const have = owned(b); if (have) return [have.file ? 'Open the file' : 'On your shelves', 'done'];
  const r = rowOf(b); if (!r) return ['', ''];
  if (r.status === 'queued') return ['Waiting its turn', 'going'];
  if (r.status === 'searching') return [r.at ? `Asking ${r.at}` : 'Asking the free libraries', 'going'];
  if (r.status === 'fetching') return [r.pct ? `Downloading, ${r.pct}%` : 'Downloading', 'going'];
  if (r.status === 'sending') return ['Sending to Reader', 'going'];
  return { sent: ['In Reader', 'done'], inbox: ['Open the file', 'done'], wish: ['No free copy', 'none'], unreached: ['Could not reach the libraries', 'failed'], missing: ['No sure match', 'none'], failed: ['That did not work', 'failed'] }[r.status] || ['', ''];
}
/* the action itself: Get → its progress → where it is now. o.open = what "No free copy" leads to */
function getBtn(b, o = {}) {
  const box = el('span', { className: 'get', ariaLive: 'polite' });
  const press = (name, fn, cls = '') => { const x = el('button', { className: cls, type: 'button' }, name); x.onclick = e => { e.stopPropagation(); fn(); boxFocus() }; return x };
  const paint = () => {
    const [text, state] = standing(b), r = rowOf(b), was = box.dataset.at; box.dataset.at = state + text; if (was === box.dataset.at) return;
    const d = owned(b);
    put(box, state === '' ? press('Get', () => getIt(b), 'go') : state === 'going' ? [text + ' ', r.status !== 'sending' && press('Stop', () => wantPost({ stop: [r.id] }), 'stop'), el('i', { className: 'getline' + (r.pct ? '' : ' wait') }, el('i', { style: `width:${r.pct || 30}%` }))]
      : state === 'done' ? (d && !d.file ? press(text, () => { boxClose(); openPeek(d.id) }) : d || r.path ? fileLink(d ? d.file : `/api/file?id=${r.id}`, text) : r.reader_url ? el('a', { href: r.reader_url, target: '_blank', rel: 'noopener' }, text) : text)
      : state === 'failed' ? [text + ' · ', press('Try again', () => getIt(b), 'go')] : o.still ? text : press(text, () => { boxClose(); openNew(b) }));
  };
  paint(); LIVE.add([box, paint, false]); return box;
}
const fileLink = (href, text) => { const a = el('a', { href, target: '_blank', rel: 'noopener', className: 'go' }, text); a.onclick = e => e.stopPropagation(); return a };
/* a book that is not on the shelves, on one line. free = offer Get only where a free copy is known */
function newRow(b, free) {
  const row = el('div', { className: 'nrow', tabIndex: 0 }, thumb(b), el('span', { className: 'tx' }, el('b', {}, b.title), el('span', {}, [b.author, b.year !== '' && b.year != null && fmtYear(+b.year)].filter(Boolean).join(' · '))),
    el('span', { className: 'src' }, owned(b) || rowOf(b) ? '' : HAS[b.file] || ''), el('span', { className: 'pdo' }, listBtn(bookPiece(b)), !free || b.file || rowOf(b) ? getBtn(b) : null));
  row.onclick = () => openNew(b); row.onkeydown = e => { if (e.key === 'Enter' && e.target === row) openNew(b) };
  return holds(row, b);
}
const thumb = b => { const c = el('span', { className: 'cover thumbc' }); if (b.cover) { const im = el('img', { src: b.cover, alt: '', loading: 'lazy', className: 'in' }); im.onerror = () => im.remove(); im.onload = () => { if (im.naturalWidth < 5) im.remove() }; c.append(im) } return c };

/* ways to have a book that nobody gives away. Plain search links; which shop is up to you */
const UK = /GB/i.test(navigator.language || '');
const SHOPS = { 'Buy': UK ? [['Bookshop.org', 'https://uk.bookshop.org/search?keywords='], ['Waterstones', 'https://www.waterstones.com/books/search/term/'], ['Second-hand', 'https://www.abebooks.co.uk/servlet/SearchResults?kn=']]
  : [['Bookshop.org', 'https://bookshop.org/search?keywords='], ['Second-hand', 'https://www.abebooks.com/servlet/SearchResults?kn=']],
  'Borrow': [['Libby', 'https://www.overdrive.com/search?q='], ['A library near you', 'https://search.worldcat.org/search?q='], ['Open Library', 'https://openlibrary.org/search?q=']] };
const shopRow = b => el('div', { className: 'shops' }, Object.entries(SHOPS).map(([name, list]) => el('p', {}, el('span', {}, name), el('span', {}, list.map(([shop, url]) => el('a', { href: url + encodeURIComponent(`${b.title.replace(/\s*[:(].*/, '')} ${b.author || ''}`.trim()), target: '_blank', rel: 'noopener noreferrer' }, shop))))));

/* the page of a book you do not have: get it, or see who sells or lends it; and what else its author wrote */
function openNew(b) { const d = owned(b); if (d) return openPeek(d.id); S.peek = null; S.fresh = b; peek() }
function newBook(p, b) {
  const by = b.author && el('button', {}, b.author); if (by) by.onclick = () => { go({ peek: null, fresh: null, sec: 'author:' + (LIB.docs.find(d => d.a && surnameOf(d.a) === surnameOf(b.author) && d.a[0] === b.author[0])?.a || b.author), q: '', tagf: null, view: 'grid' }) };
  const close = el('button', { title: 'Close', 'aria-label': 'Close', innerHTML: ICON.x }); close.onclick = closePeek;
  const state = el('div', { className: 'newstate' }), more = el('div', { className: 'morebooks' });
  const link = (name, fn) => { const x = el('button', { className: 'quiet' }, name); x.onclick = fn; return x };
  const paint = () => {
    const [, st] = standing(b), r = rowOf(b), key = st + (r ? r.status + r.interested : ''); if (state.dataset.at === key) return; state.dataset.at = key;
    const cands = (r && r.status === 'missing' && r.candidates) || [];
    put(state, r && r.tried && r.tried.length && st !== 'done' && st !== 'going' ? el('p', { className: 'tried' }, 'Asked ' + r.tried.map(t => t.said === 'does not have it' ? t.source : `${t.source} (${t.said})`).join(', ') + '. ' + (r.tried.some(t => /^did not answer/.test(t.said)) ? 'Worth trying again later. It stays on your wanted list.' : r.status === 'wish' ? 'None gives this book away, most likely because it is still in copyright. It stays on your wanted list.' : r.note || '')) : null,
      cands.length ? [el('h3', {}, 'Was it one of these?'), cands.map(c => { const x = el('button', { className: 'cand' }, el('b', {}, c.title), el('span', {}, [c.author, c.year].filter(Boolean).join(' · '))); x.onclick = () => wantPost({ fetch: [r.id], pick: c }); return x })] : null,
      st === 'done' ? null : [el('h3', {}, b.file && st === '' ? 'Or on paper' : 'Buy or borrow it'), shopRow(b)],
      st === '' || st === 'none' ? el('p', { className: 'keep' }, r && st === 'none' && link('Look again', () => getIt(b)), r ? 'On your wanted list' : link('Keep on the wanted list', () => wantPost({ add: [asRow(b)] })), link('Not interested', () => { PASSED.add(bookKey(b)); wantPost({ reject: [{ title: b.title, author: b.author }] }); closePeek(); toast('You will not be shown that one again') })) : null);
  };
  paint(); LIVE.add([state, paint, false]);
  put(p, el('div', { className: 'tools' }, close), el('div', { className: 'hero' }, b.cover ? thumb(b) : el('div', { className: 'cover thumbc ghost' }), el('div', {}, el('h2', {}, b.title), el('div', { className: 'by' }, by), el('p', { className: 'when' }, [b.year !== '' && b.year != null && fmtYear(+b.year), HAS[b.file]].filter(Boolean).join(' · ')))),
    el('div', { className: 'do' }, getBtn(b, { still: true }), el('span', { className: 'sp' }), listBtn(bookPiece(b))), b.why && el('p', { className: 'sum' }, b.why), state, more);
  p.hidden = false; p.scrollTop = 0;
  if (b.author) quietly(more, 'Also by ' + b.author, '/api/author?name=' + encodeURIComponent(b.author), got => got.results.filter(o => o.key !== b.key && bookKey(o) !== bookKey(b) && o.mark !== 'rejected').slice(0, 60).sort((x, y) => !!y.file - !!x.file).slice(0, 8).map(b => newRow(b)));
}

/* under a search, and under an author's own shelf: what there is that you do not have */
const others = r => r.results.filter(b => !owned(b) && b.mark !== 'owned' && b.mark !== 'rejected' && !PASSED.has(bookKey(b))).map((b, i) => [(b.file ? 0 : 2) + / \/ /.test(b.title), i, b]).sort((x, y) => x[0] - y[0] || x[1] - y[1]).map(x => x[2]);
elsewhere.about = () => !S.q && S.sec.startsWith('author:') ? S.sec.slice(7) : S.q.trim();
function elsewhere() {
  const name = !S.q && S.sec.startsWith('author:') ? S.sec.slice(7) : '', q = S.q.trim(), box = el('section', { className: 'elsewhere' });
  const some = (rows, max) => { const l = el('div', {}, rows.slice(0, max).map(b => newRow(b))); if (rows.length > max) { const b = el('button', { className: 'quiet' }, `Show all ${rows.length}`); b.onclick = () => put(l, rows.map(b => newRow(b))); l.append(b) } return l };
  if (!S.server) return null;
  if (name) return quietly(box, `By ${name}, not on your shelves`, '/api/author?name=' + encodeURIComponent(name), r => { const rows = others(r); return rows.length ? some(rows, 12) : [] });
  const r = q.length > 1 && engine().query(q); if (!r || !r.far) return null;
  const fill = got => { const rows = others(got), ask = el('button', { className: 'quiet' }, 'Ask the librarian'); ask.onclick = () => clerkAsk(q); put(box, rows.length ? [el('h3', {}, 'Not on your shelves', el('i', {}, String(rows.length))), some(rows, 8)] : el('p', { className: 'hint' }, 'No book found by that name anywhere. ', clerk() && ask)) };
  if (elsewhere.key === q && elsewhere.got) fill(elsewhere.got);
  else { put(box, el('p', { className: 'hint' }, 'Looking further')); api(`/api/search?limit=40&remote=${r.thin || !r.filters.length ? 1 : 0}&q=${encodeURIComponent(q)}`).then(got => { elsewhere.key = q; elsewhere.got = got; fill(got) }).catch(() => put(box)) }
  return box;
}

/* ---------- the box ---------- */
const clerkAsk = q => S.sec === 'find' && !S.q ? findAsk(q) : ask(q);   // on the wanted list the librarian drafts a list; elsewhere it answers
const tokensOf = q => Search.parse(q).rest.filter(w => w.length > 2);
/* the sentence of a highlight that was matched, with the words marked */
function passage(x, q) {
  const text = tidy(x), want = tokensOf(q), hit = w => { const p = Search.plain(w); return p && want.some(t => p === t || (t.length > 3 && p.startsWith(t.slice(0, Math.max(4, t.length - 2))))) };
  const ws = text.split(' '); let at = 0, best = -1; ws.forEach((w, i) => { let n = 0; for (let k = i; k < Math.min(ws.length, i + 14); k++) n += hit(ws[k]); if (n > best) { best = n; at = i } });
  const from = Math.max(0, at - 4), to = Math.min(ws.length, from + 24);
  return el('span', { className: 'q' }, from ? '…' : '', ws.slice(from, to).flatMap((w, i) => [i ? ' ' : '', hit(w) ? el('mark', {}, w) : w]), to < ws.length ? '…' : '');
}
/* shelves, subjects and authors whose names begin with what is typed */
function places(q, r) {
  const p = Search.plain(q); if (p.length < 2 || r.filters.length) return [];
  const starts = name => { const n = Search.plain(name); return n.startsWith(p) || (p.length > 2 && n.split(' ').some(w => w.startsWith(p))) }, n = a => LIB.docs.filter(d => d.a === a).length;
  const authors = [...new Set([...r.hits.slice(0, 6).filter(h => h.why === 'a').map(h => h.d.a), ...LIB.docs.map(d => d.a).filter(a => a && starts(a))])].filter(a => a && n(a) > 1).map(a => ({ kind: 'place', name: a, note: `everything by them · ${n(a)}`, go: { sec: 'author:' + a, view: 'grid' } }));
  const shelf = LIB.shelves.filter(s => s.ids.length && starts(SHELFNAME[s.name] || s.name)).map(s => ({ kind: 'place', name: SHELFNAME[s.name] || s.name, note: `shelf · ${s.ids.length}`, go: { sec: 'shelf:' + s.name } }));
  const have = new Set(shelf.map(s => s.name)), subj = [...new Set(Object.keys(tagN).filter(t => !STAR.test(t) && !OFFSHELF.test(t)).map(t => ALIAS[t] || t))].filter(t => starts(label(t)) && !have.has(label(t))).map(t => ({ kind: 'place', name: label(t), note: `subject · ${LIB.docs.filter(d => topics(d).includes(t)).length}`, go: { sec: 'tag:' + t } }));
  return [...authors.slice(0, 1), ...shelf.slice(0, 1), ...subj.slice(0, 1)].slice(0, 2);
}
function boxRows(q) {
  if (!q) {
    const last = LIB.docs.filter(d => status(d) === 'reading' && d.last).sort(SORTS.last[1]).slice(0, 4), got = LIB.docs.filter(d => d.file).slice(-3).reverse(), t = S.sec === 'all' || special() ? 'my library' : secTitle(S.sec);
    return [got.length && { head: 'Just fetched' }, ...got.map(d => ({ kind: 'doc', d })), last.length && { head: 'Reading now' }, ...last.map(d => ({ kind: 'doc', d })),
      ...(clerk() ? [{ head: 'Ask the librarian' }, ...[`What should I read next in ${t}?`, `What is missing from ${t}?`, 'Something short for a train journey'].map(x => ({ kind: 'ask', q: x }))] : [])].filter(Boolean);
  }
  const r = engine().query(q, { typing: true }), there = clerk(), asked = r.ask || (Search.isAsk(q) && !r.hits.length), max = innerWidth < 900 ? 5 : 6, strong = r.highlights ? [] : asked ? r.hits.filter(h => h.strong) : r.hits, at = r.highlights ? [] : places(q, r);
  const known = kindOn('book') && Box.farFor === q ? Box.far.filter(b => !owned(b) && b.mark !== 'owned' && b.mark !== 'rejected') : [], sure = Box.farFor === q && !Box.busy, guess = r.filters.length > 0 && r.thin;
  const shown = strong.slice(0, max), said = new Set(shown.map(h => h.quote)), quotes = r.quotes.filter(h => !said.has(h.x)).slice(0, r.highlights ? 12 : 3);
  const essays = kindOn('essay') && Box.saidFor === q ? Box.said : [], wide = S.server && !r.filters.length && q.length > 1 ? Object.keys(FROM).filter(kindOn).map(k => KNAME[k].toLowerCase()).join(', ') : '';
  const askRow = { kind: 'ask', q }, far = known.slice(0, strong.length > 3 ? 3 : 5), beyond = [far.length ? { head: 'Not on your shelves' } : null, ...far.map(b => ({ kind: 'new', b }))];
  return [asked && there && { head: 'The librarian' }, asked && there && askRow, asked && !there && { note: 'That is a question for the librarian, who is off: see Aa above.' },
    ...(guess ? beyond : []),
    (strong.length || at.length) ? { head: r.filters.length ? `On your shelves: ${r.filters.join(', ')}` : 'On your shelves' } : null, ...at, ...shown.map(h => ({ kind: 'doc', d: h.d, quote: h.quote, q })),
    strong.length > max && { kind: 'all', q, n: r.hits.length, name: `All ${r.hits.length} on your shelves` },
    !strong.length && !at.length && !asked && !quotes.length && { note: r.filters.length ? 'Nothing on your shelves fits that.' : 'Nothing on your shelves by that name.' },
    quotes.length ? { head: 'In your highlights' } : null, ...quotes.map(h => ({ kind: 'quote', d: h.d, x: h.x, q })),
    ...(guess ? [] : beyond),
    ...(essays.length ? [{ head: 'From what you follow' }, ...essays.slice(0, 2).map(p => ({ kind: 'piece', p }))] : []),
    r.far && !far.length && !asked && !essays.length && kindOn('book') && (Box.lost && Box.farFor === q ? { note: 'The book catalogue did not answer.' } : sure ? !strong.length && !quotes.length && { note: 'The book catalogue does not know it either.' } : { note: 'Looking further', wait: true }),
    (wide || (!asked && there)) && { head: 'Further' }, wide && { kind: 'all', q, name: `Everything on “${q}”`, note: wide }, !asked && there && askRow].filter(Boolean);
}
const rowKey = r => r.kind === 'doc' ? r.d.id : r.kind === 'piece' ? r.p.key : r.kind === 'all' ? 'all' + r.name : r.kind === 'new' ? 'n' + r.b.key : r.kind === 'place' ? 'p' + r.name : r.kind === 'quote' ? 'q' + r.x : r.kind + (r.q || '');
function boxPaint(keep) {
  const q = Box.q, rows = boxRows(q), can = rows.filter(r => r.kind); Box.rows = can;
  const was = keep && Box.moved ? can.findIndex(r => rowKey(r) === Box.key) : -1; Box.sel = was >= 0 ? was : 0; let n = -1;
  const list = rows.map(r => {
    if (r.head) return el('div', { className: 'bh' }, r.head); if (r.note && !r.kind) return el('p', { className: 'bn' + (r.wait ? ' wait' : '') }, r.note);
    const i = ++n, tx = (b, s, more) => el('span', { className: 'tx' }, el('b', {}, b), s && el('span', {}, s), more);
    const row = el('div', { className: 'hit is-' + r.kind, id: 'hit' + i, role: 'option', 'aria-selected': String(i === Box.sel) },
      r.kind === 'doc' ? [el('span', { className: 'cover thumbc' }, r.d.img && !BAD.has(r.d.img) && el('img', { src: pic(r.d, 60), alt: '', className: 'in' })), tx(r.d.t, [r.d.a || r.d.site, fmtYear(r.d.y)].filter(Boolean).join(' · '), r.quote && passage(r.quote, r.q)), el('span', { className: 'r' }, r.d.p >= .95 ? 'finished' : r.d.p > .01 ? `${Math.round(r.d.p * 100)}%` : r.d.kind !== 'book' ? r.d.kind : '')]
      : r.kind === 'new' ? [thumb(r.b), tx(r.b.title, [r.b.author, r.b.year !== '' && fmtYear(+r.b.year)].filter(Boolean).join(' · ')), el('span', { className: 'r' }, getBtn(r.b))]
      : r.kind === 'quote' ? el('span', { className: 'tx' }, passage(r.x, r.q.replace(/^.*?(highlights?|quotes?|quotations?|passages?|notes?) \w+ /i, '')), el('span', {}, [r.d.t, r.d.a].filter(Boolean).join(' · ')))
      : r.kind === 'place' ? [tx(r.name), el('span', { className: 'r' }, r.note)] : r.kind === 'piece' ? [tx(r.p.title, under(r.p), r.p.passage && el('span', { className: 'q' }, marked(r.p.passage))), el('span', { className: 'r' }, 'essay')] : r.kind === 'all' ? [tx(r.name), r.note && el('span', { className: 'r' }, r.note)] : [tx(Box.q ? `Ask the librarian: “${r.q}”` : r.q)]);
    row.onpointermove = () => { if (Box.sel !== i) boxSel(i) }; row.onclick = () => boxGo(r); return row;
  });
  put($('#kinds'), Box.q && S.server ? kindLine(() => { boxFar(Box.q); boxPaint(true); $('#say').focus() }) : null); put($('#found'), list); boxSel(Box.sel, true);
}
function boxSel(i, still) {
  const n = Box.rows.length; if (!n) return; Box.sel = (i + n) % n; Box.key = rowKey(Box.rows[Box.sel]); if (!still) Box.moved = true;
  document.querySelectorAll('#found .hit').forEach((h, k) => h.setAttribute('aria-selected', String(k === Box.sel)));
  const h = $('#hit' + Box.sel); $('#say').setAttribute('aria-activedescendant', 'hit' + Box.sel); return h;
}
function boxGo(r) {
  if (!r) return; const leave = () => boxClose();
  if (r.kind === 'doc') { leave(); openPeek(r.d.id) } else if (r.kind === 'quote') { leave(); S.mark = r.x; openPeek(r.d.id) } else if (r.kind === 'new') { leave(); openNew(r.b) } else if (r.kind === 'piece') { leave(); openPiece(r.p) }
  else if (r.kind === 'place') { leave(); go({ q: '', tagf: null, kind: '', stat: '', peek: null, ...r.go }) } else if (r.kind === 'all') { leave(); go({ q: r.q, tagf: null, kind: '', stat: '', peek: null }) }
  else { leave(); clerkAsk(r.q) }
}
/* the catalogue: what is kept here at once; and when that is thin and you have stopped typing, Open Library */
function boxFar(q) {
  clearTimeout(Box.timer); clearTimeout(Box.timer2); const seq = ++Box.seq;
  if (S.server && q.length > 2 && kindOn('essay')) Box.timer2 = setTimeout(() => api('/api/essays?q=' + encodeURIComponent(q)).then(a => { if (seq !== Box.seq) return; Box.said = a; Box.saidFor = q; if (Box.open && a.length) boxPaint(true) }).catch(() => {}), 120);
  if (!S.server || q.length < 2) { Box.busy = false; Box.far = []; Box.farFor = q; return }
  const r = engine().query(q); if (!r.far) { Box.busy = false; Box.far = []; Box.farFor = q; return } const further = r.thin || !r.filters.length;
  const look = remote => api(`/api/search?limit=12&remote=${remote}&q=${encodeURIComponent(q)}`).then(a => { if (seq !== Box.seq) return; Box.far = a.results; Box.farFor = q; Box.lost = !!remote && /did not answer/.test(a.source); Box.busy = !remote && further && a.results.length < 5 && q.length > 3; if (Box.open) boxPaint(true); if (Box.busy) Box.timer = setTimeout(() => look(1), 650) }).catch(() => { if (seq === Box.seq) { Box.busy = false; Box.farFor = q; if (Box.open) boxPaint(true) } });
  Box.busy = true; Box.timer = setTimeout(() => look(0), 90);
}
function boxInput() { Box.q = $('#say').value.trim(); Box.moved = false; boxFar(Box.q); boxPaint() }
function boxOpen() {
  if (Box.open) return; Box.open = true; Address.box(true); S.desk = false; desk(); $('#dock').classList.add('open'); document.documentElement.classList.add('boxed'); const say = $('#say'); say.setAttribute('aria-expanded', 'true');
  if (S.q && !say.value) say.value = S.q; boxInput(); say.focus(); say.select();
}
function boxClose() {
  if (!Box.open) return; Box.open = false; Address.box(false); clearTimeout(Box.timer); Box.seq++; $('#dock').classList.remove('open'); document.documentElement.classList.remove('boxed');
  const say = $('#say'); say.setAttribute('aria-expanded', 'false'); say.value = ''; say.blur(); put($('#found')); put($('#kinds'));
}
/* after a button among the answers the next letters are a new search, not shortcuts; a phone would only bring its keyboard up */
function boxFocus() { if (Box.open && !matchMedia('(pointer:coarse)').matches) { $('#say').focus(); $('#say').select() } }
function boxStart() {
  (window.requestIdleCallback || setTimeout)(engine);   // the index is ready before the first letter
  const say = $('#say'); say.onfocus = boxOpen; say.oninput = boxInput; $('#findBtn').onclick = boxOpen;
  say.onpaste = e => {   // a list, one title a line: what it is and where it goes is shown first
    const text = e.clipboardData.getData('text'), n = text.split('\n').filter(l => l.trim()).length; if (n < 2 || !S.server) return;
    e.preventDefault(); boxClose(); bringText(text);
  };
  $('#dock').onsubmit = e => { e.preventDefault(); boxGo(Box.rows[Box.sel]) };
  say.onkeydown = e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); boxSel(Box.sel + (e.key === 'ArrowDown' ? 1 : -1))?.scrollIntoView({ block: 'nearest' }) }
    else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (Box.q) boxGo({ kind: 'ask', q: Box.q }) }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); boxClose() }
  };
  addEventListener('pointerdown', e => { if (Box.open && !e.target.closest('#dock')) boxClose() });
}
