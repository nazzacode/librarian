/* Changes that are not in Readwise (yet): laid over the library before it is drawn, and said in words. No DOM; tests/front.mjs
   loads the same file in node. An entry is { id, title, op, value, at } (server: app/changes.py). */
(root => {
const AT = { progress: 'p', tags: 'tags', location: 'loc', title: 't', author: 'a', year: 'y' };
const surname = a => (String(a || '').split(/,| and /)[0].trim().split(' ').pop() || '').toLowerCase();
const key = e => `${e.id}|${e.op}` + (/^highlight/.test(e.op) ? '|' + String(e.value).replace(/^undo: /, '') : '');
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
/* entries → the books, changed in place. What the library said before is kept under `was`, so that it can be put back */
const was = new Map();
function lay(d, k, v) {
  const w = was.get(d.id) || was.set(d.id, {}).get(d.id); if (!(k in w)) w[k] = d[k];
  d[k] = v; if (k === 'tags') delete d.topics; if (k === 'a') d.sn = surname(v);
}
const replay = (byId, entries) => entries.forEach(e => { const k = AT[e.op], d = byId[e.id]; if (d && k) lay(d, k, e.value) });
/* a later change to the same thing takes the place of the earlier one; one put back to what the library says is no change */
function merge(list, more, live) {
  const kept = new Map(list.map(e => [key(e), e]));
  for (const e of more) {
    kept.delete(key(e)); const w = was.get(e.id), k = AT[e.op];
    if (/^undo: /.test(String(e.value)) || (!live && w && k in w && same(w[k], e.value))) continue;
    kept.set(key(e), e);
  }
  return [...kept.values()];
}
const STAR = /^([1-5])-star$/, PLACE = { shortlist: 'on the shortlist', archive: 'archived', later: 'moved to Later', new: 'moved to the inbox', feed: 'moved to the feed' };
/* { op, value } in words; before = the tags the library has */
function words(e, before = (was.get(e.id) || {}).tags || []) {
  const v = e.value;
  if (e.op === 'progress') return v >= .95 ? 'marked as read' : v <= .01 ? 'marked as unread' : `${Math.round(v * 100)}% read`;
  if (e.op === 'location') return PLACE[v] || `moved to ${v}`;
  if (e.op === 'tags') {
    const star = v.find(t => STAR.test(t)), had = before.find(t => STAR.test(t)), plus = v.filter(t => !before.includes(t) && !STAR.test(t)), less = before.filter(t => !v.includes(t) && !STAR.test(t));
    return [star && star !== had && `rated ${star[0]} of 5`, !star && had && 'rating cleared', plus.length && `tagged ${plus.join(', ')}`, less.length && `no longer tagged ${less.join(', ')}`].filter(Boolean).join('; ') || 'tags changed';
  }
  if (/^highlight/.test(e.op)) return { keep: 'highlight kept', mem: 'highlight to memorise', hide: 'highlight hidden' }[e.op.split(' ')[1]] || 'highlight changed';
  return `${e.op} is now ${v == null || v === '' ? 'empty' : `“${v}”`}`;
}
const api = { AT, key, lay, replay, merge, words, was, surname };
if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Edits = api;
})(globalThis);
