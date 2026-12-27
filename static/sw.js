// NutriFit AI - Service Worker Ultra Rápido (PWA v2)
const CACHE_NAME = 'nutrifit-cache-v4';
const CORE_ASSETS = [
  '/',
  '/manifest.json',
  '/favicon.ico',
  '/apple-touch-icon.png',
  '/static/icon-192.png',
  '/static/icon-512.png',
  '/static/apple-touch-icon.png',
  '/static/icon-maskable-192.png',
  '/static/icon-maskable-512.png'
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
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== CACHE_NAME) {
            return caches.delete(key);
          }
        })
      );
    })
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // 1. Peticiones de API: Network first con fallback de cache si no hay conexión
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
        .catch(() => {
          return caches.match(event.request);
        })
    );
    return;
  }

  // 2. Navegación (HTML de la App): Carga instantánea (<50ms) desde caché con actualización en background
  if (event.request.mode === 'navigate') {
    event.respondWith(
      caches.match('/').then((cachedShell) => {
        // Lanzar actualización en segundo plano
        const networkFetch = fetch(event.request)
          .then((networkResponse) => {
            if (networkResponse && networkResponse.status === 200) {
              const clone = networkResponse.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put('/', clone));
            }
            return networkResponse;
          })
          .catch(() => null);

        // Si tenemos el shell precargado en iPhone, responder al instante (cero pantalla en blanco)
        if (cachedShell) {
          return cachedShell;
        }

        // Si es la primera visita, esperar a la red con fallback al root
        return networkFetch.then((res) => res || caches.match('/'));
      })
    );
    return;
  }

  // 3. Recursos estáticos e imágenes: Cache-First con Network Fallback
  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      if (cachedResponse) {
        return cachedResponse;
      }
      return fetch(event.request).then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200) {
          const clone = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }
        return networkResponse;
      }).catch(() => {
        // Fallback silencioso si falla la red
        return null;
      });
    })
  );
});
