// Python pesa y no cambia: se guarda una vez. Lo demás, siempre lo último; sin conexión, lo guardado.
const PY = 'folgo-py-314.0.8', APP = 'folgo-app', TODO = [];
/* «Compartir» del teléfono: se guarda lo que llega y la página pregunta antes de importarlo */
const recibe = async e => {
  const a = (await e.request.formData()).getAll('ficheros').filter(f => f.size).slice(0, 20), c = await caches.open('folgo-llega');
  await Promise.all(a.map((f, i) => c.put('llega/' + i, new Response(f, { headers: { 'content-type': 'application/octet-stream', 'x-nombre': encodeURIComponent(f.name) } }))));
  return Response.redirect(new URL('./#datos/fuentes', registration.scope), 303);
};
addEventListener('install', e => {
  skipWaiting();
  e.waitUntil(Promise.all(TODO.map(async f => {
    try { const c = await caches.open(f.startsWith('py/') ? PY : APP); if (!f.startsWith('py/') || !await c.match(f)) await c.add(f) } catch {}      // lo que falte se guarda al usarlo
  })));
});
addEventListener('activate', e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k.startsWith('folgo-py-') && k !== PY) await caches.delete(k);
  await clients.claim();
})()));
addEventListener('fetch', e => {
  const u = new URL(e.request.url), aqui = new URL('./', location.href);
  if (e.request.method === 'POST' && u.href === aqui.href + 'compartir') return e.respondWith(recibe(e));
  if (e.request.method !== 'GET' || !u.href.startsWith(aqui.href)) return;
  const fijo = u.pathname.startsWith(aqui.pathname + 'py/');
  e.respondWith((async () => {
    const c = await caches.open(fijo ? PY : APP), hay = fijo && await c.match(e.request);
    if (hay) return hay;
    try {
      const r = await fetch(e.request);
      if (r.ok && !r.redirected) { const k = r.clone(); e.waitUntil(c.put(e.request, k)) }
      return r;
    } catch (x) { const g = await c.match(e.request, { ignoreSearch: true }); if (g) return g; throw x }
  })());
});
