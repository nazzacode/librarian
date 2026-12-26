/* Getting things in: paste or drop anything, anywhere. It says what it understood and where each thing would go (server: app/bring.py), and
   nothing moves until you say so. */
const In = { things: null, busy: '', say: '', files: new Map(), seq: 0 };
const WHERE = { follow: 'Follow it', wanted: 'Wanted list', inbox: 'Your shelves', list: 'A list', none: 'Leave it' };
const ISA = { book: 'Book', essay: 'Essay', picture: 'Picture', paper: 'Paper', link: 'Link', feed: 'Feed', site: 'Site' };
const bringShut = () => { In.things = null; In.busy = ''; In.files.clear(); In.seq++; const b = $('#bring'); if (!b.hidden) { b.hidden = true; $('#veil2').hidden = true; bringOpen.from?.isConnected && bringOpen.from.focus({ preventScroll: true }) } };
function bringOpen(say = '') { bringOpen.from = document.activeElement; Object.assign(In, { things: null, busy: '', say }); bringPaint() }
async function bring(ask, what) {
  if (!S.server) return toast('Start the server to bring things in');
  const seq = ++In.seq; if ($('#bring').hidden) bringOpen.from = document.activeElement; Object.assign(In, { things: [], busy: what, say: '' }); bringPaint();
  try {
    const got = await ask(); if (seq !== In.seq) return;
    if (got.search) { bringShut(); boxOpen(); $('#say').value = got.search; return boxInput() }
    In.things = got.things.map(t => ({ ...t, go: t.to[0], on: L.last && listOf(L.last) ? L.last : (L.all[0] || {}).id || 'new' })); In.say = got.say || (got.left ? `The first 200; ${got.left} more were left out` : got.things.length ? '' : 'There is nothing here that I can use');
  } catch (e) { if (seq === In.seq) { In.things = []; In.say = e.message } }
  if (seq === In.seq) { In.busy = ''; bringPaint() }
}
const bringText = text => bring(() => api('/api/understand', { text: text.slice(0, 200000) }), 'Having a look');
const readFile = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(',')[1]); r.onerror = no; r.readAsDataURL(f) });
function bringFiles(files) {
  In.files.clear();
  return bring(async () => { const out = { things: [], say: '' }; for (const f of files) { const data = await readFile(f), got = await api('/api/understand', { name: f.name, data }); if (got.search) got.things = [{ is: 'book', title: got.search, by: '', to: ['wanted', 'list'], says: 'a title' }]; got.things.filter(t => t.upload).forEach(t => In.files.set(t.upload, data)); out.things.push(...got.things); if (got.say) out.say = [out.say, got.say].filter(Boolean).join('. ') } return out }, files.length === 1 ? `Reading ${files[0].name}` : `Reading ${files.length} files`);
}
function bringPaint() {
  const box = $('#bring'), t = In.things, close = el('button', { className: 'x', title: 'Close', 'aria-label': 'Close', innerHTML: ICON.x }); close.onclick = bringShut;
  if (!t) {
    const area = el('textarea', { placeholder: 'An address, or a list of titles, one to a line', 'aria-label': 'What to bring in', rows: 5 }), file = quietBtn('Choose a file', () => $('#file').click()), on = el('button', { className: 'pill', type: 'button' }, 'Have a look'); on.onclick = () => area.value.trim() && bringText(area.value);
    area.onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); on.onclick() } };
    put(box, close, el('h2', {}, 'Bring something in'), el('p', { className: 'hint' }, 'You can also paste or drop it anywhere.'), area, el('div', { className: 'bdo' }, on, file)); return bringShow(area);
  }
  const lists = () => [...L.all.map(l => [l.id, l.name]), ['new', 'A new list']], going = t.filter(x => x.go !== 'none');
  const row = x => {
    const to = el('select', { 'aria-label': `Where ${x.title} goes` }, x.to.concat(x.to.includes('none') ? [] : ['none']).flatMap(w => w === 'list' ? lists().map(([id, name]) => el('option', { value: 'list:' + id, selected: x.go === 'list' && x.on === id }, name)) : el('option', { value: w, selected: x.go === w }, w === 'inbox' && S.server.upload === 'live' ? 'Your shelves, and Reader' : WHERE[w])));
    to.onchange = () => { const [w, id] = to.value.split(':'); x.go = w; if (id) x.on = id; bringPaint(); };
    return el('div', { className: 'brow' + (x.go === 'none' ? ' off' : '') }, x.cover || (x.piece && x.piece.img) ? el('span', { className: 'face in' }, el('img', { src: x.cover || '', alt: '', className: 'in', onerror: e => e.target.remove() })) : el('span', { className: 'face' }), el('span', { className: 'tx' }, el('b', {}, x.title), el('span', {}, [ISA[x.is], x.by, x.year && fmtYear(+x.year), x.says].filter(Boolean).join(' · '))), el('span', { className: 'pickto' }, to));
  };
  /* one choice for all of them, when there are several alike */
  const same = t.length > 2 && t.every(x => x.to.includes('list')) && (() => { const s = el('select', { 'aria-label': 'Where all of them go' }, el('option', { value: '' }, 'All of them to'), t.every(x => x.to.includes('wanted') || x.to[0] === 'none') && el('option', { value: 'wanted' }, WHERE.wanted), lists().map(([id, name]) => el('option', { value: 'list:' + id }, name))); s.onchange = () => { const [w, id] = s.value.split(':'); t.forEach(x => { if (x.to.includes(w)) x.go = w; if (id) x.on = id }); bringPaint() }; return s })();
  const named = going.some(x => x.go === 'list' && x.on === 'new') && el('input', { placeholder: 'Name of the new list', 'aria-label': 'Name of the new list', value: In.name || '', oninput: e => { In.name = e.target.value } });
  const on = el('button', { className: 'pill', type: 'button' }, going.length === 1 ? 'Put it there' : `Put ${going.length} there`); on.onclick = bringGo;
  put(box, close, el('h2', {}, In.busy ? In.busy : t.length ? 'This is what I see' : 'Nothing to bring in'), In.busy ? el('span', { className: 'dots' }, el('i'), el('i'), el('i')) : null, In.say && el('p', { className: 'hint' }, In.say + '.'), same && el('div', { className: 'bsame' }, el('span', { className: 'pickto' }, same)), t.length ? el('div', { className: 'brows' }, t.map(row)) : null,
    !In.busy && el('div', { className: 'bdo' }, going.length ? on : null, going.length ? named : null, quietBtn(going.length ? 'Not now' : 'Close', bringShut))); bringShow(on);
}
function bringShow(first) { const b = $('#bring'), was = b.contains(document.activeElement) && !b.hidden; b.hidden = false; $('#veil2').hidden = false; if (!was || !b.contains(document.activeElement)) (first && first.isConnected ? first : b).focus({ preventScroll: true }) }
async function bringGo() {
  const t = In.things.filter(x => x.go !== 'none'), by = w => t.filter(x => x.go === w), files = new Map(In.files), name = (In.name || '').trim() || 'A new list', said = [], failed = []; In.name = ''; bringShut();
  const pieceOf = x => x.piece || (x.doc && byId[x.doc] ? docPiece(byId[x.doc]) : bookPiece({ title: x.title, author: x.by, year: x.year, cover: x.cover, pick: x.pick, file: x.file }));
  const onto = new Map(); by('list').forEach(x => onto.set(x.on, [...(onto.get(x.on) || []), pieceOf(x)]));
  for (const [id, things] of onto) { const r = await listPost(id === 'new' ? { make: name, add: things } : { list: id, add: things }); if (r) { lastList(r.list); said.push(`${things.length} on ${listOf(r.list).name}`) } }
  if (by('wanted').length) { await wantPost({ add: by('wanted').map(x => ({ title: x.title, author: x.by, year: x.year, cover: x.cover, pick: x.pick, interested: true, ask: 'Brought in' })) }); said.push(`${by('wanted').length} on the wanted list`) }
  if (by('follow').length) toast('Finding the feeds');
  for (const x of by('follow')) { try { const r = await api('/api/follow', { address: x.address }); discoverShow({ sources: r.sources, suggestions: r.suggestions }); said.push(`following ${r.added.name}`) } catch (e) { failed.push(`${x.title}: ${e.message}`) } }
  for (const x of by('inbox')) { toast(`Bringing in ${x.title}`); try { wantSet(await api('/api/import', { name: x.upload, data: files.get(x.upload) })); said.push(`${x.title} is on your shelves`) } catch (e) { failed.push(`${x.title} could not be brought in: ${e.message}`) } }
  if (by('follow').length) discoverLoad();
  const all = [...said.slice(0, 3), said.length > 3 && `and ${said.length - 3} more`, ...failed.slice(0, 2)].filter(Boolean).join(', '), open = onto.size === 1 && !failed.length ? L.last : null;
  toastDo(all ? all[0].toUpperCase() + all.slice(1) : 'Nothing was changed', open ? [['Open it', () => go({ sec: 'list:' + open, q: '', tagf: null, peek: null })]] : []);
}
function bringStart() {
  const free = () => !Box.open && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && !document.activeElement.isContentEditable; let mine = false, over = 0;
  addEventListener('paste', e => { if (!free()) return; const files = [...e.clipboardData.files], text = e.clipboardData.getData('text/plain').trim(); if (files.length) { e.preventDefault(); bringFiles(files) } else if (text) { e.preventDefault(); bringText(text) } });
  addEventListener('dragstart', () => { mine = true }); addEventListener('dragend', () => { mine = false });   // a cover dragged about inside the page is not something new
  const has = e => !mine && [...e.dataTransfer.types].some(t => ['Files', 'text/uri-list', 'text/plain'].includes(t)), show = on => { over = on ? over : 0; $('#drop').hidden = !on };
  addEventListener('dragenter', e => { if (has(e)) { over++; show(true) } }); addEventListener('dragleave', e => { if (has(e) && --over <= 0) show(false) });
  addEventListener('dragover', e => { if (has(e)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy' } });
  addEventListener('drop', e => { if (!has(e)) return; e.preventDefault(); show(false); const files = [...e.dataTransfer.files], text = e.dataTransfer.getData('text/uri-list').split('\n').filter(l => l && l[0] !== '#').join('\n') || e.dataTransfer.getData('text/plain'); if (files.length) bringFiles(files); else if (text.trim()) bringText(text) });
  $('#veil2').onclick = bringShut; $('#bring').onkeydown = e => { if (e.key === 'Escape') { e.stopPropagation(); bringShut() } if (e.key === 'Tab') { const can = [...$('#bring').querySelectorAll('button,input,select,textarea,a')].filter(x => !x.disabled), i = can.indexOf(document.activeElement); if (e.shiftKey ? i <= 0 : i === can.length - 1) { e.preventDefault(); can[e.shiftKey ? can.length - 1 : 0]?.focus() } } };
}
