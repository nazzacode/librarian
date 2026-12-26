/* The app in a real browser, driven by keys and clicks: a server of its own on the sample library, headless Chrome, no packages.
     node tests/browser.mjs [name of a test]     CHROME=<path> for another browser; without one it says so and passes
   Nobody outside is asked anything: the server's way out leads to a port where nothing answers, or one that never does. */
import { spawn, spawnSync } from 'node:child_process';
import { createServer } from 'node:net';
import { createServer as web } from 'node:http';
import { mkdirSync, mkdtempSync, rmSync, utimesSync, writeFileSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const ROOT = fileURLToPath(new URL('..', import.meta.url)), sleep = ms => new Promise(r => setTimeout(r, ms));
const CHROME = [process.env.CHROME, 'google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'].find(c => c && spawnSync(c, ['--version']).status === 0);
if (!CHROME) { console.log('no Chrome here: browser tests skipped'); process.exit(0) }
const TMP = mkdtempSync(join(tmpdir(), 'librarian-browser-')), kids = [];
const until = async (f, what, ms = 6000) => { const t = Date.now(); for (;;) { let v; try { v = await f() } catch {} if (v) return v; if (Date.now() - t > ms) throw new Error('waited in vain for ' + what); await sleep(40) } };
const port = () => new Promise(ok => { const s = createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => ok(p)) }) });

/* a server; o.proxy = where its requests to the outside end up */
async function serve(dir, o = {}) {
  const p = o.port || await port(), env = { ...process.env, LIBRARY_DEMO_DATA: join(TMP, dir), LIBRARIAN_CLAUDE: o.claude || join(TMP, 'claude'), LIBRARIAN_OPENLIBRARY: `http://127.0.0.1:${shop.address().port}`, no_proxy: '127.0.0.1,localhost', https_proxy: o.proxy || 'http://127.0.0.1:9', http_proxy: o.proxy || 'http://127.0.0.1:9' };
  for (const k of ['LIBRARIAN_LIVE', 'LIBRARIAN_UPLOAD', 'LIBRARIAN_PROVIDER', 'LIBRARIAN_FETCH_CMD', 'NO_PROXY', 'HTTPS_PROXY', 'HTTP_PROXY']) delete env[k];
  const kid = spawn('python3', ['app/server.py', '--demo', ...(o.flags || []), String(p)], { cwd: ROOT, env, stdio: 'ignore' }); kids.push(kid);
  const url = `http://127.0.0.1:${p}/`; await until(async () => (await fetch(url + 'api/health')).ok, 'the server', 15000);
  return { url, port: p, stop: () => new Promise(r => { kid.on('exit', r); kid.kill() }), post: (path, body) => fetch(url + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(r => r.json()), get: path => fetch(url + path).then(r => r.json()) };
}
const cli = signed => { const f = join(TMP, signed ? 'claude' : 'claude-off'); writeFileSync(f, `#!/bin/sh\necho '{"loggedIn": ${signed}}'\n`, { mode: 0o755 }); return f };

/* the browser: one socket, one session a page */
let ws, last = 0; const calls = new Map(), pages = new Map();
async function browser() {
  kids.push(spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${join(TMP, 'chrome')}`, '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-gpu', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1', 'about:blank'], { stdio: 'ignore' }));
  const [p, path] = await until(() => readFileSync(join(TMP, 'chrome/DevToolsActivePort'), 'utf8').trim().split('\n'), 'Chrome', 20000);
  ws = new WebSocket(`ws://127.0.0.1:${p}${path}`); await new Promise(r => { ws.onopen = r });
  ws.onmessage = m => { const d = JSON.parse(m.data), c = calls.get(d.id); if (c) { calls.delete(d.id); d.error ? c[1](new Error(d.error.message)) : c[0](d.result) } else pages.get(d.sessionId)?.(d) };
}
const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => { calls.set(++last, [ok, no]); ws.send(JSON.stringify({ id: last, method, params, sessionId })) });
const KEYS = { Enter: 13, Escape: 27, Tab: 9, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, ' ': 32, Backspace: 8 };
async function open(url, { w = 1280, h = 860, phone = false } = {}) {
  const { browserContextId } = await cdp('Target.createBrowserContext'), { targetId } = await cdp('Target.createTarget', { url: 'about:blank', browserContextId }), { sessionId: s } = await cdp('Target.attachToTarget', { targetId, flatten: true });
  const errors = [], asked = [], go = (m, p) => cdp(m, p, s);
  pages.set(s, d => { if (d.method === 'Runtime.exceptionThrown') errors.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text); if (d.method === 'Network.requestWillBeSent') asked.push(d.params.request.url) });
  await Promise.all([go('Page.enable'), go('Runtime.enable'), go('Network.enable'), go('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: phone }), go('Emulation.setFocusEmulationEnabled', { enabled: true }), go('Emulation.setTouchEmulationEnabled', { enabled: phone }), go('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] })]);
  const js = async code => { const r = await go('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value };
  const ready = () => until(() => js("document.readyState === 'complete' && typeof S !== 'undefined' && !!S.server && !!document.querySelector('#content').firstChild"), 'the page', 15000);
  const P = {
    errors, asked, js, ready, text: q => js(`[...document.querySelectorAll(${JSON.stringify(q)})].map(x => x.innerText).join('\\n')`), has: (q, t, ms) => until(async () => (await P.text(q)).includes(t), `“${t}” in ${q}`, ms),
    to: async u => { await go('Page.navigate', { url: 'about:blank' }); await go('Page.navigate', { url: u }); await sleep(60); await ready() }, reload: async () => { await go('Page.reload'); await sleep(150); await ready() }, back: async () => { await js('history.back()'); await sleep(200) },
    key: async (key, mod = 0) => { const code = KEYS[key] || key.toUpperCase().charCodeAt(0), text = mod & 2 ? undefined : key === 'Enter' ? '\r' : key.length === 1 ? key : undefined; await go('Input.dispatchKeyEvent', { type: 'keyDown', key, windowsVirtualKeyCode: code, text, modifiers: mod }); await go('Input.dispatchKeyEvent', { type: 'keyUp', key, windowsVirtualKeyCode: code, modifiers: mod }); await sleep(25) },
    type: async t => { for (const c of t) await P.key(c) },
    click: async (q, mod = 0, t) => { const r = await until(() => js(`(() => { const x = [...document.querySelectorAll(${JSON.stringify(q)})].find(x => ${t ? `x.innerText.trim() === ${JSON.stringify(t)}` : 'true'}); if (!x) return null; x.scrollIntoViewIfNeeded(); const r = x.getBoundingClientRect(); return r.width && [r.x + r.width / 2, r.y + r.height / 2] })()`), `${q} ${t || ''}`); for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await go('Input.dispatchMouseEvent', { type, x: r[0], y: r[1], button: 'left', clickCount: 1, modifiers: mod }); await sleep(120) },
    find: async t => { await P.key('k', 2); await P.js("document.querySelector('#say').value = ''"); await P.type(t); await sleep(250) },
    close: () => cdp('Target.disposeBrowserContext', { browserContextId }),
  };
  await P.to(url); return P;
}
const isOpen = p => p.js("!document.querySelector('#peek').hidden && document.querySelector('#peek h2').innerText");
const doc = (p, t, k) => p.js(`JSON.stringify(LIB.docs.find(d => d.t === ${JSON.stringify(t)})?.${k} ?? null)`).then(JSON.parse);
const id = (p, t) => p.js(`LIB.docs.find(d => d.t === ${JSON.stringify(t)}).id`);

/* ---------- what a tester found, one by one ---------- */
const tests = {
  async '1 changes last: a reload, another browser, a restart of the server; and undo'() {
    let sv = await serve('one'), p = await open(sv.url); const before = [await doc(p, 'Emma', 'p'), await doc(p, 'Emma', 'loc')]; await p.to(sv.url + '#?book=' + await id(p, 'Emma'));
    await p.click('#peek .do button', 0, 'Mark as read'); await p.has('#toast', 'Saved here, not sent to Readwise');
    await p.click('#peek .stars button:nth-child(4)'); await p.click('#peek .do button', 0, 'Archive'); await p.click('#peek .chips input'); await p.type('wit'); await p.key('Enter');
    await p.js("(() => { const h = document.querySelector('#peek h2'); h.focus(); h.textContent = 'Emma, again'; h.blur() })()");
    const look = async q => [await doc(q, 'Emma, again', 'p'), await doc(q, 'Emma, again', 'loc'), (await doc(q, 'Emma, again', 'tags') || []).filter(t => /star|wit/.test(t))], want = [1, 'archive', ['4-star', 'wit']];
    await until(async () => (await sv.get('api/changes')).length === 4, 'four changes on disk');
    await p.reload(); assert.deepEqual(await look(p), want);
    await sv.stop(); sv = await serve('one', { port: sv.port }); const other = await open(sv.url); assert.deepEqual(await look(other), want); await other.close();
    await p.reload(); await p.key('Escape'); await until(async () => !await isOpen(p), 'the book to close'); await p.click('#outboxBtn'); const list = await p.text('#menu');
    for (const words of ['Saved here, not sent to Readwise', 'marked as read', 'archived', 'rated 4 of 5; tagged wit', 'title is now “Emma, again”']) assert.ok(list.includes(words), `${words} in: ${list}`);
    assert.ok(!/→|progress/.test(list)); while (await p.js("!!document.querySelector('#menu .chg .back') && !document.querySelector('#menu').hidden")) await p.click('#menu .chg .back');
    await until(async () => !(await sv.get('api/changes')).length, 'nothing left to send'); await p.reload(); assert.deepEqual([await doc(p, 'Emma', 'p'), await doc(p, 'Emma', 'loc')], before); return p;
  },
  async '1b a change made while the server is away gets there later'() {
    let sv = await serve('away'), p = await open(sv.url); await p.to(sv.url + '#?book=' + await id(p, 'Emma')); await sv.stop();
    await p.click('#peek .do button', 0, 'Archive'); await sleep(200); sv = await serve('away', { port: sv.port }); await p.reload();
    assert.equal(await doc(p, 'Emma', 'loc'), 'archive'); await until(async () => (await sv.get('api/changes')).length === 1, 'the change on the server'); p.errors.length = 0; return p;
  },
  async '2 Back closes a book and stays; links open the same thing'() {
    const p = await open(site.url, { w: 390, h: 844, phone: true }), at = await id(p, 'Emma'), n = await p.js('history.length');
    await p.js(`openPeek('${at}')`); assert.equal(await isOpen(p), 'Emma'); assert.match(await p.js('location.hash'), /book=/); await p.back(); assert.equal(await isOpen(p), false); assert.match(await p.js('location.href'), /127/);
    await p.js("go({ sec: 'shelf:History', view: 'grid', stat: 'unread' })"); const shelf = await p.js('location.href'), books = await p.js('current().map(d => d.id).join()'); await p.reload(); assert.equal(await p.js('current().map(d => d.id).join()'), books);
    await p.js(`openPeek('${at}')`); const link = await p.js('location.href'); await p.js('closePeek()'); await sleep(200); assert.equal(await p.js('location.href'), shelf); await p.back(); assert.equal(await p.js('S.sec'), 'all');
    const q = await open(link, { w: 390, h: 844, phone: true }); assert.equal(await isOpen(q), 'Emma'); assert.equal(await q.js('S.sec + S.stat + S.view'), 'shelf:Historyunreadgrid'); await q.back(); assert.equal(await isOpen(q), false); assert.equal(await q.js('location.href'), shelf);
    await q.js('boxOpen()'); await q.back(); assert.equal(await q.js('Box.open'), false); assert.equal(await q.js('location.href'), shelf); assert.deepEqual(q.errors, []); await q.close(); assert.ok(n); return p;
  },
  async '3 by keyboard alone: into a book and back, in every view'() {
    const p = await open(site.url), focus = () => p.js("(() => { const a = document.activeElement; return a.id === 'peek' ? 'peek' : a.className.toString().split(' ')[0] || a.tagName })()");
    const round = async (what, where) => { await p.key('Enter'); const t = await until(() => isOpen(p), `${what}: Enter to open`); assert.equal(await focus(), 'peek'); assert.equal(await p.js("document.querySelector('#peek').getAttribute('role')"), 'dialog'); for (let i = 0; i < 40; i++) { await p.key('Tab'); assert.ok(await p.js("document.activeElement === document.body || !!document.activeElement.closest('#peek,#menu,#toast')"), `${what}: focus left the open book`) } await p.key('Escape'); await until(async () => !await isOpen(p), 'closing'); assert.equal(await focus(), where, what); return t };
    const a = await p.js("document.querySelector('.flowcap b').innerText"); assert.equal(await round('Carousel, from anywhere', 'stage'), a); await p.key('ArrowRight'); await sleep(500); assert.notEqual(await round('Carousel', 'stage'), a);
    for (const [v, where] of [['grid', 'book'], ['table', 'TR'], ['stack', 'stage']]) {
      await p.to(site.url + '#?view=' + { stack: 'shelves' }[v] || v); if (v !== 'stack') await p.js(`go({ view: '${v}' })`); await p.key('Tab'); await p.key('Enter'); assert.equal(await focus(), where, 'Skip to the books');
      if (v !== 'stack') { const one = await p.js('document.activeElement.dataset.id'); await p.key('ArrowDown'); assert.notEqual(await p.js('document.activeElement.dataset.id'), one) } await round(v, where);
    }
    await p.js("go({ view: 'grid' })"); await p.js('document.activeElement.blur()');
    for (let i = 0; i < 60; i++) { await p.key('Tab'); await sleep(8); const bad = await p.js("(() => { const a = document.activeElement; if (a === document.body) return ''; const r = a.getBoundingClientRect(); let o = 1; for (let x = a; x; x = x.parentElement) { const s = getComputedStyle(x); if (s.visibility === 'hidden') o = 0; o *= +s.opacity } return r.width && r.height && r.right > 0 && r.bottom > 0 && o > .3 ? '' : a.outerHTML.slice(0, 120) + o })()"); assert.equal(bad, '', 'focus on something hidden') }
    return p;
  },
  async '4 nobody answered is not nobody has it'() {
    const sv = await serve('four'), p = await open(sv.url); await p.js("openNew({ title: 'Sense and Sensibility', author: 'Jane Austen', year: 1811, file: 'standardebooks', pick: { source: 'standardebooks', key: '/ebooks/jane-austen/sense-and-sensibility' } })");
    await p.click('#peek .get button', 0, 'Get'); await p.has('#peek .get', 'Could not reach the libraries', 15000); const t = await p.text('#peek'); assert.ok(t.includes('Try again')); assert.ok(!/No free copy|Error/.test(t), t); await sv.stop(); return p;
  },
  async '5 a filter word in a title does not hide the catalogue'() {
    const p = await open(site.url);
    for (const [q, title] of [['the pickwick papers', 'The Pickwick Papers'], ['short history of nearly everything', 'A Short History of Nearly Everything'], ['unfinished tales', 'Unfinished Tales']]) { await p.find(q); await p.has('#found .hit.is-new', title); await p.js("boxGo({ kind: 'all', q: Box.q })"); await p.has('.elsewhere', title); await p.js("go({ q: '' })") }
    await p.find('mobi dik'); assert.match(await p.text('#found .hit'), /^Moby Dick/); return p;
  },
  async '5b highlights are a group of their own, and open at the passage'() {
    const p = await open(site.url); await p.find('highlights about death'); await p.has('#found .bh', 'In your highlights'); const n = await p.js("document.querySelectorAll('#found .hit.is-quote').length"); assert.ok(n > 1);
    await p.click('#found .hit.is-quote'); assert.ok(await isOpen(p)); assert.match(await p.text('#peek .hl.here'), /death/i); return p;
  },
  async '6 several at once in the grid and the table, with undo; one at a time has one too'() {
    const sv = await serve('six'), p = await open(sv.url + '#?view=grid'), ids = await p.js('current().slice(0, 4).map(d => d.id)'), loc = () => p.js(`${JSON.stringify(ids)}.map(i => byId[i].loc).join()`), was = await loc();
    for (const v of ['grid', 'table']) {
      await p.js(`go({ view: '${v}' })`); await p.click(`#content [data-id="${ids[0]}"]`, 2); assert.equal(await isOpen(p), false); await p.click(`#content [data-id="${ids[3]}"]`, 8); await p.has('.picks', '4 ticked');
      await p.click('.picks button', 0, 'Archive'); assert.equal(await loc(), 'archive,archive,archive,archive'); await p.click('#toast button'); assert.equal(await loc(), was);
    }
    await p.to(sv.url + '#?book=' + await id(p, 'Emma')); await p.click('#peek .do button', 0, 'Mark as read'); await p.click('#peek .do button', 0, 'Mark as unread'); await p.click('#peek .do button', 0, 'Archive'); await p.click('#toast button'); assert.notEqual(await doc(p, 'Emma', 'loc'), 'archive');
    await p.js("document.querySelector('#peek .chips input').focus()"); assert.ok(await p.js("document.querySelector('#tags').children.length") > 20); await sv.stop(); p.errors.length = 0; return p;
  },
  async '7 after Get the next letters are the next search'() {
    const sv = await serve('seven', { proxy: `http://127.0.0.1:${mute.address().port}` }), p = await open(sv.url); await p.find('northanger abbey'); await p.click('#found .hit.is-new .get button', 0, 'Get'); await p.type('the remains of the day');
    assert.equal(await p.js("document.querySelector('#say').value"), 'the remains of the day'); assert.equal(await p.js('S.sec + Box.open'), 'alltrue');
    await p.js("document.querySelector('#say').blur()"); await p.type('fl'); assert.equal(await p.js('S.sec + Box.open + S.desk'), 'alltruefalse'); await sv.stop(); return p;
  },
  async '8 a fetched book is on the shelves and opens'() {
    const sv = await serve('eight'), p = await open(sv.url), data = readFileSync(epub()).toString('base64'); await sv.post('api/import', { name: 'Northanger Abbey.epub', data }); await p.js('wantLoad()');
    await until(() => doc(p, 'Northanger Abbey', 'file'), 'the book on the shelves'); await p.has('.pick', 'Just fetched'); await p.find('northanger'); await p.has('#found .hit.is-doc', 'Northanger Abbey'); await p.key('Enter'); await until(() => isOpen(p), 'its page');
    const href = await p.js("document.querySelector('#peek .do a').href"), r = await fetch(href); assert.equal((await p.text('#peek .do a')), 'Open the file'); assert.equal(r.status, 200); assert.match(r.headers.get('content-type'), /epub/); await p.reload(); assert.ok(await doc(p, 'Northanger Abbey', 'file')); await sv.stop(); return p;
  },
  async '9 the page behind “No free copy” opens on top'() {
    mkdirSync(join(TMP, 'nine')); writeFileSync(join(TMP, 'nine/wanted.json'), JSON.stringify([{ id: 'w1', title: 'Northanger Abbey', author: 'Jane Austen', status: 'wish', tried: [] }]));
    const sv = await serve('nine'), p = await open(sv.url); await until(() => p.js('W.rows.length === 1'), 'the wanted list'); await p.find('northanger abbey'); await p.click('#found .hit.is-new .get button', 0, 'No free copy');
    assert.equal(await p.js('Box.open'), false); assert.equal(await isOpen(p), 'Northanger Abbey'); await sv.stop(); return p;
  },
  async '10 without a signed-in librarian nothing offers one'() {
    const sv = await serve('ten', { claude: cli(false) }), p = await open(sv.url); await until(async () => !(await sv.get('api/health')).librarian, 'the check'); await p.reload(); await p.find('why did rome fall?'); const t = await p.text('#found'); assert.ok(!/Ask the librarian/.test(t) && /librarian, who is off/.test(t), t);
    await p.key('Escape'); await p.js('go({ sec: "find" })'); assert.equal(await p.text('.ideas'), ''); await p.click('#typeBtn'); await p.has('#menu', 'The librarian is off'); await sv.stop(); return p;
  },
  async '11 libraries that take the call and say nothing: about eight seconds each, and Stop'() {
    const sv = await serve('eleven', { proxy: `http://127.0.0.1:${mute.address().port}` }), p = await open(sv.url), b = "{ title: 'Northanger Abbey', author: 'Jane Austen', year: 1817 }"; await p.js(`openNew(${b})`);
    const t = Date.now(); await p.click('#peek .get button', 0, 'Get'); await p.has('#peek .get', 'slow today', 11000); await p.has('#peek .get', 'Could not reach the libraries', 14000); assert.ok(Date.now() - t < 20000);
    await p.click('#peek .get button', 0, 'Try again'); await p.click('#peek .get button', 0, 'Stop'); await until(() => p.js("!!document.querySelector('#peek .get .go')"), 'Get again', 2000); await sv.stop(); return p;
  },
  async '12 three thousand books: only what is near the screen is in the page'() {
    const p = await open(site.url); await p.js("(() => { const one = LIB.docs.slice(); for (let i = 0; LIB.docs.length < 3000; i++) { const d = { ...one[i % one.length], id: 'copy' + i }; LIB.docs.push(d); byId[d.id] = d } })()");
    for (const v of ['table', 'grid']) { await p.js(`go({ view: '${v}' })`); await sleep(200); assert.ok(await p.js('current().length') > 2500); const n = await p.js("document.querySelectorAll('#content *').length"); assert.ok(n > 50 && n < 2000, `${v}: ${n} elements`) } return p;
  },
  async '12b scrolling a little at a time: rows all the way down, and the last book is there'() {
    const p = await open(site.url, { w: 1440, h: 900 }), many = "(() => { const one = LIB.docs.slice(); for (let i = 0; LIB.docs.length < 1000; i++) { const d = { ...one[i % one.length], id: 'copy' + i }; LIB.docs.push(d); byId[d.id] = d } })()";
    for (const long of [false, true]) for (const v of ['table', 'grid']) {
      if (long) await p.js(`LIB.docs.length > 900 || ${many}`);
      await p.js(`go({ view: '${v}' })`); await sleep(200); await p.js('scrollTo(0, 0)');
      const bare = await p.js(`(async () => { const frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), q = '#content .book, #content tr[data-id]', max = () => document.documentElement.scrollHeight - innerHeight; let bare = 0;
        for (let y = 0; y < Math.min(max(), 9000); y += 300) { scrollTo(0, y); await frame(); if (![...document.querySelectorAll(q)].some(x => { const r = x.getBoundingClientRect(); return r.top < innerHeight * .8 && r.bottom > innerHeight * .5 })) bare++ }
        for (let i = 0, was = -1; i < 400 && scrollY !== was; i++) { was = scrollY; scrollBy(0, 700); await frame() }
        const all = [...document.querySelectorAll(q)], last = all[all.length - 1], docs = current(); return { bare, last: last?.dataset.id === docs[docs.length - 1].id && last.getBoundingClientRect().top < innerHeight } })()`);
      assert.deepEqual(bare, { bare: 0, last: true }, `${v}, ${long ? 1000 : 'the sample'}`);
    }
    return p;
  },
  async '12c left alone: nothing is cut off, and the first screen is full from edge to edge'() {
    for (const [w, h] of [[1440, 900], [1296, 730], [768, 1024], [390, 844]]) {
      const p = await open(site.url, { w, h, phone: w < 900 }); await sleep(400);
      const edge = await p.js("Math.min(...[...document.querySelectorAll('.home.one .cover.fl')].map(x => x.getBoundingClientRect().left))"); assert.ok(edge <= 0, `${w}: ${edge} px of nothing on the left`);
      for (const quoted of [false, true]) {
        await p.js(`(() => { document.documentElement.classList.remove('idle'); const d = [...LIB.docs].sort(SORTS.pub[1]), n = d.findIndex((x, i) => i > 8 && !!shortQuote(x) === ${quoted}); flow.at = { ...flow.at, ['home|All' + S.sort]: n }; render() })()`); await sleep(500); await p.js('alone()'); await sleep(1600);
        for (let i = 0; i < 8; i++) {
          const out = await p.js("[...document.querySelectorAll('.home.one .flowcap b, .home.one .flowcap p.q')].map(x => x.getBoundingClientRect()).filter(r => r.left < 0 || r.right > innerWidth + 1 || r.bottom > innerHeight || r.top < 0).map(r => [r.left, r.top, r.right, r.bottom].map(Math.round).join(' ')).join(' | ')");
          assert.equal(out, '', `${w}×${h}, starting ${quoted ? 'with' : 'without'} a quotation, book ${i}`); await p.js('flow.step(1)'); await sleep(120);
        }
      }
      await p.close();
    }
  },
  async '13 on a phone everything to press is 44 px, and the table fits'() {
    const p = await open(site.url, { w: 390, h: 844, phone: true });
    const small = where => p.js(`[...document.querySelectorAll(${JSON.stringify(where)})].filter(x => x.getClientRects().length && !x.closest('[inert]')).map(x => [x, x.getBoundingClientRect()]).filter(([x, r]) => r.width < 43.5 || r.height < 43.5).map(([x, r]) => (x.id || x.className || x.innerText) + ' ' + Math.round(r.width) + '×' + Math.round(r.height)).join(', ')`);
    assert.equal(await small('.top button,.top a,.ctl button,.pick button,.flowcap button'), ''); await p.js("go({ view: 'grid' })"); assert.equal(await small('.ctl button,.guide button,.quote .qa'), '');
    await p.js("go({ view: 'table' })"); assert.equal(await p.js("[...document.querySelectorAll('th')].map(x => x.innerText.replace(/ [↑↓]/, '')).filter(Boolean).join()"), 'Title,Progress'); assert.ok(await p.js("document.querySelector('table').getBoundingClientRect().right <= innerWidth"));
    await p.js(`openPeek('${await id(p, 'Emma')}')`); assert.equal(await small('#peek .tools button,#peek .stars button,#peek .do button,#peek .do a'), ''); assert.ok(await p.js("[...document.querySelectorAll('.top *,#peek .stars button')].every(x => x.getBoundingClientRect().right <= innerWidth)")); return p;
  },
  async '14 the search box lies on nothing; one right edge; the last row can be read'() {
    for (const [w, h] of [[1440, 900], [1024, 768], [768, 1024], [390, 844]]) {
      const p = await open(site.url, { w, h, phone: w < 900 });
      for (const v of ['grid', 'table']) {
        await p.js(`go({ view: '${v}' })`); const r = await p.js("(() => { const e = q => { const x = document.querySelector(q); return x && x.getClientRects().length ? Math.round(x.getBoundingClientRect().right) : null }; return { body: e('#content .grid') ?? e('#content table'), tools: e('.ctl'), quote: e('.quote .qa:nth-of-type(2)') } })()");
        if (w > 900) assert.ok(Math.abs(r.body - r.tools) <= 1 && (r.quote == null || Math.abs(r.quote - r.body) <= 1), `${w} ${v} ${JSON.stringify(r)}`);
        await p.js('scrollTo(0, 1e7)'); await sleep(250); await p.js('scrollTo(0, 1e7)'); await sleep(250);
        const clear = await p.js("(() => { const all = [...document.querySelectorAll('#content .book, #content tr[data-id]')], x = all[all.length - 1], r = x.getBoundingClientRect(); return innerHeight - r.bottom > 20 && document.elementFromPoint(r.x + r.width / 2, r.bottom - 3)?.closest('[data-id]') === x })()"); assert.ok(clear, `${w} ${v}: the last row`);
      }
      await p.close();
    }
  },
  async '15 it says what it is'() {
    const p = await open(site.url, { w: 1440, h: 900 }); assert.equal(await p.js('document.title'), 'Librarian'); await p.has('#sample', 'Sample library · use your own');
    return p;
  },
  async '16 l puts anything on a list; order, reasons and undo; it is there after a reload'() {
    const sv = await serve('lists'), p = await open(sv.url), items = () => p.js("L.all[0].items.map(i => i.title).join('|')");
    await p.key('g'); await p.key('d'); await until(() => p.js("S.sec === 'discover' && document.querySelectorAll('.prow').length > 4"), 'the few of today'); assert.match(await p.js('location.hash'), /^#discover$/);
    await p.key('j'); const first = await p.js("document.activeElement.querySelector('b').innerText"); await p.key('l'); await until(() => p.js("document.activeElement.matches('.menu input')"), 'which list');
    await p.type('Rainy days'); await p.key('Enter'); await p.has('#toast', '1 thing on Rainy days'); await p.key('j'); await p.key('l'); await p.has('#toast', 'on Rainy days'); assert.equal((await items()).split('|')[0], first); assert.equal((await items()).split('|').length, 2);
    await p.click('#toast button', 0, 'Undo'); await until(async () => await items() === first, 'undone');
    await p.key('g'); await p.key('s'); await sleep(900); const faces = await p.js("meant()[0].title"); await p.key('l'); await until(async () => (await items()).includes(faces), 'the book that faces you');
    await p.key('g'); await p.key('l'); await p.has('.lgrid', 'Rainy days'); await p.click('.lcard:nth-child(2)'); await until(() => p.js("document.querySelectorAll('.lrow').length === 2"), 'the list');
    await p.js("document.querySelector('.lrow').focus()"); await p.key('J'); await until(async () => await items() === `${faces}|${first}`, 'moved down');
    await p.js("document.querySelector('.lrow').focus()"); await p.key('n'); await p.type('For Sunday'); await p.key('Enter'); await until(() => p.js("L.all[0].items[0].note === 'For Sunday'"), 'the reason');
    await p.reload(); await until(async () => await items() === `${faces}|${first}`, 'kept'); await p.has('.lrows', 'For Sunday');
    const id = await p.js('L.all[0].id'), md = await (await fetch(`${sv.url}api/lists/file?id=${id}&as=md`)).text(), page = await (await fetch(`${sv.url}api/lists/file?id=${id}&as=html`)).text(); assert.match(md, /^# Rainy days\n\n1\. /); assert.ok(page.includes('For Sunday') && !/src="http/.test(page));
    await p.click('.bfoot button', 0, 'Remove the list'); await p.has('#toast', 'Rainy days is gone'); await p.click('#toast button', 0, 'Undo'); await p.has('.lgrid', 'Rainy days'); await sv.stop(); return p;
  },
  async '17 what is pasted or dropped is shown first, and goes only where you say'() {
    const sv = await serve('bring'), p = await open(sv.url + '#discover'), give = (kind, f) => p.js(`(() => { const d = new DataTransfer(); (${f})(d); const e = '${kind}' === 'paste' ? new ClipboardEvent('paste', { clipboardData: d, bubbles: true }) : new DragEvent('drop', { dataTransfer: d, bubbles: true, cancelable: true }); document.body.dispatchEvent(e) })()`);
    const wanted = async () => (await sv.get('api/wanted')).map(r => r.title), had = (await wanted()).length;
    await give('paste', "d => d.setData('text/plain', 'Emma - Jane Austen\\nNorthanger Abbey - Jane Austen')"); await p.has('#bring', 'on your shelves already'); assert.equal(await p.text('#bring .pill'), 'Put it there'); assert.equal((await wanted()).length, had);
    await p.key('Escape'); assert.equal(await p.js("document.querySelector('#bring').hidden"), true); assert.equal((await wanted()).length, had);
    await give('drop', "d => d.items.add(new File(['Title,Author\\nNorthanger Abbey,Jane Austen\\n'], 'books.csv', { type: 'text/csv' }))"); await p.has('#bring', 'Northanger Abbey'); await p.click('#bring .pill'); await p.has('#toast', '1 on the wanted list'); assert.ok((await wanted()).includes('Northanger Abbey'));
    await give('paste', "d => d.setData('text/plain', 'the moonstone')"); await until(() => p.js("Box.open && document.querySelector('#say').value === 'the moonstone'"), 'a word is a search'); await sv.stop(); return p;
  },
  async '18 further afield: what is down is one quiet line; a kind that is off is not asked'() {
    const sv = await serve('far', { proxy: 'http://127.0.0.1:9' }), p = await open(sv.url); await p.find('chalk'); await p.has('#found', 'A Piece of Chalk'); await p.has('#found', 'Everything on “chalk”');
    for (const k of ['Papers', 'Links']) await p.click('#kinds button', 0, k); await p.click('#found .hit', 0, 'Everything on “chalk”\nessays, pictures'); await p.has('.further', 'A Piece of Chalk', 15000);
    await until(async () => /did not answer|could not|cannot be found|too busy/i.test(await p.text('.further .hint')), 'a note', 15000); const t = await p.text('#content'); assert.ok(!/Error|undefined|arXiv|Hacker News/.test(t), t.slice(-400));
    await p.reload(); assert.equal(await p.js("kindOn('paper') || kindOn('link')"), false); await sv.stop(); return p;
  },
  async '19 the new pages on a phone: 44 px, nothing too wide; the old address still opens'() {
    const p = await open(site.url, { w: 390, h: 844, phone: true });
    for (const at of ['#discover', '#discover/following', '#lists', '#list/thesea', '#wanted']) {
      await p.to(site.url + at); await until(() => p.js("document.querySelector('#content').innerText.length > 40"), at); await sleep(300);
      assert.ok(await p.js('document.documentElement.scrollWidth <= innerWidth'), `${at} is too wide`);
      const small = await p.js("[...document.querySelectorAll('.beyond button, .beyond a')].filter(b => b.offsetParent && !b.matches('.lcard') && (b.offsetHeight < 43 || b.offsetWidth < 43)).map(b => b.innerText + ' ' + b.offsetWidth + '×' + b.offsetHeight).join(', ')"); assert.equal(small, '', at);
    }
    await p.to(site.url + '#bookshop'); assert.equal(await p.js('S.sec'), 'find'); await p.to(site.url + '#list/gone'); await p.has('#content', 'That list is gone'); return p;
  },
  async 'opening a book asks nobody; a click does'() {
    const sv = await serve('quiet'), p = await open(sv.url), at = await id(p, 'Emma'); p.asked.length = 0; await p.js(`openPeek('${at}')`); await p.has('#peek .lookup', 'Near this, not on your shelves'); await sleep(300);
    assert.deepEqual(p.asked.filter(u => !u.startsWith(sv.url)), []); assert.ok(p.asked.filter(u => /similar|author/.test(u)).every(u => /kept=1/.test(u)));
    await p.click('#peek .lookup'); await until(() => p.js("document.querySelectorAll('#peek .nrow').length > 2"), 'the books near it'); assert.deepEqual(p.asked.filter(u => !u.startsWith(sv.url)), []); await p.reload(); await until(() => p.js("document.querySelectorAll('#peek .nrow').length > 2"), 'kept: shown at once'); await sv.stop(); return p;
  },
  async 'experiments are off until asked for; one search box'() {
    const p = await open(site.url), menu = async t => { await p.key('Escape'); await p.click('.ctl button', 0, t); return p.text('#menu') }; assert.ok(!/Graph/.test(await p.text('.vsw'))); await p.key('5'); assert.equal(await p.js('S.view'), 'shelves');
    await p.click('#typeBtn'); assert.ok(!/Titles in/.test(await p.text('#menu'))); await p.click('#menu button', 0, 'Experiments'); assert.match(await p.text('#menu'), /Titles in/); await p.click('#main'); assert.match(await p.text('.vsw'), /Graph/);
    await p.js('go({ sec: "find" })'); assert.equal(await p.js("document.querySelectorAll('input[type=text],textarea').length"), 1); return p;
  },
  async 'the views stand there by name, with the controls hidden too; on a phone in one menu'() {
    const p = await open(site.url), on = () => p.text('.vsw [aria-pressed="true"]'); assert.equal(await p.text('.vsw button'), 'Carousel\nShelves\nGrid\nTable'); assert.equal(await on(), 'Carousel');
    for (const [k, name] of [['2', 'Shelves'], ['3', 'Grid'], ['4', 'Table'], ['1', 'Carousel']]) { await p.key(k); assert.equal(await on(), name) }
    await p.click('.vsw button', 0, 'Table'); assert.equal(await p.js('S.view'), 'table'); await p.click('.ctl button', 0, 'Columns'); assert.match(await p.text('#menu'), /Author/); await p.key('Escape');
    await p.click('.ctltog'); assert.equal(await p.text('.vsw button'), 'Carousel\nShelves\nGrid\nTable'); assert.ok(!/Sort/.test(await p.text('.ctl')));
    await p.js("go({ view: 'grid' })"); assert.ok(await p.js('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), 'no sideways scroll');
    const q = await open(site.url, { w: 390, h: 844, phone: true }); assert.equal(await q.js("!!document.querySelector('.vsw')"), false); await q.click('.ctl button', 0, 'View Carousel'); await q.has('#menu', 'Table'); await q.close(); return p;
  },
  async 'the dark page is soft; pure black is a setting that stays'() {
    const p = await open(site.url), bg = async () => (await p.js('getComputedStyle(document.body).backgroundColor')).match(/\d+/g).map(Number); await p.click('#typeBtn'); assert.ok(!/Pure black/.test(await p.text('#menu'))); await p.click('#menu button', 0, 'Dark');
    let c = await bg(); assert.ok(Math.min(...c) >= 24 && Math.max(...c) <= 48, c.join()); await p.click('#menu button', 0, 'Pure black'); assert.deepEqual(await bg(), [0, 0, 0]); await p.reload(); assert.deepEqual(await bg(), [0, 0, 0]); return p;
  },
  async '--dev: a saved file is on the screen at once'() {
    const sv = await serve('dev', { flags: ['--dev'] }), p = await open(sv.url), f = join(ROOT, 'app/app.css'); await sleep(1700); await p.js('window.old = true'); const t = Date.now(); utimesSync(f, new Date(), new Date());
    await until(() => p.js('window.old === undefined && document.readyState === "complete"'), 'the page to load again', 3000); assert.ok(Date.now() - t < 2500); await sv.stop(); return p;
  },
};
/* a small epub with enough text in it to be taken for a book */
function epub() {
  const f = join(TMP, 'na.epub'), code = `import sys, zipfile
z = zipfile.ZipFile(sys.argv[1], "w"); z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="c.opf"/></rootfiles></container>')
z.writestr("c.opf", "<package><metadata><dc:title>Northanger Abbey</dc:title><dc:creator>Jane Austen</dc:creator></metadata></package>"); z.writestr("a.xhtml", "<p>text</p>" * 500); z.close()`;
  spawnSync('python3', ['-c', code, f]); return f;
}
/* in the place of Open Library: knows three books the sample library does not have */
const shop = web((q, r) => { const ask = decodeURIComponent(q.url).replace(/\+/g, ' ').toLowerCase(), known = [['A Short History of Nearly Everything', 'Bill Bryson'], ['Unfinished Tales', 'J. R. R. Tolkien'], ['The Pickwick Papers', 'Charles Dickens']].filter(([t]) => ask.includes(t.toLowerCase().split(' ').slice(1, 3).join(' '))); r.setHeader('Content-Type', 'application/json'); r.end(JSON.stringify({ docs: known.map(([title, a], i) => ({ key: `/works/OL${i}W`, title, author_name: [a], first_publish_year: 1950, edition_count: 9 })) })) }).listen(0, '127.0.0.1');
const mute = createServer(() => {}).listen(0, '127.0.0.1'); await until(() => mute.address() && shop.address(), 'a port');   // takes the call, says nothing
let bad = 0, site; const only = process.argv[2];
try {
  cli(true); await browser(); site = await serve('site');
  for (const [name, run] of Object.entries(tests)) {
    if (only && !name.startsWith(only)) continue; const t = Date.now(); let p;
    try { p = await run(); if (p) assert.deepEqual(p.errors, [], 'errors in the page'); console.log(`ok    ${name} · ${((Date.now() - t) / 1000).toFixed(1)} s`) } catch (e) { bad++; console.log(`FAIL  ${name}\n      ${String(e.message).split('\n').slice(0, 14).join('\n      ')}`) }
    await p?.close().catch(() => {});
  }
} finally { for (const k of kids) k.kill(); mute.close(); shop.close(); await sleep(500); rmSync(TMP, { recursive: true, force: true, maxRetries: 5 }) }
console.log(bad ? `${bad} failed` : 'all well'); process.exit(bad ? 1 : 0);
