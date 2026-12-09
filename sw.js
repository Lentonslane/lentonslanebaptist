// Lentons Lane Baptist Church - lets the website work like an app and open without a signal.
const CACHE = "llbc-v3";
const CORE = ["./", "index.html", "manifest.webmanifest", "tree.png", "icon-192.png", "icon-512.png", "hero.jpg", "church-front.png", "church-inside.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return; // videos, Facebook and fonts come straight from the internet
  if (req.mode === "navigate" || url.pathname.endsWith(".html") || url.pathname.endsWith(".json") || url.pathname.endsWith("/")) {
    // Pages and the events list: always try for the newest version first, fall back to the saved copy offline.
    const key = url.pathname.endsWith(".json") ? req : "index.html";
    e.respondWith(fetch(req).then(res => { const copy = res.clone(); caches.open(CACHE).then(c => c.put(key, copy)); return res; })
      .catch(() => caches.match(key)));
    return;
  }
  // Pictures and other files: use the saved copy if there is one, otherwise fetch and save it.
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  })));
});
