import { h, pon, $, $$, api, num, iso, HOY, NHOY, ds, lunes, fecha, corta, nf, hm, suma, FAM, SEM, baja, avisar, plural, guardado, recordar } from './util.js';
import { D, dolor, forma } from './paginas.js';
import { bloque } from './graficas.js';
import { ics, zwo, rutaZwo, cargaDe, proyecta } from './rodillo.js';

/* Un plan son bloques (fases), sesiones con su día y unas reglas. Los tramos de bici van en % del FTP: [segundos, desde, hasta, cadencia, texto]. */
const cum = () => { let q; return () => q ||= (D.plan ? cumplidas(D.plan.s) : new Map()) };
let hechas = cum(), de, medida = 'Horas', corre = 0, abierto = false;
/* Cómo quieres ver el calendario, en pantalla y en papel. Se queda en este navegador. */
const DE_SERIE = { sem: 4, tam: 'normal', color: 'raya', papel: 'horizontal', no: [], sin: [] }, V = { ...DE_SERIE, ...guardado('calendario', {}) };
const VISTA = { tam: ['Tamaño', { compacto: 'Compacto', normal: 'Normal', amplio: 'Amplio' }], color: ['Color', { raya: 'Raya', fondo: 'Fondo', nada: 'Sin color' }], papel: ['Papel', { horizontal: 'Horizontal', vertical: 'Vertical' }] };
const PARTES = { tiempo: 'Duración', carga: 'Carga', notas: 'Notas', fases: 'Fases' };
if (!guardado('calendario', null)) V.no = ['notas'];
/* Cada cambio guarda cómo estaba el plan. Solo se deshace si nadie lo ha tocado después desde otro sitio. */
const PREV = 'previos', previos = (() => { try { return JSON.parse(sessionStorage.getItem(PREV)) || [] } catch { return [] } })();   // dura lo que la pestaña, para que recargar no quite el botón
const apila = () => { try { sessionStorage.setItem(PREV, JSON.stringify(previos.slice(-10))) } catch { } };
const foto = () => JSON.stringify(D.plan ?? null), puedo = () => previos.at(-1)?.b === foto(), desh = () => puedo() ? h`<button class="boton" data-deshace>Deshacer</button>` : '';
const caja = $('#sesion'); caja.addEventListener('click', e => { if (e.target === caja) caja.close() });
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
const estado = (x, hecho) => x.e ? x.e === 'si' ? 'hecha' : 'saltada' : hecho ? hecho.t.slice(0, 10) === x.d ? h`<button class="enlace" data-abre="${hecho.id}">hecha</button>` : h`<button class="enlace" data-abre="${hecho.id}">hecha el ${SEM[ds(num(hecho.t))]}</button>` : x.d < HOY ? x.f === 'otros' ? '' : 'sin hacer' : x.si ? 'si puedes' : x.d === HOY ? 'hoy' : '';
/* Lo que no es deporte, como el fisio, sale en su día, pero ni suma horas ni carga. */
const cita = x => x.f === 'otros', min = x => cita(x) ? 0 : x.m, cuanto = x => cita(x) ? 'cita' : hm(x.m * 60);
const fila = (x, e) => h`<li class="${x.d === HOY ? 'hoy' : ''} ${e.has(x) || x.e ? 'ya' : ''}"><div class="fila"><span class="dia">${SEM[ds(num(x.d))]} ${+x.d.slice(8)}</span><button class="que" data-ses="${D.plan.s.indexOf(x)}"><i style="background:var(--${x.f})" title="${FAM[x.f]}"></i><span>${x.n}</span></button><span class="n ${cita(x) ? 'gris' : ''}">${cuanto(x)}</span><span class="n gris est">${estado(x, e.get(x))}</span></div></li>`;
const resto = l => { const v = l.filter(x => x.e !== 'no'); return hm(suma(v, min) * 60) };

/* Lo que falta esta semana, día a día, para las barras de Hoy. */
export const previsto = () => { const e = D.plan && listo(), L0 = lunes(NHOY); return Array.from({ length: 7 }, (_, i) => e && L0 + i >= NHOY ? D.plan.s.filter(x => num(x.d) === L0 + i && !cita(x) && !x.e && !e.has(x)) : []) };
/* La sesión del plan que cumple una actividad, para su ficha. */
export const delPlan = a => D.plan && [...listo()].find(([, b]) => b === a)?.[0];

/* Lo que aún toca hoy, sin contar lo que depende de una condición. */
export const quedaHoy = () => D.plan ? D.plan.s.filter(x => x.d === HOY && !cita(x) && !x.e && !x.si && !listo().has(x)) : [];

/* Lo que te carga a ti una hora de cada deporte, por lo que has hecho en medio año. */
function porHora() {
  const S = {}, por = {}; D.acts.forEach(a => { if (num(a.t) > NHOY - 180 && a.m) { const q = S[a.f] ||= [0, 0, 0]; q[0] += a.l; q[1] += a.m; q[2]++ } }); for (const d in S) if (S[d][2] >= 4) por[d] = S[d][0] / S[d][1] * 3600;
  return por;
}
/* Adónde lleva el plan si se cumple entero: el fondo de cada día y las semanas que suben más de lo habitual. */
function adonde() {
  const f = forma(), k = f.fondo.findLastIndex(v => v != null), fin = num(D.plan.s.at(-1).d); if (k < 41 || fin - NHOY < 7) return null;
  const e = listo(), por = porHora();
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
  const v = P.s.filter(x => x.e !== 'no' && !cita(x)), r = SEM.map((d, i) => { const l = v.filter(x => ds(num(x.d)) === i), g = Object.groupBy ? Object.groupBy(l, x => x.f) : l.reduce((o, x) => { (o[x.f] ||= []).push(x); return o }, {}); return [d, Object.entries(g).filter(([, q]) => q.length >= n / 3).sort((a, b) => suma(b[1], x => x.m) - suma(a[1], x => x.m)), suma(l, x => x.m) / n] });
  const tramo = q => { const m = q.map(x => x.m), a = Math.min(...m), b = Math.max(...m); return a === b ? hm(a * 60) : `${hm(a * 60)} a ${hm(b * 60)}` };
  return n < 3 ? '' : h`<section><div class="cab"><h2>Una semana cualquiera</h2><p>Lo que suele caer cada día, y la media de las ${n} semanas: <b>${hm(suma(r, q => q[2]) * 60)}</b>.</p></div><table class="hab tipica"><tbody>${r.map(([d, g, m]) => h`<tr><td>${d}</td><td>${g.length ? g.map(([f, q]) => h`<span class="clave"><i style="background:var(--${f})"></i>${FAM[f]}, ${tramo(q)}${q.every(x => x.si) ? ', con condición' : ''}</span> `) : 'Descanso'}</td><td class="n">${m >= 1 ? hm(m * 60) : ''}</td></tr>`)}</tbody></table></section>`;
}
const trueque = P => h`<section><div class="cab"><h2>Cambiar un deporte de día</h2></div><form id="trueque" class="mueve"><label>Cambiar<select name="f">${[...new Set(P.s.filter(x => !cita(x)).map(x => x.f))].sort((a, b) => P.s.filter(x => x.f === b).length - P.s.filter(x => x.f === a).length).map(f => h`<option value="${f}">${FAM[f]}</option>`)}</select></label>${[['a', 'del', 2], ['b', 'al', 0]].map(([k, t, v]) => h`<label>${t}<select name="${k}">${DIAS.map((d, i) => h`<option value="${i}" ${i === v ? h`selected` : ''}>${d}</option>`)}</select></label>`)}<button class="boton">Cambiar desde la semana que viene</button></form><p class="nota">Lo que hubiera de ese deporte en el otro día pasa a este: si lo repites, vuelve a estar como antes. Tu cita no se mueve.</p></section>`;
export const DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'];

/* Lo de hoy, o lo siguiente, para la portada. */
export function planHoy() {
  if (!D.plan) return ''; const e = listo(), falta = D.plan.s.filter(x => !x.e && !e.has(x)), hoy = falta.filter(x => x.d === HOY), l = hoy.length ? hoy : falta.filter(x => x.d > HOY).slice(0, 1); if (!l.length) return '';
  return h`<div class="cita toca"><div class="cab"><h2>${hoy.length ? 'Hoy te toca' : 'Lo siguiente'}</h2><a class="gris" href="#plan">Ver el plan</a></div>${l.map(x => h`<p class="gris"><b>${x.n}</b>${cita(x) ? '' : `, ${hm(x.m * 60)}`}${hoy.length ? '' : `, ${fecha(x.d)}`}.${x.si ? h` Solo si ${x.si}` : ''}</p>`)}${hoy.length && D.plan.r.length && dolor() ? h`<p class="aviso">${dolor()} Mira <a href="#plan">tus reglas</a> antes de empezar.</p>` : ''}</div>`;
}

/* Lo de todos los días, como unos ejercicios: no va en el calendario ni suma horas. Se tacha desde Hoy o día a día en la semana. */
const cuantos = x => `${x.d.filter(d => num(d) > NHOY - 7 && num(d) <= NHOY).length} de los últimos 7 días`;
export const habitosHoy = () => D.habitos.map(x => h`<p class="mol habito"><label><input type="checkbox" data-habito="${x.n}" data-dia="${HOY}" ${x.d.includes(HOY) ? h`checked` : ''}> ${x.n}</label><span class="gris">${cuantos(x)}</span></p>`);
const cadaDia = () => h`<section id="cada"><div class="cab"><h2>Cada día</h2><p>Ejercicios, estirar, lo que quieras hacer a diario. Se tacha aquí o en Hoy, y no suma horas ni carga.</p></div>
${D.habitos.length ? h`<ul class="habitos">${D.habitos.map(x => h`<li><div><b>${x.n}</b>${x.x ? h`<p class="gris">${x.x}</p>` : ''}<p class="gris">${cuantos(x)} <button class="plano" data-nohabito="${x.n}" aria-label="Quitar ${x.n}">Quitar</button></p></div><div class="siete" role="group" aria-label="${x.n}, los últimos 7 días">${SEM.map((_, i) => { const n = NHOY - 6 + i, k = iso(n); return h`<button data-habito="${x.n}" data-dia="${k}" aria-pressed="${x.d.includes(k)}" aria-label="${fecha(k)}">${n === NHOY ? 'hoy' : SEM[ds(n)]}</button>` })}</div></li>`)}</ul>` : ''}
<form id="habito" class="mueve"><label>Nombre<input name="n" required maxlength="60" autocomplete="off" placeholder="Estirar 10 minutos"></label><label>Notas<input name="x" maxlength="500" autocomplete="off" placeholder="Series, cuándo"></label><button class="boton">Añadir</button></form></section>`;
export function habitos(m, recarga) {
  const manda = async (x, dice) => { try { await api('/api/ajustes', { habito: x }); const y = scrollY; await recarga(); scrollTo(0, y); avisar(dice) } catch (e) { avisar(e.message) } };
  $$('[data-habito]', m).forEach(b => { const caja = b.type === 'checkbox', va = () => { const v = caja ? b.checked : b.getAttribute('aria-pressed') !== 'true'; manda({ n: b.dataset.habito, dia: b.dataset.dia, v }, v ? 'Hecho.' : 'Sin tachar.') }; if (caja) b.onchange = va; else b.onclick = va });
  $$('[data-nohabito]', m).forEach(b => b.onclick = () => { if (b.dataset.seguro) return manda({ n: b.dataset.nohabito, quita: true }, 'Quitado.'); b.dataset.seguro = 1; b.removeAttribute('aria-label'); b.textContent = 'Púlsalo otra vez: se borra también lo tachado' });
  const f = $('#habito', m); if (f) f.onsubmit = e => { e.preventDefault(); const c = f.elements, n = c.n.value.trim(); if (!n) return c.n.focus(); manda({ n, x: c.x.value.trim() }, 'Listo. Ya sale en Hoy.') };
}

/* El calendario: una fila por semana, con sus horas y su carga. En el teléfono, cada semana es una lista de días. */
function calendario(P, e, W_, por) {
  const ve = x => !V.sin.includes(x.f), si = q => !V.no.includes(q), vivas = w => deSemana(w).filter(x => x.e !== 'no' && ve(x));
  const chip = x => h`<button class="ch ${e.has(x) || x.e === 'si' ? 'ya' : x.e === 'no' ? 'no' : ''}" draggable="true" style="--c:var(--${x.f})" data-ses="${P.s.indexOf(x)}"><i></i><span>${x.n}</span><small>${[si('tiempo') ? cuanto(x) : '', x.si ? 'si puedes' : '', e.has(x) || x.e === 'si' ? 'hecha' : x.e === 'no' ? 'saltada' : ''].filter(Boolean).join(', ')}</small>${si('notas') && x.x ? h`<em>${x.x}</em>` : ''}</button>`;
  const dia = n => h`<td data-dia="${iso(n)}" class="${n === NHOY ? 'hoy' : n < NHOY ? 'pasado' : ''}"><div class="dn"><span><b>${SEM[ds(n)]} </b>${corta(iso(n))}</span><button data-nueva="${iso(n)}" aria-label="Añadir algo el ${fecha(iso(n))}">+</button></div>${P.s.filter(x => num(x.d) === n && ve(x)).map(chip)}</td>`;
  const tope = Math.max(...W_.map(w => suma(vivas(w), min))) || 1, dentro = P.s.filter(x => !cita(x) && x.e !== 'no' && ve(x) && num(x.d) >= W_[0] && num(x.d) < W_.at(-1) + 7), c = D.cita, faltan = c ? num(c.fecha) - NHOY : -1;
  let puesta; const fase = w => { if (!si('fases')) return ''; const b = P.b.findLast(q => q.d <= iso(w + 6)); if (!b || b === puesta) return ''; puesta = b; return h`<tr class="fs"><th colspan="8" scope="colgroup"><b>${b.n}</b><span>${b.x}</span></th></tr>` };
  return h`<div class="papel"><p class="marca">folgo</p><div><p class="tit">${P.n}</p><p>${fecha(iso(W_[0]))} a ${fecha(iso(W_.at(-1) + 6))}</p></div><dl><div><dt>Entreno</dt><dd>${hm(suma(dentro, x => x.m) * 60)}</dd></div><div><dt>Sesiones</dt><dd>${dentro.length}</dd></div>${faltan > 0 ? h`<div><dt>${c.nombre}</dt><dd>${plural(faltan, 'día', 'días')}</dd></div>` : ''}</dl></div><table class="cal" data-tam="${V.tam}" data-color="${V.color}"><thead><tr>${SEM.map(d => h`<th scope="col">${d}</th>`)}<th scope="col" class="n">Semana</th></tr></thead><tbody>${W_.map(w => { const l = vivas(w); return h`${fase(w)}<tr data-w="${w}">${SEM.map((_, i) => dia(w + i))}<td class="tot"><b>${suma(l, min) ? hm(suma(l, min) * 60) : 'Libre'}</b>${suma(l, min) ? h`${si('carga') ? h`<span>${nf(suma(l, x => cargaDe(x, por)))} de carga</span>` : ''}<span class="tira" aria-hidden="true">${Object.keys(FAM).map(f => [f, suma(l.filter(x => x.f === f), min)]).filter(q => q[1]).map(([f, v]) => h`<i style="width:${v / tope * 100}%;background:var(--${f})"></i>`)}</span>` : ''}</td></tr>` })}</tbody></table><p class="papel pie">${Object.keys(FAM).filter(f => dentro.some(x => x.f === f)).map(f => h`<span class="clave"><i style="background:var(--${f})"></i>${FAM[f]}</span>`)}</p>`;
}
const vivas = w => deSemana(w).filter(x => x.e !== 'no');

/* Tus sesiones, para no escribirlas: lo que has hecho en un año y lo que hay en el plan, una vez cada una. Primero lo que más repites y más reciente. */
let cogida = null, busca = '', tuyas = false;
const llave = x => `${x.f}|${x.n.trim().toLowerCase()}`;
function propias() {
  const M = new Map(), pon1 = (x, t) => { const k = llave(x), q = M.get(k); if (!q) return M.set(k, { x, t, c: 1 }); q.c++; if (x.p || t > q.t && !q.x.p) { q.x = x; q.t = Math.max(t, q.t) } };
  D.acts.forEach(a => { const t = num(a.t); if (t > NHOY - 365 && a.n?.trim() && a.m) pon1({ f: a.f, n: a.n.trim().slice(0, 80), m: Math.max(1, Math.min(1440, Math.round(a.m / 60))), x: '' }, t) });
  D.plan?.s.forEach(({ d, e, ...x }) => pon1(x, Math.min(num(d), NHOY)));
  const v = q => q.c / (1 + (NHOY - q.t) / 30); return [...M.values()].sort((a, b) => v(b) - v(a)).map(q => q.x);
}
const llano = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
/* Pinta la lista en `el` y avisa de la que se pulsa. `mueve` deja arrastrarlas al calendario. */
function lista(el, elige, mueve) {
  const T = propias(), pinta = () => {
    const q = llano(busca.trim()), v = T.filter(x => !q || llano(`${x.n} ${FAM[x.f]}`).includes(q)).slice(0, 12);
    pon($('.hallo', el), v.length ? v.map((x, i) => h`<button type="button" class="ch" data-i="${i}" draggable="${!!mueve}" style="--c:var(--${x.f})" ${mueve ? h`aria-pressed="${!!cogida && llave(cogida) === llave(x)}"` : ''}><i></i><span>${x.n}</span><small>${hm(x.m * 60)}${x.p ? ', con tramos' : ''}</small></button>`) : h`<p class="gris">Nada con ese nombre.</p>`);
    $$('.hallo [data-i]', el).forEach(b => { b.onclick = () => elige(v[b.dataset.i], pinta); if (mueve) mueve(b, v[b.dataset.i]) });
  };
  const c = $('input[type=search]', el); c.value = busca; c.oninput = () => { busca = c.value; pinta() }; pinta();
}
const buscador = h`<label class="busca"><span>Busca entre lo tuyo</span><input type="search" autocomplete="off" placeholder="Pilates, series, pádel"></label><div class="hallo"></div>`;
/* Semanas guardadas: se guardan de lo que hiciste o de lo que tienes en el plan, y se ponen en la que quieras. */
const hecha = w => D.acts.filter(a => { const t = num(a.t); return t >= w && t < w + 7 && a.m && a.n?.trim() }).map(a => ({ d: a.t.slice(0, 10), f: a.f, n: a.n.trim().slice(0, 80), m: Math.max(1, Math.min(1440, Math.round(a.m / 60))), x: '' }));
const bandeja = W_ => { const L = lunes(NHOY), G = D.semanas || [], op = (w, t) => h`<option value="${t}${w}">Semana del ${corta(iso(w))}</option>`, van = [...new Set([...Array.from({ length: 8 }, (_, i) => L + 7 * i), ...W_.filter(w => w >= L)])].sort((a, b) => a - b), hechas = Array.from({ length: 8 }, (_, i) => L - 7 * i).filter(w => hecha(w).length);
  return h`<details class="ajustes bandeja" ${tuyas ? h`open` : ''}><summary>Repetir sesiones o semanas</summary><div class="dos"><div class="tuyas"><h3>Sesiones</h3><p class="nota">${matchMedia('(hover:hover)').matches ? 'Arrastra una al calendario, o púlsala' : 'Toca una'} y luego el + de cada día donde la quieras.</p>${buscador}</div>
<div><h3>Semanas guardadas</h3>${G.length ? h`<ul class="guardadas">${G.map((g, i) => h`<li><span><b>${g.n}</b><small>${plural(g.s.length, 'sesión', 'sesiones')}, ${hm(suma(g.s, x => x.m) * 60)}</small></span><button class="plano" data-suelta="${i}" aria-label="Quitar la semana guardada ${g.n}">Quitar</button></li>`)}</ul>
<form id="pone" class="mueve"><label>Poner<select name="g">${G.map((g, i) => h`<option value="${i}">${g.n}</option>`)}</select></label><label>en la<select name="w">${van.map(w => op(w, ''))}</select></label><label class="marca1"><input type="checkbox" name="q"> Quitar lo que hubiera pendiente</label><button class="boton">Poner</button></form>` : h`<p class="nota">Todavía no tienes ninguna. Guarda una que te haya salido bien y repítela cuando quieras.</p>`}
<form id="guarda" class="mueve"><label>Guardar<select name="w"><optgroup label="Del plan">${W_.filter(w => deSemana(w).length).map(w => op(w, 'p'))}</optgroup>${hechas.length ? h`<optgroup label="Lo que hiciste">${hechas.map(w => op(w, 'h'))}</optgroup>` : ''}</select></label><label>con el nombre<input name="n" required maxlength="80" autocomplete="off" placeholder="Semana de carga"></label><button class="boton">Guardar</button></form></div></div></details>` };

const ajustes = P => h`<details class="ajustes" ${abierto ? h`open` : ''}><summary>Diseño e imprimir</summary><div class="opciones"><fieldset><legend>Semanas</legend><div class="modos">${[1, 2, 4, 8, 0].map(v => h`<button type="button" data-rango="${v}" aria-pressed="${v === V.sem}">${v || 'Todo'}</button>`)}</div></fieldset>${Object.entries(VISTA).map(([k, [t, o]]) => h`<fieldset><legend>${t}</legend><div class="modos">${Object.entries(o).map(([v, n]) => h`<button type="button" data-v="${k}" data-a="${v}" aria-pressed="${V[k] === v}">${n}</button>`)}</div></fieldset>`)}<fieldset><legend>Se ve</legend><div class="chips">${Object.entries(PARTES).map(([k, n]) => h`<button type="button" data-v="no" data-a="${k}" aria-pressed="${!V.no.includes(k)}">${n}</button>`)}</div></fieldset><fieldset><legend>Deportes</legend><div class="chips">${Object.keys(FAM).filter(f => P.s.some(x => x.f === f)).map(f => h`<button type="button" data-v="sin" data-a="${f}" aria-pressed="${!V.sin.includes(f)}"><i style="background:var(--${f})"></i>${FAM[f]}</button>`)}</div></fieldset></div><p class="nota">Se guarda en este navegador, y al imprimir sale igual. Las horas y la carga cuentan solo los deportes que se ven. <button type="button" class="plano" data-serie>Volver al diseño de siempre</button></p><p class="acciones"><button type="button" class="boton lleno" data-imprime>Imprimir</button></p></details>`;

const APARTADOS = { semana: 'Semana', calendario: 'Calendario', progreso: 'Progreso', ajustes: 'Ajustes' }; let apartado = 'semana';
export function plan(m, _, recarga) {
  if (!D.plan) {
    pon(m, h`<section><div class="cab"><h1>Plan</h1><p>Tus entrenos de las próximas semanas, con lo que toca cada día. Folgo mira lo que vas haciendo y lo tacha solo. Los de bici se descargan para el rodillo.</p></div><p class="acciones">${carga()}<button class="boton" data-nueva="${HOY}">Empezar uno a mano</button>${desh()}</p><p class="nota">Se trae de un archivo .json con las sesiones. El formato está en la guía «Traer un plan» del proyecto.</p></section>${cadaDia()}`);
    return engancha(m, recarga);
  }
  const P = D.plan, e = listo(), L0 = lunes(NHOY), ini = lunes(num(P.s[0].d)), fin = lunes(num(P.s.at(-1).d)), pas = P.s.filter(x => !cita(x) && x.d < HOY && !x.si && x.e !== 'no'), ok = pas.filter(x => x.e || e.has(x)).length;
  const antes = L0 < ini, W = antes ? ini : Math.min(L0, fin), esta = deSemana(W), b = bloqueDe(iso(W + 6)), n = (fin - ini) / 7 + 1, k = (W - ini) / 7 + 1, W_ = Array.from({ length: n }, (_, i) => ini + 7 * i), por = porHora();
  const estrecha = matchMedia('(max-width:900px)').matches, t = location.hash.split('/')[1]; if (!D.porId.has(t)) apartado = APARTADOS[t] ? t : 'semana';
  const cuenta = () => { const v = esta.filter(x => !cita(x) && (x.e === 'si' || e.has(x))), s = suma(v, x => e.has(x) ? e.get(x).m : x.m * 60); return v.length ? `${v.length} de ${vivas(W).filter(x => !cita(x)).length} hechas, ${hm(s)} de ${resto(esta)}` : resto(esta) };
  const A = apartado === 'progreso' && adonde(), paso = 7 * V.sem;
  corre = V.sem ? Math.max(Math.ceil((ini - W) / paso), Math.min(corre, Math.floor((fin - W) / paso))) : 0;
  const vistas = V.sem ? Array.from({ length: V.sem }, (_, i) => W + corre * paso + 7 * i) : W_;
  const partes = {
    semana: () => h`<section><div class="cab"><h2>${antes ? 'La primera semana' : W === L0 ? 'Esta semana' : 'La última semana'}</h2><span class="gris">${b ? b.n + ', ' : ''}${cuenta()}</span></div><ul class="ses">${esta.map(x => fila(x, e))}</ul></section>
${cadaDia()}${P.r.length ? h`<section><div class="cab"><h2>Reglas</h2></div><div class="normas">${P.r.map(q => h`<details class="sem"><summary>${q.t}</summary><p class="gris">${q.x}</p></details>`)}</div></section>` : ''}`,
    calendario: () => h`<section id="calendario" class="${V.papel} ${cogida ? 'poniendo' : ''}"><div class="cab"><h2>${corta(iso(vistas[0]))} a ${corta(iso(vistas.at(-1) + 6))}</h2>${V.sem ? h`<div class="acciones"><button class="boton" data-corre="-1" ${vistas[0] <= ini ? h`disabled` : ''}>Antes</button><button class="boton" data-corre="1" ${vistas.at(-1) >= fin ? h`disabled` : ''}>Después</button></div>` : ''}<p>${estrecha ? 'Toca una sesión para cambiarla, o el + para añadir otra.' : 'Arrastra una sesión a otro día, púlsala para cambiarla o usa el + para añadir otra.'}</p></div><div class="extras">${bandeja(W_)}${ajustes(P)}</div>${calendario(P, e, vistas, por)}</section>`,
    progreso: () => h`${n > 2 ? h`<section><div class="cab"><h2>Semana a semana</h2><div class="modos" role="group" aria-label="Medida">${['Horas', 'Carga'].map(v => h`<button data-medida="${v}" aria-pressed="${v === medida}">${v}</button>`)}</div></div><div id="semanas"></div></section>` : ''}
${A ? h`<section><div class="cab"><h2>Adónde lleva</h2>${textoAdonde(A)}</div><div id="adonde"></div></section>` : ''}
${tipica(P, n)}`,
    ajustes: () => h`${P.s.some(x => x.f === 'bici' && x.p?.length) ? h`<section><div class="cab"><h2>Rodillo</h2></div><div class="reglas">${rodillo()}${miFtp()}</div></section>` : ''}
${n > 2 ? trueque(P) : ''}
<section><div class="cab"><h2>Llevarlo a tu calendario</h2><p>Un aviso de día entero por cada sesión que falta. Si luego cambias el plan, descárgalo otra vez.</p></div><p><button class="boton" data-ics>Descargar (.ics)</button></p></section>
<section><div class="cab"><h2>Archivo del plan</h2><p>Trae otro y sustituye a este entero. Lo que ya has hecho no se toca.</p></div><p class="acciones">${carga()}<button class="boton" data-saca>Descargar este plan</button><button class="boton rojo" data-quita>Quitar el plan</button></p></section>` };
  pon(m, h`<section><div class="cab"><h1>${P.n}</h1><p>${antes ? `Empieza el ${fecha(P.s[0].d)}. Son ${plural(n, 'semana', 'semanas')}.` : `Semana ${k} de ${n}.`}${pas.length ? ` Llevas ${ok} de ${plural(pas.length, 'sesión', 'sesiones')}.` : ''}</p></div><p class="acciones" data-hueco>${desh()}</p><nav class="sub" aria-label="Apartados del plan">${Object.entries(APARTADOS).map(([q, v]) => h`<a href="#plan/${q}" ${q === apartado ? h`aria-current="page"` : ''}>${v}</a>`)}</nav></section>
${partes[apartado]()}`);
  const barras = () => { const el = $('#semanas', m); if (!el) return; const c = medida === 'Carga', v = x => c ? cargaDe(x, por) : min(x) / 60, fmt = q => c ? nf(q) : hm(q * 3600);
    bloque(el, { titulo: medida, x: W_.map(iso), alto: 200, fmt, eje: q => c ? nf(q) : nf(q) + ' h', rotulo: i => `Semana del ${corta(iso(W_[i]))}: ${fmt(suma(vivas(W_[i]), v))}`, series: Object.keys(FAM).filter(q => q !== 'otros' && P.s.some(x => x.f === q)).map(q => ({ n: FAM[q], color: `var(--${q})`, tipo: 'barra', y: W_.map(w => suma(vivas(w).filter(x => x.f === q), v)) })), alPulsar: i => { corre = V.sem ? Math.floor((W_[i] - W) / paso) : 0; location.hash = 'plan/calendario' } }) };
  $$('[data-medida]', m).forEach(q => q.onclick = () => { medida = q.dataset.medida; $$('[data-medida]', m).forEach(z => z.setAttribute('aria-pressed', z === q)); barras() });
  const otra = foco => { const y = scrollY; plan(m, _, recarga); scrollTo(0, y); const q = $(foco, m); (q?.disabled ? $('[data-corre]:enabled', m) : q)?.focus({ preventScroll: true }) }, apunta = foco => { recordar('calendario', V); otra(foco) };
  $$('[data-rango]', m).forEach(q => q.onclick = () => { V.sem = +q.dataset.rango; corre = 0; apunta(`[data-rango="${V.sem}"]`) });
  $$('[data-corre]', m).forEach(q => q.onclick = () => { corre += +q.dataset.corre; otra(`[data-corre="${q.dataset.corre}"]`) });
  $$('[data-v]', m).forEach(q => q.onclick = () => { const { v, a } = q.dataset; V[v] = Array.isArray(V[v]) ? V[v].includes(a) ? V[v].filter(z => z !== a) : [...V[v], a] : a; apunta(`[data-v="${v}"][data-a="${a}"]`) });
  if (apartado === 'calendario') {
  $('.ajustes:not(.bandeja)', m).ontoggle = v => { abierto = v.target.open }; $('.bandeja', m).ontoggle = v => { tuyas = v.target.open }; $('[data-serie]', m).onclick = () => { Object.assign(V, DE_SERIE, { no: ['notas'], sin: [] }); apunta('.ajustes:not(.bandeja) summary') };
  $('[data-imprime]', m).onclick = () => print();
  }
  barras(); if (A) pintaAdonde(A); engancha(m, recarga);
}

/* La ficha de una sesión: qué es, cambiarla, moverla o quitarla. Sin sesión, es para añadir una ese día. */
function ficha(x, dia, manda) {
  const e = D.plan ? listo() : new Map(), ya = x && e.get(x), tramos = x?.p?.length;
  pon(caja, h`<div class="fcab"><span></span><div><button class="plano" data-cierra>Cerrar</button></div></div><div class="fcu"><p class="gris">${fecha(x?.d || dia)}${x && !cita(x) ? `, ${hm(x.m * 60)}` : ''}</p><h2>${x ? x.n : 'Añadir al plan'}</h2>
${x ? h`${tramos ? perfil(x.p) : ''}${tramos && D.ftp ? h`<p class="gris">${vatios(x.p)}</p>` : ''}${x.x ? h`<p class="txt">${x.x}</p>` : ''}${x.si ? h`<p><b>Solo si</b> ${x.si}</p>` : ''}<p class="acciones">${tramos ? h`<button class="boton" data-zwo>Descargar para el rodillo (.zwo)</button>` : ''}${ya ? h`<button class="boton" data-abre="${ya.id}">Ver lo que hiciste</button>` : x.e ? h`<button class="boton" data-e="">Volver a dejarla pendiente</button>` : h`<button class="boton" data-e="si">Ya la hice</button><button class="boton" data-e="no">Me la salto</button>`}<button class="boton" data-otra>Repetir una semana después</button></p>` : ''}
${x ? '' : h`<div class="tuyas">${buscador}</div><h3>O escríbela</h3>`}<form class="edita"><label>Día<input type="date" name="d" required value="${x?.d || dia}"></label><label>Nombre<input name="n" required maxlength="80" autocomplete="off" value="${x?.n || ''}"></label><label>Deporte<select name="f">${Object.entries(FAM).map(([k, v]) => h`<option value="${k}" ${k === x?.f ? h`selected` : ''}>${k === 'otros' ? 'Cita u otra cosa, no suma' : v}</option>`)}</select></label><label>Minutos<input type="number" name="m" min="1" max="1440" step="1" inputmode="numeric" required value="${x?.m || 60}"></label><label class="ancha">Notas<textarea name="x" rows="4" maxlength="1500">${x?.x || ''}</textarea></label>${tramos ? h`<p class="nota ancha">Si cambias el deporte o los minutos, pierde los tramos del rodillo.</p>` : ''}<p class="acciones ancha"><button class="boton lleno">${x ? 'Guardar' : 'Añadir'}</button>${x ? h`<button type="button" class="boton rojo" data-borra>Quitar del plan</button>` : ''}</p></form></div>`);
  const q = s => $(s, caja), da = (c, dice) => { caja.close(); manda(x, c, dice) }, F = q('form');
  q('[data-cierra]').onclick = () => caja.close(); if (q('[data-abre]')) q('[data-abre]').addEventListener('click', () => caja.close());
  if (q('[data-zwo]')) q('[data-zwo]').onclick = () => { bajaZwo(`${x.d} ${x.n}`, x.x, x.p); avisar('Descargado. En MyWhoosh se sube desde workout.mywhoosh.com.') };
  if (x) q('[data-otra]').onclick = () => { const { e: _, ...y } = x, d = iso(num(x.d) + 7); caja.close(); manda(null, { nueva: { ...y, d } }, `Repetida el ${fecha(d)}.`, tramos) };
  $$('[data-e]', caja).forEach(b => b.onclick = () => da({ e: b.dataset.e || null }, { si: 'Hecha.', no: 'Saltada. No pasa nada.' }[b.dataset.e] || 'Vuelve a estar pendiente.'));
  const z = q('[data-borra]'); if (z) z.onclick = () => { if (z.dataset.seguro) return da({ quita: true }, 'Quitada del plan.'); z.dataset.seguro = 1; z.textContent = 'Púlsalo otra vez para quitarla' };
  F.onsubmit = v => { v.preventDefault(); const c = F.elements, n = { f: c.f.value, n: c.n.value.trim(), m: +c.m.value, x: c.x.value.trim() }; if (!n.n) return c.n.focus(); if (x) da({ a: c.d.value, pon: n }, 'Guardada.'); else da({ nueva: { ...n, d: c.d.value } }, 'Añadida.') };
  if (!x) { busca = ''; lista($('.tuyas', caja), y => { const d = F.elements.d.value || dia; caja.close(); manda(null, { nueva: { ...y, d } }, `Añadida el ${fecha(d)}.`, y.p) }) }
  caja.showModal();
}
const rodillo = () => {
  const R = D.rodillo; if (!D.conexiones?.intervals) return h`<p>MyWhoosh y otras aplicaciones leen los entrenos del calendario de intervals.icu, que es gratis. Conéctalo y Folgo los pondrá ahí.</p><p><a class="boton" href="#datos/fuentes">Conectar intervals.icu</a></p>`;
  return h`<p>${R ? `Enviados a intervals.icu el ${fecha(R.cuando)}. ${R.cambios ? 'El plan ha cambiado desde entonces.' : 'Si mueves o saltas una sesión aquí, también cambia allí.'}${R.ftp && D.ftp && R.ftp !== D.ftp ? ` Ojo: allí tu FTP es ${nf(R.ftp)} W y aquí ${nf(D.ftp)}. Guárdalo aquí y quedarán iguales.` : ''}` : 'Folgo pone tus entrenos de bici en el calendario de intervals.icu. MyWhoosh los coge de ahí, los de los próximos 7 días: conéctalo una vez en su apartado Connections.'}</p><p class="acciones">${!R || R.cambios ? h`<button class="boton lleno" data-envia>${R ? 'Enviar los cambios' : 'Enviar a intervals.icu'}</button>` : ''}${R ? h`<button class="boton" data-retira>Quitarlos de allí</button>` : ''}</p>`;
};
/* Donde esté conectado, a la vez aquí y en intervals.icu, que es de donde lee el rodillo. */
export const ponFtp = async w => { const dos = D.conexiones?.intervals; await api(dos ? '/api/rodillo' : '/api/ajustes', { ftp: w }); return `FTP: ${w} W${dos ? ', aquí y en intervals.icu' : ''}.` };
const miFtp = () => { const kg = D.bienestar.findLast(b => b.peso)?.peso; return h`<form class="mueve" id="ftp"><label>Tu FTP, en vatios<input type="number" name="w" min="50" max="600" step="1" inputmode="numeric" required value="${D.ftp ?? ''}"></label><button class="boton">Guardar</button></form><p>De él salen los vatios de cada entreno. ${D.conexiones?.intervals ? 'Al guardarlo cambia también en intervals.icu. ' : ''}En MyWhoosh tienes que ponerlo tú: usa el suyo.${kg && D.ftp ? ` Con tus ${nf(kg, 1)} kg son ${nf(D.ftp / kg, 1)} vatios por kilo.` : ''}</p>` };
const carga = () => h`<label class="suelta"><input type="file" accept=".json,application/json"><span class="boton lleno">Traer un plan</span></label>`;
function engancha(m, recarga) {
  habitos(m, recarga);
  const manda = async (x, dice) => { try { await api('/api/ajustes', { plan: x }); avisar(dice); await recarga() } catch (e) { avisar(e.message) } };
  const rueda = async () => { if (D.rodillo && D.conexiones?.intervals) return api('/api/rodillo', {}).then(() => '', e => `Cambiado aquí, pero no en el rodillo. ${e.message}`) }, vuelve = async dice => { const y = scrollY; await recarga(); scrollTo(0, y); avisar(dice) };
  const guarda = async (c, dice, bici) => { const a = D.plan; try { await api('/api/ajustes', c); const o = bici && await rueda(); await vuelve(o || dice); previos.push({ a, b: foto() }); apila(); pintaDesh() } catch (e) { avisar(e.message) } };
  const cambia = (x, c, dice, bici) => guarda({ sesion: x ? { i: D.plan.s.indexOf(x), d: x.d, n: x.n, ...c } : c }, dice, bici || x?.p?.length);
  const deshace = async () => { const { a } = previos.at(-1), p = [a, D.plan].some(q => q?.s.some(x => x.p?.length)); try { await api('/api/ajustes', { plan: a }); previos.pop(); apila(); await vuelve(p && await rueda() || 'Deshecho.') } catch (e) { avisar(e.message) } };
  const pintaDesh = () => { const y = $('[data-hueco]'); if (y) pon(y, desh()); $$('[data-deshace]').forEach(b => b.onclick = deshace) }; $$('[data-deshace]', m).forEach(b => b.onclick = deshace);
  $$('[data-ses]', m).forEach(b => b.onclick = () => ficha(D.plan.s[b.dataset.ses], '', cambia)); $$('[data-nueva]', m).forEach(b => b.onclick = () => cogida ? cambia(null, { nueva: { ...cogida, d: b.dataset.nueva } }, `${cogida.n}, añadida el ${fecha(b.dataset.nueva)}.`, cogida.p) : ficha(null, b.dataset.nueva, cambia));
  let lleva_, trae; $$('.cal .ch', m).forEach(b => { b.ondragstart = v => { lleva_ = D.plan.s[b.dataset.ses]; v.dataTransfer.effectAllowed = 'move'; v.dataTransfer.setData('text/plain', lleva_.n) }; b.ondragend = () => { lleva_ = null; $$('.cal .cae', m).forEach(q => q.classList.remove('cae')) } });
  $$('.cal [data-dia]', m).forEach(c => { c.ondragover = v => { if (lleva_ || trae) { v.preventDefault(); c.classList.add('cae') } }; c.ondragleave = v => { if (!c.contains(v.relatedTarget)) c.classList.remove('cae') }; c.ondrop = v => { v.preventDefault(); if (trae) return cambia(null, { nueva: { ...trae, d: c.dataset.dia } }, `${trae.n}, añadida el ${fecha(c.dataset.dia)}.`, trae.p); const x = lleva_; if (x && x.d !== c.dataset.dia) cambia(x, { a: c.dataset.dia }, `Pasada al ${fecha(c.dataset.dia)}.`) } });
  const B = $('.bandeja', m); if (B) {
    lista($('.tuyas', B), (x, pinta) => { cogida = cogida && llave(cogida) === llave(x) ? null : x; $('#calendario').classList.toggle('poniendo', !!cogida); pinta(); avisar(cogida ? 'Ahora toca el + de cada día donde la quieras. Púlsala otra vez para soltarla.' : 'Suelta.') },
      (b, x) => { b.ondragstart = v => { trae = x; v.dataTransfer.effectAllowed = 'copy'; v.dataTransfer.setData('text/plain', x.n) }; b.ondragend = () => { trae = null; $$('.cal .cae', m).forEach(q => q.classList.remove('cae')) } });
    const guardaS = async (s, dice) => { try { await api('/api/ajustes', { semanas: s }); await vuelve(dice) } catch (x) { avisar(x.message) } }, G = D.semanas || [];
    $('#guarda', B).onsubmit = v => { v.preventDefault(); const c = v.target.elements, w = +c.w.value.slice(1), n = c.n.value.trim(); if (!n) return c.n.focus(); const s = c.w.value[0] === 'h' ? hecha(w) : deSemana(w).filter(x => x.e !== 'no').map(({ e, ...x }) => x); if (!s.length) return avisar('Esa semana no tiene nada que guardar.'); guardaS([...G.filter(g => g.n !== n), { n, s }], `«${n}» guardada.`) };
    $$('[data-suelta]', B).forEach(b => b.onclick = () => { if (!b.dataset.seguro) { b.dataset.seguro = 1; b.removeAttribute('aria-label'); b.textContent = '¿Seguro?'; return } guardaS(G.filter((_, i) => i !== +b.dataset.suelta), 'Semana quitada de las guardadas.') });
    if ($('#pone', B)) $('#pone', B).onsubmit = v => {
      v.preventDefault(); const c = v.target.elements, g = G[c.g.value], w = +c.w.value, e = listo(), fuera = c.q.checked, q = D.plan.s.filter(x => { const k = num(x.d); return !(fuera && k >= w && k < w + 7 && !x.e && !e.has(x) && x.d !== D.cita?.fecha) }), ya = new Set(q.map(x => x.d + llave(x)));
      const s = g.s.map(x => ({ ...x, d: iso(w + ds(num(x.d))) })).filter(x => !ya.has(x.d + llave(x))); if (!s.length) return avisar('Esa semana ya tiene todo eso.');
      guarda({ plan: { ...D.plan, s: [...q, ...s] } }, `«${g.n}» puesta en la semana del ${corta(iso(w))}: ${plural(s.length, 'sesión', 'sesiones')}.`, true) };
  }
  const T = $('#trueque', m); if (T) T.onsubmit = async v => {
    v.preventDefault(); const c = T.elements, f = c.f.value, a = +c.a.value, b = +c.b.value, w = lunes(NHOY) + 7, e = listo(); if (a === b) return avisar('Elige dos días distintos.');
    let n = 0; const s = D.plan.s.map(x => { const k = num(x.d), i = ds(k); if (x.f !== f || k < w || x.e || e.has(x) || x.d === D.cita?.fecha || i !== a && i !== b) return x; n++; return { ...x, d: iso(k + (i === a ? b - a : a - b)) } });
    if (!n) return avisar('No queda nada de eso esos días.'); guarda({ plan: { ...D.plan, s } }, `${plural(n, 'sesión cambiada', 'sesiones cambiadas')} de día.`, true)
  };
  const suyo = $('input[type=file]', m); if (suyo) suyo.onchange = async e => { const f = e.target.files[0]; if (!f) return; let x; try { x = JSON.parse(await f.text()) } catch { return avisar('Ese archivo no es un plan de Folgo.') } await manda(x, 'Plan guardado.') };
  const lleva = (sel, x, dice) => { const b = $(sel, m); if (b) b.onclick = async () => { b.disabled = true; try { const r = await api('/api/rodillo', x); const y = scrollY; await recarga(); scrollTo(0, y); avisar(dice(r)) } catch (e) { b.disabled = false; avisar(e.message) } } };
  lleva('[data-envia]', {}, r => `Listo: ${plural(r.nuevas, 'entreno puesto', 'entrenos puestos')}${r.quitadas ? ` y ${plural(r.quitadas, 'quitado', 'quitados')}` : ''} en intervals.icu.`); lleva('[data-retira]', { quitar: true }, () => 'Quitados de intervals.icu.');
  const F = $('#ftp', m); if (F) F.onsubmit = async v => { v.preventDefault(); const b = $('button', F); b.disabled = true; try { const dice = await ponFtp(+F.elements.w.value), y = scrollY; await recarga(); scrollTo(0, y); avisar(dice) } catch (x) { b.disabled = false; avisar(x.message) } };
  const c = $('[data-ics]', m); if (c) c.onclick = () => { const e = listo(); baja(new Blob([ics(D.plan.n, D.plan.s.filter(x => x.d >= HOY && !x.e && !e.has(x)))], { type: 'text/calendar' }), limpio(D.plan.n) + '.ics') };
  const s = $('[data-saca]', m), q = $('[data-quita]', m); if (s) s.onclick = () => baja(new Blob([JSON.stringify(D.plan)], { type: 'application/json' }), limpio(D.plan.n) + '.json');
  if (q) q.onclick = () => { if (q.dataset.seguro) return manda(null, 'Plan quitado.'); q.dataset.seguro = 1; q.textContent = 'Púlsalo otra vez para quitarlo' };
}
