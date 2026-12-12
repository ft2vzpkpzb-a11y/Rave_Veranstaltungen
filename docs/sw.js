const CACHE = 'rave-radar-b7a9222b';
const VORRAT = ["./", "./index.html", "./events.json", "./manifest.webmanifest", "./icon-192.png?v=3d2f0c18", "./icon-512.png?v=2b8b6e02", "./icon-maskable-512.png?v=2f48b7eb", "./apple-touch-icon.png?v=1717290f", "./favicon-32.png?v=92625f15", "./kopf-symbol.png?v=cca0ee62", "./schriften/archivo.woff2?v=dc1c96e7", "./schriften/martian-mono.woff2?v=b547dca7", "./schriften/unbounded.woff2?v=7fe7698b"];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE).then((cache) =>
      Promise.all(VORRAT.map((pfad) => cache.add(pfad).catch(() => {})))
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((namen) => Promise.all(namen.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== self.location.origin) return;
  e.respondWith(
    fetch(e.request)
      .then((antwort) => {
        if (antwort.ok) {
          const kopie = antwort.clone();
          caches.open(CACHE).then((cache) => cache.put(e.request, kopie));
        }
        return antwort;
      })
      .catch(() =>
        caches.match(e.request, { ignoreSearch: e.request.mode === 'navigate' }).then(
          (treffer) => treffer || (e.request.mode === 'navigate' ? caches.match('./index.html') : undefined)
        )
      )
  );
});
