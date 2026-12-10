const C = "stockguru-v1";
self.addEventListener("install", e => e.waitUntil(caches.open(C).then(c => c.addAll(["/", "/manifest.json", "/icon.svg"]))));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (u.pathname.startsWith("/api/")) return; // always live data
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
