/* Makes the library open without a connection: the last copy of the app, the books and the covers already seen.
   App and books: network first, so a new release or a new book shows at once. Covers and fonts: kept, they never change. */
const KEPT = 'library-kept-1', FRESH = 'library-fresh-1';
const FONTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];
self.addEventListener('install', e => e.waitUntil(caches.open(FRESH).then(c => c.addAll(['/', '/app.css', '/search.js', '/edits.js', '/address.js', '/data/edits.js', '/window.js', '/pick.js', '/box.js', '/piece.js', '/look.js', '/lists.js', '/discover.js', '/bring.js', '/keys.js', '/beyond.css', '/app.js', '/data/library.js', '/manifest.webmanifest'])).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== KEPT && k !== FRESH).map(k => caches.delete(k)))).then(() => self.clients.claim())));
const save = (name, req, res) => { if (res.ok || res.type === 'opaque') { const copy = res.clone(); caches.open(name).then(c => c.put(req, copy)).catch(() => {}) } return res };
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url); if (e.request.method !== 'GET') return;
  if (FONTS.includes(u.hostname) || (u.origin === location.origin && /^\/api\/(img|cover)$/.test(u.pathname))) return e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(r => save(KEPT, e.request, r))));
  if (u.origin !== location.origin || u.pathname.startsWith('/api/')) return;
  e.respondWith(fetch(e.request).then(r => save(FRESH, e.request, r)).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
