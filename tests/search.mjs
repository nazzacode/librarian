/* The search, scored: a set of queries typed the way a person types them, each with the book that should come up.
     node tests/search.mjs                                    the demo library (demo/library.js), tests/search_queries.json; fails below 95%
     node tests/search.mjs <library.js> <queries.json> [-v]    your own
   Every query is put to the old search too (one unbroken piece of text, sorted by year) for the score before. */
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const at = p => fileURLToPath(new URL(p, import.meta.url)), Search = createRequire(import.meta.url)('../app/search.js');
const args = process.argv.slice(2).filter(a => a !== '-v'), loud = process.argv.includes('-v');
const lib = JSON.parse(readFileSync(args[0] || at('../demo/library.js'), 'utf8').slice('window.LIB = '.length).replace(/;\s*$/, ''));
const queries = JSON.parse(readFileSync(args[1] || at('search_queries.json'), 'utf8'));
const engine = Search.make(lib), last = y => y == null ? Infinity : y;
const before = q => lib.docs.filter(d => (d.t + ' ' + d.a + ' ' + d.tags.join(' ')).toLowerCase().includes(q.toLowerCase())).sort((a, b) => last(a.y) - last(b.y));
const STATUS = { reading: d => d.p > .01 && d.p < .95, unread: d => d.p <= .01, finished: d => d.p >= .95 };
/* catalogue = the whole of what was typed has to go on to the catalogue of books you do not have; quotes = the highlights shown carry the word */
const beyond = (c, r) => (!c.catalogue || r.far === c.q) && (!c.quotes || (r.quotes.length > 0 && r.quotes.slice(0, c.top).every(h => h.x.toLowerCase().includes(c.quotes))));
/* found = every wanted title is among the first `top`; with a status, nothing of another status may be there */
const ok = (c, docs) => { const first = docs.slice(0, c.top); return c.none ? !docs.length : (c.want || []).every(w => first.some(d => d.t.includes(w))) && (!c.status || first.every(STATUS[c.status])) && (!c.tag || first.every(d => d.tags.includes(c.tag))) };
let was = 0, now = 0; const times = [];
for (const c of queries) {
  const t0 = performance.now(), r = engine.query(c.q), docs = r.hits.map(h => h.d); times.push(performance.now() - t0);
  const a = ok(c, before(c.q)) && !c.catalogue && !c.quotes, b = ok(c, docs) && beyond(c, r); was += a; now += b;
  if (loud || !b) console.log(`${a ? 'found ' : 'missed'} → ${b ? 'found ' : 'MISSED'}  ${c.q}${b && !loud ? '' : '\n      ' + docs.slice(0, Math.min(c.top, 5)).map(d => d.t.slice(0, 34)).join(' | ')}`);
}
times.sort((a, b) => a - b);
console.log(`${queries.length} queries · before ${was} · now ${now} · median ${times[times.length >> 1].toFixed(1)} ms, slowest ${times.at(-1).toFixed(1)} ms`);
if (now / queries.length < .95) process.exit(1);
