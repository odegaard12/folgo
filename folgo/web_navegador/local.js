// Folgo sin servidor: lo que la página pediría a un servidor lo contesta motor.js, en este mismo navegador.
'use strict';
{
  const J = (d, s = 200) => new Response(typeof d === 'string' ? d : JSON.stringify(d), { status: s, headers: { 'content-type': 'application/json' } });
  const de = globalThis.fetch.bind(globalThis), P = new Map(), CADA = 15 * 60; let motor, n = 0, imp = null, sincro = null, visto = false, primera = true;

  // Dos pestañas a la vez se pisarían los datos. Se espera un poco por si es la misma, que se está recargando.
  const sola = !navigator.locks ? Promise.resolve(true) : new Promise(si => navigator.locks.request('folgo', { signal: AbortSignal.timeout(3000) }, () => { si(true); return new Promise(() => {}) }).catch(() => si(false)));
  async function pide(que, x = {}) {
    if (!await sola) throw new Error('Folgo ya está abierto en otra pestaña. Ciérrala y vuelve a cargar esta.');
    if (!motor) {
      motor = new Worker('motor.js', { type: 'module' });
      motor.onmessage = ({ data: d }) => { if (d.leidos != null) { if (imp) imp.estado.leidos = d.leidos; return } const p = P.get(d.id); P.delete(d.id); d.error ? p?.[1](new Error(d.error)) : p?.[0](d.valor) };
      motor.onerror = e => { e.preventDefault(); P.forEach(p => p[1](new Error('Este navegador no deja ejecutar Folgo. Actualízalo o, en un iPhone, mira si está puesto el modo de aislamiento.'))); P.clear() };
    }
    return new Promise((s, no) => { P.set(++n, [s, no]); motor.postMessage({ id: n, que, ...x }) });
  }
  const responde = async (orden, cuerpo) => { try { const [c, t] = await pide('responde', { orden, cuerpo }); return J(t, c) } catch (e) { return J({ error: e.message }, 503) } };
  const queda = () => navigator.storage?.persist?.().catch(() => {});      // que no lo borre si le falta sitio
  const sincroniza = () => sincro ||= responde('POST /api/sincronizar').catch(() => {}).finally(() => { sincro = null });

  // Python tarda unos segundos en arrancar: mientras, se enseña lo último que se vio.
  const VISTA = 'folgo-vista', vista = f => caches.open(VISTA).then(f).catch(() => {}), olvida = () => caches.delete(VISTA).catch(() => {}), avisa = () => dispatchEvent(new Event('folgo-datos'));
  async function datos() {
    const r = await responde('GET /api/datos'); if (!r.ok) return r;
    await vista(c => c.put('datos', r.clone()));
    if (!visto) {      // al abrir, se pone al día solo
      visto = true; const d = await r.clone().json(), viejas = Object.entries(d.conexiones).filter(([f, c]) => c && Date.now() / 1000 - (d.estado[f]?.bien || 0) > CADA);
      if (viejas.length) sincroniza().then(avisa);
    }
    return r;
  }

  const PROPIAS = {
    async 'GET /api/datos'() {
      const g = primera && await vista(c => c.match('datos')); primera = false; if (!g) return datos();
      const antes = await g.clone().text(); datos().then(async r => { if (r.ok && await r.clone().text() !== antes) avisa() });
      return g;
    },
    'GET /api/importar': () => imp ? J(imp.estado) : null,
    'POST /api/importar/nueva'(d) {
      if (!/\.(zip|fit|tcx|gpx|csv|json|gz)$/i.test(d.nombre)) return J({ error: 'Ese tipo de fichero no lo sé leer.' }, 400);
      if (imp?.estado.fase === 'leyendo') return J({ error: 'Ya hay una importación en marcha.' }, 400);
      imp = { nombre: d.nombre, trozos: [], estado: { fase: 'subiendo' } }; return J({ id: 'aqui', trozo: 2 ** 28 });
    },
    'POST /api/importar/empezar'(d) {
      const i = imp; i.estado = { fase: 'leyendo', leidos: 0 }; queda();
      pide('importa', { fichero: new Blob(i.trozos), nombre: i.nombre, clave: d.clave }).then(r => { i.estado = JSON.parse(r) }, e => { i.estado = { fase: 'error', error: e.message } });
      return J({ bien: true });
    },
    'POST /api/importar/cancelar'() { imp = null; return J({ bien: true }) },
    'POST /api/sincronizar'() { sincroniza(); return J({ bien: true }) },
  };
  globalThis.fetch = async (u, o) => {
    if (typeof u !== 'string' || !u.startsWith('/')) return de(u, o);
    const m = o?.method || 'GET', [ruta] = u.split('?');
    if (ruta === '/api/importar/trozo') { imp.trozos.push(o.body); return J({ bien: true }) }
    const mia = await PROPIAS[`${m} ${ruta}`]?.(o?.body ? JSON.parse(o.body) : {}); if (mia) return mia;
    const r = await responde(`${m} ${decodeURIComponent(ruta)}`, o?.body);
    if (r.ok && ruta === '/api/conectar' && JSON.parse(o.body).valores) { queda(); sincroniza() }
    if (r.ok && ruta === '/api/borrar') await olvida();
    return r;
  };
  setInterval(() => { if (!document.hidden && navigator.onLine) visto = false }, CADA * 1000);

  const baja = (b, nombre) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([b])); a.download = nombre; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 6e4) };
  const di = (el, t) => { const s = el.closest('p,div').parentNode.querySelector('[data-dice]'); if (s) s.textContent = t };
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-ac=baja],[data-local=copia]'); if (!b) return; e.preventDefault(); e.stopPropagation();
    try { b.dataset.local ? baja(await pide('copia'), `folgo-copia-${new Date().toISOString().slice(0, 10)}.db`) : baja(await pide('zip'), 'folgo-mis-datos.zip') } catch (x) { di(b, x.message) }
  }, true);
  document.addEventListener('change', async e => {
    if (e.target.dataset.local !== 'recupera' || !e.target.files[0]) return; const el = e.target;
    if (!confirm('Se cambiará todo lo que hay ahora en este navegador por lo de la copia. ¿Seguir?')) { el.value = ''; return }
    try { const mal = await pide('recupera', { fichero: el.files[0] }); if (mal) di(el, mal); else { await olvida(); location.reload() } } catch (x) { di(el, x.message) }
    el.value = '';
  });
  navigator.serviceWorker?.register('sw.js').catch(() => {});
}
