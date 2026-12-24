/* Sin conexión se ve lo último que se cargó. Con conexión manda siempre el servidor: aquí nunca se sirve algo viejo. */
const C = 'folgo';
/* «Compartir» del teléfono: se guarda lo que llega y la página pregunta antes de importarlo */
const recibe = async e => {
  const a = (await e.request.formData()).getAll('ficheros').filter(f => f.size).slice(0, 20), c = await caches.open('folgo-llega');
  await Promise.all(a.map((f, i) => c.put('llega/' + i, new Response(f, { headers: { 'content-type': 'application/octet-stream', 'x-nombre': encodeURIComponent(f.name) } }))));
  return Response.redirect(new URL('./#datos/fuentes', registration.scope), 303);
};
addEventListener('install', () => skipWaiting());
addEventListener('activate', e => e.waitUntil(clients.claim()));
addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method === 'POST' && u.origin === location.origin && u.pathname === '/compartir') return e.respondWith(recibe(e));
  if (e.request.method !== 'GET' || u.origin !== location.origin || /^\/(acceso|strava|salud|api\/(seguridad|importar|ocultas|mis-datos))/.test(u.pathname)) return;
  e.respondWith((async () => {
    try {
      const r = await fetch(e.request);
      if (r.status === 401 || r.type === 'opaqueredirect') await caches.delete(C);      // sesión cerrada: fuera los datos guardados
      else if (r.ok && r.type === 'basic' && !r.redirected) { const k = r.clone(); e.waitUntil(caches.open(C).then(c => c.put(e.request, k))) }
      return r;
    } catch (x) {
      const g = !navigator.onLine && await (await caches.open(C)).match(e.request, { ignoreVary: true }); if (g) return g;
      throw x;
    }
  })());
});
