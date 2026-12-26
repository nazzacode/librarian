/* Lists: put anything on one with l, order it, say why, take it elsewhere. Kept by the server in data/lists.json (app/lists.py); nothing on a
   list goes to Readwise. Loaded before app.js. */
const L = { all: [], last: store0('lastlist'), at: null };
const listOf = id => L.all.find(l => l.id === id);
const onLists = p => L.all.filter(l => l.items.some(i => i.key === p.key));
const listsPage = () => S.sec === 'lists' || S.sec.startsWith('list:');
function listsSet(all) { L.all = all; if (listsPage() && !S.q && !document.activeElement.isContentEditable) render() }
const listsLoad = () => api('/api/lists').then(listsSet).catch(() => {});
async function listPost(body) {
  if (!S.server) return toast('Start the server to keep lists');
  try { const r = await api('/api/lists', body); listsSet(r.lists); if (r.stale) toast('That list was changed somewhere else; here it is as it stands'); return r } catch (e) { toast('The list could not be kept: ' + e.message) }
}
const lastList = id => { L.last = id; store.set('lastlist', id) };
const several = n => n === 1 ? '1 thing' : `${n} things`;

/* ---------- onto a list ---------- */
async function addTo(id, things, from) {
  const l = listOf(id), some = things.filter(p => !l.items.some(i => i.key === p.key)); lastList(id);
  if (!some.length) return toast(`Already on ${l.name}`);
  const r = await listPost({ list: id, add: some }); if (!r) return;
  const what = some.length === 1 ? some[0].title.length > 44 ? some[0].title.slice(0, 42).trim() + '…' : some[0].title : several(some.length);
  toastDo(`${what}: on ${l.name}`, [['Another list', () => pickList(things, from)], ['Undo', () => listPost({ list: id, remove: some.map(p => p.key) }).then(() => toast('Undone'))]]);
}
async function newList(name, things) { const r = await listPost({ make: name, add: things }); if (!r) return; lastList(r.list); toastDo(things.length ? `${several(things.length)} on ${name}` : `${name} is made`, [['Open it', () => go({ sec: 'list:' + r.list, q: '', tagf: null, peek: null, fresh: null })]]); return r.list }
/* l: straight onto the list you used last. The first time, or with shift, it asks which */
function quickList(things, ask) { if (!things.length) return; if (!ask && L.last && listOf(L.last)) return addTo(L.last, things); pickList(things) }
const listBtn = (p, name = 'List') => { const b = quietBtn(name, e => pickList([p], e.currentTarget), { className: 'quiet tolist', title: 'Put it on a list · l' }); return b };

/* which list: type to find one or to name a new one */
function pickList(things, from) {
  const m = $('#menu'), rows = el('div', { className: 'lpick' }), box = el('input', { placeholder: L.all.length ? 'Find a list, or name a new one' : 'Name your first list', 'aria-label': 'List', spellcheck: false }); let sel = 0, can = [];
  const back = document.activeElement, done = f => { m.hidden = true; if (back && back.isConnected) back.focus({ preventScroll: true }); f() };
  const paint = () => {
    const q = box.value.trim(), p = Search.plain(q), some = L.all.filter(l => !p || Search.plain(l.name).includes(p)).sort((a, b) => (b.id === L.last) - (a.id === L.last)).slice(0, 8);
    can = [...some.map(l => ({ name: l.name, r: things.every(t => l.items.some(i => i.key === t.key)) ? 'on it' : String(l.items.length), do: () => addTo(l.id, things, from) })), ...(q && !L.all.some(l => Search.plain(l.name) === p) ? [{ name: `New list “${q}”`, do: () => newList(q, things) }] : [])];
    sel = Math.min(sel, Math.max(0, can.length - 1));
    put(rows, can.map((c, i) => { const b = el('button', { type: 'button', className: i === sel ? 'on' : '' }, el('span', { className: 'nm' }, c.name), el('span', { className: 'r' }, c.r)); b.onclick = () => done(c.do); b.onpointermove = () => { if (sel !== i) { sel = i; [...rows.children].forEach((x, k) => x.classList.toggle('on', k === i)) } }; return b }));
  };
  box.oninput = () => { sel = 0; paint() };
  box.onkeydown = e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + can.length) % (can.length || 1); paint() } else if (e.key === 'Enter' && can[sel]) { e.preventDefault(); done(can[sel].do) } else if (e.key === 'Escape') { e.stopPropagation(); done(() => {}) } };
  put(m, el('h6', {}, things.length === 1 ? 'Put it on' : `Put ${things.length} on`), box, rows); paint(); m.hidden = false;
  const r = from && from.isConnected ? from.getBoundingClientRect() : back && back !== document.body && back.isConnected ? back.getBoundingClientRect() : null, w = m.offsetWidth, h = m.offsetHeight;
  m.style.left = Math.max(8, Math.min(r ? (from ? r.right - w : r.left + 40) : innerWidth / 2 - w / 2, innerWidth - w - 12)) + 'px'; m.style.top = Math.max(8, Math.min(r ? r.bottom + 6 : innerHeight / 3, innerHeight - Math.max(h, 220) - 12)) + 'px'; box.focus();
}

/* ---------- all of them ---------- */
/* a list's cover is made of what is on it */
const listCover = items => el('span', { className: 'lcover' }, items.length ? items.slice(0, 5).map(p => likeness(p, 200)) : el('i', {}, 'Nothing yet'));
function card(name, items, n, open) { const c = el('button', { className: 'lcard', type: 'button' }, listCover(items), el('b', {}, name), el('span', {}, n)); c.onclick = open; return c }
function listsIndex() {
  const wants = W.rows.filter(r => !owned(r)).sort((a, b) => !a.cover - !b.cover), going = W.rows.filter(wActive).length, make = quietBtn('New list', e => nameList(e.currentTarget));
  const firstPictures = l => [...l.items.filter(p => picOf(p)), ...l.items.filter(p => !picOf(p))];
  return el('section', { className: 'beyond lists' }, el('div', { className: 'bhead' }, el('h1', {}, 'Lists'), el('span', { className: 'sp' }), make, quietBtn('Bring something in', () => bringOpen())),
    el('div', { className: 'lgrid' }, card('Wanted', wants.map(r => bookPiece({ ...r, author: r.author || '' })), going ? `fetching ${going}` : wants.length ? `${wants.length} ${wants.length === 1 ? 'book' : 'books'} to get` : 'Books you want go here', () => go({ sec: 'find', q: '', tagf: null, peek: null })),
      L.all.map(l => card(l.name, firstPictures(l), several(l.items.length), () => go({ sec: 'list:' + l.id, q: '', tagf: null, peek: null })))),
    !L.all.length && el('p', { className: 'hint' }, 'A list holds anything: books, essays, pictures, links. Point at one and press ', el('kbd', {}, 'l'), '.'));
}
function nameList(from) { const m = $('#menu'), box = el('input', { placeholder: 'What is it called?', 'aria-label': 'Name of the list' }), r = from.getBoundingClientRect(); box.onkeydown = async e => { if (e.key === 'Enter' && box.value.trim()) { e.preventDefault(); m.hidden = true; const id = await newList(box.value.trim(), []); if (id) go({ sec: 'list:' + id }) } }; put(m, box); m.hidden = false; m.style.left = Math.max(8, Math.min(r.left, innerWidth - m.offsetWidth - 12)) + 'px'; m.style.top = r.bottom + 6 + 'px'; box.focus() }

/* ---------- one ---------- */
/* text you type into where it stands; o.keep(text) when you leave it */
function typed(tag, cls, text, hint, keep, lines) {
  const n = el(tag, { className: cls, spellcheck: false }, text); n.contentEditable = 'plaintext-only'; n.setAttribute('role', 'textbox'); n.setAttribute('aria-label', hint); n.dataset.hint = hint;
  n.onclick = e => e.stopPropagation(); n.onfocus = () => { n.dataset.was = n.innerText.trim() }; n.onblur = () => { const now = n.innerText.trim(); if (!now) n.textContent = ''; if (now !== n.dataset.was) keep(now) };
  n.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter' && !(lines && e.shiftKey)) { e.preventDefault(); n.blur() } if (e.key === 'Escape') { n.textContent = n.dataset.was; n.blur() } }; return n;
}
function listPage(l) {
  if (!l) return el('section', { className: 'beyond' }, el('p', { className: 'empty' }, L.all.length || !S.server ? 'That list is gone.' : ''));
  const crumb = el('button', { className: 'crumb' }, 'Lists', el('i', {}, '/')); crumb.onclick = () => go({ sec: 'lists' });
  const get = (as, name) => el('a', { className: 'quiet', href: `/api/lists/file?id=${l.id}&as=${as}`, download: '' }, name), order = keys => listPost({ list: l.id, rev: l.rev, order: keys });
  const move = (p, by) => { const keys = l.items.map(i => i.key), i = keys.indexOf(p.key), j = i + by; if (j < 0 || j >= keys.length) return; keys.splice(j, 0, ...keys.splice(i, 1)); L.at = p.key; order(keys) };
  const off = p => { const was = structuredClone(l); listPost({ list: l.id, rev: l.rev, remove: [p.key] }).then(() => toastDo(`${p.title.slice(0, 40)}: off the list`, [['Undo', () => listPost({ back: was })]])) };
  const line = (p, i) => {
    const d = docOf(p), b = p.kind === 'book' && !d && asBook(p), grip = el('span', { className: 'num', title: 'Drag to move' }, String(i + 1)), act = (name, text, fn, cls = '') => quietBtn(text, fn, { className: 'quiet' + cls, 'aria-label': name, title: name });
    const row = el('div', { className: 'lrow', tabIndex: 0 }, grip, likeness(p, 100), el('span', { className: 'tx' }, el('b', {}, p.title), el('span', {}, [under({ ...p, note: '' }), d ? 'on your shelves' : p.kind !== 'book' && p.kind].filter(Boolean).join(' · ')), typed('span', 'why', p.note || '', 'Say why', t => listPost({ list: l.id, rev: l.rev, key: p.key, note: t }), true)),
      el('span', { className: 'pdo' }, b && getBtn(b), act('Move up', '↑', () => move(p, -1), ' step'), act('Move down', '↓', () => move(p, 1), ' step'), act('Take it off', '×', () => off(p))));
    row.dataset.key = p.key; row.onclick = () => { if (!row.dragged) openPiece(p) };
    row.onkeydown = e => { if (e.target !== row) return; const k = e.key; if (k === 'Enter') openPiece(p); else if (k === 'J' || (k === 'ArrowDown' && e.altKey)) move(p, 1); else if (k === 'K' || (k === 'ArrowUp' && e.altKey)) move(p, -1); else if (k === 'x') off(p); else if (k === 'n') row.querySelector('.why').focus(); else return; e.preventDefault(); e.stopPropagation() };
    grip.onpointerdown = e => {
      e.preventDefault(); grip.setPointerCapture(e.pointerId); const box = row.parentNode; let went = false;
      grip.onpointermove = m => { const to = [...box.children].find(x => x !== row && m.clientY > x.getBoundingClientRect().top && m.clientY < x.getBoundingClientRect().bottom); if (!to) return; went = row.dragged = true; row.classList.add('moving'); const r = to.getBoundingClientRect(); m.clientY < r.top + r.height / 2 ? to.before(row) : to.after(row) };
      grip.onpointerup = grip.onpointercancel = () => { grip.onpointermove = null; row.classList.remove('moving'); setTimeout(() => { row.dragged = false }, 50); if (went) order([...box.children].map(x => x.dataset.key)) };
    };
    return holds(row, p);
  };
  const rows = el('div', { className: 'lrows' }, l.items.map(line)); if (L.at) { const k = L.at; L.at = null; requestAnimationFrame(() => [...rows.children].find(x => x.dataset.key === k)?.focus()) }
  return el('section', { className: 'beyond list' },
    el('div', { className: 'bhead' }, el('h1', {}, crumb, typed('span', 'nm', l.name, 'Name of the list', t => listPost({ list: l.id, rev: l.rev, name: t || l.name })), el('small', {}, String(l.items.length)))),
    typed('p', 'about', l.note || '', 'What is it for?', t => listPost({ list: l.id, rev: l.rev, note: t }), true),
    l.items.length ? rows : el('p', { className: 'empty' }, 'Nothing on it yet. Point at anything and press l, or paste an address here.'),
    el('div', { className: 'bfoot' }, l.items.length > 0 && ['Take it with you:', get('md', 'Markdown'), get('html', 'Web page')], el('span', { className: 'sp' }), quietBtn('Remove the list', () => { const was = structuredClone(l); listPost({ drop: l.id }).then(() => { go({ sec: 'lists' }); toastDo(`${l.name} is gone`, [['Undo', () => listPost({ back: was })]]) }) })));
}
