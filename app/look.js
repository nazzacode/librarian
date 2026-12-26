/* Further afield: under a search, what else there is, by kind (server: app/look.py). Each source is asked in a request of its own, so what is
   quick shows at once and what is down is one quiet line. Which kinds are asked is one line of words, under the box and above the answers. */
const FROM = { essay: ['followed', 'substack'], picture: ['artic', 'met', 'commons'], paper: ['arxiv'], link: ['hackernews', 'arena'] };
const SRC = { followed: 'what you follow', substack: 'Substack', artic: 'the Art Institute of Chicago', met: 'The Met', commons: 'Wikimedia Commons', arxiv: 'arXiv', hackernews: 'Hacker News', arena: 'Are.na' };
const Look = { q: '', got: {}, off: new Set(store0('kindsoff') || []) };
const kindOn = k => !Look.off.has(k);
function kindLine(then) {
  return el('div', { className: 'kinds', role: 'group', 'aria-label': 'Where to look' }, Object.entries(KNAME).map(([k, name]) => {
    const b = quietBtn(name, () => { Look.off.has(k) ? Look.off.delete(k) : Look.off.add(k); store.set('kindsoff', [...Look.off]); then() }, { 'aria-pressed': String(kindOn(k)), title: kindOn(k) ? `Leave out ${name.toLowerCase()}` : `Look for ${name.toLowerCase()} too` }); return b }));
}
function lookAsk(q, src) {
  if (Look.q !== q) { Look.q = q; Look.got = {} }
  if (Look.got[src]) return; Look.got[src] = { wait: true, results: [] };
  api(`/api/look?from=${src}&n=${src === 'met' ? 6 : 8}&q=${encodeURIComponent(q)}`).catch(() => ({ results: [], note: `${SRC[src]} did not answer` })).then(r => { if (Look.q !== q) return; Look.got[src] = r; document.querySelectorAll('#content .further').forEach(x => x.paint && x.paint()) });
}
/* one from each source in turn, each thing once */
function dealt(lists) { const out = [], seen = new Set(); for (let i = 0; i < Math.max(0, ...lists.map(l => l.length)); i++) for (const l of lists) { const p = l[i]; if (p && !seen.has(p.key)) { seen.add(p.key); out.push(p) } } return out }
function further(q) {
  if (!S.server || q.length < 2) return null;
  const box = el('div', { className: 'further' }), kinds = Object.keys(FROM).filter(kindOn), all = {}; kinds.flatMap(k => FROM[k]).forEach(s => lookAsk(q, s));
  box.paint = () => {
    const got = s => Look.got[s] || { results: [] }, wait = kinds.flatMap(k => FROM[k]).filter(s => got(s).wait), notes = kinds.flatMap(k => FROM[k]).filter(s => got(s).note);
    const section = k => {
      const rows = dealt(FROM[k].map(s => got(s).results)); if (!rows.length) return null;
      const max = k === 'picture' ? 10 : 5, some = all[k] ? rows : rows.slice(0, max), more = rows.length > max && !all[k] && quietBtn(`Show all ${rows.length}`, () => { all[k] = true; box.paint() });
      return el('section', { className: 'elsewhere is-' + k }, el('h3', {}, KNAME[k], el('i', {}, String(rows.length))), k === 'picture' ? plates(some) : el('div', {}, some.map(p => pieceRow(p, { sum: k !== 'link' }))), more);
    };
    const mine = document.activeElement && box.contains(document.activeElement) ? HOLDS.get(document.activeElement)?.key : null;
    put(box, kinds.map(section), wait.length ? el('p', { className: 'hint waiting' }, 'Asking ' + names(wait)) : null, notes.length ? el('p', { className: 'hint' }, notes.map(s => got(s).note.replace(/^./, c => c.toUpperCase())).join('. ') + '. ', quietBtn('Ask again', () => { notes.forEach(s => delete Look.got[s]); notes.forEach(s => lookAsk(q, s)); box.paint() }, { className: 'quiet lookup' })) : null);
    if (mine) [...box.querySelectorAll('.prow,.plate')].find(x => HOLDS.get(x)?.key === mine)?.focus({ preventScroll: true });
  };
  box.paint(); return box;
}
const names = list => list.map(s => SRC[s]).reduce((a, s, i, l) => a + (i ? i === l.length - 1 ? ' and ' : ', ' : '') + s, '');
/* pictures side by side at one height, each in its own shape */
function plates(list) {
  return el('div', { className: 'plates' }, list.map(p => {
    const im = el('img', { src: picOf(p, 320), alt: p.title, loading: 'lazy' }), f = el('figure', { className: 'plate', tabIndex: 0 }, im, el('figcaption', {}, el('b', {}, p.title), el('span', {}, [p.by, p.date].filter(Boolean).join(', ')))), fit = r => { f.style.setProperty('--shape', Math.max(.55, Math.min(2.2, r))) };
    if (p.shape) fit(p.shape); im.onload = () => { fit(im.naturalWidth / im.naturalHeight); im.className = 'in' }; im.onerror = () => f.remove();
    f.onclick = () => openPiece(p); f.onkeydown = e => { if (e.key === 'Enter') openPiece(p) }; return holds(f, p);
  }));
}
