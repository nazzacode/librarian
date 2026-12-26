/* Discover: a few new things from what you follow, a few near what you liked, one picture, and then it ends (server: app/discover.py).
   #discover/following is who you follow: paste any address to add one. */
const D = { data: null, busy: '', say: '' };
const discovering = () => S.sec === 'discover' || S.sec === 'discover:following';
const discoverShow = d => { D.data = { ...D.data, ...d }; if (discovering() && !S.q) { const a = document.activeElement, typing = a && a.closest('.follow input'); if (!typing) render() } };
async function discoverLoad() {
  if (!S.server) return;
  try { const d = await api('/api/discover'); D.err = ''; discoverShow(d); if (!d.picture) api('/api/discover', { picture: true }).then(discoverShow).catch(() => {}) } catch (e) { D.err = e.message; discoverShow({}) }
}
const discoverDo = body => api('/api/discover', body).then(discoverShow).catch(e => toast(e.message));
function follow(body, what) {
  D.busy = what; discoverShow({});
  return api('/api/follow', body).then(r => { D.busy = ''; D.say = r.note || ''; discoverShow({ sources: r.sources, suggestions: r.suggestions }); if (r.added) toast(r.added.feed ? `Following ${r.added.name}` : `${r.added.name} has no feed: kept as a place to visit`); discoverLoad(); return r })
    .catch(e => { D.busy = ''; D.say = `${what}: ${e.message}`; discoverShow({}) });
}
function discoverPage() {
  const d = D.data, tab = (name, sec, n) => { const b = el('button', { 'aria-pressed': String(S.sec === sec) }, name, n ? el('i', {}, String(n)) : null); b.onclick = () => go({ sec }); return b };
  const head = el('div', { className: 'bhead' }, el('h1', {}, S.sec === 'discover' ? 'Today' : 'Following'), el('span', { className: 'sp' }), el('nav', { className: 'tabs' }, tab('Today', 'discover'), tab('Following', 'discover:following', d && (d.sources || []).length)));
  if (!S.server) return el('section', { className: 'beyond' }, head, el('p', { className: 'empty' }, 'Start the server to discover things.'));
  if (!d || !d.sources) return el('section', { className: 'beyond' }, head, D.err ? el('p', { className: 'empty' }, D.err) : null);
  return el('section', { className: 'beyond' + (S.sec === 'discover' ? ' today' : '') }, head, S.sec === 'discover' ? todayPage(d) : followingPage(d));
}
/* "not for me" takes it away, and for a book keeps it away */
const pass = p => row => { const b = p.kind === 'book' && asBook(p), gone = d => ({ ...d, new: d.new.filter(x => x.key !== p.key), near: d.near.filter(x => (x.book ? bookPiece(x.book).key : x.key) !== p.key) });
  const was = D.data; D.data = gone(was); render();
  if (b) { PASSED.add(bookKey(b)); wantPost({ reject: [{ title: b.title, author: b.author }] }) } else api('/api/discover', { pass: p.key }).catch(() => {});
  toastDo('You will not be shown that again', b ? [] : [['Undo', () => { api('/api/discover', { unpass: p.key }).then(discoverLoad) }]]) };
/* the picture of the day */
function dayPlate({ picture: pic }) {
  const plate = pic && el('figure', { className: 'plate day', tabIndex: 0 }, el('img', { src: picOf(pic, 800), alt: pic.title, className: 'in' }), el('figcaption', {}, el('b', {}, pic.title), el('span', {}, [pic.by, pic.date].filter(Boolean).join(', ')), listBtn(pic)));
  if (plate) { plate.onclick = () => openPiece(pic); plate.onkeydown = e => { if (e.target === plate && e.key === 'Enter') openPiece(pic) }; plate.querySelector('img').onerror = () => plate.remove(); holds(plate, pic) }
  return plate;
}
/* three books of yours that were never opened, another three each day; the shortlist first */
function unopened() {
  const all = LIB.docs.filter(b => b.kind === 'book' && !b.last && !b.p && b.loc !== 'archive'), first = all.filter(b => b.loc === 'shortlist'), from = first.length > 2 ? first : all, n = from.length, at = Math.floor(Date.now() / DAYMS) * 3;
  const some = [...new Set([0, 1, 2].map(i => from[(at + i) % n]))].filter(Boolean); if (!some.length) return null;
  return el('section', { className: 'own' }, el('h3', {}, 'On your shelves, not opened yet'), el('div', { className: 'trio' }, some.map(d => { const b = el('button', { type: 'button', title: `${d.t} · ${d.a}` }, likeness(docPiece(d), 320), el('b', {}, d.t), el('span', {}, d.a)); b.onclick = () => openPeek(d.id); return holds(b, d) })));
}
function todayPage(d) {
  const plate = dayPlate(d);
  if (!d.sources.length) return el('div', { className: 'two' }, el('div', { className: 'main' }, el('p', { className: 'lead' }, 'Follow a few places and each day brings a handful of what is new. Then it stops.'), followBox(), S.server.missing ? nothing('') : unopened(), suggestedRows(d)), plate && el('aside', {}, plate));
  const near = d.near.map(x => x.book ? { p: bookPiece(x.book), why: x.why } : { p: x, why: x.why }), group = (name, rows) => rows.length ? el('section', {}, el('h3', {}, name), rows) : null;
  const ask = !d.books && LIB.docs.some(b => b.kind === 'book') && quietBtn('Look for books near yours', e => { e.currentTarget.textContent = 'Asking Open Library'; discoverDo({ ask: true }) }), all = [...d.new, ...near];
  return el('div', { className: 'two' }, el('div', { className: 'main' },
    group('New', d.new.map(p => pieceRow(p, { pass: pass(p), sum: true }))), group('Because of what you liked', near.map(({ p, why }) => pieceRow(p, { why: why[0].toUpperCase() + why.slice(1), pass: pass(p) }))),
    el('p', { className: 'end' }, all.length ? 'That is all for today. ' : 'Nothing new today. ', quietBtn('A few more', () => { const n = D.data.new.length + D.data.near.length; discoverDo({ more: true }).then(() => { if (D.data.new.length + D.data.near.length <= n) toast('There is nothing more that you have not seen') }) }), ask)), plate && el('aside', {}, plate));
}
function followBox() {
  const box = el('input', { placeholder: 'Paste the address of a site, a newsletter or a feed', 'aria-label': 'An address to follow', type: 'text', inputMode: 'url', spellcheck: false, disabled: !!D.busy }), f = el('form', { className: 'follow' }, box, el('button', { className: 'quiet', type: 'submit' }, 'Follow'));
  f.onsubmit = e => { e.preventDefault(); const v = box.value.trim(); if (v) follow({ address: v }, v) };
  return [f, D.busy ? el('p', { className: 'hint waiting' }, `Looking for a feed at ${D.busy}`) : D.say ? el('p', { className: 'hint' }, D.say) : null];
}
function suggestedRows(d) {
  if (!d.suggestions.length) return null;
  const every = quietBtn('Follow them all', e => { e.currentTarget.textContent = 'Asking each for its feed'; follow({ all: true }, 'all of them') });
  return el('section', { className: 'some' }, el('h3', {}, d.sources.length ? 'More to follow' : 'Somewhere to start', el('span', { className: 'sp' }), every), d.suggestions.map(s => el('div', { className: 'srow' }, el('span', { className: 'tx' }, el('b', {}, s.name), el('span', {}, s.says)), el('span', { className: 'pdo' }, quietBtn('Follow', () => follow({ address: s.address }, s.name))))));
}
function followingPage(d) {
  const row = s => { const n = el('div', { className: 'srow' }, el('span', { className: 'tx' }, el('b', {}, s.name), s.said ? el('span', {}, `Last time: ${s.said}`) : s.last ? el('span', {}, `${s.last.title} · ${when(s.latest)}`) : el('span', {}, 'No feed. A place to visit')),
    el('span', { className: 'pdo' }, quietBtn('Unfollow', () => follow({ drop: s.id }, s.name).then(() => toastDo(`No longer following ${s.name}`, [['Undo', () => follow({ address: s.home, name: s.name }, s.name)]]))), el('a', { className: 'quiet', href: s.home, target: '_blank', rel: 'noopener noreferrer' }, 'Visit'))); return n };
  return [followBox(), d.sources.length ? el('section', { className: 'some' }, d.sources.map(row)) : null, suggestedRows(d)];
}
