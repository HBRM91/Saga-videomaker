const VERSION = 'studio-v9';
const SHELL = ['./', 'index.html', 'tokens.css', 'app.css', 'shell.css', 'premium.css', 'ui.js', 'app.js', 'api.js', 'banque.js', 'base.js', 'sources.js', 'studio.js', 'editor.js', 'jaouad-logic.js', 'jaouad.js', 'jaouad.css', 'copilot.js', 'analytics-logic.js', 'analytics.js', 'commentaires-logic.js', 'commentaires.js', 'veille.js', 'cartes-logic.js', 'cartes.js', 'copilot.css', 'guide.css', 'guide.js', 'aide.js', 'fabrique.js',
  'icons.svg', 'logo.svg', 'favicon.svg', 'fonts/inter-latin-wght-normal.woff2', 'fonts/bodoni-moda-latin-opsz-normal.woff2', 'fonts/bodoni-moda-latin-opsz-italic.woff2', 'fonts/source-serif-4-latin-wght-normal.woff2',
  'fonts/noto-naskh-arabic-400.woff2', 'fonts/noto-naskh-arabic-600.woff2'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL).catch(() => {})).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request; const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/login' || url.pathname === '/logout') return;
  if (/\.json$/.test(url.pathname)) { // données : réseau d'abord, cache en secours
    e.respondWith(fetch(req).then(r => { const copy = r.clone(); caches.open(VERSION).then(c => c.put(req, copy)); return r; }).catch(() => caches.match(req)));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => { if (r.ok) { const copy = r.clone(); caches.open(VERSION).then(c => c.put(req, copy)); } return r; })));
});
