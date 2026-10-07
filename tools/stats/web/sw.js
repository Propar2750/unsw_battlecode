// Service worker: keeps the app shell available, never caches data.
// - /api/*: not handled here, so it always goes to the network.
// - app shell (same-origin static files + Chart.js): network first, cache as fallback, so updates
//   show up on the next load and the shell still opens when the server is unreachable.
// Bump CACHE when the shell file list changes; old caches are deleted on activate.
const CACHE = 'kaizen-shell-v1';
const CHART_JS = 'https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js';
const SHELL = [
  '/', '/index.html', '/style.css', '/app.js', '/lib.js', '/charts.js',
  '/pages/rating.js', '/pages/maps.js', '/pages/opponents.js',
  '/manifest.webmanifest', '/icon.svg', '/icon-192.png', '/icon-512.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    // One failed file (e.g. the CDN while offline) must not stop the install.
    await Promise.all([...SHELL, CHART_JS].map((url) => cache.add(url).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) if (key !== CACHE) await caches.delete(key);
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const sameOrigin = url.origin === self.location.origin;
  if (sameOrigin && url.pathname.startsWith('/api/')) return; // network only
  if (!sameOrigin && req.url !== CHART_JS) return;           // fonts etc.: browser default
  event.respondWith((async () => {
    try {
      const res = await fetch(req);
      if (res.ok) {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
      }
      return res;
    } catch (err) {
      const hit = await caches.match(req, { ignoreSearch: true })
        || (req.mode === 'navigate' ? await caches.match('/index.html') : undefined);
      if (hit) return hit;
      throw err;
    }
  })());
});
