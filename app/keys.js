/* The keys that work everywhere, and the page that lists them (?). app.js asks here first; true = dealt with. */
const HELP = [
  ['Go', [['/', 'Search'], ['g d', 'Discover'], ['g l', 'Lists'], ['g s', 'Shelves'], ['g w', 'Wanted'], ['Esc', 'Close, or go back']]],
  ['On anything', [['j k', 'Next, previous'], ['Enter', 'Open'], ['l', 'Put it on the last list'], ['L', 'Choose the list'], ['Ctrl v', 'Bring in what you copied']]],
  ['On a list', [['J K', 'Move it down, up'], ['n', 'Say why'], ['x', 'Take it off']]],
  ['On the shelves', [['1 … 4', 'Carousel, shelves, grid, table'], ['+ −', 'Larger, smaller covers'], ['Space', 'Tick, in the grid'], ['[', 'Sidebar'], ['a', 'Ask the librarian']]],
];
const Keys = { g: 0 };
function helpShow(on = $('#help').hidden) {
  const h = $('#help'); if (on) helpShow.from = document.activeElement; h.hidden = !on; $('#veil2').hidden = !on && $('#bring').hidden; if (!on) return helpShow.from?.isConnected && helpShow.from.focus({ preventScroll: true });
  const close = el('button', { className: 'x', title: 'Close', 'aria-label': 'Close', innerHTML: ICON.x }); close.onclick = () => helpShow(false); $('#veil2').onclick = () => { helpShow(false); bringShut() };
  put(h, close, el('h2', {}, 'Keys'), el('div', { className: 'kcols' }, HELP.map(([name, rows]) => el('section', {}, el('h3', {}, name), rows.filter(r => r[0] !== 'a' || clerk()).map(([k, what]) => el('p', {}, el('span', {}, k.split(' ').map(x => x === '…' ? '–' : el('kbd', {}, x))), what)))))); h.focus();
}
/* what a key is meant for: the open page, else what has the focus, else the book that faces you */
function meant() {
  if (S.peek && byId[S.peek]) return [docPiece(byId[S.peek])]; if (S.fresh) return [asPiece(S.fresh)];
  const ticked = !special() && Pick.ids.size ? picked() : []; if (ticked.length) return ticked.map(docPiece);
  const at = [document.activeElement?.closest?.('.prow,.lrow,.plate,.nrow,.book,tr[data-id]'), document.querySelector('.prow:hover,.lrow:hover,.plate:hover,.nrow:hover,.book:hover,tr[data-id]:hover')].find(Boolean);
  if (at) return HOLDS.has(at) ? [asPiece(HOLDS.get(at))] : byId[at.dataset.id] ? [docPiece(byId[at.dataset.id])] : [];
  const c = !special() && $('#content .home.one .stage .mid, #content > .flow .stage .mid'); return c && HOLDS.has(c) ? [asPiece(HOLDS.get(c))] : [];
}
/* j and k: down the page from thing to thing. On a carousel they turn it; in a long grid the arrow keys' own way is taken */
function stepTo(by) {
  if (!special() && !S.q && flow.step && ['shelves', 'stack'].includes(S.view)) return flow.step(by);
  const all = [...document.querySelectorAll('#content :is(.prow,.lrow,.plate,.nrow,.lcard,.srow button,.book,tr[data-id])')].filter(x => x.offsetParent && (x.tabIndex >= 0 || x.matches('button'))), i = all.indexOf(document.activeElement);
  let to = i >= 0 ? all[i + by] : by > 0 ? all.find(x => x.getBoundingClientRect().top >= 60) || all[0] : null; if (!to) return; to.focus({ preventScroll: true }); to.scrollIntoView({ block: 'nearest' });
  const r = to.getBoundingClientRect(); if (r.top < 90) scrollBy(0, r.top - 100); else if (r.bottom > innerHeight - 40) scrollBy(0, r.bottom - innerHeight + 60);
}
function moreKeys(e) {
  const k = e.key, was = Date.now() - Keys.g < 1200; Keys.g = 0;
  if (!$('#help').hidden) { if (k === 'Escape' || k === '?') { helpShow(false); return true } return k !== 'Tab' }
  if (!$('#bring').hidden) return true;
  if (was && 'dlsw'.includes(k)) { const to = { d: 'discover', l: 'lists', s: 'all', w: 'find' }[k]; go({ sec: to, q: '', tagf: null, peek: null, fresh: null, ...(k === 's' ? { view: 'shelves' } : {}) }); return true }
  if (k === 'g') { Keys.g = Date.now(); return true } if (k === '?') { helpShow(true); return true }
  if (k === 'l' || k === 'L') { quickList(meant(), k === 'L'); return true }
  if ((k === 'j' || k === 'k') && !S.peek && !S.fresh) { stepTo(k === 'j' ? 1 : -1); return true }
  return false;
}
