import { h, pon, $, $$, api, num, iso, HOY, NHOY, ds, lunes, fecha, corta, nf, hm, suma, FAM, SEM, baja, avisar, plural } from './util.js';
import { D, forma } from './paginas.js';
import { bloque } from './graficas.js';
import { ics, zwo, rutaZwo, cargaDe, proyecta } from './rodillo.js';

/* Un plan son bloques (fases), sesiones con su día y unas reglas. Los tramos de bici van en % del FTP: [segundos, desde, hasta, cadencia, texto]. */
const cum = () => { let q; return () => q ||= (D.plan ? cumplidas(D.plan.s) : new Map()) };
let hechas = cum(), de, abre = new Set();
/* Qué actividad cumple cada sesión: primero la del mismo día; si no, otra de ese deporte en la misma semana que no cuente ya para otra. */
function cumplidas(s) {
  s = s.filter(x => !x.e); const r = new Map(), libres = new Set(D.acts.filter(a => a.t.slice(0, 10) >= s[0].d)), busca = (x, vale) => { for (const a of libres) if (a.f === x.f && a.m >= Math.min(2400, x.m * 30) && vale(num(a.t), num(x.d))) { r.set(x, a); libres.delete(a); return } };
  s.forEach(x => busca(x, (a, b) => a === b)); s.forEach(x => r.has(x) || busca(x, (a, b) => lunes(a) === lunes(b))); return r;
}
const listo = () => { if (de !== D) { de = D; hechas = cum() } return hechas() };
const deSemana = l => D.plan.s.filter(x => lunes(num(x.d)) === l);
const bloqueDe = d => D.plan.b.findLast(b => b.d <= d);
const limpio = s => s.replace(/[\\/:*?"<>|\x00-\x1f]/g, '').trim().slice(0, 60);

const bajaZwo = (n, x, p) => baja(new Blob([zwo(n, x, p)], { type: 'application/xml' }), limpio(n) + '.zwo');

export function bajaRuta(a, s, min) {
  const p = rutaZwo(s, min); if (p.length < 2) return avisar('Esa ruta no tiene altitud para hacer un entreno.');
  bajaZwo(`${a.n || 'Ruta'}${min ? ` ${min} min` : ''}`, `${nf(a.km, 1)} km y ${nf(a.d)} m de subida, pasados a rodillo.`, p); avisar('Descargada. En MyWhoosh se sube desde workout.mywhoosh.com.');
}

const perfil = p => { const T = suma(p, q => q[0]), M = Math.max(110, ...p.map(q => Math.max(q[1], q[2]))); let x = 0; return h`<svg class="perfil" viewBox="0 0 600 70" preserveAspectRatio="none" aria-hidden="true">${p.map(([s, a, b]) => { const w = s / T * 600, X = x; x += w; const m = Math.max(a, b); return h`<path d="M${X.toFixed(1)} 70V${(70 - a / M * 70).toFixed(1)}L${(X + Math.max(.5, w - 1)).toFixed(1)} ${(70 - b / M * 70).toFixed(1)}V70Z" opacity="${m > 100 ? 1 : m > 87 ? .85 : m > 75 ? .62 : .35}"/>` })}</svg>` };
/* Los vatios de un entreno: de dónde a dónde, y cuánto dura lo más fuerte. */
const vatios = p => { const w = q => Math.round(q * D.ftp / 100), M = Math.max(...p.map(q => Math.max(q[1], q[2]))), m = Math.min(...p.map(q => Math.min(q[1], q[2]))); return `De ${w(m)} a ${w(M)} W con tu FTP de ${D.ftp} W. Lo más fuerte dura ${hm(suma(p.filter(q => Math.max(q[1], q[2]) === M), q => q[0]))} en total.` };
const estado = (x, hecho) => x.e ? x.e === 'si' ? 'hecha' : 'saltada' : hecho ? hecho.t.slice(0, 10) === x.d ? h`<button class="enlace" data-abre="${hecho.id}">hecha</button>` : h`<button class="enlace" data-abre="${hecho.id}">hecha el ${SEM[ds(num(hecho.t))]}</button>` : x.d < HOY ? 'sin hacer' : x.d === HOY ? 'hoy' : '';
const fila = (x, e) => h`<li class="${x.d === HOY ? 'hoy' : ''} ${e.has(x) || x.e ? 'ya' : ''}"><details><summary><span class="dia">${SEM[ds(num(x.d))]} ${+x.d.slice(8)}</span><span class="que"><i style="background:var(--${x.f})" title="${FAM[x.f]}"></i><span>${x.n}</span></span><span class="n">${hm(x.m * 60)}</span><span class="n gris est">${estado(x, e.get(x))}</span></summary><div class="dentro">${x.p?.length ? perfil(x.p) : ''}${x.p?.length && D.ftp ? h`<p class="gris">${vatios(x.p)}</p>` : ''}<p>${x.x}</p>${x.si ? h`<p class="cond"><b>Solo si</b> ${x.si}</p>` : ''}${x.p?.length ? h`<p><button class="boton" data-zwo="${D.plan.s.indexOf(x)}">Descargar para el rodillo (.zwo)</button></p>` : ''}${e.has(x) ? '' : h`<p class="mueve" data-i="${D.plan.s.indexOf(x)}">${x.e ? h`<button class="boton" data-e="">Volver a dejarla pendiente</button>` : h`<label>Pasarla al<input type="date" required value="${x.d}"></label><button class="boton" data-mover>Mover</button><button class="boton" data-e="si">Ya la hice</button><button class="boton" data-e="no">Me la salto</button>`}</p>`}</div></details></li>`;
const resto = l => { const v = l.filter(x => x.e !== 'no'); return `${hm(suma(v, x => x.m) * 60)}` };

/* Lo que falta esta semana, día a día, para las barras de Hoy. Lo que depende de una condición no cuenta. */
export const previsto = () => { const e = D.plan && listo(), L0 = lunes(NHOY); return Array.from({ length: 7 }, (_, i) => e && L0 + i >= NHOY ? D.plan.s.filter(x => num(x.d) === L0 + i && !x.e && !x.si && !e.has(x)) : []) };
/* La sesión del plan que cumple una actividad, para su ficha. */
export const delPlan = a => D.plan && [...listo()].find(([, b]) => b === a)?.[0];

/* Lo que aún toca hoy, sin contar lo que depende de una condición. */
export const quedaHoy = () => D.plan ? D.plan.s.filter(x => x.d === HOY && !x.e && !x.si && !listo().has(x)) : [];

/* Adónde lleva el plan si se cumple entero: el fondo de cada día y las semanas que suben más de lo habitual. */
function adonde() {
  const f = forma(), k = f.fondo.findLastIndex(v => v != null), fin = num(D.plan.s.at(-1).d); if (k < 41 || fin - NHOY < 7) return null;
  const e = listo(), S = {}, por = {}; D.acts.forEach(a => { if (num(a.t) > NHOY - 180 && a.m) { const q = S[a.f] ||= [0, 0, 0]; q[0] += a.l; q[1] += a.m; q[2]++ } }); for (const d in S) if (S[d][2] >= 4) por[d] = S[d][0] / S[d][1] * 3600;
  const c = Array(fin - NHOY).fill(0), L0 = lunes(NHOY), sem = new Map(), pon1 = (n, v) => sem.set(lunes(n), (sem.get(lunes(n)) || 0) + v);
  D.acts.forEach(a => { if (num(a.t) >= L0 - 28 && num(a.t) <= NHOY) pon1(num(a.t), a.l) });
  D.plan.s.forEach(x => { const n = num(x.d); if (n < NHOY || x.e || e.has(x)) return; const v = cargaDe(x, por); c[Math.max(0, n - NHOY - 1)] += v; pon1(n, v) });
  // tras una semana suave casi todas parecen una subida: solo cuenta la que además pasa de la más fuerte de esas cuatro
  const r = proyecta(f.fondo[k], f.fatiga[k], c), sube = []; for (let w = L0; w <= fin; w += 7) { const v = [1, 2, 3, 4].map(i => sem.get(w - 7 * i) || 0), m = suma(v, y => y) / 4, q = (sem.get(w) || 0) / m; if (m > 20 && q > 1.3 && sem.get(w) > 1.1 * Math.max(...v)) sube.push([w, q]) }
  return { f, k, r, sube };
}
const textoAdonde = ({ f, k, r, sube }) => { const i = r.reduce((a, q, j) => q[0] > r[a][0] ? j : a, 0), c = D.cita && num(D.cita.fecha) - NHOY, q = c > 0 && r[c - 1], z = q && q[0] - q[1]; return h`<p>Hoy tu fondo es ${nf(f.fondo[k])}. Si lo haces todo, también lo que depende de una condición, llegaría a <b>${nf(r[i][0])}</b> el ${fecha(iso(NHOY + 1 + i))}.${q ? ` El día de «${D.cita.nombre}» estarías ${z > .08 * q[0] ? 'fresco' : z < -.12 * q[0] ? 'cargado' : 'en equilibrio'}.` : ''}</p>${sube.length ? h`<p><b>${sube.length === 1 ? 'Una semana sube' : `${sube.length} semanas suben`} más de lo habitual</b> frente a la media de las cuatro anteriores: ${sube.map(([w, x], j) => `${j ? ', ' : ''}la del ${corta(iso(w))}, +${nf((x - 1) * 100)} %`)}. Si llegas cansado, recorta ahí.</p>` : ''}` };
function pintaAdonde(A) {
  if (!A) return; const { f, k, r } = A, a = Math.max(0, k - 55), n0 = num(f.x[k]), N = NHOY + r.length, x = Array.from({ length: N - num(f.x[a]) + 1 }, (_, i) => iso(num(f.x[a]) + i)), y = i => i - (NHOY - num(f.x[a]));
  bloque($('#adonde'), { titulo: 'Fondo con el plan', x, fmt: q => nf(q), series: [{ n: 'Fondo', color: 'var(--raqueta)', tipo: 'area', y: x.map((d, i) => f.fondo[a + i] ?? null) }, { n: 'Si cumples el plan', color: 'var(--raqueta)', tipo: 'linea', raya: 1, y: x.map((d, i) => num(d) === n0 ? f.fondo[k] : y(i) > 0 ? r[y(i) - 1][0] : null) }], hueco: 8 });
}

/* Cómo es una semana cualquiera: qué cae cada día, entre cuánto y cuánto, y la media. Solo lo que se repite en una de cada tres semanas. */
function tipica(P, n) {
  const v = P.s.filter(x => x.e !== 'no'), r = SEM.map((d, i) => { const l = v.filter(x => ds(num(x.d)) === i), g = Object.groupBy ? Object.groupBy(l, x => x.f) : l.reduce((o, x) => { (o[x.f] ||= []).push(x); return o }, {}); return [d, Object.entries(g).filter(([, q]) => q.length >= n / 3).sort((a, b) => suma(b[1], x => x.m) - suma(a[1], x => x.m)), suma(l, x => x.m) / n] });
  const cuanto = q => { const m = q.map(x => x.m), a = Math.min(...m), b = Math.max(...m); return a === b ? hm(a * 60) : `${hm(a * 60)} a ${hm(b * 60)}` };
  return n < 3 ? '' : h`<section><div class="cab"><h2>Una semana cualquiera</h2><p>Lo que suele caer cada día, y la media de las ${n} semanas: <b>${hm(suma(r, q => q[2]) * 60)}</b>.</p></div><table class="hab tipica"><tbody>${r.map(([d, g, m]) => h`<tr><td>${d}</td><td>${g.length ? g.map(([f, q]) => h`<span class="clave"><i style="background:var(--${f})"></i>${FAM[f]}, ${cuanto(q)}${q.every(x => x.si) ? ', con condición' : ''}</span> `) : 'Descanso'}</td><td class="n">${m >= 1 ? hm(m * 60) : ''}</td></tr>`)}</tbody></table></section>`;
}

/* Lo de hoy, o lo siguiente, para la portada. */
export function planHoy() {
  if (!D.plan) return ''; const e = listo(), falta = D.plan.s.filter(x => !x.e && !e.has(x)), hoy = falta.filter(x => x.d === HOY), l = hoy.length ? hoy : falta.filter(x => x.d > HOY).slice(0, 1); if (!l.length) return '';
  return h`<div class="cita toca"><div class="cab"><h2>${hoy.length ? 'Hoy te toca' : 'Lo siguiente'}</h2><a class="gris" href="#plan">Ver el plan</a></div>${l.map(x => h`<p class="gris"><b>${x.n}</b>, ${hm(x.m * 60)}${hoy.length ? '' : `, ${fecha(x.d)}`}.${x.si ? h` Solo si ${x.si}` : ''}</p>`)}${hoy.length && D.plan.r.length && D.molestia?.d[HOY] >= 4 ? h`<p class="aviso">Hoy has apuntado un ${D.molestia.d[HOY]} en «${D.molestia.n}». Mira <a href="#plan">tus reglas</a> antes de empezar.</p>` : ''}</div>`;
}

export function plan(m, _, recarga) {
  if (!D.plan) {
    pon(m, h`<section><div class="cab"><h1>Plan</h1><p>Tus entrenos de las próximas semanas, con lo que toca cada día. Folgo mira lo que vas haciendo y lo tacha solo. Los de bici se descargan para el rodillo.</p></div><p>${carga()}</p><p class="nota">Es un archivo .json con las sesiones. El formato está en la guía «Traer un plan» del proyecto.</p></section>`);
    return engancha(m, recarga);
  }
  const P = D.plan, e = listo(), L0 = lunes(NHOY), ini = lunes(num(P.s[0].d)), fin = lunes(num(P.s.at(-1).d)), pas = P.s.filter(x => x.d < HOY && !x.si && x.e !== 'no'), ok = pas.filter(x => x.e || e.has(x)).length;
  const antes = L0 < ini, W = antes ? ini : Math.min(L0, fin), esta = deSemana(W), b = bloqueDe(iso(W + 6)), n = (fin - ini) / 7 + 1, k = (W - ini) / 7 + 1;
  const min = l => suma(l.filter(x => x.e !== 'no'), x => x.m), W_ = Array.from({ length: n }, (_, i) => ini + 7 * i), tope = Math.max(...W_.map(w => min(deSemana(w)))) || 1;
  const tira = l => h`<span class="tira" aria-hidden="true">${Object.keys(FAM).flatMap(f => [0, 1].map(si => [f, min(l.filter(x => x.f === f && !!x.si === !!si)), si])).filter(q => q[1]).map(([f, v, si]) => h`<i ${si ? h`class="si"` : ''} style="width:${v / tope * 100}%;background:var(--${f})" title="${FAM[f]}, ${hm(v * 60)}"></i>`)}</span>`;
  const estrecha = matchMedia('(max-width:900px)').matches, regla = q => estrecha ? h`<details class="sem"><summary>${q.t}</summary><p class="gris">${q.x}</p></details>` : h`<div><dt>${q.t}</dt><dd>${q.x}</dd></div>`;
  const lleva = l => { const v = l.filter(x => x.e === 'si' || e.has(x)); return [v.length, suma(v, x => e.has(x) ? e.get(x).m : x.m * 60)] };
  const cuenta = (w, l) => { const [c, s] = lleva(l), t = l.filter(x => x.e !== 'no').length; return w > L0 || w === L0 && !c ? `${plural(l.length, 'sesión', 'sesiones')}, ${resto(l)}` : `${c} de ${t} hechas, ${s ? hm(s) : '0 h'} de ${resto(l)}` };
  const semana = w => { const l = deSemana(w); return l.length ? h`<details class="sem" data-w="${w}" ${abre.has(w) ? h`open` : ''}><summary><span>${corta(iso(w))} a ${corta(iso(w + 6))}</span>${tira(l)}<span class="gris">${cuenta(w, l)}</span></summary><ul class="ses">${l.map(x => fila(x, e))}</ul></details>` : '' };
  const A = adonde(), cae = w => P.b.findLastIndex(q => q.d <= iso(w + 6));
  pon(m, h`<section><div class="cab"><h1>${P.n}</h1><p>${antes ? `Empieza el ${fecha(P.s[0].d)}. Son ${n} semanas.` : `Semana ${k} de ${n}.`}${pas.length ? ` Llevas ${ok} de ${plural(pas.length, 'sesión', 'sesiones')}.` : ''}</p></div>
<div class="cab"><h2>${antes ? 'La primera semana' : W === L0 ? 'Esta semana' : 'La última semana'}</h2><span class="gris">${b ? b.n + ', ' : ''}${lleva(esta)[0] ? cuenta(W, esta) : resto(esta)}</span></div><ul class="ses">${esta.map(x => fila(x, e))}</ul>${W < fin ? h`<div class="luego"><h3>La siguiente</h3>${semana(W + 7)}</div>` : ''}</section>
${A ? h`<section><div class="cab"><h2>Adónde lleva</h2>${textoAdonde(A)}</div><div id="adonde"></div></section>` : ''}
${tipica(P, n)}
${P.r.length ? h`<section><div class="cab"><h2>Reglas</h2></div>${estrecha ? P.r.map(regla) : h`<dl class="reglas">${P.r.map(regla)}</dl>`}</section>` : ''}
<section id="fuera"><div class="cab"><h2>Fuera de Folgo</h2></div><dl class="reglas">${P.s.some(x => x.f === 'bici' && x.p?.length) ? h`<div><dt>En el rodillo</dt><dd>${rodillo()}${miFtp()}</dd></div>` : ''}<div><dt>En tu calendario</dt><dd><p>Un aviso de día entero por cada sesión que falta. Es una foto del plan: si luego lo cambias, descárgalo otra vez.</p><p><button class="boton" data-ics>Descargar para el calendario (.ics)</button></p></dd></div></dl></section>
<section><div class="cab"><h2>Todo el plan</h2><p>La tira de cada semana es lo que suma y de qué: ${[...new Set(P.s.map(x => x.f))].map(f => h`<span class="clave"><i style="background:var(--${f})"></i>${FAM[f]}</span> `)}${P.s.some(x => x.si) ? 'Lo más apagado depende de una condición.' : ''}</p></div>${P.b.map((q, i) => h`<div class="fase"><h3>${q.n}</h3><p class="nota">${q.x}</p>${W_.filter(w => cae(w) === i).map(semana)}</div>`)}</section>
<section><div class="cab"><h2>El archivo</h2><p>Para cambiar el plan, trae otro: sustituye a este entero. Lo que ya has hecho no se toca.</p></div><p class="acciones">${carga()}<button class="boton" data-saca>Descargar este plan</button><button class="boton rojo" data-quita>Quitar el plan</button></p></section>`);
  pintaAdonde(A); engancha(m, recarga);
}
const rodillo = () => {
  const R = D.rodillo; if (!D.conexiones?.intervals) return h`<p>MyWhoosh y otras aplicaciones leen los entrenos del calendario de intervals.icu, que es gratis. Conéctalo y Folgo los pondrá ahí.</p><p><a class="boton" href="#datos/fuentes">Conectar intervals.icu</a></p>`;
  return h`<p>${R ? `Enviados a intervals.icu el ${fecha(R.cuando)}. ${R.cambios ? 'El plan ha cambiado desde entonces.' : 'Si mueves o saltas una sesión aquí, también cambia allí.'}${R.ftp && D.ftp && R.ftp !== D.ftp ? ` Ojo: allí tu FTP es ${nf(R.ftp)} W y aquí ${nf(D.ftp)}. Guárdalo abajo y quedarán iguales.` : ''}` : 'Folgo pone tus entrenos de bici en el calendario de intervals.icu. MyWhoosh los coge de ahí, los de los próximos 7 días: conéctalo una vez en su apartado Connections.'}</p><p class="acciones">${!R || R.cambios ? h`<button class="boton lleno" data-envia>${R ? 'Enviar los cambios' : 'Enviar a intervals.icu'}</button>` : ''}${R ? h`<button class="boton" data-retira>Quitarlos de allí</button>` : ''}</p>`;
};
const miFtp = () => h`<form class="mueve" id="ftp"><label>Tu FTP, en vatios<input type="number" name="w" min="50" max="600" step="1" inputmode="numeric" required value="${D.ftp ?? ''}"></label><button class="boton">Guardar</button></form><p>De él salen los vatios de cada entreno. ${D.conexiones?.intervals ? 'Al guardarlo cambia también en intervals.icu. ' : ''}En MyWhoosh tienes que ponerlo tú: usa el suyo.</p>`;
const carga = () => h`<label class="suelta"><input type="file" accept=".json,application/json"><span class="boton lleno">Traer un plan</span></label>`;
function engancha(m, recarga) {
  const manda = async (x, dice) => { try { await api('/api/ajustes', { plan: x }); avisar(dice); await recarga() } catch (e) { avisar(e.message) } };
  const cambia = async (el, c, dice) => { const i = +el.closest('[data-i]').dataset.i, x = D.plan.s[i]; abre = new Set($$('.sem[open]', m).map(q => +q.dataset.w)); try { await api('/api/ajustes', { sesion: { i, d: x.d, n: x.n, ...c } }); let mal; if (D.rodillo && D.conexiones?.intervals && x.p?.length) await api('/api/rodillo', {}).catch(e => { mal = `Cambiada aquí, pero no en el rodillo. ${e.message}` }); const y = scrollY; await recarga(); scrollTo(0, y); avisar(mal || dice) } catch (e) { avisar(e.message) } };
  $$('.mueve [data-e]', m).forEach(b => b.onclick = () => cambia(b, { e: b.dataset.e || null }, { si: 'Hecha.', no: 'Saltada. No pasa nada.' }[b.dataset.e] || 'Vuelve a estar pendiente.'));
  $$('[data-mover]', m).forEach(b => b.onclick = () => { const q = $('input', b.parentNode); if (!q.reportValidity()) return; if (q.value === q.defaultValue) return q.showPicker?.(); cambia(b, { a: q.value }, `Pasada al ${fecha(q.value)}.`) });
  $('input[type=file]', m).onchange = async e => { const f = e.target.files[0]; if (!f) return; let x; try { x = JSON.parse(await f.text()) } catch { return avisar('Ese archivo no es un plan de Folgo.') } await manda(x, 'Plan guardado.') };
  $$('[data-zwo]', m).forEach(b => b.onclick = () => { const x = D.plan.s[b.dataset.zwo]; bajaZwo(`${x.d} ${x.n}`, x.x, x.p); avisar('Descargado. En MyWhoosh se sube desde workout.mywhoosh.com.') });
  const lleva = (sel, x, dice) => { const b = $(sel, m); if (b) b.onclick = async () => { b.disabled = true; try { const r = await api('/api/rodillo', x); const y = scrollY; await recarga(); scrollTo(0, y); avisar(dice(r)) } catch (e) { b.disabled = false; avisar(e.message) } } };
  lleva('[data-envia]', {}, r => `Listo: ${plural(r.nuevas, 'entreno puesto', 'entrenos puestos')}${r.quitadas ? ` y ${plural(r.quitadas, 'quitado', 'quitados')}` : ''} en intervals.icu.`); lleva('[data-retira]', { quitar: true }, () => 'Quitados de intervals.icu.');
  const F = $('#ftp', m); if (F) F.onsubmit = async v => { v.preventDefault(); const w = +F.elements.w.value, dos = D.conexiones?.intervals, b = $('button', F); b.disabled = true; try { await api(dos ? '/api/rodillo' : '/api/ajustes', { ftp: w }); const y = scrollY; await recarga(); scrollTo(0, y); avisar(`FTP: ${w} W${dos ? ', aquí y en intervals.icu' : ''}.`) } catch (x) { b.disabled = false; avisar(x.message) } };
  const c = $('[data-ics]', m); if (c) c.onclick = () => { const e = listo(); baja(new Blob([ics(D.plan.n, D.plan.s.filter(x => x.d >= HOY && !x.e && !e.has(x)))], { type: 'text/calendar' }), limpio(D.plan.n) + '.ics') };
  const s = $('[data-saca]', m), q = $('[data-quita]', m); if (s) s.onclick = () => baja(new Blob([JSON.stringify(D.plan)], { type: 'application/json' }), limpio(D.plan.n) + '.json');
  if (q) q.onclick = () => { if (q.dataset.seguro) return manda(null, 'Plan quitado.'); q.dataset.seguro = 1; q.textContent = 'Púlsalo otra vez para quitarlo' };
}
