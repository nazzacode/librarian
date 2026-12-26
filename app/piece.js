/* A piece: anything that can be found and put on a list. A book on your shelves, a book that is not, an essay, a picture, a paper, a link.
   { key, kind, title, by, source, url, img, date, sum, … } (server: app/sources/common.py). It looks the same wherever it turns up, and the
   same three things can be done with it: open, list, and for a book Get. Loaded before app.js; nothing here runs until it is called. */
const KNAME = { book: 'Books', essay: 'Essays', picture: 'Pictures', paper: 'Papers', link: 'Links' };
function store0(k) { try { return JSON.parse(localStorage.getItem('lib.' + k)) } catch { return null } }
const HOLDS = new WeakMap();   // node → the piece it stands for, so that a key can be pressed on it
const holds = (node, p) => { HOLDS.set(node, p); return node };
const isDoc = x => !!x && 'saved' in x && 'loc' in x;
const DOCKIND = { book: 'book', paper: 'paper', article: 'essay', email: 'essay' };

/* a book of yours, or one the catalogue knows, as a piece */
const docPiece = d => ({ key: 'doc:' + d.id, kind: DOCKIND[d.kind] || 'link', title: d.t, by: d.a, source: d.kind === 'book' ? '' : d.site, url: /^https?:/.test(d.url || '') ? d.url : '', date: fmtYear(d.y), doc: d.id });
const bookPiece = b => ({ key: 'book:' + bookKey(b), kind: 'book', title: b.title, by: b.author, date: b.year === '' || b.year == null ? '' : fmtYear(+b.year), img: b.cover ? b.cover.replace('&kept=1', '') : '', pick: b.pick, file: b.file });
const asPiece = x => !x ? null : isDoc(x) ? docPiece(x) : x.key && x.kind ? x : bookPiece(x);
/* and back: what a book on a list was when it was found */
const asBook = p => ({ key: p.key.replace(/^book:/, ''), title: p.title, author: p.by || '', year: /BC/.test(p.date || '') ? -parseInt(p.date, 10) : parseInt(p.date, 10) || '', cover: p.img || '', pick: p.pick, file: p.file, why: p.note });
const docOf = p => byId[p.doc] || (p.kind === 'book' ? owned(asBook(p)) : null);

const DAYMS = 864e5;
function when(iso) {
  if (!/^\d{4}-\d\d-\d\d/.test(iso || '')) return iso || '';
  const d = new Date(iso.length > 10 ? iso : iso + 'T12:00:00'), days = Math.floor((new Date().setHours(24, 0, 0, 0) - d) / DAYMS);
  return days <= 0 ? 'today' : days === 1 ? 'yesterday' : days < 7 ? d.toLocaleDateString('en-GB', { weekday: 'long' }) : d.getFullYear() === new Date().getFullYear() ? d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }) : String(d.getFullYear());
}
const minutes = p => p.words > 150 ? `${Math.max(1, Math.round(p.words / 230))} min` : '';
const hostOf = u => { try { return new URL(u).hostname.replace(/^www\./, '') } catch { return '' } };
/* who and where, on one line */
function under(p) {
  const by = p.by && p.by !== p.source ? p.by : '';
  return (p.kind === 'link' ? [p.source === 'Are.na' ? by : hostOf(p.url), p.source, p.note && /^(\d|a ch)/.test(p.note) ? p.note : '', when(p.date)] : p.kind === 'picture' ? [by, p.date, p.source] : p.kind === 'paper' ? [by, p.source, (p.date || '').slice(0, 4)]
    : p.kind === 'book' ? [by, p.date] : [by, p.source, minutes(p), (p.source || '').includes(p.date || '-') ? '' : when(p.date), p.note && /subscribers/.test(p.note) ? p.note : '']).filter(Boolean).filter((x, i, a) => a.indexOf(x) === i).join(' · ');
}
const picOf = (p, w = 320) => { const d = docOf(p); return d && d.img ? pic(d, w) : /^\/api\/(cover|img|pic)\?/.test(p.img || '') ? p.img : p.img ? `/api/pic?k=${encodeURIComponent(p.key)}&w=${w > 400 ? 800 : 320}` : '' };
const CLOTH = ['#8c7a58', '#6f7f6c', '#64768a', '#94695a', '#7b6f86'];   // sand, sage, slate, clay, heather: a book without a cover is bound in one of them, always the same
/* its picture; without one, a small page with its title. A picture that will not load becomes the page */
function likeness(p, w) {
  const c = el('span', { className: 'face is-' + p.kind }), blank = () => { c.classList.add('bare'); c.style.setProperty('--cloth', CLOTH[[...p.title].reduce((n, x) => n + x.charCodeAt(0), 0) % CLOTH.length]); put(c, el('b', {}, p.title), el('i', {}, p.by || p.source || '')) }, src = picOf(p, w);
  if (!src) return blank(), c;
  const im = el('img', { src, alt: '', loading: 'lazy', decoding: 'async' }); im.onload = () => { if (im.naturalWidth < 5) blank(); else c.classList.add('in') }; im.onerror = blank; c.append(im); return c;
}
const marked = s => String(s).split(/(\x02[^\x03]*\x03)/).map(x => x[0] === '\x02' ? el('mark', {}, x.slice(1, -1)) : x);

/* ---------- a piece on a line ---------- */
const quietBtn = (name, fn, more = {}) => { const b = el('button', { className: 'quiet', type: 'button', ...more }, name); b.onclick = e => { e.stopPropagation(); fn(e) }; return b };
/* o.why = the reason it is shown · o.pass = what "not for me" does · o.face = draw its picture too */
function pieceRow(p, o = {}) {
  const words = p.passage ? el('span', { className: 'q' }, marked(p.passage)) : o.sum && p.sum ? el('span', { className: 'q' }, p.sum) : null, b = p.kind === 'book' && asBook(p);
  const row = el('div', { className: 'prow' + (p.state === 'opened' ? ' seen' : ''), tabIndex: 0 }, o.face && likeness(p, 100), el('span', { className: 'tx' }, el('b', {}, p.title), el('span', {}, under(p)), o.why && el('span', { className: 'whyso' }, o.why), words),
    el('span', { className: 'pdo' }, o.pass && quietBtn('Not for me', () => o.pass(row)), listBtn(p), b && getBtn(b)));
  row.onclick = () => openPiece(p); row.onkeydown = e => { if (e.target === row && e.key === 'Enter') openPiece(p) };
  return holds(row, p);
}
function openPiece(p) {
  const d = docOf(p); if (d) return openPeek(d.id); if (p.kind === 'book') return openNew(asBook(p));
  if (p.kind === 'essay' || p.kind === 'link') { p.state = 'opened'; api('/api/discover', { opened: p.key }).catch(() => {}) }
  S.peek = null; S.fresh = p; peek();
}

/* ---------- its page: enough to decide on; the reading happens where it was published ---------- */
const READ = { essay: 'Read it', paper: 'Read it at arXiv', picture: 'See it at the museum', link: 'Open it' };
function piecePage(box, p) {
  const close = el('button', { title: 'Close', 'aria-label': 'Close', innerHTML: ICON.x }); close.onclick = closePeek;
  const out = (href, name, cls = 'pill') => href && el('a', { className: cls, href, target: '_blank', rel: 'noopener noreferrer' }, name), body = el('div', { className: 'opening' }), src = p.kind === 'picture' ? picOf(p, 800) : '';
  const own = p.kind === 'essay' ? nearHere(p) : [];
  put(box, el('div', { className: 'tools' }, close), src && el('figure', { className: 'plate' }, el('img', { src, alt: p.title })),
    el('div', { className: 'phead' }, el('h2', {}, p.title), el('div', { className: 'by' }, under(p))),
    el('div', { className: 'do' }, out(p.url, p.kind === 'picture' && p.source === 'Wikimedia Commons' ? 'See it at Commons' : p.kind === 'link' && p.source === 'Are.na' ? 'Open the channel' : READ[p.kind] || READ.link), p.talk && out(p.talk, `${p.said} comments`, 'pill o'), el('span', { className: 'sp' }), listBtn(p)),
    p.kind === 'picture' ? el('p', { className: 'sum' }, [p.sum, p.licence].filter(Boolean).join('. ')) : p.sum && el('p', { className: 'sum' }, p.sum), body,
    own.length ? [el('h3', {}, 'Near this on your shelves'), el('div', { className: 'kin' }, own.map(d => { const b = el('button', { title: `${d.t} · ${d.a}`, 'aria-label': `${d.t} by ${d.a}` }, cover(d)); b.onclick = () => openPeek(d.id); return b }))] : null);
  box.hidden = false; box.scrollTop = 0;
  if (p.kind === 'essay' && S.server) api('/api/piece?k=' + encodeURIComponent(p.key)).then(got => {
    if (!got.opening || !got.opening.length || S.fresh !== p) return;
    const same = p.sum && got.opening[0].replace(/\s+/g, ' ').startsWith(p.sum.replace(/…$/, '').slice(0, 60)); if (same) box.querySelector('.sum')?.remove();
    put(body, got.opening.map(t => el('p', {}, t)), got.more && el('p', { className: 'on' }, out(p.url, `Read on at ${hostOf(p.url)}`, 'quiet')));
  }).catch(() => {});
}
/* books of yours that share its author's name, or are named in its title or first lines */
function nearHere(p) {
  const words = Search.plain([p.title, p.sum, p.why].join(' ')), last = surnameOf(p.by);
  return LIB.docs.filter(d => d.kind === 'book' && ((last.length > 3 && surnameOf(d.a) === last) || (d.a && ` ${words} `.includes(` ${surnameOf(d.a)} `) && surnameOf(d.a).length > 4) || (d.t.length > 7 && ` ${words} `.includes(` ${Search.plain(d.t)} `)))).slice(0, 7);
}
