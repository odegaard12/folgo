import { h, pon, $, $$, api, fecha, corta, nf, hm, reloj, ritmo, dep, DEP, color, suma, avisar, num, baja, HOY } from './util.js';
import { graf, bloque, leyenda } from './graficas.js';
import { Mapa, decodificar, aMundo, saltos, huecos } from './mapa.js';
import { D, medida, sesiones, equipo, conDorsal, VENTANAS, porKilo, ftpEn } from './paginas.js';
import { comparteLienzo } from './anio.js';
import { bajaRuta, delPlan, ponFtp } from './plan.js';

const FU = { strava: 'Strava', intervals: 'intervals.icu', archivo: 'Histórico' };
let alCambiar = () => { }; export const cambios = f => { alCambiar = f };
const fic = $('#ficha');
fic.addEventListener('click', e => { if (e.target === fic) fic.close() });
let abierta; const enFicha = () => D?.porId.has(location.hash.split('/')[1]);
// abrir una ficha deja un paso en el historial: el gesto de volver la cierra en vez de sacarte de la página
fic.addEventListener('close', () => { if (!enFicha()) return; if (history.state?.ficha) history.back(); else history.replaceState(null, '', location.hash.split('/')[0]) });
addEventListener('popstate', () => { if (enFicha()) { if (!fic.open || abierta !== location.hash.split('/')[1]) abrir(location.hash.split('/')[1]) } else if (fic.open) fic.close() });

/* el lienzo no entiende var(): se mezcla a mano entre los dos colores del tema */
const mezcla = (t, a, b) => { const p = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)), x = p(a), y = p(b); return `rgb(${x.map((q, i) => Math.round(q + (y[i] - q) * t)).join()})` };

export async function abrir(id) {
  const a = D.porId.get(id); if (!a) return; const url = (location.hash.split('/')[0] || '#hoy') + '/' + id; if (fic.open || enFicha()) history.replaceState(history.state, '', url); else history.pushState({ ficha: 1 }, '', url);
  abierta = id; if (!fic.open) fic.showModal();
  const i = D.acts.indexOf(a), pre = D.acts[i - 1], sig = D.acts[i + 1];
  const cif = [['Tiempo', hm(a.m)], a.b - a.m > 30 && ['Tiempo de meta', reloj(a.b)], a.km && ['Distancia', nf(a.km, 2) + ' km'], ritmo(a) && [a.f === 'bici' ? 'Velocidad' : 'Ritmo', ritmo(a)], a.d && ['Desnivel', nf(a.d) + ' m'], a.v && ['Potencia media', nf(a.v[0]) + ' W'], a.p && ['Pulso medio', a.p + ' ppm'], a.x && ['Pulso máximo', a.x + ' ppm'], a.c && ['Calorías', nf(a.c)], a.l && ['Carga', nf(a.l)]].filter(Boolean);
  const par = D.acts.filter(b => b.s === a.s && b.t < a.t).slice(-10), mm = f => par.length > 3 ? suma(par, f) / par.length : 0, comp = [['tiempo', a.m, mm(b => b.m)], ['carga', a.l, mm(b => b.l)]].filter(q => q[2] && Math.abs(q[1] / q[2] - 1) > .08).map(([n, v, w]) => { const q = nf(Math.abs(v / w - 1) * 100); if (v >= 2 * w) return `${n === 'tiempo' ? 'Dura' : 'La carga es'} ${nf(v / w, 1)} veces`; return n === 'tiempo' ? `Un ${q}\u00a0% más ${v > w ? 'larga' : 'corta'} que` : `Con un ${q}\u00a0% ${v > w ? 'más' : 'menos'} de carga que` }).slice(0, 1), alto = especial(a);
  const dp = delPlan(a), foco = $$('[data-ir]', fic).indexOf(document.activeElement);
  pon(fic, h`<div class="fcab"><div><button class="plano" data-ir="${pre?.id}" ${pre ? '' : h`disabled`} aria-label="Actividad anterior">&lsaquo;<span> Anterior</span></button><button class="plano" data-ir="${sig?.id}" ${sig ? '' : h`disabled`} aria-label="Actividad siguiente"><span>Siguiente </span>&rsaquo;</button></div><div><button class="plano" data-comparte>Compartir</button><button class="plano" data-cierra>Cerrar</button></div></div>
<div class="fcu"><p class="gris">${dep(a.s)} · ${fecha(a.t)}, ${a.t.slice(11)}${equipo(a.g) ? ` · ${equipo(a.g)}` : ''}${a.b != null ? ' · con dorsal' : ''}</p><h2>${a.n || dep(a.s)}</h2><dl class="cifras">${cif.map(c => h`<div><dt>${c[0]}</dt><dd>${c[1]}</dd></div>`)}</dl>${alto.length ? h`<p class="alto">${alto.join('. ')}.</p>` : ''}${comp.length ? h`<p class="nota" style="margin-top:${alto.length ? 4 : 18}px">${comp[0]} la media de tus ${par.length} anteriores del mismo deporte.</p>` : ''}${dp ? h`<p class="nota" style="margin-top:${alto.length || comp.length ? 4 : 18}px">Del plan: ${dp.n}, ${hm(dp.m * 60)} previstos.</p>` : ''}<div id="como"></div><div class="compartir" hidden></div><div id="det"><p class="cargando">Cargando el detalle</p></div></div>`);
  como(a); fic.scrollTop = 0; $$('[data-ir]', fic)[foco]?.focus();
  fic.onclick = e => { const b = e.target.closest('[data-ir]'); if (b) return abrir(b.dataset.ir); if (e.target.closest('[data-cierra]')) fic.close(); if (e.target.closest('[data-comparte]')) comparte(a) };
  let d; try { d = await api('/api/actividad/' + encodeURIComponent(id)) } catch (e) { return pon('#det', h`<p class="cargando">${e.message}</p>`) }
  if (!$('[data-ir]', fic) || location.hash.split('/')[1] !== id) return;
  detalle(a, d);
}

/* Cómo te fue, con tus palabras. Se guarda como una corrección: solo está aquí, y nunca sale en la imagen de compartir. */
const ANIMO = ['Mal', 'Regular', 'Bien', 'Genial'];
function como(a, borrador) {
  const [v, t, k] = a.w || [0, '', 0], el = $('#como', fic), edita = borrador != null, tenia = el.contains(document.activeElement) && document.activeElement.dataset.an;
  pon(el, h`<div class="como"><span id="comot">¿Cómo te fue?</span><div class="modos" role="group" aria-labelledby="comot">${ANIMO.map((n, i) => h`<button data-an="${i + 1}" aria-pressed="${v === i + 1}">${n}</button>`)}</div>${edita ? '' : h`<button class="plano" data-nota>${t ? 'Cambiar la nota' : 'Añadir una nota'}</button>`}</div>${edita ? h`<form class="form"><label>Nota<textarea name="nota" maxlength="1000" rows="3">${borrador}</textarea></label><button class="boton lleno">Guardar</button><button class="boton" type="button" data-deja>Cancelar</button></form>` : t ? h`<p class="mia">${t}</p>` : ''}`);
  if (tenia) $(`[data-an="${tenia}"]`, el).focus();
  const guarda = async (c, w, sigue) => { const [f, id] = a.o[k] || a.o[0]; try { await api('/api/correccion', { fuente: f, id, cambios: c }); a.w = w[0] || w[1] ? [...w, k] : undefined; if ($('#como', fic) === el) { como(a, sigue ? $('textarea', el)?.value : null); if ('nota' in c) $('[data-nota]', el).focus() } dispatchEvent(new Event('folgo-datos')) } catch (e) { avisar(e.message) } };
  el.onclick = e => { const b = e.target.closest('[data-an]'); if (b) { const n = +b.dataset.an === v ? 0 : +b.dataset.an; return guarda({ animo: n || null }, [n, t], true) } if (e.target.closest('[data-nota]')) { como(a, t); $('textarea', el).focus() } if (e.target.closest('[data-deja]')) { como(a); $('[data-nota]', el).focus() } };
  if (edita) $('form', el).onsubmit = e => { e.preventDefault(); const n = $('textarea', el).value.trim(); guarda({ nota: n || null }, [v, n]) };
}
/* han llegado datos nuevos con la ficha abierta: la nota se pone al día, salvo que se esté escribiendo */
export const repasa = () => { const a = fic.open && D.porId.get(abierta); if (a && $('#como', fic) && !$('#como form', fic)) como(a) };

/* Lo que tuvo de especial: una marca o la más larga en mucho tiempo. Si no hay nada, no se dice nada. */
const DIS = { '400m': '400 m', '1K': 'kilómetro', '1 mile': 'milla', '5K': '5 km', '10K': '10 km', '15K': '15 km', 'Half-Marathon': 'media maratón', Marathon: 'maratón' };
const UNA = { correr: ['Tu carrera', 'a'], caminar: ['Tu caminata', 'a'], bici: ['Tu salida en bici', 'a'], agua: ['Tu sesión en el agua', 'a'], raqueta: ['Tu partido', 'o'], fuerza: ['Tu sesión de gimnasio', 'a'], suave: ['Tu sesión', 'a'] };
function especial(a) {
  const o = Object.entries(D.esfuerzos).map(([k, l]) => [k, l.findIndex(q => q[1] === a.id), l]).filter(q => q[1] >= 0 && (q[1] || q[2].length > 1 || q[0].includes('Marathon'))).reverse().sort((x, y) => x[1] - y[1]).slice(0, 2).map(([k, i, l]) => l.length < 2 ? `${k === 'Marathon' ? 'Maratón' : 'Media maratón'} en ${reloj(l[0][0])}` : `Tu ${i ? `${i + 1}.${k === '1 mile' || k === 'Half-Marathon' ? 'ª' : i === 2 ? 'er' : 'º'} ` : ''}mejor ${DIS[k]}, ${reloj(l[i][0])}`);
  const u = UNA[a.f], f = a.km ? b => b.km : b => b.m, antes = D.acts.filter(b => b.f === a.f && b.t < a.t);
  if (u && antes.length > 4) { const b = antes.findLast(b => f(b) >= f(a)), d = b && num(a.t) - num(b.t); if (!b) o.unshift(`${u[0]} más larg${u[1]} hasta entonces`); else if (d >= 60 && antes.length - 1 - antes.indexOf(b) >= 4) o.unshift(`${u[0]} más larg${u[1]} desde ${MESL[b.t.slice(5, 7) - 1]}${b.t.slice(0, 4) === a.t.slice(0, 4) ? '' : ' de ' + b.t.slice(0, 4)}`) }
  return o.slice(0, 2);
}
const MESL = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
/* El FTP que sale de lo que acabas de hacer. En una prueba, el 75 % del mejor minuto de la rampa o el 95 % de los mejores 20 min;
   en cualquier otra salida, solo si esos 20 min demuestran que el que tienes puesto se ha quedado corto. */
function ftpDe(a) {
  if (!a.v || num(HOY) - num(a.t) > 42) return null; const prueba = /\bftp\b|ramp test/i.test(`${a.n} ${delPlan(a)?.n || ''}`), rampa = prueba && a.v[1] * .75, largo = (a.v[3] || 0) * .95;
  const w = Math.round(Math.max(rampa, largo)); return w >= 50 && w <= 600 && (prueba || w > (D.ftp || 0)) ? { w, prueba, de: rampa > largo ? `El 75\u00a0% de tu mejor minuto, ${nf(a.v[1])} W` : `El 95\u00a0% de tus mejores 20 minutos, ${nf(a.v[3])} W` } : null;
}
function vatios(a) {
  if (!a.v) return ''; const kg = porKilo(a.t), F = ftpEn(a.t), f = ftpDe(a), otras = D.acts.filter(b => b.v && b.t < a.t), filas = VENTANAS.map((n, i) => [n, a.v[i + 1], otras.length && Math.max(...otras.map(b => b.v[i + 1] || 0))]).filter(q => q[1]);
  if (!filas.length) return '';
  return h`<section><div class="cab"><h3>Tus mejores vatios</h3>${F ? h`<span class="gris">tu FTP ${F === D.ftp ? 'es' : 'era'} ${nf(F)} W</span>` : ''}</div><table><tbody>${filas.map(([n, w, antes]) => h`<tr><td>${n}${antes && w > antes ? h`<span class="dif">tu mejor marca, ${nf(w - antes)} W más</span>` : ''}</td><td class="n"><b>${nf(w)} W</b></td>${kg ? h`<td class="n gris">${nf(w / kg, 1)} W/kg</td>` : ''}${F ? h`<td class="n gris">${nf(w / F * 100)}\u00a0% del FTP</td>` : ''}</tr>`)}</tbody></table>${f ? h`<div class="como ftp"><span>${f.de}, da un FTP de <b>${nf(f.w)} W</b>.${f.w === D.ftp ? ' Es el que tienes puesto.' : f.prueba || !D.ftp ? '' : ' Más que el que tienes puesto.'}</span>${f.w === D.ftp ? '' : h`<button class="boton lleno" data-ftp="${f.w}">Usar ${nf(f.w)} W</button>`}</div>` : ''}</section>`;
}

/* Los vatios que pedía el plan en cada momento, contando desde que empieza la grabación. */
function pedido(a, s) {
  const p = delPlan(a)?.p, w = ftpEn(a.t); if (!p?.length || !w) return null; let i = 0, x = 0;
  return s.time.map(t => { while (i < p.length && t >= x + p[i][0]) x += p[i++][0]; return i < p.length ? Math.round((p[i][1] + (p[i][2] - p[i][1]) * (t - x) / p[i][0]) * w / 100) : null });
}

/* La primera mitad del tiempo contra la segunda. Con mucha cuesta la comparación engaña: se enseñan las cifras y no se opina. */
function mitades(a, s) {
  const W = a.f === 'bici' && s?.watts?.some(w => w) && s.watts, V = W || s?.velocity_smooth; if (!['correr', 'bici'].includes(a.f) || a.m < 2400 || !s?.heartrate || !V || !W && !a.km) return '';
  // con vatios, sin el calentamiento ni la vuelta a la calma: el pulso tarda en bajar y parecería cansancio
  const T0 = W ? 600 : 0, T = s.time.at(-1) - (W ? 480 : 0), q = [0, 1].map(() => [0, 0, 0, 0]); s.time.forEach((t, i) => { const dt = i ? t - s.time[i - 1] : 0, v = V[i], g = q[+(t > (T0 + T) / 2)]; if (dt <= 0 || dt > 60 || t < T0 || t > T || !(v > .4)) return; g[0] += v * dt; g[1] += dt; if (s.heartrate[i]) { g[2] += s.heartrate[i] * dt; g[3] += dt } });
  if (q.some(g => g[1] < 600 || g[3] < 600)) return ''; const [x, y] = q.map(g => [g[0] / g[1], g[2] / g[3]]), c = (y[0] / y[1]) / (x[0] / x[1]) - 1;
  return h`<section><div class="cab"><h3>Primera mitad y segunda</h3>${(W ? Math.abs(y[0] / x[0] - 1) < .1 : a.d < 12 * a.km) ? h`<span class="gris">${c < -.05 ? `rendiste un ${nf(-c * 100)}\u00a0% menos por latido` : c > .03 ? 'acabaste mejor que empezaste' : 'aguantaste bien'}</span>` : ''}</div><table><thead><tr><td></td><th class="n">${W ? 'Potencia' : a.f === 'bici' ? 'Velocidad' : 'Ritmo'}</th><th class="n">Pulso</th></tr></thead><tbody>${[x, y].map(([v, p], i) => h`<tr><td>${i ? 'Segunda' : 'Primera'}</td><td class="n">${W ? nf(v) + ' W' : a.f === 'bici' ? nf(v * 3.6, 1) + ' km/h' : reloj(1000 / v) + ' /km'}</td><td class="n">${nf(p)} ppm</td></tr>`)}</tbody></table></section>`;
}

/* 3 series iguales se leen mejor como «3 × 10 · 35 kg» que repetidas */
const series = s => { const t = s.map(([p, r, d]) => `${r || ''}${r && d ? ' en ' : ''}${d ? d + ' s' : ''}${p ? ` · ${nf(p, 1)} kg` : ''}`), o = []; t.forEach(x => o.at(-1)?.[1] === x ? o.at(-1)[0]++ : o.push([1, x])); return o.map(([n, x]) => h`<span class="serie">${n} × ${x}</span>`) };
/* este ejercicio frente a la vez anterior */
function frente(n, ss, dia) {
  const l = sesiones(n), antes = l.filter(q => q[0] < dia); if (!antes.length) return 'primera vez'; const [c, u] = medida(l), ult = antes.at(-1), v = Math.max(...ss.map(s => c === 1 ? s[0] : c === 4 ? s[2] : s[1])), r = Math.max(0, ...ss.filter(s => s[0] === v).map(s => s[1])), dif = v - (ult[c] || 0), mas = q => `${nf(Math.abs(q), 1)} ${u} ${q > 0 ? 'más' : 'menos'}`;
  const mejor = Math.max(...antes.map(q => q[c] || 0)); if (v > mejor) return `nueva marca, ${mas(v - mejor)}`;
  return dif ? `${mas(dif)} que el ${corta(ult[0])}` : c === 1 && r !== ult[2] ? `mismo peso, ${Math.abs(r - ult[2])} rep. ${r > ult[2] ? 'más' : 'menos'} que el ${corta(ult[0])}` : `igual que el ${corta(ult[0])}`;
}
/* La ruta para llevarla en el reloj o pasársela a alguien. Sin hora ni pulso. */
function gpx(a, pts, alt) {
  const n = (a.n || dep(a.s)).replace(/[\x00-\x1f\ufffe\uffff]/g, ' ');
  baja(new Blob([String(h`<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="Folgo" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>${n}</name><trkseg>${pts.map((p, i) => h`<trkpt lat="${p[0].toFixed(6)}" lon="${p[1].toFixed(6)}">${alt?.[i] != null ? h`<ele>${alt[i]}</ele>` : ''}</trkpt>`)}</trkseg></trk></gpx>`)], { type: 'application/gpx+xml' }), `${a.t.slice(0, 10)} ${n.replace(/[\\/:*?"<>|]/g, '').trim().slice(0, 60)}.gpx`);
}
const kilos = e => { const v = suma(e, q => suma(q[1], s => s[0] * s[1])); return v ? `${nf(v)} kg movidos` : '' };
const puesto = (v, id) => { const o = v.slice().sort((x, y) => x[2] / x[3] - y[2] / y[3]), k = o.findIndex(q => q[0] === id) + 1; return `${v.length} veces; esta es ${k === 1 ? 'la más rápida' : k === v.length ? 'la más lenta' : `la ${k}.ª más rápida`}` };

const CAMPO = [['nombre', 'el nombre'], ['deporte', 'el deporte'], ['seg', 'el tiempo'], ['km', 'la distancia'], ['kcal', 'las calorías']], y = l => new Intl.ListFormat('es').format(l);
function detalle(a, d) {
  const s = d.series, virtual = a.s.startsWith('Virtual'), pts = s?.latlng?.length > 1 ? aMundo(s.latlng) : d.traza ? aMundo(decodificar(d.traza)) : null; a.pts = pts; a.cortes = pts && saltos(pts, a.km); const sinGps = s?.latlng?.length > 1 ? huecos(pts) : new Set();
  // sin GPS, la distancia se escribe de golpe al final: el total vale, pero no dice nada de cada tramo
  const golpe = s?.distance?.some((q, i, l) => q - l[i - 1] > l.at(-1) / 2), porKm = a.km && !golpe;
  const vel = s?.velocity_smooth, esBici = a.f === 'bici', suav = (v, k = 4) => v.map((_, i) => { const w = v.slice(Math.max(0, i - k), i + k + 1); return suma(w, q => q || 0) / w.length });
  // mientras el GPS estuvo perdido no se sabe el ritmo: ni «parado» antes del salto ni un pico al darlo
  const perdido = new Set([...sinGps].flatMap(i => { const l = [i]; for (let j = i - 1; j >= 0 && pts[j][0] === pts[i - 1][0] && pts[j][1] === pts[i - 1][1]; j--) l.push(j); return l }));
  const ritmo = vel?.map((_, i) => { if (perdido.has(i)) return null; let n = 0, t = 0; for (let j = Math.max(0, i - 4); j <= Math.min(vel.length - 1, i + 4); j++) if (!perdido.has(j)) { n++; t += vel[j] || 0 } return t / n * (esBici ? 3.6 : 1) });
  const capas = s ? [s.heartrate && ['Pulso', s.heartrate, 'var(--correr)', q => nf(q) + ' ppm'], vel && porKm && [esBici ? 'Velocidad' : 'Ritmo', ritmo, 'var(--raqueta)', esBici ? q => nf(q, 1) + ' km/h' : q => q > .4 ? reloj(1000 / q) + ' /km' : 'parado'], s.altitude && ['Altitud', s.altitude, 'var(--caminar)', q => nf(q) + ' m'], s.watts?.some(w => w) && ['Potencia', suav(s.watts), 'var(--fuerza)', q => nf(q) + ' W']].filter(Boolean) : []; if (esBici && capas.at(-1)?.[0] === 'Potencia') capas.unshift(capas.pop());      // con medidor, es lo que más dice
  const plan = s?.watts?.some(w => w) && pedido(a, s), mx = D.pulso.max, Z = [['Muy suave', 0, .6], ['Suave', .6, .7], ['Medio', .7, .8], ['Fuerte', .8, .9], ['Máximo', .9, 9]], zt = Z.map(() => 0);
  if (s?.heartrate) s.heartrate.forEach((p, i) => { const dt = i ? s.time[i] - s.time[i - 1] : 0; if (p && dt < 300) zt[Z.findIndex(z => p / mx >= z[1] && p / mx < z[2])] += dt });
  const zT = suma(zt, x => x), pq = d.parciales.filter(p => p[0] > 200), vq = pq.map(p => p[0] / p[1]), pm = Math.max(...vq.filter((_, i) => pq[i][0] > 900 || pq.length < 2)), pn = Math.min(...vq);
  const co = d.coche || [], cm = suma(co, q => q[2]) / 1000, cs = suma(co, q => q[1] - q[0]), mm = q => Math.round(q / 60), cam = CAMPO.filter(c => d.corregido.some(q => q[2].includes(c[0]))).map(c => c[1]);
  pon('#det', h`${co.length ? h`<section class="aviso"><h3>Parece que hay un tramo en coche</h3><p class="nota">Va ${y(co.map(q => `del minuto ${mm(q[0])} al ${mm(q[1])}, ${nf(q[2] / 1000, 1)} km a ${nf(q[2] / (q[1] - q[0]) * 3.6)} km/h`))}. Si lo quitas, dejan de contar esos kilómetros y minutos, y tampoco salen en el mapa. En Strava queda como estaba.</p><div class="acciones">${a.km - cm > .1 && a.m - cs > 60 ? h`<button class="boton lleno" data-sincoche>Quitar esos ${nf(cm, 1)} km</button>` : ''}<button class="boton" data-vale>Está bien así</button></div></section>` : ''}${pts ? h`<section><div class="cab"><h3>${virtual ? 'Ruta virtual' : 'Ruta'}</h3>${capas.length && s.latlng ? h`<div class="modos" id="capa">${capas.slice(0, 3).map((c, i) => h`<button data-c="${i}" aria-pressed="${!i}">${c[0]}</button>`)}</div>` : ''}</div><div id="fmapa"></div>${[...sinGps].some(i => !a.cortes.has(i)) ? h`<p class="nota">La línea de puntos une ${d.corregido.some(q => q[2].includes('sincoche')) ? 'los trozos que quedan sin el coche o sin GPS' : 'los sitios entre los que el reloj se quedó sin GPS'}.</p>` : ''}<p class="gpx"><button class="boton" data-gpx>Descargar la ruta (GPX)</button>${a.f === 'bici' && s?.distance && s.altitude ? h`<label class="alrod">Al rodillo<select data-rod><option value="">elige cuánto</option>${[45, 60, 90, 120, 150].filter(v => v * 60 < a.m).map(v => h`<option value="${v}">${v} min</option>`)}<option value="0">entera, ${hm(a.m)}</option></select></label>` : ''}${virtual ? '' : h`<span class="nota">El GPX lleva el recorrido entero, también de dónde sales.</span>`}</p></section>` : ''}
${capas.length ? h`<section>${capas.map((c, i) => h`<div class="cab" style="margin:${i ? 16 : 0}px 0 2px"><h3>${c[0]}</h3></div>${c[0] === 'Potencia' && plan ? leyenda([{ n: 'Lo que hiciste', color: c[2], tipo: 'linea' }, { n: 'Lo que pedía el plan', color: 'var(--tinta)', tipo: 'linea', raya: true }]) : ''}<div id="c${i}" class="graf"></div>`)}</section>` : d.aviso ? h`<section><p class="nota">${d.aviso}</p></section>` : ''}
${vatios(a)}
${d.ejercicios.length ? h`<section><div class="cab"><h3>Ejercicios</h3><span class="gris">${kilos(d.ejercicios)}</span></div><table class="ejs"><tbody>${d.ejercicios.map(([n, s]) => h`<tr><td>${n}<span class="dif">${frente(n, s, a.t.slice(0, 10))}</span></td><td class="n parte">${series(s)}</td></tr>`)}</tbody></table></section>` : ''}
${d.veces.length ? h`<section><div class="cab"><h3>Esta ruta, en minutos</h3><span class="gris">${puesto(d.veces, a.id)}</span></div><div id="veces"></div></section>` : ''}
${zT ? h`<section><div class="cab"><h3>Zonas de pulso</h3><span class="gris">${zT > a.m * 1.03 + 60 ? 'paradas incluidas, ' : ''}sobre un máximo de ${mx} ppm</span></div><ul class="zonas">${Z.map((z, i) => h`<li><span>${z[0]}</span><div class="barra"><i style="width:${zt[i] / zT * 100}%"></i></div><span>${hm(zt[i])}</span></li>`)}</ul></section>` : ''}
${pq.length > 1 && porKm && !(virtual && esBici) ? h`<section><h3 style="margin-bottom:8px">Kilómetro a kilómetro</h3><ul class="zonas kms">${pq.map((p, i) => h`<li class="${vq[i] === pm ? 'mejor' : ''}"><span>${p[0] > 990 ? i + 1 : nf(i + p[0] / 1000, 1)}</span><div class="barra"><i style="width:${Math.min(100, 15 + (vq[i] - pn) / (pm - pn || 1) * 85)}%;background:var(--raqueta)"></i></div><span>${esBici ? nf(vq[i] * 3.6, 1) + ' km/h' : reloj(1000 / vq[i])}</span><span class="gris">${p[2] ? nf(p[2]) + ' ppm' : ''}</span></li>`)}</ul></section>` : ''}${golpe ? '' : mitades(a, s)}
<section><div class="cab"><h3>De dónde sale</h3>${d.origenes.length > 1 ? h`<span class="gris">${d.origenes.length} registros unidos</span>` : ''}</div><div class="desliza"><table><thead><tr><th>Fuente</th><th class="n">Inicio</th><th class="n">Tiempo</th><th class="n">Km</th><th class="n">Pulso</th><th class="n">Kcal</th></tr></thead><tbody>${d.origenes.map(o => h`<tr><td>${FU[o.fuente] || o.fuente} <span class="gris">${o.aparato === 'Development' ? '' : o.aparato || ''}</span>${o.fuente === 'strava' ? h` <a class="strava" target="_blank" rel="noopener" href="https://www.strava.com/activities/${o.id}">View on Strava</a>` : ''}${o.sigue ? h`<span class="dif">siguió grabando</span>` : ''}</td><td class="n">${o.inicio.slice(11, 16)}</td><td class="n">${reloj(o.seg)}</td><td class="n">${o.km ? nf(o.km, 2) : ''}</td><td class="n">${o.pulso || ''}</td><td class="n">${o.kcal ? nf(o.kcal) : ''}</td></tr>`)}</tbody></table></div></section>
<section>${d.corregido.length ? h`<div class="como" style="margin:0 0 16px"><span>${[d.corregido.some(q => q[2].includes('sincoche')) && 'Has quitado el tramo en coche.', cam.length && `Has cambiado a mano ${y(cam)}.`].filter(Boolean).join(' ')}</span><button class="boton" data-original>Volver a lo original</button></div>` : ''}<details><summary>Corregir esta actividad</summary><p class="nota" style="margin:8px 0 14px">Solo cambia aquí; en Strava queda como estaba.</p><form class="form"><label>Nombre<input name="nombre" maxlength="200" value="${a.n}"></label><label>Deporte<select name="deporte">${Object.entries({ [a.s]: dep(a.s), ...DEP }).map(([k, n]) => h`<option value="${k}" ${k === a.s ? h`selected` : ''}>${n}</option>`)}</select></label><label>Minutos<input name="min" type="number" min="1" step="1" value="${Math.round(a.m / 60)}" style="width:100px"></label><label>Km<input name="km" type="number" min="0" step="any" value="${a.km || ''}" style="width:100px"></label><label>Kcal<input name="kcal" type="number" min="0" value="${a.c || ''}" style="width:100px"></label><button class="boton lleno">Guardar</button>${conDorsal(a.f) ? h`<button class="boton" type="button" data-dorsal>${a.b != null ? 'No fue con dorsal' : 'Fue con dorsal'}</button>` : ''}<button class="boton rojo" type="button" data-oculta>Ocultar</button></form></details></section>`);
  const otra = async () => { await alCambiar(); if (location.hash.startsWith('#datos')) abrir(a.id) };     // en las demás páginas, repintar ya vuelve a abrir la ficha
  const [fu, fid] = a.o[0], manda = async (c, t) => { try { await api('/api/correccion', { fuente: fu, id: fid, cambios: c }); avisar(t); if (c.oculta) { await alCambiar(); fic.close() } else await otra() } catch (e) { avisar(e.message) } };
  $('#det form').onsubmit = e => { e.preventDefault(); const v = Object.fromEntries(new FormData(e.target)), c = {}; if (v.nombre && v.nombre !== a.n) c.nombre = v.nombre; if (v.deporte !== a.s) c.deporte = v.deporte; if (+v.min && +v.min !== Math.round(a.m / 60)) c.seg = v.min * 60; if (+v.km !== a.km) c.km = +v.km; if (+v.kcal && +v.kcal !== a.c) c.kcal = +v.kcal; Object.keys(c).length ? manda(c, 'Guardado.') : avisar('No has cambiado nada.') };
  if (d.corregido.length) $('[data-original]', fic).onclick = async e => { e.target.disabled = true; try { for (const [f, id, ks] of d.corregido) await api('/api/correccion', { fuente: f, id, cambios: Object.fromEntries(ks.map(k => [k, null])) }); avisar('Vuelve a estar como llegó.'); await otra() } catch (x) { e.target.disabled = false; avisar(x.message) } };
  if (co.length) { const q = $('[data-sincoche]', fic); if (q) q.onclick = () => manda({ sincoche: true }, 'Quitado. Puedes volver a lo original aquí mismo.'); $('[data-vale]', fic).onclick = () => manda({ vista: true }, 'Se queda como está.') }
  const qd = $('[data-dorsal]', fic); if (qd) qd.onclick = async () => { try { await api('/api/ajustes', { dorsales: a.o.map(o => [...o, a.b == null]) }); avisar(a.b == null ? 'Apuntada en Récords, con tus otras pruebas.' : 'Quitada de tus pruebas.'); await otra() } catch (e) { avisar(e.message) } };
  const qf = $('[data-ftp]', fic); if (qf) qf.onclick = async () => { qf.disabled = true; try { avisar(`${await ponFtp(+qf.dataset.ftp)} En MyWhoosh ponlo tú.`); await otra() } catch (e) { qf.disabled = false; avisar(e.message) } };
  $('[data-oculta]', fic).onclick = () => manda({ oculta: true }, 'Oculta. Puedes recuperarla en Datos.');
  const ro = $('[data-rod]', fic); if (ro) ro.onchange = () => { if (ro.value) bajaRuta(a, s, +ro.value); ro.value = '' };
  if (pts) $('[data-gpx]', fic).onclick = () => gpx(a, s?.latlng?.length > 1 ? s.latlng : decodificar(d.traza), s?.latlng?.length > 1 && s.altitude);
  let M; const pinta = i => { const v = capas[i][1], o = v.filter(q => q).slice().sort((x, y) => x - y), lo = o[Math.floor(o.length * .05)], hi = o[Math.floor(o.length * .95)], ca = color('raqueta'), cb = color('correr'); M.rutas[0].tramos = v.map(q => mezcla(Math.max(0, Math.min(1, (q - lo) / (hi - lo || 1))), ca, cb)); M.pinta() };
  if (pts) { M = new Mapa($('#fmapa'), { fijo: true, virtual }); M.rutas = [{ f: a.f, pts, cortes: a.cortes, huecos: sinGps }]; M.encuadra(M.rutas); if (s?.latlng && capas.length) { pinta(0); $('#capa').onclick = e => { const b = e.target.closest('button'); if (b) { $$('button', b.parentNode).forEach(q => q.setAttribute('aria-pressed', q === b)); pinta(+b.dataset.c) } } } }
  if (d.veces.length) bloque($('#veces'), { titulo: 'Tiempo en cada vez', alto: 150, x: d.veces.map(v => corta(v[1])), rotulo: i => fecha(d.veces[i][1]), fmt: q => hm(q * 60), eje: q => nf(q), alPulsar: i => d.veces[i][0] !== a.id && abrir(d.veces[i][0]),
    series: [{ n: 'Otras veces', color: 'var(--linea2)', tipo: 'barra', y: d.veces.map(v => v[0] === a.id ? 0 : v[2] / 60) }, { n: 'Esta', color: `var(--${a.f})`, tipo: 'barra', y: d.veces.map(v => v[0] === a.id ? v[2] / 60 : 0) }] });
  if (capas.length) {
    const km = s.distance && porKm && !virtual, fin = km ? s.distance.at(-1) / 1000 : s.time.at(-1) / 60, cadaU = (km ? [.5, 1, 2, 5, 10, 20, 50] : [1, 5, 10, 15, 30, 60]).find(k => fin / k <= 6) || 120;
    const marcas = Array.from({ length: Math.ceil(fin / cadaU) - 1 }, (_, i) => (i + 1) * cadaU).map(v => [(km ? s.distance : s.time).findIndex(q => q >= v * (km ? 1000 : 60)), km ? nf(v, 1) + ' km' : `${v} min`]);
    const x = s.time.map((t, i) => km ? nf(s.distance[i] / 1000, 1) : reloj(t));
    capas.forEach((c, i) => graf($('#c' + i), { titulo: c[0], alto: 130, x, marcas, libre: true, hueco: c[1] === ritmo ? 1 : 99, eje: c[0] === 'Ritmo' ? q => q > .4 ? reloj(1000 / q) : '' : q => nf(q, 1), rotulo: k => km ? `${nf(s.distance[k] / 1000, 2)} km · ${reloj(s.time[k])}` : reloj(s.time[k]), alPasar: k => { if (M && s.latlng) { M.punto = k == null ? null : pts[k]; M.pide() } }, series: [{ n: c[0], color: c[2], y: c[1].map(q => q || (c[0] === 'Pulso' ? null : q)), tipo: c[0] === 'Altitud' ? 'area' : 'linea', fmt: c[3] }, c[0] === 'Potencia' && plan && { n: 'Plan', color: 'var(--tinta)', y: plan, tipo: 'linea', raya: true, fmt: c[3] }].filter(Boolean) }));
  }
}

/* Imagen vertical para historias. Lleva la forma de la ruta, nunca el mapa ni la dirección. */
function comparte(a) {
  const c = document.createElement('canvas'); c.width = 1080; c.height = 1920; const g = c.getContext('2d'), F = 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif', col = color(a.f);
  g.fillStyle = '#101214'; g.fillRect(0, 0, 1080, 1920); g.lineJoin = g.lineCap = 'round';
  if (a.pts) { const xs = a.pts.map(p => p[0]), ys = a.pts.map(p => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), k = Math.min(800 / (x1 - x0 || 1e-9), 800 / (y1 - y0 || 1e-9)), dx = 540 - (x0 + x1) / 2 * k, dy = 700 - (y0 + y1) / 2 * k; g.strokeStyle = col; g.lineWidth = 16; g.beginPath(); a.pts.forEach((p, i) => i && !a.cortes.has(i) ? g.lineTo(p[0] * k + dx, p[1] * k + dy) : g.moveTo(p[0] * k + dx, p[1] * k + dy)); g.stroke() }
  else { const l = D.acts.filter(b => b.f === a.f && b.t <= a.t).slice(-60), mx = Math.max(...l.map(b => b.m)); l.forEach((b, i) => { const t = i / 60 * 2 * Math.PI, r = 180 + b.m / mx * 220; g.strokeStyle = b === a ? '#fff' : col; g.lineWidth = b === a ? 22 : 14; g.beginPath(); g.moveTo(540 + 170 * Math.sin(t), 700 - 170 * Math.cos(t)); g.lineTo(540 + r * Math.sin(t), 700 - r * Math.cos(t)); g.stroke() }) }
  g.fillStyle = '#f1f2f3'; let tam = 92; const n = a.n || dep(a.s); do g.font = `720 ${tam -= 4}px ${F}`; while (g.measureText(n).width > 920 && tam > 44); g.fillText(n, 80, 1330, 920);
  g.fillStyle = '#a0a5ab'; g.font = `400 40px ${F}`; g.fillText(`${dep(a.s)} · ${fecha(a.t)}`, 80, 1400);
  [['Tiempo', hm(a.m)], a.km ? ['Distancia', nf(a.km, 1) + ' km'] : ['Calorías', nf(a.c)], a.km ? [a.f === 'bici' ? 'Velocidad' : 'Ritmo', ritmo(a)] : ['Carga', nf(a.l)]].forEach(([t, v], i) => { const x = 80 + i * 320; g.fillStyle = '#f1f2f3'; g.font = `680 62px ${F}`; g.fillText(v, x, 1580, 290); g.fillStyle = '#a0a5ab'; g.font = `400 34px ${F}`; g.fillText(t, x, 1632) });
  g.fillStyle = '#f1f2f3'; g.font = `720 48px ${F}`; g.fillText('folgo', 80, 1800);
  const el = $('.compartir', fic); el.hidden = false; pon(el, h`<section><p class="nota" style="margin-bottom:14px">Lista para una historia. Lleva la forma de la ruta sin mapa, pulso ni hora.</p><button class="boton lleno">Compartir imagen</button></section>`); $('section', el).prepend(c);
  $('button', el).onclick = () => comparteLienzo(c, 'folgo.png');
  el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
