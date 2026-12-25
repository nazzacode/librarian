/* Search over the library already in the page: titles, authors, subjects, summaries, highlights. No network, no DOM: the
   browser loads it as window.Search, tests/search.mjs loads the same file in node.
     const s = Search.make(LIB, { topics, label });  s.query('philosophy i started but never finished')
     → { hits: [{ d, score, why, quote? }], filters: ['started, not finished'], quotes: [{ d, x }], far, ask }
   far = what to put to the catalogue of books you do not have ('' = nothing); thin = few or none here fit, so ask further afield.
   Words are matched whole, by stem, by beginning, or with a letter or two wrong. Everyday phrases become filters. */
(root => {
const plain = s => String(s || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’'‘]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
const words = s => { const p = plain(s); return p ? p.split(' ') : [] };
/* light stemming: enough for plurals and the commonest endings */
const stem = w => w.length < 4 ? w : w.replace(/ies$/, 'y').replace(/(ss|us|is)$/, '$1_').replace(/s$/, '').replace(/_$/, '').replace(/(.{4,})(ing|ed)$/, '$1');
/* letters changed, missing, added or swapped; gives up past max */
function distance(a, b, max) {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let p2 = [], p1 = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const row = [i]; let low = i;
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(p1[j] + 1, row[j - 1] + 1, p1[j - 1] + (a[i - 1] !== b[j - 1]));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], p2[j - 2] + 1);
      low = Math.min(low, row[j]);
    }
    if (low > max) return max + 1;
    p2 = p1; p1 = row;
  }
  return p1[b.length];
}
const slack = w => w.length < 4 ? 0 : w.length < 7 ? 1 : 2;

/* words that carry nothing when looking for a book */
const STOP = new Set(('a an the of and or in on at to for from with about as by is are was were be been it its this that these those i im ive my me you your he she his her they their we us '
  + 'one ones some any anything something thing things stuff what which who whom where when why how do does did have has had can could would should will just very really but if than then so not no '
  + 'book books read reading find show give get want looking look like called titled written wrote author maybe think remember guy all every more there into out up over').split(' '));
/* everyday names for a subject → the tags it goes by */
const THEMES = { city: 'urbanism', cities: 'urbanism', town: 'urbanism', towns: 'urbanism', ww2: 'world-war-ii', wwii: 'world-war-ii', ww1: 'world-war-i', wwi: 'world-war-i', scifi: 'science-fiction', ai: 'artificial-intelligence', novel: 'fiction', novels: 'fiction', stories: 'fiction',
  poem: 'poetry', poems: 'poetry', verse: 'poetry', autobiography: 'memoir', autobiographies: 'memoir', memoirs: 'memoir', buildings: 'architecture', building: 'architecture', houses: 'housing', computers: 'computing', programming: 'computing', software: 'computing',
  money: 'finance', economy: 'economics', economic: 'economics', political: 'politics', philosopher: 'philosophy', philosophers: 'philosophy', philosophical: 'philosophy', psychological: 'psychology', religious: 'religion', god: 'religion', sea: 'sea', funny: 'satire', comic: 'satire', comedy: 'satire',
  ancients: 'ancient', antiquity: 'ancient', communist: 'communism', socialist: 'socialism', management: 'management', startup: 'startups', russian: 'russian', russia: 'russian', english: 'british', france: 'french', germany: 'german', greece: 'greek', scientific: 'science' };
const PHRASES = [[/\b(second world war|world war (two|2|ii))\b/g, 'ww2'], [/\b(first world war|great war|world war (one|1|i))\b/g, 'ww1'], [/\bsci fi\b/g, 'scifi'], [/\b(town|city|urban) planning\b/g, 'cities'], [/\bartificial intelligence\b/g, 'ai'], [/\bscience fiction\b/g, 'scifi'], [/\bself help\b/g, 'psychology']];
const ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(' '), TENS = ', ,twenty,thirty,forty,fifty,sixty,seventy,eighty,ninety'.split(',');
const two = n => n < 20 ? ONES[n] : TENS[Math.floor(n / 10)] + (n % 10 ? ' ' + ONES[n % 10] : '');

/* phrases that say which books, rather than what they are about → [pattern, name, test]. Taken out of the words that are looked up */
const started = d => d.p > .01 && d.p < .95, unread = d => d.p <= .01, done = d => d.p >= .95;
const ORDINAL = { first: 1, second: 2, fifteenth: 15, sixteenth: 16, seventeenth: 17, eighteenth: 18, nineteenth: 19, twentieth: 20, 'twenty first': 21 };
const FILTERS = [
  [/\b((that )?(i )?(have |had |ive )?(started|began|begun)( reading)?( it| them)?( and| but)?( (i )?(have |had )?(never|not|didnt|havent|hadnt)( yet)? (finish(ed)?|complete(d)?|end(ed)?)( it| them)?)?)\b/, 'started, not finished', started],
  [/\b((i )?(have |had )?(never|not|didnt|havent|hadnt|yet to) (finish(ed)?|complete(d)?)|unfinished|half (read|finished)|abandoned|gave up( on)?|(still|currently|am) reading|reading now|in progress|partway( through)?|halfway( through)?)\b/, 'started, not finished', started],
  [/\b(unread|unopened|((i )?(have |had )?(not|never|havent|hadnt|yet to) (yet )?(read|start(ed)?|open(ed)?)( yet)?))\b/, 'unread', unread],
  [/(?<!\b(should|can|could|do|will|might|to) )\b((i |ive |i have |already |have )+(read|finished|completed)|finished|completed)\b/, 'finished', done],
  [/\b((on |in )?(my |the )?shortlist(ed)?)\b/, 'on the shortlist', d => d.loc === 'shortlist'],
  [/\b(archived?|in the archive)\b/, 'archived', d => d.loc === 'archive'],
  [/\b((my )?(favou?rites?|faves?))\b/, 'favourites', d => d.tags.includes('fave') || d.tags.includes('5-star')],
  [/\b(five|5) stars?\b/, 'five stars', d => d.tags.includes('5-star')],
  [/\b((with|have|that have) (my )?(highlights|notes)|(that )?i (have )?highlighted)\b/, 'with highlights', d => d.nh > 0],
  [/\b(most highlighted)\b/, 'most highlighted', d => d.nh > 0, d => d.nh],
  [/\b(recent(ly)?( added| saved)?|newest|latest)\b/, 'newest first', () => true, d => Date.parse(d.saved) / 864e5 || 0],
  [/\b(articles?|blog ?posts?|posts?)\b/, 'articles', d => d.kind === 'article'], [/\b(papers?|pdfs?)\b/, 'papers', d => d.kind === 'paper'], [/\b(tweets?|threads?)\b/, 'tweets', d => d.kind === 'tweet'],
  [/\b(videos?)\b/, 'videos', d => d.kind === 'video'], [/\b(podcasts?)\b/, 'podcasts', d => d.kind === 'podcast'],
  [/\b(short|quick|brief)( (books?|reads?|novels?|ones?|things?))\b|\bsomething (short|quick|brief)\b|\b(short|quick)(?= (poetry|poems?|fiction|philosophy|history|essays?|memoirs?|biograph\w+|classics?)\b)/, 'short', d => d.w > 0 && d.w < 60000, d => -d.w], [/\b(long|big|fat)( (books?|reads?|novels?|ones?))\b|\bsomething (long|big)\b/, 'long', d => d.w > 180000],
];
const YEARS = [
  [/\b(first|second|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty first|\d{1,2}(?:st|nd|rd|th)) century( bc)?\b/, m => { const n = ORDINAL[m[1]] || parseInt(m[1], 10); return m[2] ? [-n * 100, -(n - 1) * 100 - 1] : [(n - 1) * 100, n * 100 - 1] }],
  [/\b(?:the )?(1[4-9]\d0|20[0-2]0)s\b/, m => [+m[1], +m[1] + (+m[1] % 100 ? 9 : 99)]], [/\b(?:the )?([2-9]0)s\b/, m => [1900 + +m[1], 1909 + +m[1]]],
  [/\b(?:before|older than|pre) (\d{3,4})\b/, m => [-9999, +m[1] - 1]], [/\b(?:after|since|newer than|post) (\d{3,4})\b/, m => [+m[1], 9999]],
];
const yearName = ([a, b]) => a === -9999 ? `before ${b + 1}` : b === 9999 ? `since ${a}` : a < 0 ? `${-a}–${-b} BC` : `${a}–${b}`;

/* 'highlights about death', 'my notes on cities': what is wanted is the passages */
const HIGHLIGHTS = /^(show |find )?(me )?(all )?(my )?(highlights?|quotes?|quotations?|passages?|notes?) (about|on|of|from|in|with|mentioning)\b/;

function parse(q) {
  let s = plain(q); const filters = []; let years = null, order = null;
  for (const [re, to] of PHRASES) s = s.replace(re, to);
  for (const [re, f] of YEARS) { const m = s.match(re); if (m) { years = f(m); s = s.replace(re, ' '); break } }
  for (const [re, name, test, by] of FILTERS) if (re.test(s)) { if (filters.some(f => f.name === name)) { s = s.replace(re, ' '); continue } s = s.replace(re, m => /novel/.test(m) ? ' novels ' : ' '); filters.push({ name, test }); if (by) order = by }
  if (filters.length && /\bbooks?\b/.test(plain(q)) && !filters.some(f => /^(articles|papers|tweets|videos|podcasts)$/.test(f.name))) filters.push({ name: 'books', test: d => d.kind === 'book' });
  if (years) filters.push({ name: yearName(years), test: d => d.y != null && d.y >= years[0] && d.y <= years[1] });
  return { rest: s.split(/\s+/).filter(Boolean), filters, order };
}
/* a request for the librarian rather than a search: a question, or an order */
const isAsk = q => /\?\s*$/.test(q) || /^(what|which|who|why|how|should|could|can|recommend|suggest|tell me|find me|give me|help me|i want|i need|im in the mood|in the mood)\b/.test(plain(q));

const FIELD = { t: 10, a: 8.5, g: 5, k: 3, s: 2 }, QUOTE = 3;
function make(lib, o = {}) {
  const topics = o.topics || (d => d.tags), label = o.label || (t => t.replace(/-/g, ' '));
  const docs = lib.docs, N = docs.length, post = new Map(), main = new Set(), names = new Set(), hls = [], hpost = new Map(), stems = new Map();
  const put = (w, i, f, x = 1) => { let p = post.get(w); if (!p) post.set(w, p = new Map()); const v = FIELD[f] * x; if (!(p.get(i)?.[0] >= v)) p.set(i, [v, f]); if ('tag'.includes(f)) main.add(w) };
  const titles = docs.map((d, i) => {
    const t = words(d.t), short = words(d.t.replace(/\s*[:(].*/, ''));
    t.forEach((w, k) => { put(w, i, 't', k < short.length ? 1 : .75); if (t[k + 1]) put(w + t[k + 1], i, 't', .8) });
    if (short.length > 2) put(short.map(w => w[0]).join(''), i, 't', .7);
    words(d.a).forEach(w => { names.add(w); put(w, i, 'a', w === plain(d.sn) ? 1.18 : 1) }); words(d.site).forEach(w => put(w, i, 'k'));
    [...new Set([...d.tags, ...topics(d)])].forEach(g => { put(g, i, 'g'); [...words(g), ...words(label(g))].forEach(w => put(w, i, 'g', words(g).length > 1 ? .7 : 1)) });
    words(d.sum).forEach(w => put(w, i, 's')); words(d.note).forEach(w => put(w, i, 's')); if (d.y > 0) put(String(d.y), i, 'k');
    (lib.hl[d.id] || []).forEach(h => { const n = hls.length, text = plain(h.x + ' ' + (h.n || '')); hls.push({ i, x: h.x, text }); for (const w of new Set(text.split(' '))) { let p = hpost.get(w); if (!p) hpost.set(w, p = []); p.push(n) } });
    return { t: t.join(' '), short: short.join(' '), a: plain(d.a) };
  });
  for (const w of new Set([...post.keys(), ...hpost.keys()])) { const s = stem(w); stems.has(s) || stems.set(s, []); stems.get(s).push(w) }
  const vocab = [...post.keys()], hvocab = [...hpost.keys()], memo = new Map();

  /* one word of the query → { in: doc → [weight, field, quality], hl: highlight → quality } */
  function look(w, lastWord, among) {   // among = there are other words to go by, so a word of three letters may be wrong too
    const key = w + (lastWord ? '…' : '') + (among ? '+' : ''); if (memo.has(key)) return memo.get(key);
    const near = new Map(), add = (v, x) => { if (!(near.get(v) >= x)) near.set(v, x) };
    if (post.has(w) || hpost.has(w)) add(w, 1);
    (stems.get(stem(w)) || []).forEach(v => add(v, .92));
    if (THEMES[w] && post.has(THEMES[w])) add(THEMES[w], .95);
    if (w.length > 1) { const x = lastWord ? .85 : .6; if (lastWord || w.length > 2) { for (const v of vocab) if (v.startsWith(w) && v !== w) add(v, x * (.6 + .4 * w.length / v.length)); if (w.length > 3) for (const v of hvocab) if (v.startsWith(w) && v !== w) add(v, x * (.5 + .4 * w.length / v.length)) } }
    const three = among && w.length === 3 && !near.size, max = three ? 1 : slack(w), known = [...near].some(([v, x]) => x > .9 && main.has(v));
    /* a word that is spelled right is left alone, except that names have many spellings (Dostoevsky, Dostoyevsky) */
    if (max) for (const v of known ? (w.length > 6 ? names : []) : vocab) if (main.has(v) && v.length > 3 && v !== w && (!three || v[0] === w[0])) { const lim = known ? 1 : max, k = distance(w, v, lim); if (k <= lim) add(v, (k === 1 ? (known ? .95 : .8) : .55) * (v[0] === w[0] ? 1 : .75)); else if (!known && lastWord && w.length > 4 && v.length > w.length) { if (distance(w, v.slice(0, w.length), 1) <= 1) add(v, .5) } }
    if (max && !near.size) for (const v of hvocab) { const k = distance(w, v, 1); if (k <= 1) add(v, .6) }
    const inDocs = new Map(), tagged = new Map(), inHl = new Map();
    for (const [v, x] of near) { for (const [i, [fw, f]] of post.get(v) || []) { if (f === 'g') tagged.set(i, Math.max(fw * x, tagged.get(i) || 0)); if (!(inDocs.get(i)?.[0] >= fw * x)) inDocs.set(i, [fw * x, f, x]) } for (const n of hpost.get(v) || []) if (!(inHl.get(n) >= x)) inHl.set(n, x) }
    const df = new Set([...inDocs.keys(), ...[...inHl.keys()].map(n => hls[n].i)]).size, r = { w, near, in: inDocs, tagged, hl: inHl, idf: df ? Math.log(1 + N / df) : Math.log(1 + N) };
    if (memo.size > 400) memo.clear(); memo.set(key, r); return r;
  }

  /* the matched words stand near each other, not a paragraph apart */
  function together(text, ts) {
    const at = []; text.split(' ').forEach((w, i) => ts.forEach((t, k) => { if (t.near.has(w)) at.push([i, k]) }));
    const room = ts.length * 4 + 3, seen = new Map(); let lo = 0;
    for (const [i, k] of at) { seen.set(k, (seen.get(k) || 0) + 1); while (i - at[lo][0] > room) { const o = at[lo++][1]; seen.set(o, seen.get(o) - 1); if (!seen.get(o)) seen.delete(o) } if (seen.size === ts.length) return true }
    return false;
  }

  function rank(rest, keep, typing) {
    const about = rest.some(w => w === 'on' || w === 'about');   // 'books on cities': the subject counts, not the title
    let toks = rest.filter(w => !STOP.has(w)); if (!toks.length) toks = rest; if (!toks.length) return [];
    /* '1984' is also 'nineteen eighty four' */
    const alt = toks.length === 1 && /^1\d{3}$/.test(toks[0]) ? `${two(+toks[0].slice(0, 2))} ${two(+toks[0].slice(2))}` : '', said = rest.join(' '), core = toks.join(' ');
    const terms = toks.map((w, k) => look(w, typing && k === toks.length - 1, toks.length > 1)), joined = toks.slice(1).map((w, k) => look(toks[k] + w, false));
    const total = terms.reduce((s, t) => s + t.idf, 0), S = new Map(), at = i => { let s = S.get(i); if (!s) S.set(i, s = { got: new Float64Array(terms.length), has: new Float64Array(terms.length), named: new Uint8Array(terms.length), f: {} }); return s };
    const give = (i, k, v, x, f) => { const s = at(i); s.got[k] = Math.max(v, s.got[k]) + .15 * Math.min(v, s.got[k]); if (x > s.has[k]) s.has[k] = x; s.f[f] = (s.f[f] || 0) + v; if ((f === 't' || f === 'a') && x > .4) s.named[k] = 1 };
    terms.forEach((t, k) => { for (const [i, [v, f, x]] of t.in) give(i, k, v * t.idf, x, f); if (about) for (const [i, v] of t.tagged) give(i, k, v * 2.4 * t.idf, .95, 'g') });
    joined.forEach((t, k) => { for (const [i, [v, f, x]] of t.in) if (x > .9 && (f === 't' || f === 'g' || f === 'a')) { give(i, k, v * terms[k].idf * .9, x, f); give(i, k + 1, v * terms[k + 1].idf * .9, x, f) } });
    /* highlights: the words must sit together in one of them */
    const H = new Map(); terms.forEach((t, k) => { for (const [n, x] of t.hl) { let h = H.get(n); if (!h) H.set(n, h = { v: 0, ks: [] }); h.v += x * t.idf; h.ks.push([k, x]) } });
    const bestH = new Map(); for (const [n, h] of H) { const { i, text } = hls[n], exact = toks.length > 1 && (text.includes(said) || text.includes(core)); h.v = h.v / total * (exact ? 2.4 : h.ks.length > 1 && !together(text, h.ks.map(x => terms[x[0]])) ? .3 : 1); h.exact = exact; h.n = n; const b = bestH.get(i); if (!b || h.v > b.v) bestH.set(i, h) }
    for (const [i, h] of bestH) if (h.v > .5) for (const [k, x] of h.ks) give(i, k, QUOTE * (h.exact ? 3 : 1) * x * terms[k].idf, x * .9, 'q');
    const out = [];
    for (const [i, s] of S) {
      const d = docs[i]; if (!keep(d)) continue;
      const cover = terms.reduce((c, t, k) => c + t.idf * Math.min(1, s.has[k] + .1), 0) / total, all = s.has.every(x => x > 0);
      if (!all && cover < .55) continue;
      const T = titles[i]; let v = s.got.reduce((a, b) => a + b, 0) / total * cover * cover;
      if (T.short === said || T.t === said || T.short === core || (alt && T.short === alt) || T.short.replace(/^(the|a|an) /, '') === core) v += 9; else if (T.t.startsWith(said)) v += 4; else if (toks.length > 1 && T.t.includes(said)) v += 4;
      if (T.a && T.a === said) v += 3;
      const h = bestH.get(i), why = Object.entries(s.f).sort((a, b) => b[1] - a[1])[0][0];
      v += (d.kind === 'book' ? 1 : 0) + (d.loc === 'archive' ? -.2 : 0) + (d.loc === 'shortlist' ? .1 : 0) + (d.nh ? .1 : 0) + (d.last || '') .slice(0, 4) / 1e5;
      out.push({ d, score: v, cover, why, all, strong: s.f.t > 0 && s.named.every(Boolean), ...(h && (why === 'q' || h.exact) ? { quote: hls[h.n].x } : {}) });
    }
    if (alt) docs.forEach((d, i) => { if (titles[i].short === alt && keep(d) && !out.some(x => x.d === d)) out.push({ d, score: 20, cover: 1, why: 't', all: true, strong: true }) });
    out.sort((a, b) => b.score - a.score || a.d.t.localeCompare(b.d.t));
    /* whatever trails far behind the best is noise */
    const top = out[0]?.score || 0, full = out.some(x => x.all);
    return out.filter(x => x.score > Math.max(1, top * .16) && (!full || x.all || x.score > top * .45));
  }

  /* the highlights themselves: every word in one of them, near each other. Without any, those of the book or author that is named */
  function quotesOn(rest, asked, typing) {
    const toks = rest.filter(w => !STOP.has(w)); if (!toks.length || (!asked && toks.join('').length < 4)) return [];
    const terms = toks.map((w, k) => look(w, typing && k === toks.length - 1)), n = new Map();
    terms.forEach(t => t.hl.forEach((x, h) => { const o = n.get(h) || [0, 0]; if (x > .5) n.set(h, [o[0] + 1, o[1] + x]) }));
    const out = [...n].filter(([h, [k]]) => k === terms.length && (k === 1 || together(hls[h].text, terms))).sort((a, b) => b[1][1] - a[1][1] || a[0] - b[0]).map(([h]) => ({ d: docs[hls[h].i], x: hls[h].x }));
    if (out.length || !asked) return out;
    return rank(rest, d => d.nh > 0, typing).filter(h => h.strong).slice(0, 3).flatMap(h => (lib.hl[h.d.id] || []).map(x => ({ d: h.d, x: x.x })));
  }

  function query(q, { typing = false, limit = 400 } = {}) {
    const raw = words(q); if (!raw.length) return { hits: [], filters: [], quotes: [], far: '', ask: false };
    const about = plain(q).match(HIGHLIGHTS);
    if (about) { const quotes = quotesOn(words(plain(q).replace(HIGHLIGHTS, ' ')), true, typing); if (quotes.length) return { hits: [...new Set(quotes.map(h => h.d))].map(d => ({ d, score: 1, why: 'q', quote: quotes.find(h => h.d === d).x })), filters: [], quotes, subject: '', far: '', highlights: true, ask: false } }
    const p = parse(q), subject = p.rest.filter(w => !STOP.has(w));
    let hits;
    if (!p.filters.length) hits = rank(p.rest, () => true, typing);
    else {
      const keep = d => p.filters.every(f => f.test(d));
      hits = subject.length ? rank(p.rest, keep, typing) : docs.filter(keep).map(d => ({ d, score: Date.parse(d.last || d.saved) / 864e5 || 0, why: 'f' })).sort((a, b) => b.score - a.score);
      if (p.order) hits = hits.map(h => [p.order(h.d), h]).sort((a, b) => b[0] - a[0]).map(x => x[1]);
      /* the same words may simply be a title: The Federalist Papers, The Lost World */
      const literal = rank(raw, () => true, typing).filter(h => h.strong && h.cover > .9 && (!hits.length || raw.length < 5));
      hits = [...literal, ...hits.filter(h => !literal.some(l => l.d === h.d))];
    }
    /* a filter is a guess: the same words may be the title of a book you do not have (The Pickwick Papers). Only when they are nothing
       but filters, and something fits, is there nothing to look for elsewhere */
    const ask = isAsk(q) && !p.filters.length, thin = hits.length < 3;
    return { hits: hits.slice(0, limit), filters: p.filters.map(f => f.name), subject: subject.join(' '), quotes: p.filters.length || ask ? [] : quotesOn(p.rest, false, typing), far: ask || (p.filters.length && !subject.length && !thin) ? '' : q.trim(), thin, ask };
  }
  return { query };
}
const api = { make, parse, plain, distance, isAsk };
if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Search = api;
})(globalThis);
