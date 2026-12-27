// NutriFit AI - Service Worker Ultra Rápido (PWA v5 - Compatible con raíz y GitHub Pages)
const CACHE_NAME = 'nutrifit-cache-v5';
const CORE_ASSETS = [
  './',
  './manifest.json',
  './static/js/client-engine.js',
  './static/icon-192.png',
  './static/icon-512.png',
  './static/apple-touch-icon.png',
  './static/icon-maskable-192.png',
  './static/icon-maskable-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(CORE_ASSETS).catch((err) => {
        console.warn('[SW] Fallo precache de algunos recursos:', err);
      });
    })
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.map((key) => (key !== CACHE_NAME ? caches.delete(key) : null)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // No interceptar llamadas externas (ej: Google Gemini API)
  if (url.origin !== self.location.origin) {
    return;
  }

  // 1. Peticiones de API: Network-first con fallback de cache
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(
      fetch(event.request)
        .then((response) => {
          if (event.request.method === 'GET' && response.status === 200) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
          }
          return response;
        })
        .catch(() => caches.match(event.request))
    );
    return;
  }

  // 2. Navegación HTML: Network-first con fallback instantáneo a caché
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request)
        .then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200) {
            const clone = networkResponse.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put('./', clone));
          }
          return networkResponse;
        })
        .catch(() => caches.match('./'))
    );
    return;
  }

  // 3. Recursos estáticos: Cache-first con actualización de red
  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      if (cachedResponse) return cachedResponse;
      return fetch(event.request).then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200) {
          const clone = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }
        return networkResponse;
      }).catch(() => null);
    })
  );
});
