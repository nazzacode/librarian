/* Several books at once, in the grid or the table: tick them, or click with Ctrl or Shift held (a long press on a phone), and
   what can be done to them takes the place of the controls above.
   Every change goes the way a change to one book goes (change() in app.js): on screen at once, then the outbox. */
const Pick = { ids: new Set(), last: null };
const tickbox = (on, fn, name) => { const c = el('button', { className: 'tickbox', role: 'checkbox', 'aria-checked': String(on), 'aria-label': name, title: name }); c.onclick = e => { e.stopPropagation(); fn(e) }; return c };
/* a click that ticks instead of opening: with Ctrl or Shift, or on a phone once something is ticked */
function pickClick(d, e) {
  if (!['grid', 'table'].includes(S.view) || !(e.ctrlKey || e.metaKey || e.shiftKey || (Pick.ids.size && matchMedia('(pointer:coarse)').matches))) return false;
  getSelection()?.removeAllRanges(); pickOne(d, e); return true;
}
/* a tick; with shift held, every line from the last one ticked to this one */
function pickOne(d, e) {
  const list = current().map(x => x.id), on = !Pick.ids.has(d.id), a = list.indexOf(Pick.last), b = list.indexOf(d.id);
  const ids = e.shiftKey && a >= 0 ? list.slice(Math.min(a, b), Math.max(a, b) + 1) : [d.id];
  ids.forEach(id => on ? Pick.ids.add(id) : Pick.ids.delete(id)); Pick.last = d.id; pickPaint();
}
const pickAll = () => { const list = current(), all = list.every(d => Pick.ids.has(d.id)); Pick.ids = new Set(all ? [] : list.map(d => d.id)); pickPaint() };
const pickNone = () => { Pick.ids.clear(); Pick.last = null; pickPaint() };
/* a book that is no longer in the list is no longer ticked: nothing is done to what cannot be seen */
const picked = () => { if (Pick.ids.size) { const here = new Set(current().map(d => d.id)); for (const id of Pick.ids) here.has(id) || Pick.ids.delete(id) } return [...Pick.ids].map(id => byId[id]) };
function pickPaint() {
  const list = current(), n = picked().length;
  document.querySelectorAll('#content tr[data-id]').forEach(tr => { const on = Pick.ids.has(tr.dataset.id); tr.classList.toggle('picked', on); $('.tickbox', tr).setAttribute('aria-checked', String(on)) });
  document.querySelectorAll('#content .grid .book').forEach(b => { const on = Pick.ids.has(b.dataset.id); b.classList.toggle('picked', on); let t = $('.tickbox', b); if (!t && on) b.append(t = tickbox(true, e => pickOne(byId[b.dataset.id], e), `Tick ${byId[b.dataset.id].t}`)); t?.setAttribute('aria-checked', String(on)) });
  $('#content .grid')?.classList.toggle('picking', !!n);
  const all = $('#content thead .tickbox'); if (all) all.setAttribute('aria-checked', n && n === list.length ? 'true' : n ? 'mixed' : 'false');
  $('#content table')?.classList.toggle('picking', !!n); head(list, isHome());
}
function pickBar() {
  const ds = picked(); if (!['grid', 'table'].includes(S.view) || !ds.length) return null;
  const told = done => `${ds.length} ${ds.length === 1 ? 'book' : 'books'} ${done}`;
  const act = (name, make, done) => { const some = ds.map(d => [d, make(d)]).filter(x => x[1]); if (!some.length) return null; const b = el('button', { className: 'quiet' }, name); b.onclick = () => { const undo = change(some); Pick.ids.clear(); pickPaint(); say(told(done), undo) }; return b };
  const tag = el('input', { placeholder: 'Add tag', 'aria-label': 'Add a tag to these', list: 'tags' });
  tag.onfocus = allTags;
  tag.onkeydown = e => { const v = tag.value.trim().toLowerCase().replace(/\s+/g, '-'); if (e.key !== 'Enter' || !v) return; const undo = change(ds.filter(d => !d.tags.includes(v)).map(d => [d, { tags: [...d.tags, v] }])); Pick.ids.clear(); pickPaint(); say(told(`tagged ${v}`), undo) };
  const none = el('button', { className: 'quiet' }, 'Clear'); none.onclick = pickNone;
  return el('div', { className: 'ctl picks' }, el('span', {}, `${ds.length} ticked`),
    act('Mark as read', d => d.p < .95 && { p: 1 }, 'marked as read') || act('Mark as unread', d => d.p >= .95 && { p: 0 }, 'marked as unread'), act('Shortlist', d => d.loc !== 'shortlist' && { loc: 'shortlist' }, 'on the shortlist'),
    act('Archive', d => d.loc !== 'archive' && { loc: 'archive' }, 'archived'), act('Favourite', d => !d.tags.includes('fave') && { tags: [...d.tags, 'fave'] }, 'favourited'), quietBtn('List', e => pickList(ds.map(docPiece), e.currentTarget)), tag, none);
}
