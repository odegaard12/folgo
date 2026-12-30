import { $, $$, api, h, pon, foco, avisar, globo, quieto, queDia, HOY } from './util.js';
import * as P from './paginas.js';
import { olvidar } from './graficas.js';
import { abrir, cambios, repasa } from './ficha.js';
import { plan } from './plan.js';

const PAG = { hoy: ['Hoy', P.hoy], plan: ['Plan', plan], actividades: ['Actividades', P.actividades], mapa: ['Mapa', P.mapa], tendencias: ['Tendencias', P.tendencias], cuerpo: ['Cuerpo', P.cuerpo], records: ['Récords', P.records], datos: ['Datos', P.datos] };
/* Tres páginas van juntas en el menú: cómo evolucionas, cómo está tu cuerpo y tus marcas. */
const JUNTAS = ['tendencias', 'cuerpo', 'records'];
let actual, pase, parte, debe = false, estrena = true;      // solo se anima al abrir: entre pestañas, la página sale ya entera
const ir = (p, x) => { pase = x; if (location.hash === '#' + p) pinta(); else location.hash = p };
async function pinta(queda) {
  if (!P.D) return;   // han tocado el menú antes de que lleguen los datos
  const [p0, id] = location.hash.slice(1).split('/'), p = PAG[p0] ? p0 : 'hoy';
  if (p === 'datos' && !P.D.porId.has(id)) parte = id;      // con una ficha abierta, el apartado es el que había debajo
  debe = false; olvidar(); globo(); const viejo = $('#contenido'), donde = queda === true && foco(viejo), m = viejo.cloneNode(false); m.classList.toggle('nueva', estrena); if (estrena) setTimeout(() => m.classList.remove('nueva'), 1300); estrena = false; viejo.replaceWith(m); // main nuevo: se lleva los eventos de la página anterior
  const junta = JUNTAS.includes(p); $('#grupo').hidden = !junta; $$('#nav a, #irdatos, #grupo a').forEach(a => a.hash === '#' + p || junta && a.dataset.juntas ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')); $('#nav [aria-current]').scrollIntoView({ inline: 'center', block: 'nearest' });
  document.title = PAG[p][0] + ' · Folgo'; const y = scrollY, x = pase; pase = null; actual = p;
  if (!P.D.acts.length && p !== 'datos' && p !== 'plan' && !(p === 'cuerpo' && P.D.bienestar.length)) { document.title = 'Empezar · Folgo'; return P.empezar(m, recarga) }
  setTimeout(() => { if (!m.firstChild) pon(m, h`<p class="cargando" role="status">Un momento</p>`) }, 400);
  try { await PAG[p][1](m, p === 'tendencias' || p === 'records' ? ir : p === 'datos' ? parte : x, recarga) } catch (e) { console.error(e); pon(m, h`<p class="cargando">Algo ha fallado al pintar esta página: ${e.message}</p>`) }
  if (!m.isConnected) return;     // ya estás en otra página: ni se mueve ni se abre nada
  scrollTo(0, queda === true ? y : 0); if (donde && !m.contains(document.activeElement)) $(donde, m)?.focus({ preventScroll: true }); if (id && p !== 'datos') abrir(id);
}
async function recarga() { P.usar(await api('/api/datos')); P.olvidaRutas(); await pinta(true) }
cambios(recarga);

const ICO = {   // solo se ven en el móvil
  hoy: 'M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.2 2.2M16.2 16.2l2.2 2.2M5.6 18.4l2.2-2.2M16.2 7.8l2.2-2.2', actividades: 'M4 6h16M4 12h16M4 18h10',
  plan: 'M5 5h14v15H5zM5 10h14M9 3v4M15 3v4',
  mapa: 'M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z', tendencias: 'M3 17l6-7 4 4 8-9',
  datos: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM9 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z' };
pon('#nav', Object.entries(PAG).filter(([k]) => !JUNTAS.includes(k) || k === JUNTAS[0]).map(([k, [n]]) => h`<a href="#${k}" ${k === JUNTAS[0] ? h`data-juntas="1"` : ''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICO[k]}"/></svg>${k === JUNTAS[0] ? 'Evolución' : n}</a>`));
pon('#grupo', JUNTAS.map(k => h`<a href="#${k}">${PAG[k][0]}</a>`));
// si ha caducado la entrada que haya delante del servidor (Cloudflare Access u otra), solo se arregla volviendo a cargar la página
const recargar = el => { const b = document.createElement('button'); b.className = 'boton'; b.textContent = 'Volver a cargar'; b.onclick = () => location.reload(); el.append(' ', b) };
const tema = () => { $('#tema').textContent = document.documentElement.dataset.tema === 'claro' ? 'Oscuro' : 'Claro'; $$('meta[name=theme-color]').forEach(e => { e.content = document.documentElement.dataset.tema === 'claro' ? '#fbfbfa' : '#101214' }) }; tema();
$('#tema').onclick = () => { const t = document.documentElement.dataset.tema === 'claro' ? 'oscuro' : 'claro'; document.documentElement.dataset.tema = t; localStorage.setItem('tema', t); tema(); pinta(true) };
const sinRed = $('#red').textContent, red = () => { $('#red').textContent = sinRed; $('#red').hidden = navigator.onLine }; addEventListener('online', red); addEventListener('offline', red); red();
if (!['demo', 'navegador'].some(k => k in document.documentElement.dataset)) navigator.serviceWorker?.register('/sw.js').catch(() => { });
$('#salir').onclick = async () => { await api('/salir', {}); await globalThis.caches?.delete('folgo'); await globalThis.caches?.delete('folgo-llega'); sessionStorage.removeItem('previos'); location.href = '/acceso' };
// lo pegado llega a veces con un espacio de más: se quita a la vista, no solo al enviar
addEventListener('input', e => { if (e.inputType === 'insertFromPaste' && e.target.matches('[type=password],[autocomplete=one-time-code]') && e.target.value !== e.target.value.trim()) e.target.value = e.target.value.trim() });
// tocar la sección en la que ya estás sube arriba, como en cualquier aplicación
$('#cabecera').addEventListener('click', e => { if (e.target.closest('a')?.hash === location.hash) scrollTo({ top: 0, behavior: quieto() ? 'auto' : 'smooth' }) });
document.addEventListener('click', e => { const a = e.target.closest('[data-abre]') || (!e.target.closest('button,a') && e.target.closest('tr[data-id]')); if (a) abrir(a.dataset.abre || a.dataset.id) });
addEventListener('hashchange', e => {
  const [de, a] = [e.oldURL, e.newURL].map(u => new URL(u).hash.split('/'));
  if (de[0] === a[0] && [de, a].some(x => P.D?.porId.has(x[1]))) return;   // solo se ha abierto o cerrado una ficha
  const q = u => { const t = new URL(u).hash.slice(1) || 'hoy'; return /^(datos|plan)/.test(t) ? t : t.split('/')[0] }; if (q(e.oldURL) !== q(e.newURL) || actual !== q(e.newURL).split('/')[0]) pinta() });
// lo nuevo se pinta cuando no molesta: ni con una ficha abierta, ni escribiendo, ni moviendo el mapa
const alDia = () => { if (!debe || actual === 'datos' || actual === 'mapa' || $('dialog[open]') || document.activeElement?.matches('input:not([type=checkbox]),textarea') || P.D.porId.has(location.hash.split('/')[1])) return; pinta(true) };
$$('dialog').forEach(d => d.addEventListener('close', () => setTimeout(alDia, 300)));      // la dirección tarda un momento en volver
const refresca = () => { cargado = Date.now(); api('/api/datos').then(d => { P.usar(d); P.olvidaRutas(); red(); repasa(); debe = true; alDia() }).catch(() => { if (!navigator.onLine) return; cargado = 0; $('#red').textContent = 'No se ha podido actualizar: ves datos de antes.'; $('#red').hidden = false; recargar($('#red')) }) };
document.addEventListener('visibilitychange', () => { if (!document.hidden && (Date.now() - cargado > 9e5 || queDia() !== HOY)) refresca() });
addEventListener('online', refresca);
setInterval(() => { if (!document.hidden && queDia() !== HOY && Date.now() - cargado > 6e4) refresca() }, 6e4);      // pasa la medianoche con el panel delante
addEventListener('folgo-datos', refresca);
let cargado = Date.now();
try { P.usar(await api('/api/datos')); if (P.D.demo) $('#cabecera').insertAdjacentHTML('beforebegin', '<aside class="demo">Demostración: todos los datos son inventados</aside>'); await pinta() } catch (e) { avisar(e.message); pon('#contenido', h`<p class="cargando">No se han podido cargar los datos. ${e.message}</p>`); recargar($('.cargando')) }
