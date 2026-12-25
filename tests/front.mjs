/* The front end's own logic, in node: changes laid over the library, addresses, contrast.   node tests/front.mjs */
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
const load = createRequire(import.meta.url), Edits = load('../app/edits.js'), Address = load('../app/address.js');
const entry = (op, value, id = 'x') => ({ id, title: 'Emma', op, value });

test('changes are laid over the library, and put back they are gone', () => {
  const byId = { x: { id: 'x', t: 'Emma', a: 'Jane Austen', sn: 'austen', p: 0, tags: ['novel'], loc: 'later', y: 1815, topics: ['old'] } };
  let list = [entry('progress', 1), entry('tags', ['4-star', 'novel']), entry('title', 'Emma, a Novel'), entry('author', 'J. Smith'), entry('location', 'archive')];
  Edits.replay(byId, [...list, entry('tags', ['x'], 'not here')]);
  const { p, tags, t, sn, loc, topics } = byId.x;
  assert.deepEqual({ p, tags, t, sn, loc, topics }, { p: 1, tags: ['4-star', 'novel'], t: 'Emma, a Novel', sn: 'smith', loc: 'archive', topics: undefined });
  list = Edits.merge(list, [entry('location', 'shortlist')]); assert.deepEqual(list.filter(e => e.op === 'location').map(e => e.value), ['shortlist']);
  assert.equal(Edits.merge(list, [entry('location', 'later')]).some(e => e.op === 'location'), false);
  assert.equal(Edits.merge(list, [entry('location', 'later')], true).some(e => e.op === 'location'), true);   // live: the earlier one may have gone out already
});
test('changes are said in words', () => {
  const say = (op, value, tags = ['novel']) => Edits.words({ id: 'nobody', op, value }, tags);
  assert.equal(say('progress', 1), 'marked as read'); assert.equal(say('location', 'shortlist'), 'on the shortlist');
  assert.equal(say('tags', ['4-star', 'novel', 'wit']), 'rated 4 of 5; tagged wit'); assert.equal(say('tags', []), 'no longer tagged novel');
  assert.equal(say('title', 'Emma'), 'title is now “Emma”');
});
test('every shelf, view, filter, search and open book has an address that leads back to it', () => {
  const s = { ...Address.PLAIN, peek: null, fresh: null };
  for (const at of [{}, { sec: 'shelf:Biography & memoir', view: 'grid', stat: 'unread' }, { q: 'war & peace?', view: 'table' }, { sec: 'tag:a/b', kind: 'book', group: 'era' }, { sec: 'find' }, { sec: 'review' }, { sec: 'new' }, { sec: 'author:Jane Austen', peek: 'id 1' }, { tagf: 'war', view: 'stack' }, { sort: 'title', dir: -1 }])
    assert.deepEqual(Address.read(Address.write({ ...s, ...at })), { ...s, ...at }, JSON.stringify(at));
  const f = Address.read(Address.write({ ...s, fresh: { title: 'War / Peace', author: 'Leo Tolstoy' } })).fresh; assert.deepEqual([f.title, f.author], ['War / Peace', 'Leo Tolstoy']);
  assert.equal(Address.write({ ...s, sort: 'pub', dir: 1 }), ''); assert.equal(Address.read('#%E0%A4%A'), null);
});
test('text is at least 4.5 to 1 against the page, in every tone', () => {
  const css = readFileSync(new URL('../app/app.css', import.meta.url), 'utf8');
  const rgb = v => v[0] === '#' ? (v.length === 4 ? [...v.slice(1)].map(c => c + c) : v.slice(1).match(/../g)).map(h => parseInt(h, 16)) : v.match(/[\d.]+/g).map(Number);
  const lum = c => c.slice(0, 3).map(x => (x /= 255) <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4).reduce((s, x, i) => s + x * [.2126, .7152, .0722][i], 0);
  const ratio = (f, b) => { const a = f[3] ?? 1, on = f.slice(0, 3).map((x, i) => x * a + b[i] * (1 - a)), [x, y] = [lum(on), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05) };
  let seen = 0;
  for (const [, body] of css.matchAll(/:root[^{]*\{([^}]*--fg3[^}]*)\}/g)) {
    const v = n => rgb(body.match(new RegExp(`--${n}:([^;}]+)`))[1].trim()), bg = v('bg');
    for (const n of ['fg', 'fg2', 'fg3']) { seen++; assert.ok(ratio(v(n), bg) >= 4.5, `--${n} on ${bg}: ${ratio(v(n), bg).toFixed(2)}`) }
  }
  assert.ok(seen >= 12);
});
