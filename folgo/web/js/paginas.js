import { h, pon, $, $$, api, num, iso, HOY, NHOY, ponHoy, ds, lunes, fecha, corta, relativo, nf, hm, reloj, suma, media, ritmo, FAM, dep, color, SEM, MES, avisar, baja, guardado, recordar, globo, plural } from './util.js';
import { bloque, chispa, suaviza, graf, leyenda } from './graficas.js';
import { roda } from './roda.js';
import { Mapa, decodificar, aMundo, saltos, cuadros, mayorBloque, ladoKm } from './mapa.js';
import { abrir } from './ficha.js';
import { verAnio } from './anio.js';
import { DIAS, habitos, habitosHoy, planHoy, previsto, quedaHoy } from './plan.js';
import { predice, empujon } from './rodillo.js';

export let D;
export const usar = d => { ponHoy(); D = d; D.porId = new Map(D.acts.map(a => [a.id, a])); D.bien = new Map(D.bienestar.map(b => [b.dia, b])) };
const RANGOS = { '12 semanas': 84, '6 meses': 182, '1 año': 365, 'Todo': 0 };
const est = guardado('estado', { rango: '6 meses', medida: 'horas', fam: null });
const guarda = () => recordar('estado', est);
const inicio = () => { const d = RANGOS[est.rango]; return d ? iso(lunes(NHOY - d + 1)) : D.acts[0].t.slice(0, 10) };
const modos = (nombre, ops, act) => h`<div class="modos" role="group" aria-label="${nombre}" data-modo="${nombre}">${ops.map(o => h`<button data-v="${o}" aria-pressed="${o === act}">${o}</button>`)}</div>`;
const alModo = (el, f) => el.addEventListener('click', e => { const b = e.target.closest('[data-modo] button'); if (b) f(b.parentNode.dataset.modo, b.dataset.v) });
const dias = (a, b) => Array.from({ length: num(b) - num(a) + 1 }, (_, i) => iso(num(a) + i));
const nombre = a => h`<button class="nom ${/\S{25}/.test(a.n) ? 'parte' : ''}" data-abre="${a.id}"><i style="background:var(--${a.f})" title="${FAM[a.f]}"></i>${a.n || dep(a.s)}</button>`;

/* Fondo y fatiga: los de intervals.icu si están al día y completos; si no, calculados con la carga propia.
   Si el propio sale bastante mayor es que a intervals.icu le faltan entrenos que aquí sí están. */
let _forma; export function forma() {
  if (_forma?.d === D) return _forma;
  const n0 = num(D.acts[0].t), N = Math.max(1, NHOY - n0 + 1), c = Array(N).fill(0); D.acts.forEach(a => { if (num(a.t) <= NHOY) c[num(a.t) - n0] += a.l });   // un reloj mal en hora puede traer una de mañana
  let F = 0, T = 0; const x = [], fondo = [], fatiga = []; c.forEach((v, i) => { x.push(iso(n0 + i)); fondo.push(F += (v - F) / 42); fatiga.push(T += (v - T) / 7) });
  const u = ultimos('fondo', 14), ajena = u.length >= 10 && F <= u[0] * 1.1; if (ajena) x.forEach((k, i) => { const b = D.bien.get(k); fondo[i] = b?.fondo ?? null; fatiga[i] = b?.fatiga ?? null });
  return _forma = { d: D, x, fondo, fatiga, ajena };
}
/* Una prueba larga infla el fondo de golpe; no es forma ganada y se va sola. Si pesa, se dice. */
function pico() {
  const f = forma(), k = f.fondo.at(-1); if (!k || NHOY - num(D.acts[0].t) < 60) return '';
  const c = Array(42).fill(0); D.acts.forEach(a => { const i = NHOY - num(a.t); if (i >= 0 && i < 42) c[41 - i] += a.l });
  const [q, hace] = empujon(c), dia = iso(NHOY - hace), a = q > .1 * k && hace > 0 && D.acts.filter(a => a.t.slice(0, 10) === dia).reduce((x, a) => !x || a.l > x.l ? a : x, null);
  return a ? h`<p class="nota">De tu fondo de ${nf(k)}, ${nf(q)} vienen de un solo día: <button class="enlace" data-abre="${a.id}">${a.n || dep(a.s)}</button>, el ${corta(a.t)}. Una prueba grande lo sube de golpe y luego se va sola; lo que cuenta es lo de cada semana.</p>` : '';
}
const ultimos = (campo, n, hasta = NHOY) => Array.from({ length: n }, (_, i) => D.bien.get(iso(hasta - i))?.[campo]).filter(v => v > 0);
/* menos de 4 h casi siempre es que el reloj se quitó o se quedó sin batería */
const sueno = b => b?.sueno >= 14400 ? b.sueno : null;

/* La carga de esta semana y el margen de lo habitual, por la media de las cuatro anteriores: subir mucho de golpe es lo que lesiona. */
function habitual() {
  const L0 = lunes(NHOY), de = (i, j) => suma(D.acts.filter(a => num(a.t) >= i && num(a.t) < j), a => a.l), m = de(L0 - 28, L0) / 4;
  return num(D.acts[0].t) <= L0 - 28 && m > 20 ? [de(L0, L0 + 7), m * .8, m * 1.3] : [];
}
/* La próxima cita que has apuntado, si no ha pasado ya. */
const proxima = () => D.cita && num(D.cita.fecha) >= NHOY ? { ...D.cita, faltan: num(D.cita.fecha) - NHOY } : null;
/* La cita ya hecha: lo más largo de ese deporte aquel día (el calentamiento va aparte). Se cuenta durante una semana. */
const cumplida = () => { const c = D.cita, d = c ? NHOY - num(c.fecha) : -1; return d >= 0 && d <= 7 ? D.acts.filter(a => a.f === c.f && a.t.slice(0, 10) === c.fecha).reduce((x, a) => !x || a.m > x.m ? a : x, null) : null };
/* Qué harías hoy, con tus mejores esfuerzos de 90 días; a maratón, solo desde 10 km o más. */
const pie = () => predice(Object.entries(D.recientes || {}).filter(([k]) => KM[k] >= 5).map(([k, [s, id]]) => [KM[k], s, deCarrera(D.porId.get(id))]));
const harias = (km, p = pie()) => { km = [21.0975, 42.195].find(k => Math.abs(k - km) < .11) ?? km; return p && km >= 5 && (km < 42 || (p.larga || p.base).km >= 10) && p.en(km) };
/* Con qué se mide un ejercicio: kilos si los hay, si no segundos o repeticiones. Cada fila es [día, peso, repeticiones, volumen, segundos]. */
export const medida = l => l.some(q => q[1]) ? [1, 'kg'] : l.some(q => q[4]) ? [4, 's'] : [2, 'rep.'];
export const sesiones = n => D.fuerza.filter(q => q[1] === n).map(([d, , p, r, v, s]) => [d, p, r, v, s]);
/* El dolor que frena: el de hoy o, si aún no lo has apuntado, el de ayer. */
export const dolor = () => { const M = D.molestia, h = M?.d[HOY], v = h ?? M?.d[iso(NHOY - 1)]; return v >= 4 && `${h == null ? 'Ayer apuntaste' : 'Hoy has apuntado'} un ${v} en «${M.n}».` };
function consejo() {
  const f = forma(), k = f.fondo.findLastIndex(v => v != null), forma_ = k >= 0 ? f.fondo[k] - f.fatiga[k] : 0, rel = k >= 0 && f.fondo[k] > 5 ? forma_ / f.fondo[k] : 0;
  const bh = D.bien.get(HOY), an = sueno(bh?.sueno > 0 ? bh : D.bien.get(iso(NHOY - 1))), noches = D.bienestar.slice(-60).map(sueno).filter(Boolean), msu = noches.length > 6 ? media(noches) : 0;      // con tres noches aún no hay un «normal»
  const v7 = media(ultimos('hrv', 7)), b60 = ultimos('hrv', 60), m60 = media(b60), sd = Math.sqrt(media(b60.map(v => (v - m60) ** 2)));
  // pasear o estirar no carga: ni cuenta como día seguido de entreno ni da el día por cumplido
  const hechos = new Set(D.acts.filter(a => !['caminar', 'suave'].includes(a.f)).map(a => num(a.t))), hoy = D.acts.filter(a => a.t.slice(0, 10) === HOY && (a.f !== 'caminar' || a.m >= 2700)); let seg = 0; for (let n = NHOY - 1; hechos.has(n); n--) seg++;
  let p = 0; const r = [], ojo = seg >= 3 ? [`Llevas ${seg} días seguidos`] : [];       // lo que hoy pide cuidado, para no decir «nada te frena» justo al lado
  if (k >= 0) { if (rel < -.12) ojo.push('Vienes cargado'); p += rel < -.3 ? -2 : rel < -.12 ? -1 : rel > .08 ? 1 : 0; r.push(['Forma', (forma_ > 0 ? '+' : '') + nf(forma_).replace('-', '−'), rel < -.3 ? 'muy cargado' : rel < -.12 ? 'cargado' : rel > .08 ? 'fresco' : 'en equilibrio']) }
  if (an) { const d = msu && an - msu; if (an < 21600) ojo.push('Has dormido poco'); p += an < 21600 ? -1 : d > 1800 ? 1 : 0; r.push(['Sueño', hm(an), !msu ? '' : Math.abs(d) < 900 ? 'como siempre' : `${hm(Math.abs(d))} ${d > 0 ? 'más' : 'menos'} de lo normal`]) }
  if (b60.length > 14 && v7) { if (v7 < m60 - sd) ojo.push('La HRV está por debajo de tu rango'); p += v7 < m60 - sd ? -1 : v7 > m60 + sd / 2 ? 1 : 0; r.push(['HRV, 7 días', nf(v7) + ' ms', v7 < m60 - sd ? 'por debajo de tu rango' : v7 > m60 + sd / 2 ? 'alta para ti' : 'en tu rango']) }
  const rh = ultimos('reposo', 2)[0], r60 = ultimos('reposo', 60, NHOY - 1); if (rh && r60.length > 14) { const q = media(r60), d = Math.round(rh - q), raro = Math.abs(rh - q) >= Math.max(4, 1.5 * Math.sqrt(media(r60.map(v => (v - q) ** 2)))); if (raro && d > 0) ojo.push('El pulso en reposo está algo alto'); p += raro && d > 0 ? -1 : 0; r.push(['Reposo', nf(rh) + ' ppm', raro ? `${Math.abs(d)} ${d > 0 ? 'más' : 'menos'} de lo normal` : 'como siempre']) }
  const poco = NHOY - num(D.acts[0].t) < 14 || D.acts.filter(a => num(a.t) > NHOY - 42).length < 5; if (poco) r.shift();
  p += seg >= 5 ? -2 : seg >= 3 ? -1 : 0; const van = seg + (hechos.has(NHOY) ? 1 : 0); r.push(['Seguidos', `${van} ${van === 1 ? 'día' : 'días'}`, seg >= 5 ? 'el cuerpo pide un descanso' : seg >= 3 ? 'ya empiezan a pesar' : seg ? 'sin problema' : D.acts.some(a => num(a.t) === NHOY - 1) ? 'ayer, algo suave' : van ? 'empiezas hoy' : 'ayer, sin entreno']);
  const gim = D.acts.findLast(a => a.f === 'fuerza'); const d = gim && NHOY - num(gim.t); if (d < 60) { r.push(['Gimnasio', d > 1 ? `hace ${d} días` : d ? 'ayer' : 'hoy', d > 5 ? 'ya toca' : 'al día']) }
  const [lleva, , hi] = habitual(); if (rel < -.3 || lleva > hi) p = Math.min(p, -1);      // muy cargado no es día de «nada te frena»
  const mal = dolor(); if (mal) p = Math.min(p, -1);      // con dolor no es día de apretar
  const c = proxima(), cerca = c?.faltan > 0 && c.faltan <= 3; if (cerca) p = Math.min(p, -1);      // en los últimos días ya no se gana forma, solo cansancio
  const falta = quedaHoy(), espera = c?.faltan === 0 && !cumplida(), t = hoy.length && !espera && falta.length ? ['Hoy aún te falta', `${falta.map(x => `${x.n}, ${hm(x.m * 60)}`).join(', y ')}. Ya llevas ${hm(suma(hoy, a => a.m))} de ${hoy.length === 1 ? hoy[0].n || dep(hoy[0].s) : hoy.length + ' actividades'}.`]
    : hoy.length && !espera ? ['Hoy ya has cumplido', `${hoy.length === 1 ? hoy[0].n || dep(hoy[0].s) : hoy.length + ' actividades'}, ${hm(suma(hoy, a => a.m))}. Ahora toca recuperar.`]
    : espera ? ['Hoy es el día', `${c.nombre}. El trabajo ya está hecho: sal con calma y disfruta.`]
    : poco ? ['Hoy, a tu ritmo', NHOY - num(D.acts[0].t) >= 60 ? 'Llevas unas semanas con poco movimiento. Empieza suave y ve subiendo.' : 'Folgo todavía te está conociendo. Con un par de semanas de entrenos empezará a aconsejarte.']
    : p <= -3 ? ['Hoy, descansa', rel < -.12 || seg >= 3 ? 'Llevas mucha carga encima. Parar hoy te hace mejorar más que entrenar.' : 'Tu cuerpo pide parar. Duerme y recupera antes de volver a apretar.'] : p < 0 ? ['Hoy, algo suave', mal ? `${mal} Si te mueves, que sea con algo que no lo despierte.` : cerca ? `${c.faltan === 1 ? 'Mañana es' : `En ${c.faltan} días es`} ${c.nombre}. Llega descansado: ahora ya no se gana forma.` : 'Un paseo, movilidad o un rodaje tranquilo. Deja lo duro para cuando el cuerpo esté más fresco.']
      : p >= 2 && !ojo.length ? ['Hoy, a por todas', 'Has recuperado bien y tienes buena forma. Buen día para series, partido o tirada larga.'] : ['Hoy, entreno normal', `${ojo[0] || 'Nada te frena'}. Haz lo que tenías pensado, sin forzar de más.`];
  return { t, r };
}

const faltan = (s, m) => {
  if (!s && !m) return 'Hoy acaban la semana y el mes.';
  if (s > 1 && m > 1) return `Quedan ${s} días de semana y ${m} de mes.`;
  const q = (n, de) => n ? `${n === 1 ? 'queda' : 'quedan'} ${plural(n, 'día', 'días')} de ${de}` : `hoy acaba ${de === 'mes' ? 'el mes' : 'la semana'}`, t = `${q(s, 'semana')} y ${q(m, 'mes')}.`;
  return t[0].toUpperCase() + t.slice(1);
};
/* Lo que hiciste este mismo día otros años; de cada año, lo más largo. */
const taldia = () => { const l = new Map(); D.acts.forEach(a => { const y = a.t.slice(0, 4); if (a.t.slice(5, 10) === HOY.slice(5) && y < HOY.slice(0, 4) && !(l.get(y)?.m > a.m)) l.set(y, a) }); return [...l.values()].reverse().slice(0, 3) };
function comoFue(a) {
  const e = a.b != null && en5(a), v = e ? D.acts.filter(x => x.b != null).map(en5).filter(Boolean) : [], pos = v.filter(x => x < e).length + 1;
  return h`<div class="cita"><div class="cab"><h2>${D.cita.nombre}</h2><span class="gris">${relativo(a.t)}</span></div><p class="gris">Hecha: <b>${reloj(a.b ?? a.m)}</b>${a.km ? h`, ${nf(a.km, 1)} km a ${ritmo({ ...a, m: a.b ?? a.m })}` : ''}. ${v.length > 2 ? pos === 1 ? h`<b>Tu mejor carrera con dorsal</b>, comparándolas todas a 5 km.` : `Tu ${pos}.ª mejor de ${v.length} con dorsal, comparándolas todas a 5 km.` : ''}</p><p class="tras"><button class="boton" data-abre="${a.id}">Ver la actividad</button>${conDorsal(a.f) && a.b == null && !a.nd ? h`<button class="boton" data-condorsal>Apuntarla con dorsal</button>` : ''}<a class="gris" href="#datos/objetivos">Poner la siguiente</a></p></div>`;
}
export function hoy(m, _, recarga) {
  const { t, r } = consejo(), L0 = lunes(NHOY), sem = D.acts.filter(a => num(a.t) >= L0), M = D.metas, mes = D.acts.filter(a => a.t.slice(0, 7) === HOY.slice(0, 7)), falta = previsto(), porHacer = suma(falta.flat().filter(x => !x.si), x => x.m * 60), dudosas = falta.flat().filter(x => x.si), tope = Math.max(3600, ...falta.map((q, i) => suma(sem.filter(a => num(a.t) === L0 + i), a => a.m) + suma(q, x => x.m * 60)));
  const su = Array.from({ length: 7 }, (_, i) => sueno(D.bien.get(iso(NHOY - i)))).filter(Boolean);
  const h_ = s => hm(s).replace(/ h 00$/, ' h'), quedan = 6 - ds(NHOY), quedaMes = num(iso(num(HOY.slice(0, 8) + '01') + 31).slice(0, 8) + '01') - NHOY - 1;
  const ses = D.plan?.s || [], mm = HOY.slice(0, 7), sinCorrer = M.correr > 0 && ses[0]?.d <= mm + '-01' && ses.at(-1).d > mm + '-31' && !ses.some(x => x.f === 'correr' && x.d.slice(0, 7) === mm);      // un objetivo que contradice al plan no anima: despista
  const A0 = num(HOY.slice(0, 4) + '-01-01'), alAno = suma(D.acts.filter(a => num(a.t) >= A0 && num(a.t) <= NHOY), a => a.m), va = alAno - M.ano * 3600 * (NHOY - A0) / (num(iso(A0 + 366).slice(0, 4) + '-01-01') - A0);      // hasta ayer: lo de hoy aún está por hacer
  const metas = [['Horas, semana', suma(sem, a => a.m), M.horas * 3600, h_], ['Días activos, semana', new Set(sem.map(a => a.t.slice(0, 10))).size, M.dias, nf], ['Gimnasio, semana', sem.filter(a => a.f === 'fuerza').length, M.fuerza, nf],
    ['Correr, mes', suma(mes.filter(a => a.f === 'correr'), a => a.km), sinCorrer ? 0 : M.correr, x => nf(x) + ' km'], ['Horas, año', alAno, M.ano * 3600, h_], ['Sueño, 7 noches', media(su), su.length ? M.sueno * 3600 : 0, h_]].filter(x => x[2] > 0);
  const [lleva, lo, hi] = habitual(), esc = Math.max(hi * 1.25, lleva * 1.05), dec = x => nf(Math.round(x / 5) * 5);
  const margen = hi ? h`<div class="margen"><p>Llevas <b>${nf(lleva)}</b> de carga. Lo habitual en ti, de ${dec(lo)} a ${dec(hi)} a la semana.</p><div aria-hidden="true"><b style="left:${lo / esc * 100}%;width:${(hi - lo) / esc * 100}%"></b><i style="width:${lleva / esc * 100}%"></i></div><p class="gris">${lleva > hi ? 'Vas por encima de lo que sueles: toca aflojar.' : lleva >= lo ? 'Ya estás en tu margen.' : quedan && (hi - lleva) / quedan > hi / 3 ? 'Será una semana suave, y no pasa nada: querer recuperarla de golpe es lo que lesiona.' : quedan ? `Hasta el domingo te caben unos ${dec(hi - lleva)} más sin pasarte.` : 'Semana suave.'}</p></div>` : '';
  const L = D.acts.filter(a => num(a.t) >= L0 - 7 && num(a.t) < L0), pasada = ds(NHOY) < 2 && L.length ? h`<p class="nota" style="margin-top:14px">La semana pasada, ${hm(suma(L, a => a.m))} en ${plural(L.length, 'actividad', 'actividades')}.</p>` : '';
  const c = proxima(), y = c?.f === 'correr' && harias(c.km), largo = c?.km ? Math.max(0, ...D.acts.filter(a => a.f === c.f && num(a.t) > NHOY - 42).map(a => a.km)) : 0;
  const he = cumplida(), cita = he ? comoFue(he) : c ? h`<div class="cita"><div class="cab"><h2>${c.nombre}</h2><span class="gris">${c.faltan ? c.faltan === 1 ? 'mañana' : `faltan ${c.faltan} días` : 'es hoy'}</span></div><p class="gris">${fecha(c.fecha)}${c.km ? `, ${nf(c.km, 1)} km` : ''}. ${y ? h`A día de hoy podrías hacer <b>${reloj(y)}</b>, a ${reloj(y / c.km)} /km. ` : ''}${largo ? `Lo más largo que has hecho en seis semanas: ${nf(largo, 1)} km.` : ''}</p></div>` : '';
  const movil = matchMedia('(max-width:900px)').matches, RO = h`<div class="roda"></div>`;     // en el teléfono, antes lo de hoy que lo del año
  pon(m, h`<section class="portada"><div><h1>${t[0]}</h1><p class="lema">${t[1]}</p><dl class="datos">${r.map(x => h`<div><dt>${x[0]}</dt><dd><b>${x[1]}</b><span>${x[2]}</span></dd></div>`)}</dl>${planHoy()}${habitosHoy()}${molestiaHoy()}${cita}</div>${movil ? '' : RO}</section>
<section class="dos"><div><div class="cab"><h2>Esta semana</h2><span class="gris">${sem.length ? `Llevas ${hm(suma(sem, a => a.m))}.` : porHacer ? '' : 'Aún sin actividades.'}${porHacer ? ` Te quedan ${hm(porHacer)} del plan.` : ''}</span></div><div class="semana">${SEM.map((d, i) => { const l = sem.filter(a => num(a.t) === L0 + i); return h`<div class="${L0 + i === NHOY ? 'hoy' : ''}"><div class="col">${falta[i].map(x => h`<a class="previsto ${x.si ? 'quiza' : ''}" href="#plan" style="height:${x.m * 60 / tope * 110}px;border-color:var(--${x.f})" aria-label="Del plan: ${x.n}, ${hm(x.m * 60)}${x.si ? ', si puedes' : ''}" title="Del plan: ${x.n} · ${hm(x.m * 60)}${x.si ? ', si puedes' : ''}"></a>`)}${l.map(a => h`<button data-abre="${a.id}" style="height:${a.m / tope * 110}px;background:var(--${a.f})" aria-label="${a.n || dep(a.s)}, ${hm(a.m)}" title="${a.n || dep(a.s)} · ${hm(a.m)}"></button>`)}</div><span>${d}</span><span>${l.length ? hm(suma(l, a => a.m)) : falta[i].length ? hm(suma(falta[i], x => x.m * 60)) : ''}</span></div>` })}</div>${dudosas.map(x => h`<p class="nota" style="margin-top:14px">Aparte, el ${DIAS[ds(num(x.d))]}: ${x.n}, ${hm(x.m * 60)}, solo si ${x.si}.</p>`)}${pasada}${margen}</div>
<div><div class="cab"><h2>Objetivos</h2><a class="gris" href="#datos/objetivos">Cambiar</a></div><ul class="metas">${metas.map(([n, v, o, f]) => h`<li><span>${n}</span><div class="barra"><i style="width:${Math.min(100, v / o * 100)}%"></i></div><span><b class="${v >= o ? 'verde' : ''}">${f(v)}</b> de ${f(o)}</span></li>`)}</ul>${metas.length ? h`<p class="nota" style="margin-top:18px">${faltan(quedan, quedaMes)}${sinCorrer ? ' Tu plan no tiene carrera este mes, así que el objetivo de correr descansa.' : ''}${M.ano > 0 && NHOY - A0 > 6 ? ` En el año vas ${Math.abs(va) < 1800 ? 'justo al ritmo' : `${hm(Math.abs(va))} por ${va > 0 ? 'delante' : 'detrás'}`}.` : ''}</p>` : ''}</div></section>
${movil ? h`<section>${RO}</section>` : ''}<section><div class="cab"><h2>Lo último</h2><a class="gris" href="#actividades">Ver todas</a></div>${listado(D.acts.slice(-7).reverse())}${taldia().map((a, i) => h`<p class="taldia">${i ? 'Y en' : 'Tal día como hoy, en'} ${a.t.slice(0, 4)}: <button data-abre="${a.id}">${a.n || dep(a.s)}</button>, ${a.km ? nf(a.km, 1) + ' km en ' : ''}${hm(a.m)}.</p>`)}</section>`);
  roda($('.roda', m), D.acts, abrir, y => verAnio(D, y, rutas));
  apunta(m, recarga); habitos(m, recarga);
  const cd = $('[data-condorsal]', m); if (cd) cd.onclick = async () => { cd.disabled = true; try { await api('/api/ajustes', { dorsales: he.o.map(o => [...o, true]) }); avisar('Apuntada en Récords, con tus otras pruebas.'); await recarga() } catch (e) { cd.disabled = false; avisar(e.message) } };
}

const COLS = [['t', 'Fecha'], ['n', 'Actividad'], ['m', 'Tiempo'], ['km', 'Distancia'], ['v', 'Ritmo'], ['p', 'Pulso'], ['c', 'Kcal'], ['l', 'Carga']];
const listado = (l, orden) => h`<div class="desliza"><table class="larga"><thead><tr>${COLS.map(([k, n], i) => h`<th class="${i > 1 ? 'n' : ''} ${k === 'km' ? 'km' : ''}" ${orden?.[0] === k ? h`aria-sort="${orden[1] > 0 ? 'ascending' : 'descending'}"` : ''}>${orden ? h`<button data-orden="${k}">${n}${orden[0] === k ? (orden[1] > 0 ? ' ↑' : ' ↓') : ''}</button>` : n}</th>`)}</tr></thead><tbody>${l.map(a => h`<tr data-id="${a.id}"><td class="gris">${relativo(a.t)}</td><td>${nombre(a)}${a.w?.[1] ? h`<span class="apunte">${a.w[1]}</span>` : ''}</td><td class="n">${hm(a.m)}</td><td class="n km">${a.km ? nf(a.km, 1) + ' km' : ''}</td><td class="n">${ritmo(a)}</td><td class="n">${a.p || ''}</td><td class="n">${a.c ? nf(a.c) : ''}</td><td class="n">${a.l || ''}</td></tr>`)}</tbody></table></div>`;

/* Una fila por semana y una columna por día: se ve de un vistazo qué hiciste, cuándo paraste y cuánto sumó. */
const semanas = (l, n, todo) => {
  if (!l.length) return ''; const de = new Map(), t = l.map(a => num(a.t)), fin = lunes(t.reduce((a, b) => Math.max(a, b))), ini = lunes(t.reduce((a, b) => Math.min(a, b))), H = s => `${Math.floor(Math.round(s / 60) / 60)}:${String(Math.round(s / 60) % 60).padStart(2, '0')}`; l.forEach(a => { const k = num(a.t); de.has(k) ? de.get(k).push(a) : de.set(k, [a]) });
  const W = Array.from({ length: Math.min(n, (fin - ini) / 7 + 1) }, (_, i) => fin - i * 7);
  return h`<table class="sems"><thead><tr><th>Semana</th>${SEM.map(d => h`<th>${d}</th>`)}<th class="n">Tiempo</th><th class="n">Distancia</th><th class="n">Carga</th><th class="n">Sueño</th></tr></thead><tbody>${W.map(w => { const D7 = Array.from({ length: 7 }, (_, i) => w + i), v = D7.flatMap(d => de.get(d) || []), su = D7.map(d => sueno(D.bien.get(iso(d)))).filter(Boolean), km = suma(v, a => a.km), a = iso(w), b = iso(w + 6);
    return h`<tr><th scope="row">${a.slice(0, 7) === b.slice(0, 7) ? +a.slice(8) : corta(a)} a ${corta(b)}${b.slice(0, 4) === HOY.slice(0, 4) ? '' : ' ' + b.slice(0, 4)}</th>${D7.map(d => h`<td class="${d === NHOY ? 'hoy' : ''}">${(de.get(d) || []).sort((x, y) => x.t < y.t ? -1 : 1).map(q => h`<button data-abre="${q.id}" title="${q.n || dep(q.s)}" aria-label="${q.n || dep(q.s)}, ${fecha(iso(d))}, ${hm(q.m)}"><i style="background:var(--${q.f})"></i>${H(q.m)}</button>`)}</td>`)}<td class="n"><b>${v.length ? hm(suma(v, q => q.m)) : todo ? 'descanso' : ''}</b></td><td class="n">${km >= .1 ? nf(km, 1) + ' km' : ''}</td><td class="n">${nf(suma(v, q => q.l)) === '0' ? '' : nf(suma(v, q => q.l))}</td><td class="n gris">${su.length > 2 ? hm(media(su)) : ''}</td></tr>` })}</tbody></table>${(fin - ini) / 7 + 1 > n ? h`<p style="margin-top:20px"><button class="boton" data-mas>Ver más</button></p>` : ''}`;
};
/* el mismo desplegable en Actividades y en el Mapa, con los años que hay de verdad */
const periodo = l => h`<select id="cuando" aria-label="Cuándo">${[['', 'Siempre'], ['30', 'Últimos 30 días'], ...[...new Set(l.map(a => a.t.slice(0, 4)))].reverse().map(a => [a, a])].map(([k, n]) => h`<option value="${k}">${n}</option>`)}</select>`;
const fil = { q: '', cuando: '', orden: ['t', -1], n: 60 };
/* Zapatillas y bicis, con el nombre que tienen en Strava. */
export const equipo = g => D.equipo?.[g]?.[0] || '';
export function actividades(m, desde) {
  if (!D.acts.some(a => a.f === est.fam)) est.fam = null;       // un filtro guardado de un deporte que ya no está no se podría quitar
  if (desde) { Object.assign(fil, { ...desde, q: '', cuando: '', n: 60 }); est.fam = null }     // se llega desde una gráfica o un récord: sin los filtros de antes
  const sin = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(), val = { t: a => a.t, n: a => sin(a.n), v: a => ritmo(a) && a.m / a.km };
  const texto = new Map(D.acts.map(a => [a, sin(`${a.n} ${dep(a.s)} ${FAM[a.f]} ${fecha(a.t)} ${a.t.slice(0, 4)} ${equipo(a.g)} ${a.w?.[1] || ''}`)])), A = HOY.slice(0, 4);
  pon(m, h`<section><div class="cab"><h1>Actividades</h1><span class="gris" id="cuenta" role="status"></span></div><div class="buscar"><input type="search" placeholder="Nombre, deporte o nota" aria-label="Buscar" enterkeyhint="search" value="${fil.q}">${periodo(D.acts)}${modos('Ver', ['Lista', 'Semanas'], est.ver || 'Lista')}<div class="chips" id="fam"></div></div><div id="lista"></div></section>`);
  const hay = () => fil.q || fil.cuando || fil.entre || fil.g || est.fam, buscador = () => $('input', m);
  const pinta = () => {
    const q = sin(fil.q).split(/\s+/).filter(Boolean), c = fil.cuando, base = D.acts.filter(a => q.every(p => texto.get(a).includes(p)) && (!c || (c === '30' ? num(a.t) > NHOY - 30 : a.t.startsWith(c))) && (!fil.g || a.g === fil.g) && (!fil.entre || a.t.slice(0, 10) >= fil.entre[0] && a.t.slice(0, 10) <= fil.entre[1])), l = base.filter(a => !est.fam || a.f === est.fam), [k, s] = fil.orden, f = val[k] || (a => a[k]);
    l.sort((a, b) => { const x = f(a), y = f(b); return !x - !y || (x > y ? 1 : x < y ? -1 : 0) * s });   // lo que no tiene ese dato, siempre al final
    pon('#fam', h`${fil.entre ? h`<button data-entre aria-label="Quitar el filtro de fechas">${corta(fil.entre[0])}${fil.entre[0].slice(0, 4) === fil.entre[1].slice(0, 4) ? '' : ' ' + fil.entre[0].slice(0, 4)} a ${corta(fil.entre[1])}${fil.entre[1].slice(0, 4) === A ? '' : ' ' + fil.entre[1].slice(0, 4)} ✕</button>` : ''}${fil.g ? h`<button data-sing aria-label="Quitar el filtro de ${equipo(fil.g)}">${equipo(fil.g)} ✕</button>` : ''}${Object.keys(FAM).filter(f => D.acts.some(a => a.f === f)).map(f => h`<button data-fam="${f}" aria-pressed="${est.fam === f}"><i style="background:var(--${f})"></i>${FAM[f]} <span class="gris">${base.filter(a => a.f === f).length}</span></button>`)}${hay() ? h`<button class="plano" data-limpia>Quitar filtros</button>` : ''}`); $('#cuando').value = c;
    $('#cuenta').textContent = `${nf(l.length)} · ${nf(suma(l, a => a.m) / 3600)} h · ${nf(suma(l, a => a.km))} km`;
    pon('#lista', l.length && est.ver === 'Semanas' ? semanas(l, Math.round(fil.n / 5), l.length === D.acts.length) : l.length ? h`${listado(l.slice(0, fil.n), fil.orden)}${l.length > fil.n ? h`<p style="margin-top:20px"><button class="boton" data-mas>Ver más</button></p>` : ''}` : h`<p class="cargando">Nada coincide con esos filtros.<br><button class="boton" style="margin-top:16px" data-limpia>Quitar filtros</button></p>`);
  };
  alModo($('.buscar', m), (_, v) => { est.ver = v; guarda(); $$('[data-modo] button', m).forEach(b => b.setAttribute('aria-pressed', b.dataset.v === v)); pinta() });
  pinta(); buscador().oninput = e => { fil.q = e.target.value; fil.n = 60; pinta() }; $('#cuando').onchange = e => { Object.assign(fil, { cuando: e.target.value, entre: null, n: 60 }); pinta() };
  m.onclick = e => { const o = e.target.closest('[data-orden]'), f = e.target.closest('[data-fam]'); if (o) fil.orden = [o.dataset.orden, fil.orden[0] === o.dataset.orden ? -fil.orden[1] : 'nv'.includes(o.dataset.orden) ? 1 : -1]; else if (f) { est.fam = est.fam === f.dataset.fam ? null : f.dataset.fam; guarda() } else if (e.target.closest('[data-entre]')) fil.entre = null; else if (e.target.closest('[data-sing]')) fil.g = null; else if (e.target.closest('[data-limpia]')) { Object.assign(fil, { q: '', cuando: '', entre: null, g: null, n: 60 }); est.fam = null; guarda(); buscador().value = '' } else if (e.target.closest('[data-mas]')) fil.n += 200; else return;
    pinta(); if (document.activeElement === document.body) $('#cuando').focus({ preventScroll: true }) };     // el botón pulsado puede haber desaparecido: con teclado no se vuelve a empezar
}

let RUTAS; export const olvidaRutas = () => { RUTAS = null };
const rutas = async () => RUTAS ||= (await api('/api/rutas')).map(([id, t]) => { const a = D.porId.get(id), pts = a && aMundo(decodificar(t)); return a && { a, id, f: a.f, pts, cortes: saltos(pts, a.km) } }).filter(r => r && r.pts.length > 1);
const vista = () => est.vista || (est.calor ? 'Calor' : 'Rutas');
export async function mapa(m) {
  pon(m, h`<section><div class="cab"><h1>Mapa</h1><span class="gris" id="mres" role="status">Cargando rutas</span></div><div class="buscar">${modos('Vista', ['Rutas', 'Calor', 'Explorado'], vista())}<span id="mcu"></span><button class="boton" id="todo">Ver todo</button><div class="chips" id="mfam"></div></div><div class="grande" id="elmapa"></div><p class="nota" id="mexp" hidden></p><div class="tiempo"><button class="boton" id="play">Reproducir</button><input type="range" id="hasta" min="0" aria-label="Hasta qué fecha se ven las rutas"><output id="hf"></output></div></section>`);
  await rutas();
  if (!m.isConnected) return;     // mientras llegaban las rutas te has ido, o se ha pintado otra vez
  if (!RUTAS.length) { $('#mres').textContent = 'Aún no hay rutas con GPS'; return }
  const M = new Mapa($('#elmapa'), { alElegir: r => { $('.elegida', m)?.remove(); if (r) $('#elmapa').insertAdjacentHTML('beforeend', String(h`<button class="elegida" data-abre="${r.id}"><b>${r.a.n || dep(r.a.s)}</b><span>${fecha(r.a.t)} · ${nf(r.a.km, 1)} km · ${ritmo(r.a)}</span></button>`)) } });
  pon('#mcu', periodo(RUTAS.map(r => r.a))); const ra = $('#hasta'), sel = $('#cuando'); let fam = null, cron, n0;
  const pon0 = () => { const c = sel.value, fin = c > 30 ? Math.min(NHOY, num(c + '-12-31')) : NHOY; n0 = c > 30 ? num(c + '-01-01') : c ? NHOY - 29 : num(RUTAS[0].a.t); ra.max = fin - n0; ra.value = ra.max }; pon0();
  const pinta = enc => {
    const lim = n0 + +ra.value, l = RUTAS.filter(r => (!fam || r.f === fam) && num(r.a.t) >= n0 && num(r.a.t) <= lim); M.rutas = l; M.calor = vista() === 'Calor'; M.vistos = null; M.sel = null; $('.elegida', m)?.remove();
    $('#hf').textContent = 'hasta el ' + fecha(iso(lim)); ra.setAttribute('aria-valuetext', fecha(iso(lim))); $('#mres').ariaLive = cron ? 'off' : 'polite'; $('#mres').textContent = `${plural(l.length, 'ruta', 'rutas')} · ${nf(suma(l, r => r.a.km))} km`; $('#mexp').hidden = vista() !== 'Explorado';
    if (vista() === 'Explorado') {
      const zonas = l => new Set(l.flatMap(r => [...(r.z ||= cuadros(r.pts, r.cortes))])), s = M.vistos = zonas(l), y = iso(lim).slice(0, 4), d0 = sel.value === '30' ? iso(n0) : y, ya = zonas(RUTAS.filter(r => (!fam || r.f === fam) && r.a.t < d0)), nuevas = [...s].filter(k => !ya.has(k)).length;
      const b = M.bloque = mayorBloque(s); $('#mres').textContent = `${plural(s.size, 'zona', 'zonas')} · ${plural(nuevas, 'nueva', 'nuevas')}${sel.value === '30' ? '' : ` en ${y}`}`;
      $('#mexp').textContent = l.length ? `Cada cuadro mide unos ${nf(ladoKm(l.at(-1).pts[0][1]), 1)} km de lado y se destapa cuando pasas por él. ${b[0] > 1 ? `El recuadro es tu mayor bloque sin huecos: ${b[0]} × ${b[0]}.` : ''}` : '';
    }
    pon('#mfam', Object.keys(FAM).filter(f => RUTAS.some(r => r.f === f)).map(f => h`<button data-fam="${f}" aria-pressed="${fam === f}"><i style="background:var(--${f})"></i>${FAM[f]}</button>`)); enc ? M.encuadra(l, enc) : M.pinta();
  };
  const para = () => { clearInterval(cron); cron = 0; const b = $('#play'); if (b) b.textContent = 'Reproducir' };
  const encaja = () => vista() === 'Explorado' ? .96 : .8;
  pinta(.8); sel.onchange = () => { para(); pon0(); pinta(encaja()) }; ra.oninput = () => { para(); pinta() };
  $('#play').onclick = () => { if (cron) return para(); if (+ra.value >= +ra.max) ra.value = 0; $('#play').textContent = 'Parar'; cron = setInterval(() => { if (!ra.isConnected || +ra.value >= +ra.max) return para(); ra.value = +ra.value + Math.ceil(ra.max / 240); pinta() }, 50) };
  $('#todo').onclick = () => M.encuadra(M.rutas, 1);
  m.onclick = e => { const f = e.target.closest('[data-fam]'); if (f) { fam = fam === f.dataset.fam ? null : f.dataset.fam; pinta(.8) } };
  alModo($('.buscar', m), (_, v) => { est.vista = v; guarda(); $$('[data-modo] button', m).forEach(b => b.setAttribute('aria-pressed', b.dataset.v === v)); pinta(v === 'Explorado' ? .96 : 0) });
}

const DIAL = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábados', 'domingos'];
const ZON = ['Muy suave', 'Suave', 'Medio', 'Fuerte', 'Máximo'];
const MED = { horas: ['Horas', a => a.m / 3600, x => nf(x, 1) + ' h'], km: ['Kilómetros', a => a.km, x => nf(x, 1) + ' km'], carga: ['Carga', a => a.l, x => nf(x)], veces: ['Veces', () => 1, x => nf(x)] };
export function tendencias(m, ir) {
  const pinta = () => {
    const d0 = [inicio(), iso(Math.min(lunes(num(D.acts[0].t)), lunes(NHOY - 83)))].sort()[1], A = D.acts.filter(a => a.t.slice(0, 10) >= d0), largo = NHOY - num(d0) > 400, [, f, fmt] = MED[est.medida];
    const clave = largo ? a => a.t.slice(0, 7) : a => iso(lunes(num(a.t))), x = largo ? (() => { const o = []; let [y, k] = d0.split('-').map(Number); for (; y * 12 + k <= +HOY.slice(0, 4) * 12 + +HOY.slice(5, 7); k++) { if (k > 12) { k = 1; y++ } o.push(`${y}-${String(k).padStart(2, '0')}`) } return o })() : Array.from({ length: (lunes(NHOY) - lunes(num(d0))) / 7 + 1 }, (_, i) => iso(lunes(num(d0)) + i * 7));
    const ix = new Map(x.map((k, i) => [k, i])), fs = Object.keys(FAM).filter(k => A.some(a => a.f === k && f(a))), ser = fs.map(k => ({ n: FAM[k], color: `var(--${k})`, tipo: 'barra', y: Array(x.length).fill(0) })); A.forEach(a => { const s = ser[fs.indexOf(a.f)]; if (s) s.y[ix.get(clave(a))] += f(a) });
    const fo = forma(), i0 = Math.max(0, fo.x.indexOf(d0));
    pon(m, h`<section><div class="cab"><h1>Tendencias</h1>${modos('Rango', Object.keys(RANGOS), est.rango)}</div><div class="cab"><h2>Volumen por ${largo ? 'mes' : 'semana'}</h2>${modos('Medida', Object.values(MED).map(q => q[0]), MED[est.medida][0])}</div><div id="vol"></div><p class="nota">Pulsa una barra para ver sus actividades.</p></section>
<section><div class="cab"><h2>Forma</h2><p>El fondo es lo que has construido en seis semanas; la fatiga, lo de la última. Si la fatiga va muy por encima, toca aflojar.</p></div><div id="forma"></div>${pico()}</section>
<section><div class="cab"><h2>Intensidad</h2><p id="inp"></p></div><div id="inte"></div></section>
<section class="dos"><div><div class="cab"><h2>Año contra año</h2><p>Lo acumulado desde enero, en ${MED[est.medida][0].toLowerCase()}.</p></div><div id="anios"></div></div><div><div class="cab"><h2>Cuándo te mueves</h2><p id="cuap"></p></div><div id="cuando"></div></div></section>
<section><div class="cab"><h2>Objetivos cumplidos</h2><p>Las últimas 12 semanas, con los objetivos que tienes ahora.</p></div><div id="cumple"></div></section>
<section><div class="cab"><h2>Comparar</h2>${modos('Comparar', ['Mes', 'Trimestre', 'Año'], est.comp || 'Mes')}<p><span id="compt"></span></p></div><div id="comp"></div></section>
<section><div class="cab"><h2>Eficiencia corriendo</h2><p>Metros que avanzas con cada latido. Si sube, corres más con el mismo esfuerzo. Sin trail ni cinta, que la falsean.</p></div><div id="efi"></div></section>`);
    const dia = k => largo ? `${MES[k.slice(5, 7) - 1]} ${k.slice(0, 4)}` : fecha(k).slice(4), rot = largo ? i => `${MES[x[i].slice(5) - 1]} ${x[i].slice(0, 4)}` : i => `Semana del ${corta(x[i])}`;
    bloque($('#vol'), { titulo: 'Volumen', x: x.map(k => largo ? k + '-01' : k), series: ser, fmt, rotulo: rot, dia, alto: 270, alPulsar: i => { ir('actividades', { g: null, entre: largo ? [x[i] + '-01', iso(num(iso(num(x[i] + '-01') + 31).slice(0, 8) + '01') - 1)] : [x[i], iso(num(x[i]) + 6)] }) } });
    if (!fo.ajena && NHOY - num(D.acts[0].t) < 14) pon('#forma', h`<p class="nota">Aparecerá cuando lleves un par de semanas de entrenos.</p>`); else bloque($('#forma'), { titulo: 'Forma', x: fo.x.slice(i0), fmt: q => nf(q), series: [{ n: 'Fondo', color: 'var(--raqueta)', y: fo.fondo.slice(i0), tipo: 'area' }, { n: 'Fatiga', color: 'var(--correr)', y: fo.fatiga.slice(i0), tipo: 'linea', ancho: 1.5 }, { n: 'Forma', color: 'var(--otros)', y: fo.fondo.slice(i0).map((v, i) => v == null ? null : v - fo.fatiga[i0 + i]), tipo: 'linea', ancho: 1.5 }] });
    const conZ = A.filter(a => a.z), zs = ZON.map((n, k) => ({ n, color: `color-mix(in oklab,var(--correr) ${[35, 50, 66, 83, 100][k]}%,var(--fondo))`, tipo: 'barra', y: Array(x.length).fill(0) })); conZ.forEach(a => a.z.forEach((s, k) => zs[k].y[ix.get(clave(a))] += s / 3600));
    const zt = zs.map(z => suma(z.y, v => v)), zT = suma(zt, v => v);
    const suv = Math.round((zt[0] + zt[1]) / zT * 100), fue = Math.round((zt[3] + zt[4]) / zT * 100), pc = [suv, 100 - suv - fue, fue], z0 = Math.max(0, x.findIndex((_, i) => zs.some(z => z.y[i]))); zs.forEach(z => { z.y = z.y.slice(z0) });
    if (zT) { $('#inp').textContent = `${pc[0]}\u00a0% suave (menos de ${nf(D.pulso.max * .7)} ppm), ${pc[1]}\u00a0% medio y ${pc[2]}\u00a0% fuerte (${nf(D.pulso.max * .8)} o más). ${conZ.length < A.length ? `De ${nf(A.length)} actividades, ${plural(conZ.length, 'tiene', 'tienen')} el pulso grabado. ` : ''}Cuentan también las paradas.`; bloque($('#inte'), { titulo: 'Intensidad', x: x.slice(z0).map(k => largo ? k + '-01' : k), series: zs, fmt: q => hm(q * 3600), eje: q => nf(q, 1) + ' h', rotulo: i => rot(i + z0), dia }) } else $('#inp').textContent = 'Aparecerá cuando haya actividades con el pulso grabado.';
    const an = [...new Set(D.acts.map(a => a.t.slice(0, 4)))].slice(-4), xa = Array.from({ length: 366 }, (_, i) => iso(num('2024-01-01') + i)), co = ['var(--linea2)', 'var(--otros)', 'var(--raqueta)', 'var(--correr)'].slice(-an.length);
    const ya = an.map((y, k) => { const t = Array(366).fill(0); D.acts.forEach(a => { if (a.t.slice(0, 4) === y) t[num('2024' + a.t.slice(4, 10)) - num('2024-01-01')] += f(a) }); let s = 0; const lim = y === HOY.slice(0, 4) ? num('2024' + HOY.slice(4)) - num('2024-01-01') : 366; return { n: y, color: co[k], tipo: 'linea', ancho: k === an.length - 1 ? 3 : 1.75, y: t.map((v, i) => i <= lim ? s += v : null) } });
    bloque($('#anios'), { titulo: 'Año contra año', sinAnio: true, x: xa, series: ya, fmt, rotulo: i => corta(xa[i]) });
    const g = Array.from({ length: 7 }, () => Array(18).fill(0)); A.forEach(a => { g[ds(num(a.t))][Math.max(0, +a.t.slice(11, 13) - 6)] += a.m / 3600 }); const mg = Math.max(...g.flat()), md = g.findIndex(r => r.includes(mg)), mh = g[md].indexOf(mg), mas = mg ? `Lo que más, los ${DIAL[md]} ${mh ? `a las ${mh + 6}:00` : 'antes de las 7:00'}.` : '';
    $('#cuap').textContent = `Horas de deporte según el día y la hora de inicio. ${mas}`;
    pon('#cuando', h`<div class="calorh" role="img" aria-label="Mapa de calor por día y hora. ${mas}"><span></span>${Array.from({ length: 18 }, (_, i) => h`<span class="h">${i % 3 ? '' : i + 6}</span>`)}${g.map((r, d) => h`<span>${SEM[d]}</span>${r.map((v, i) => h`<i data-g="${SEM[d]}, ${i ? `${i + 6}:00` : 'antes de las 7:00'}|${nf(v, 1)} h" style="${v ? `background:color-mix(in oklab,var(--raqueta) ${Math.round(18 + 82 * Math.sqrt(v / mg))}%,var(--fondo))` : ''}"></i>`)}`)}</div>`);
    const cu = $('#cuando'); cu.onpointermove = e => { const t = e.target.dataset?.g?.split('|'); globo(e, t && h`<b>${t[0]}</b><span>${t[1]}</span>`) }; cu.onpointerleave = () => globo();
    cumplidos(); comparar();
    const ca = D.acts.filter(a => a.s === 'Run' && a.p > 90 && a.km >= 3 && a.t.slice(0, 10) >= d0), xe = dias(d0, HOY), ye = Array(xe.length).fill(null); ca.forEach(a => { ye[num(a.t) - num(d0)] = a.km * 1000 / (a.m / 60 * a.p) });
    const it = ye.map((v, i) => [v, i]).filter(q => q[0] != null), su = Array(xe.length).fill(null); it.forEach(([, i], k) => { su[i] = media(it.slice(Math.max(0, k - 5), k + 1).map(q => q[0])) });
    if (it.length > 5) bloque($('#efi'), { titulo: 'Eficiencia', x: xe, libre: true, hueco: 60, fmt: q => nf(q, 2) + ' m', eje: q => nf(q, 2), series: [{ n: 'Cada carrera', color: 'color-mix(in oklab,var(--correr) 50%,var(--fondo))', y: ye, tipo: 'punto', r: 3, op: 1 }, { n: 'Media de 6', color: 'var(--correr)', y: su, tipo: 'linea' }] }); else pon('#efi', h`<p class="nota">Hacen falta más carreras con pulso en este rango.</p>`);
  };
  const cumplidos = () => {
    const M = D.metas, fin = lunes(NHOY), W = Array.from({ length: 12 }, (_, i) => fin - 77 + i * 7).filter(w => w + 6 >= num(D.acts[0].t)), S = W.map(w => D.acts.filter(a => { const n = num(a.t); return n >= w && n < w + 7 }));
    const F = [['Horas', M.horas, l => suma(l, a => a.m) / 3600, 1], ['Días activos', M.dias, l => new Set(l.map(a => a.t.slice(0, 10))).size, 0], ['Gimnasio', M.fuerza, l => l.filter(a => a.f === 'fuerza').length, 0], ['Horas de sueño', M.sueno, (l, w) => { const s = dias(iso(w), iso(w + 6)).map(k => sueno(D.bien.get(k))).filter(Boolean); return s.length > 2 ? media(s) / 3600 : null }, 1]].filter(q => q[1] > 0).map(([n, o, f, d]) => [n, o, d, W.map((w, i) => f(S[i], w))]).filter(q => q[3].some(Boolean));
    pon('#cumple', F.length ? h`<ul class="cumple">${F.map(([n, o, d, v]) => { const ok = v.filter(q => q != null && q >= o).length, hay = v.filter((q, i) => q != null && (W[i] !== fin || q >= o)).length; return h`<li><span>${n}, al menos ${nf(o, 1)}</span><span class="gris">${hay ? h`<b>${ok}</b> de ${plural(hay, 'semana', 'semanas')}` : 'tu primera semana'}</span><ol>${v.map((q, i) => h`<li class="${q != null && q >= o ? 'si' : ''}" title="Semana del ${corta(iso(W[i]))}">${q == null ? '' : nf(d ? Math.floor(q * 10 + 1e-6) / 10 : q, d)}</li>`)}</ol></li>` })}</ul><p class="nota" style="margin-top:12px">Cada casilla es una semana; las rellenas, conseguidas. La última es esta, aún sin acabar.</p>` : h`<p class="nota">Pon algún objetivo en Datos y aquí verás las semanas en que lo cumples.</p>`);
  };
  const comparar = () => {
    const Y = +HOY.slice(0, 4), Mo = +HOY.slice(5, 7), t = est.comp || 'Mes', p = (y, k) => { while (k < 1) { k += 12; y-- } return `${y}-${String(k).padStart(2, '0')}-01` }, q = Mo - (Mo - 1) % 3;
    // con menos de una semana no hay nada que comparar: se enseña el último periodo entero
    const I = t === 'Mes' ? [0, 1, 2].map(i => p(Y, Mo - i)) : t === 'Trimestre' ? [0, 3, 6].map(i => p(Y, q - i)) : [0, 1, 2].map(i => p(Y - i, 1)), entero = NHOY - num(I[0]) < 6, [a0, b0] = entero ? I.slice(1) : I, a1 = entero ? iso(num(I[0]) - 1) : HOY, b1 = iso(entero ? num(a0) - 1 : Math.min(num(b0) + NHOY - num(a0), num(a0) - 1));
    $('#compt').textContent = entero ? `${{ Mes: 'Este mes', Trimestre: 'Este trimestre', Año: 'Este año' }[t]} acaba de empezar: aquí va el último completo frente al anterior.` : 'El periodo en curso frente a los mismos días del anterior.';
    const en = (i, f) => D.acts.filter(a => a.t.slice(0, 10) >= i && a.t.slice(0, 10) <= f), A = en(a0, a1), B = en(b0, b1), sm = (i, f) => { const v = dias(i, f).map(k => sueno(D.bien.get(k))).filter(Boolean); return v.length > 2 ? media(v) : 0 };
    const F = [['Tiempo', suma(A, a => a.m), suma(B, a => a.m), hm], ['Actividades', A.length, B.length, nf], ['Distancia', suma(A, a => a.km), suma(B, a => a.km), v => nf(v) + ' km'], ['Desnivel', suma(A, a => a.d), suma(B, a => a.d), v => nf(v) + ' m'], ['Calorías', suma(A, a => a.c), suma(B, a => a.c), nf], ['Carga', suma(A, a => a.l), suma(B, a => a.l), nf], ['Sueño medio', sm(a0, a1), sm(b0, b1), v => v ? hm(v) : 'sin datos']];
    pon('#comp', h`<div class="desliza"><table><thead><tr><th>Medida</th><th class="n">${corta(a0)} a ${fecha(a1).slice(4)}</th><th class="n">${corta(b0)} a ${fecha(b1).slice(4)}</th><th class="n">Cambio</th></tr></thead><tbody>${F.map(([k, a, b, f]) => { const c = a && b ? (a / b - 1) * 100 : null; return h`<tr><td>${k}</td><td class="n">${f(a)}</td><td class="n gris">${f(b)}</td><td class="n">${c == null ? '' : Math.abs(c) < 1 ? 'igual' : (c > 0 ? '+' : '−') + nf(Math.abs(c)) + ' %'}</td></tr>` })}</tbody></table></div>`);
  };
  pinta(); alModo(m, (k, v) => { if (k === 'Rango') est.rango = v; if (k === 'Medida') est.medida = Object.keys(MED).find(q => MED[q][0] === v); if (k === 'Comparar') est.comp = v; guarda(); const y = scrollY; pinta(); scrollTo(0, y) });
}

/* Cómo amaneces después de cada cosa. Cada mañana se compara con las de alrededor (dos semanas antes y dos después), para que
   ni un cambio de reloj ni la época del año cuenten como efecto del deporte. Son unas 30 comparaciones a la vez: con el listón
   habitual de 2 errores típicos, 7 de cada 10 paneles sin ningún efecto enseñarían alguno; con 3,5, uno de cada 20. */
const QUE = { libre: 'un día sin entreno', raqueta: 'jugar', correr: 'correr', caminar: 'caminar', bici: 'la bici', suave: 'pilates o yoga', agua: 'el agua', fuerza: 'el gimnasio', otros: 'otros deportes', tarde: 'entrenar desde las 20\u00a0h' };
const lista = l => new Intl.ListFormat('es', { type: 'disjunction' }).format(l);
function manana() {
  if (!D.acts.length) return '';
  const n0 = Math.max(NHOY - 364, num(D.acts[0].t), num(D.bienestar[0].dia)), N = NHOY - n0 + 1; if (N < 60) return '';
  const B = Array.from({ length: N }, (_, i) => D.bien.get(iso(n0 + i))), C = [['Sueño', b => sueno(b) / 60, 'min', 0], ['HRV', b => b?.hrv, 'ms', 1], ['Reposo', b => b?.reposo, 'ppm', 1]].map(([n, f, u, d]) => {
    const v = B.map(b => f(b) || null); return { n, u, d, r: v.map((x, i) => { const w = v.slice(Math.max(0, i - 14), i + 15).filter(Boolean); return x && w.length > 9 ? x - media(w) : null }) };
  }).filter(c => c.r.filter(x => x != null).length > 40);
  const G = new Map([['libre', new Set(B.keys())]]), mete = (k, i) => G.has(k) ? G.get(k).add(i) : G.set(k, new Set([i]));
  D.acts.forEach(a => { const i = num(a.t) - n0; if (i < 0 || i >= N) return; mete(a.f, i); if (a.f !== 'caminar') { G.get('libre').delete(i); if (+a.t.slice(11, 13) >= 20) mete('tarde', i) } });
  const F = ['libre', ...Object.keys(FAM), 'tarde'].filter(k => G.has(k)).map(k => { const d = [...G.get(k)].map(i => i + 1).filter(i => C.some(c => c.r[i] != null)); return [k, d.length, C.map(c => { const r = d.map(i => c.r[i]).filter(x => x != null); if (r.length < 10) return null; const q = media(r), s = Math.sqrt(media(r.map(x => (x - q) ** 2)) / r.length); return Math.abs(q) > 3.5 * s && +Math.abs(q).toFixed(c.d) ? `${q > 0 ? '+' : '−'}${nf(Math.abs(q), c.d)} ${c.u}` : 'igual' })] }).filter(q => q[2].some(Boolean));
  if (!C.length || F.length < 2) return ''; const si = F.filter(q => q[2].some(x => x && x !== 'igual')), no = F.filter(q => !si.includes(q)).map(q => QUE[q[0]]);
  return h`<section id="manana"><div class="cab"><h2>La mañana siguiente</h2><p>Cómo amaneces después de cada cosa, frente a tus mañanas de esas mismas semanas. Solo cuentan las diferencias que no parecen azar, y es lo que te ha pasado este último año, no una regla.</p></div>${si.length ? h`<div class="desliza"><table class="man"><thead><tr><th>Después de</th><th class="n">Mañanas</th>${C.map(c => h`<th class="n">${c.n}</th>`)}</tr></thead><tbody>${si.map(([k, n, v]) => h`<tr><td>${FAM[k] ? h`<span class="nom"><i style="background:var(--${k})"></i>${FAM[k]}</span>` : k === 'libre' ? 'Un día sin entreno' : 'Entrenar desde las 20\u00a0h'}</td><td class="n gris">${n}</td>${v.map(x => h`<td class="n ${x === 'igual' || !x ? 'gris' : ''}">${x === 'igual' || !x ? x : h`<b>${x}</b>`}</td>`)}</tr>`)}</tbody></table></div>` : ''}${no.length ? h`<p class="nota" style="margin-top:14px">${si.length ? `Después de ${lista(no)} no se ve una diferencia clara.` : 'De momento no se ve ninguna diferencia clara entre unos días y otros.'}</p>` : ''}</section>`;
}

/* Una molestia que quieres seguir: un número del 0 al 10 cada día. No opina: enseña si va a más o a menos. */
const NUMS = v => h`<option value="">sin apuntar</option>${Array.from({ length: 11 }, (_, i) => h`<option value="${i}" ${v === i ? h`selected` : ''}>${i}${i ? i === 10 ? ', el peor' : '' : ', nada'}</option>`)}`;
const molestiaHoy = () => D.molestia ? h`<p class="mol"><label>${D.molestia.n}, de 0 a 10<select data-mol="${HOY}">${NUMS(D.molestia.d[HOY])}</select></label><a class="gris" href="#cuerpo">Cómo va</a></p>` : '';
function apunta(m, recarga) {
  const manda = async (x, dice) => { try { await api('/api/ajustes', { molestia: x }); const y = scrollY; await recarga(); scrollTo(0, y); avisar(dice) } catch (e) { avisar(e.message) } };
  $$('[data-mol]', m).forEach(s => s.onchange = () => manda({ dia: s.dataset.mol, v: s.value === '' ? null : +s.value }, 'Apuntado.'));
  const f = $('#molf', m), q = $('[data-nomol]', m); if (f) f.onsubmit = e => { e.preventDefault(); manda({ n: f.elements.n.value }, 'Listo. Ya puedes apuntarla cada día, también desde Hoy.') };
  const k = $('[data-copia]', m); if (k) k.onclick = async () => { const s = `${D.molestia.n}, de 0 a 10\n` + diario(D.molestia).map(([d, v, l]) => `${corta(d)}: ${v ?? 'sin apuntar'}. ${l || 'Nada apuntado'}.`).join('\n'); try { await navigator.clipboard.writeText(s); avisar('Copiado.') } catch { baja(new Blob([s], { type: 'text/plain' }), 'molestia.txt') } };
  if (q) q.onclick = () => { if (q.dataset.seguro) return manda(null, 'Borrado.'); q.dataset.seguro = 1; q.textContent = 'Púlsalo otra vez: se borra lo apuntado' };
}
/* Las dos últimas semanas: el número de cada día, los entrenos y lo de cada día que tachaste. */
const diario = M => Array.from({ length: 14 }, (_, i) => iso(NHOY - i)).map(d => [d, M.d[d], [...D.acts.filter(a => a.t.slice(0, 10) === d).map(a => `${a.n || dep(a.s)}, ${hm(a.m)}`), ...D.habitos.filter(x => x.d.includes(d)).map(x => x.n)].join('; ')]);
/* Tras qué deporte amanece peor. Solo se dice con cuatro días o más de cada lado y un punto entero de diferencia. */
function trasQue(M) {
  const tras = {}; Object.entries(M.d).forEach(([d, v]) => { const n = num(d) - 1, l = new Set(D.acts.filter(a => num(a.t) === n).map(a => a.f)); for (const f of Object.keys(FAM)) { const q = tras[f] ||= [[], []]; q[l.has(f) ? 0 : 1].push(v) } });
  const l = Object.entries(tras).filter(([, [a, b]]) => a.length >= 4 && b.length >= 4).map(([f, [a, b]]) => [f, media(a), media(b), a.length]).filter(q => q[1] - q[2] >= 1).sort((a, b) => b[1] - b[2] - a[1] + a[2]);
  return l.length ? h`<p>El día después de ${FAM[l[0][0]].toLowerCase()} apuntas ${nf(l[0][1], 1)} de media; los demás días, ${nf(l[0][2], 1)}. Son ${l[0][3]} días: una pista, no una prueba.</p>` : '';
}
function molestias() {
  const M = D.molestia; if (!M) return h`<section><div class="cab"><h2>Una molestia</h2><p>¿Te duele algo al entrenar? Ponle nombre y apunta cada día un número del 0 al 10. Verás si va a más o a menos.</p></div><form class="form" id="molf"><label>Qué quieres seguir<input name="n" required maxlength="40" placeholder="Rodilla derecha"></label><button class="boton">Empezar</button></form></section>`;
  const dia = k => M.d[iso(NHOY - k)], tr = (a, b) => { const l = Array.from({ length: b - a }, (_, i) => dia(a + i)).filter(v => v != null); return l.length > 2 ? media(l) : null }, x = tr(0, 7), y = tr(7, 14);
  return h`<section id="molestia"><div class="cab"><h2>${M.n}</h2><span class="gris">${x == null ? '' : `media de 7 días ${nf(x, 1)}${y == null ? '' : x - y > .4 ? `, a más: la semana anterior ${nf(y, 1)}` : y - x > .4 ? `, a menos: la semana anterior ${nf(y, 1)}` : ', como la semana anterior'}`}</span><p>De 0, nada, a 10, el peor dolor. Si va a más o no se va, que te lo miren.</p></div><p class="mol"><label>Hoy<select data-mol="${HOY}">${NUMS(dia(0))}</select></label><label>Ayer<select data-mol="${iso(NHOY - 1)}">${NUMS(dia(1))}</select></label></p>${Object.keys(M.d).length ? h`<div id="mo"></div>${trasQue(M)}<details class="tabla"><summary>Día a día, para enseñárselo a quien te trate</summary><div class="desliza entera"><table><thead><tr><th>Día</th><th class="n">Molestia</th><th>Lo que hiciste</th></tr></thead><tbody>${diario(M).map(([d, v, l]) => h`<tr><td>${corta(d)}</td><td class="n">${v ?? ''}</td><td>${l || 'nada apuntado'}</td></tr>`)}</tbody></table></div><p><button class="boton" data-copia>Copiar como texto</button></p></details>` : ''}<p><button class="plano" data-nomol>Dejar de seguirla</button></p></section>`;
}
function pintaMolestia() {
  if (!$('#mo')) return; const k = Object.keys(D.molestia.d).sort(), x = dias([k[0], iso(NHOY - 13)].sort()[0], HOY).slice(-180), y = x.map(d => D.molestia.d[d] ?? null);
  bloque($('#mo'), { titulo: D.molestia.n, x, hueco: 5, fmt: q => nf(q, 1), series: [{ n: 'Cada día', color: 'var(--correr)', y, tipo: 'punto' }, { n: 'Media de 7 días', color: 'var(--correr)', y: suaviza(y, 7), tipo: 'linea' }] });
}
/* El peso se puede apuntar a mano: sin báscula conectada, no llega de ningún sitio. */
function pesos(B) {
  const p = B.filter(b => b?.peso), z = p.at(-1), u = z || D.bienestar.findLast(b => b.peso), hoy = D.bien.get(HOY)?.peso, c = z && z.peso - p[0].peso, cu = d => `${corta(d)}${d.slice(0, 4) === HOY.slice(0, 4) ? '' : ' de ' + d.slice(0, 4)}`;
  return h`<section><div class="cab"><h2>Peso</h2><span class="gris">${!u ? '' : p.length < 2 ? `${nf(u.peso, 1)} kg, del ${cu(u.dia)}` : `${nf(z.peso, 1)} kg, ${Math.abs(c) < .05 ? 'igual' : `${nf(Math.abs(c), 1)} ${c > 0 ? 'más' : 'menos'}`} que el ${cu(p[0].dia)}`}</span></div>${p.length > 1 ? h`<div id="pe"></div>` : ''}<form class="mueve" id="peso"><label>Hoy, en kilos<input name="v" required inputmode="decimal" maxlength="6" autocomplete="off" value="${hoy ? nf(hoy, 1) : ''}"></label><button class="boton">${hoy ? 'Cambiar' : 'Apuntar'}</button>${hoy ? h`<button type="button" class="plano" data-nopeso>Quitar</button>` : ''}</form></section>`;
}
function pesa(m, recarga) {
  const f = $('#peso', m), q = $('[data-nopeso]', m), manda = async (v, dice) => { try { await api('/api/ajustes', { peso: { dia: HOY, v } }); const y = scrollY; await recarga(); scrollTo(0, y); avisar(dice) } catch (e) { avisar(e.message) } };
  f.onsubmit = e => { e.preventDefault(); const v = +f.elements.v.value.trim().replace(',', '.'); if (!(v >= 20 && v <= 400)) { avisar('El peso va en kilos, de 20 a 400.'); return f.elements.v.focus() } manda(v, 'Apuntado.') };
  if (q) q.onclick = () => manda(null, 'Quitado.');
}
export function cuerpo(m, _, recarga) {
  if (!D.bienestar.length) return pon(m, h`<section><h1>Cuerpo</h1><p class="lema nota" style="margin:16px 0 24px">Aquí verás el sueño, la HRV, el pulso en reposo, los pasos y el peso. Llegan de intervals.icu o del zip de Garmin, Xiaomi, Huawei o Amazfit.</p><a class="boton lleno" href="#datos">Traer mis datos</a></section>${pesos([])}${molestias()}`), pintaMolestia(), apunta(m, recarga), pesa(m, recarga);
  const pinta = () => {
    const d0 = RANGOS[est.rango] ? [inicio(), D.bienestar[0].dia].sort()[1] : D.bienestar[0].dia, x = dias(d0, HOY), B = x.map(k => D.bien.get(k)), v = k => B.map(b => b?.[k] > 0 ? b[k] : null), H = s => s && s / 3600, hay = k => v(k).some(Boolean);
    const fases = B.some(b => b?.profundo || b?.rem || b?.ligero), s = B.map(sueno), cortas = B.filter(b => b?.sueno > 0 && b.sueno < 14400).length, hrv = v('hrv'), m7 = suaviza(hrv, 7);
    const hv = dias(iso(num(d0) - 59), HOY).map(k => D.bien.get(k)?.hrv), ba = x.map((_, i) => { const w = hv.slice(i, i + 60).filter(q => q > 0); if (w.length < 14 || !hv.slice(i + 53, i + 60).some(q => q > 0)) return null; const q = media(w), sd = Math.sqrt(media(w.map(y => (y - q) ** 2))); return [q - sd, q + sd] });
    const cab = (t, p, val) => h`<div class="cab"><h2>${t}</h2><span class="gris">${val}</span>${p ? h`<p>${p}</p>` : ''}</div>`, M = (a, f) => { const q = a.filter(y => y != null); return q.length ? 'media ' + f(media(q)) : '' };
    pon(m, h`<section><div class="cab"><h1>Cuerpo</h1>${modos('Rango', Object.keys(RANGOS), est.rango)}</div>${cab('Sueño', cortas ? cortas === 1 ? 'Una noche de menos de 4 h no se cuenta: casi siempre es que el reloj no la grabó entera.' : `${cortas} noches de menos de 4 h no se cuentan: casi siempre es que el reloj no las grabó enteras.` : '', M(s, hm))}${s.some(Boolean) ? h`<div id="su"></div>` : h`<p class="nota">Sin noches grabadas en este rango.${(u => u ? ` La última que hay es del ${fecha(u.dia)}: elige «Todo» para verla.` : '')(D.bienestar.findLast(sueno))}</p>`}</section>
${hay('hrv') ? h`<section>${cab('Variabilidad del pulso (HRV)', 'La franja es tu rango normal de 60 días. Compárate solo contigo, y con cuidado si cambiaste de reloj.', M(hrv, q => nf(q) + ' ms'))}<div id="hr"></div></section>` : ''}
${hay('reposo') || hay('pasos') ? h`<section class="${hay('reposo') && hay('pasos') ? 'dos' : ''}">${hay('reposo') ? h`<div>${cab('Pulso en reposo', '', M(v('reposo'), q => nf(q) + ' ppm'))}<div id="re"></div></div>` : ''}${hay('pasos') ? h`<div>${cab('Pasos', '', M(v('pasos'), nf))}<div id="pa"></div></div>` : ''}</section>` : ''}${pesos(B)}${molestias()}${manana()}`);
    const fh = q => hm(q * 3600), et = (n, c, k) => ({ n, color: c, tipo: 'barra', y: B.map((b, i) => s[i] ? H(b[k]) : 0) }), otro = { n: 'Sin fases', color: 'var(--otros)', tipo: 'barra', y: B.map((b, i) => s[i] && !(b.profundo || b.rem || b.ligero) ? H(s[i]) : 0) };
    if ($('#su')) bloque($('#su'), { titulo: 'Sueño', tramos: true, x, fmt: fh, eje: q => nf(q, 1) + ' h', meta: D.metas.sueno, series: fases ? [et('Profundo', 'var(--fuerza)', 'profundo'), et('REM', 'var(--raqueta)', 'rem'), et('Ligero', 'var(--otros)', 'ligero'), ...(otro.y.some(q => q) ? [{ ...otro, color: 'var(--linea2)' }] : [])] : [{ ...otro, n: 'Sueño', color: 'var(--raqueta)' }] });
    if ($('#hr')) bloque($('#hr'), { titulo: 'HRV', x, libre: true, hueco: 5, fmt: q => nf(q) + ' ms', banda: { lo: ba.map(q => q?.[0]), hi: ba.map(q => q?.[1]) }, series: [{ n: 'Cada noche', color: 'var(--caminar)', y: hrv, tipo: 'punto' }, { n: 'Media de 7 días', color: 'var(--caminar)', y: m7.map((q, i) => hrv.slice(Math.max(0, i - 6), i + 1).some(z => z) ? q : null), tipo: 'linea' }] });
    if ($('#re')) bloque($('#re'), { titulo: 'Pulso en reposo', x, libre: true, hueco: 5, fmt: q => nf(q) + ' ppm', series: [{ n: 'Cada día', color: 'var(--correr)', y: v('reposo'), tipo: 'punto' }, { n: 'Media de 7 días', color: 'var(--correr)', y: suaviza(v('reposo'), 7), tipo: 'linea' }] });
    if ($('#pa')) bloque($('#pa'), { titulo: 'Pasos', tramos: true, x, fmt: q => nf(q), eje: q => q ? nf(q / 1000) + ' mil' : '0', series: [{ n: 'Pasos', color: 'var(--bici)', y: v('pasos'), tipo: 'barra' }] });
    if ($('#pe')) bloque($('#pe'), { titulo: 'Peso', x, libre: true, hueco: 400, fmt: q => nf(q, 1) + ' kg', series: [{ n: 'Peso', color: 'var(--fuerza)', y: v('peso'), tipo: 'linea' }] });
    pintaMolestia(); apunta(m, recarga); pesa(m, recarga);
  };
  pinta(); alModo(m, (_, v) => { est.rango = v; guarda(); const y = scrollY; pinta(); scrollTo(0, y) });
}

/* La barra de unas zapatillas se llena a los 700 km. Los kilómetros son los de Strava, que cuenta también los de antes de Folgo. */
const VIDA = 700;
function material() {
  const T = Object.entries(D.equipo || {}).filter(([, q]) => q[0]).map(([g, [n, km, fuera]]) => { const l = D.acts.filter(a => a.g === g); return { g, n, km, fuera, veces: l.length, m: suma(l, a => a.m), ult: l.at(-1)?.t, f: Object.keys(FAM).map(f => [suma(l, a => a.f === f), f]).sort((a, b) => b[0] - a[0])[0][1] } }).filter(q => q.veces).sort((a, b) => a.ult < b.ult ? 1 : -1);
  if (!T.length) return ''; const usa = T.filter(q => !q.fuera), ya = T.filter(q => q.fuera), pie = q => q.g[0] === 'g' && ['correr', 'caminar'].includes(q.f);
  const tabla = l => h`<div class="desliza"><table class="mat"><thead><tr><th>Nombre</th><th class="n">Veces</th><th class="n">Tiempo</th><th class="n">Km</th><th class="n">Último uso</th></tr></thead><tbody>${l.map(q => h`<tr><td><button class="nom" data-g="${q.g}"><i style="background:var(--${q.f})"></i><span>${q.n}</span></button>${pie(q) && !q.fuera ? h`<div class="barra"><i style="width:${Math.min(100, q.km / VIDA * 100)}%"></i></div>` : ''}</td><td class="n">${nf(q.veces)}</td><td class="n">${hm(q.m)}</td><td class="n"><b>${q.km >= 1 ? nf(q.km) : ''}</b></td><td class="n gris">${relativo(q.ult)}</td></tr>`)}</tbody></table></div>`;
  return h`<section id="material"><div class="cab"><h2>Material</h2><p>Lo que llevas puesto, según Strava. ${usa.some(pie) ? `La barra se llena a los ${VIDA} km: entre 500 y 800 muchas zapatillas piden relevo.` : ''} Pulsa uno para ver sus actividades.</p></div>${usa.length ? tabla(usa) : ''}${ya.length ? h`<details><summary>${plural(ya.length, 'retirado', 'retirados')}</summary>${tabla(ya)}</details>` : ''}</section>`;
}

/* Las que más repites, con su dibujo. Llegan aparte: compararlas todas lleva un momento. */
async function habituales(el) {
  let l; try { l = (await api('/api/repetidas')).map(([id, t, ids]) => [D.porId.get(id), aMundo(decodificar(t)), ids.map(i => D.porId.get(i)).filter(Boolean)]).filter(q => q[0] && q[2].length > 2) } catch { return }
  if (!l.length || !el.isConnected) return;
  const dibujo = p => { const xs = p.map(q => q[0]), ys = p.map(q => q[1]), x0 = Math.min(...xs), y0 = Math.min(...ys), an = Math.max(...xs) - x0, al = Math.max(...ys) - y0, k = 34 / (Math.max(an, al) || 1); return p.map(q => `${((q[0] - x0 - an / 2) * k + 20).toFixed(1)},${((q[1] - y0 - al / 2) * k + 20).toFixed(1)}`).join(' ') };
  el.hidden = false; pon(el, h`<div class="cab"><h2>Rutas habituales</h2><p>Las que has hecho tres veces o más. Pulsa una para ver todas las veces.</p></div><div class="desliza"><table class="hab"><thead><tr><th>Ruta</th><th class="n">Veces</th><th class="n">La mejor</th><th class="n">La última</th><th class="n">Cuándo</th></tr></thead><tbody>${l.map(([a, p, v]) => { const b = v.reduce((x, y) => y.m / y.km < x.m / x.km ? y : x); return h`<tr data-id="${a.id}"><td><button class="nom" data-abre="${a.id}"><svg width="40" height="40" aria-hidden="true"><polyline points="${dibujo(p)}" fill="none" stroke="var(--${a.f})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg><span>${a.n || dep(a.s)}<small>${nf(a.km, 1)} km</small></span></button></td><td class="n">${v.length}</td><td class="n"><b>${ritmo(b)}</b></td><td class="n">${b === a ? 'la mejor' : ritmo(a)}</td><td class="n gris">${relativo(a.t)}</td></tr>` })}</tbody></table></div>`);
}

/* Pruebas con dorsal: las que marcas en Strava o aquí. Lo que lo parece por el nombre solo se propone; nunca se apunta solo. */
const PARECE = /carreira|san silvestre|\b(carrera|cursa|corrida) (popular|solidaria|nocturna|pedestre|urbana)|\b\d{1,2}\s?k\b|marat[oó]n|marathon|\bmilla\b|\bcross\b|leguas|gran fondo|cicloturista|triatl|duatl|parkrun|\btrail\b|\brace\b|edici[oó]n/i, ROMANO = /\b([IVXL]{2,}|[VX])\b/;
const NOES = /entren|pre-|road to|activaci|calent|rodaje|series|tirada|kinomap|zwift|spinning|por la (mañana|tarde|noche)|de (mañana|tarde|noche|mediod[ií]a)|(morning|lunch|afternoon|evening|night) (trail )?(run|ride|walk)/i;
export const conDorsal = f => ['correr', 'bici', 'caminar', 'agua'].includes(f);
const suena = a => (PARECE.test(a.n) || ROMANO.test(a.n)) && !NOES.test(a.n);
/* Una carrera de verdad: la marcada o, mientras no digas que no, la que lo parece por el nombre. */
const deCarrera = a => !!a && (a.b != null || !a.nd && suena(a));
const propuestas = () => D.acts.filter(a => a.b == null && !a.nd && conDorsal(a.f) && a.km >= 1 && !a.s.startsWith('Virtual') && suena(a)).reverse();
const en5 = a => a.s === 'Run' && a.km >= 1.5 && a.km < 45 ? a.b * (5 / a.km) ** 1.06 : null;      // Riegel, para poder comparar distancias distintas
function dorsales() {
  const l = D.acts.filter(a => a.b != null).reverse(), p = propuestas(); if (!l.length && !p.length) return '';
  const v = l.map(en5).filter(Boolean), mejor = Math.min(...v), tabla = l => h`<table class="hab dor"><thead><tr><th>Prueba</th><th class="n">Tiempo</th><th class="n">Ritmo</th>${v.length > 1 ? h`<th class="n">En 5 km</th>` : ''}</tr></thead><tbody>${l.map(a => { const e = en5(a); return h`<tr data-id="${a.id}"><td><button class="nom" data-abre="${a.id}"><i style="background:var(--${a.f})"></i><span>${a.n || dep(a.s)}<small>${fecha(a.t)}${a.km ? ` · ${nf(a.km, 1)} km` : ''}</small></span></button></td><td class="n"><b>${reloj(a.b)}</b></td><td class="n gris">${ritmo({ ...a, m: a.b })}</td>${v.length > 1 ? h`<td class="n ${e === mejor ? '' : 'gris'}">${e ? e === mejor ? h`<b>${reloj(e)}</b>` : reloj(e) : ''}</td>` : ''}</tr>` })}</tbody></table>`;
  return h`<section id="dorsal"><div class="cab"><h2>Con dorsal</h2><p>${l.length ? `${plural(l.length, 'prueba', 'pruebas')}${suma(l, a => a.km) >= 1 ? ` y ${nf(suma(l, a => a.km))} km` : ''}, con el tiempo de meta: las paradas cuentan.${v.length > 1 ? ' «En 5 km» pasa cada carrera a pie a esa distancia, para poder compararlas: cuanto más abajo, más rápido. El trail no entra.' : ''}` : 'Las carreras y marchas en las que te has apuntado, todas juntas.'}</p></div>${v.length > 3 ? h`<div id="dorg"></div>` : ''}${l.length ? tabla(l.slice(0, 8)) : ''}${l.length > 8 ? h`<details><summary>${plural(l.length - 8, 'más antigua', 'más antiguas')}</summary>${tabla(l.slice(8))}</details>` : ''}${p.length ? h`<details class="prop" ${l.length ? '' : h`open`}><summary>${p.length === 1 ? 'Hay otra que parece' : `Hay ${nf(p.length)} que parecen`} de dorsal</summary><form><p class="nota">Por el nombre. Quita la marca a las que no lo fueron y guarda.</p><ul>${p.map((a, i) => h`<li><label><input type="checkbox" name="${i}" checked><span>${a.n}<small>${fecha(a.t)} · ${nf(a.km, 1)} km</small></span></label></li>`)}</ul><button class="boton lleno">Guardar</button></form></details>` : ''}</section>`;
}
function vivosDorsales(m, recarga) {
  const g = $('#dorg', m), l = D.acts.filter(a => a.b != null && en5(a));
  if (g) { const x = dias(l[0].t.slice(0, 10), HOY), y = Array(x.length).fill(null), q = {}; l.forEach(a => { const i = num(a.t) - num(l[0].t), e = en5(a) / 60; if (y[i] == null || e < y[i]) { y[i] = e; q[i] = a } }); const c = { color: 'var(--correr)', y }; bloque(g, { titulo: 'Tus carreras, pasadas a 5 km', alto: 190, x, libre: true, hueco: 1e4, fmt: v => reloj(v * 60), eje: v => reloj(v * 60), rotulo: i => q[i] ? q[i].n : fecha(x[i]), series: [{ ...c, n: 'En 5 km', tipo: 'linea', op: .45 }, { ...c, n: '', tipo: 'punto', r: 4, op: 1, mudo: true }] }) }
  const f = $('#dorsal form', m); if (f) f.onsubmit = async e => { e.preventDefault(); const b = $('button', f), p = propuestas(), si = p.map((_, i) => f.elements[i].checked); b.disabled = true; try { await api('/api/ajustes', { dorsales: p.map((a, i) => [...a.o[0], si[i]]) }); avisar(si.some(Boolean) ? `${plural(si.filter(Boolean).length, 'prueba apuntada', 'pruebas apuntadas')}.` : 'Guardado: no se vuelven a proponer.'); await recarga() } catch (x) { b.disabled = false; avisar(x.message) } };
}

const DIST = { '400m': '400 m', '1K': '1 km', '1 mile': '1 milla', '5K': '5 km', '10K': '10 km', '15K': '15 km', 'Half-Marathon': 'Media maratón', Marathon: 'Maratón' };
const KM = { '400m': .4, '1K': 1, '1 mile': 1.609, '5K': 5, '10K': 10, '15K': 15, 'Half-Marathon': 21.0975, Marathon: 42.195 };
const dist = km => DIST[Object.keys(KM).find(k => KM[k] === km)].toLowerCase();
/* A qué ritmo toca cada entreno a pie. El umbral es lo que aguantarías una hora; lo demás sale de ahí y de tus marcas. */
function ritmosPie(p) {
  const r = s => reloj(Math.round(s)), u = p.umbral, f = [['Suave', `${r(u * 1.22)} a ${r(u * 1.35)}`, 'Casi todo. Tienes que poder hablar.'], ...(harias(21.0975, p) ? [['Media maratón', r(harias(21.0975, p) / 21.0975), 'Tramos largos, o el ritmo de carrera.']] : []), ['Umbral', r(u), 'Bloques de 8 a 20 min. Frases cortas.'], ['Series', r(p.formula(5) / 5), 'De 2 a 5 min, con descanso.']];
  const L = p.larga, q = L && L.s - p.formula(L.km), falta = q && p.e > 1.1;
  return h`<section id="ritmos"><div class="cab"><h2>Tus ritmos a pie</h2><p>Para entrenar, por kilómetro y en llano. Son orientativos: con cuestas, calor o dolor, manda la sensación.</p></div><table class="hab"><tbody>${f.map(([n, v, x]) => h`<tr><td>${n}<small>${x}</small></td><td class="n"><b>${v}</b> /km</td></tr>`)}</tbody></table>${falta ? h`<p style="margin-top:18px"><b>Te falta fondo, no velocidad.</b> Por tu ${dist(p.base.km)}, la fórmula te daría ${reloj(p.formula(L.km))} en ${dist(L.km)}, y en carrera hiciste ${reloj(L.s)}: unos ${hm(q)} más. Eso se gana con kilómetros suaves y tiradas largas. Si ese día hubo cuestas, calor o dolor, también cuentan.</p>` : ''}</section>`;
}
/* Los vatios que has sostenido de verdad: salen de la grabación, no de una estimación. */
export const VENTANAS = ['1 minuto', '5 minutos', '20 minutos', '1 hora'];
export const porKilo = t => (D.bienestar.findLast(b => b.peso && b.dia <= t.slice(0, 10)) || D.bienestar.find(b => b.peso))?.peso;
/* El FTP con el que saliste ese día. El que pones tras una prueba vale desde el día siguiente. */
export const ftpEn = t => { const h = D.ftps || []; return D.ftp && ((h.findLast(q => q[0] < t.slice(0, 10)) || h[0])?.[1] ?? D.ftp) };
const subida = () => { const l = (D.ftps || []).map(([d, w], i, v) => [d, w, i && w - v[i - 1][1]]).reverse(); return D.ftp && l.length > 1 ? h`<h3 style="margin:32px 0 8px">Cómo va tu FTP</h3><table><thead><tr><th>Desde</th><th class="n">FTP</th><th class="n">Por kilo</th><th class="n">Cambio</th></tr></thead><tbody>${l.map(([d, w, x]) => { const p = d && porKilo(d); return h`<tr><td>${d ? fecha(d).slice(4) : 'Antes'}</td><td class="n"><b>${nf(w)} W</b></td><td class="n gris">${p ? nf(w / p, 1) + ' W/kg' : ''}</td><td class="n gris">${x ? `${x > 0 ? '+' : '−'}${nf(Math.abs(x))} W` : ''}</td></tr>` })}</tbody></table>` : '' };
function potencia() {
  const l = D.acts.filter(a => a.v), mejor = (q, i) => q.reduce((b, a) => (a.v[i] || 0) > (b?.v[i] || 0) ? a : b, null), filas = VENTANAS.map((n, i) => [n, mejor(l, i + 1), mejor(l.filter(a => num(a.t) > NHOY - 90), i + 1), i + 1]).filter(q => q[1]);
  if (!filas.length) return ''; const kg = porKilo(HOY);
  return h`<section id="vatios"><div class="cab"><h2>Vatios</h2><p>Lo más que has aguantado en la bici, con un medidor o en el rodillo. Los que estima una aplicación sin medirlos no cuentan.</p></div><div class="desliza"><table><thead><tr><th>Durante</th><th class="n">Tu mejor</th><th class="n">Por kilo</th><th class="n">En 90 días</th></tr></thead><tbody>${filas.map(([n, a, r, i]) => { const p = porKilo(a.t); return h`<tr data-id="${a.id}"><td><button class="nom" data-abre="${a.id}">${n}</button><span class="dif">${fecha(a.t).slice(4)}</span></td><td class="n"><b>${nf(a.v[i])} W</b></td><td class="n gris">${p ? nf(a.v[i] / p, 1) + ' W/kg' : ''}</td><td class="n gris">${r === a ? 'la misma' : r ? nf(r.v[i]) + ' W' : ''}</td></tr>` })}</tbody></table></div><p class="nota" style="margin-top:12px">${D.ftp ? `Tu FTP, lo que aguantarías cerca de una hora, está en ${nf(D.ftp)} W${kg ? `, ${nf(D.ftp / kg, 1)} por kilo` : ''}.` : 'Pon tu FTP en el plan y sabrás los vatios de cada entreno.'} <a href="#plan/ajustes">Cambiarlo</a></p>${subida()}</section>`;
}
export function records(m, ir, recarga) {
  const mx = (l, f) => l.reduce((b, a) => !b || f(a) > f(b) ? a : b, null), F = f => D.acts.filter(a => a.f === f), sem = {}; D.acts.forEach(a => { const k = iso(lunes(num(a.t))); sem[k] = (sem[k] || 0) + a.m }); const ms = Object.entries(sem).sort((a, b) => b[1] - a[1])[0];
  const marcas = [['Carrera más larga', mx(F('correr'), a => a.km), a => nf(a.km, 1) + ' km'], ['Bici más larga', mx(F('bici'), a => a.km), a => nf(a.km, 1) + ' km'], ['Caminata más larga', mx(F('caminar'), a => a.km), a => nf(a.km, 1) + ' km'], ['Más desnivel', mx(D.acts, a => a.d), a => nf(a.d) + ' m'], ['Partido más largo', mx(F('raqueta'), a => a.m), a => hm(a.m)], ['Más calorías', mx(D.acts, a => a.c), a => nf(a.c) + ' kcal'], ['Mayor carga', mx(D.acts, a => a.l), a => nf(a.l)]].filter(x => x[1] && !/^0( |$)/.test(x[2](x[1])));
  const edd = ['correr', 'bici', 'caminar'].map(f => { const d = {}; F(f).forEach(a => { const k = a.t.slice(0, 10); d[k] = (d[k] || 0) + a.km }); const v = Object.values(d).sort((a, b) => b - a); let e = 0; while (v[e] >= e + 1) e++; return [f, e, e + 1 - v.filter(q => q >= e + 1).length] }).filter(q => q[1]);
  const hitos = [['Actividades', () => 1, [50, 100, 250, 500, 750, 1000, 1500, 2000], ''], ['Horas', a => a.m / 3600, [50, 100, 250, 500, 750, 1000, 1500, 2000], ' h'], ['Km corriendo', a => a.f === 'correr' ? a.km : 0, [50, 100, 250, 500, 1000, 1500, 2000, 3000], ' km'], ['Km en bici', a => a.f === 'bici' ? a.km : 0, [100, 250, 500, 1000, 2000, 5000, 10000], ' km'], ['Km caminando', a => a.f === 'caminar' ? a.km : 0, [100, 250, 500, 1000, 2000, 5000], ' km'], ['Metros subidos', a => a.d, [1000, 5000, 8849, 20000, 50000, 100000, 200000], ' m']].map(([n, f, ps, u]) => { let c = 0, ult; D.acts.forEach(a => { const antes = c; c += f(a); ps.forEach(p => { if (antes < p && c >= p) ult = [p, a.t] }) }); return [n, c, ult, ps.find(p => p > c), u, f] }).filter(q => q[1]);
  const R0 = Math.max(NHOY - 364, num(D.acts[0].t)), ritmoDe = f => suma(D.acts.filter(a => num(a.t) >= R0), f) / (NHOY - R0 + 1);
  const cerca = NHOY - R0 > 60 && hitos.filter(q => q[3]).map(q => [q, (q[3] - q[1]) / ritmoDe(q[5])]).filter(q => q[1] < 730).sort((a, b) => a[1] - b[1])[0];
  const fz = [...new Set(D.fuerza.map(q => q[1]))].map(e => [e, sesiones(e)]).filter(q => q[1].length > 1).sort((a, b) => b[1].length - a[1].length);
  const [hechos, total] = D.detalles;
  const rec = pie(), haria = k => harias(KM[k], rec);
  const esf = Object.keys(DIST).filter(k => D.esfuerzos[k] || (haria(k) && k !== '15K'));
  pon(m, h`<section><div class="cab"><h1>Récords</h1></div><div class="dos"><div><div class="cab"><h2>Mejores esfuerzos</h2><p>El tramo más rápido de cada distancia, aunque la carrera fuese más larga.</p></div>${esf.length ? h`<table class="esf"><thead><tr><th>Distancia</th><th class="n">Tiempo</th><th class="n">Ritmo</th><th class="n">Cuándo</th>${rec ? h`<th class="n">Podrías</th>` : ''}</tr></thead><tbody>${esf.map(k => { const l = D.esfuerzos[k], a = l && D.porId.get(l[0][1]), y = haria(k); return h`<tr ${a ? h`data-id="${a.id}"` : ''}><td>${a ? h`<button class="nom" data-abre="${a.id}">${DIST[k]}</button>` : DIST[k]}</td><td class="n"><b>${l ? reloj(l[0][0]) : ''}</b></td><td class="n gris">${l ? reloj(l[0][0] / KM[k]) + ' /km' : ''}</td><td class="n gris">${a ? fecha(a.t).slice(4) : ''}</td>${rec ? h`<td class="n">${y ? reloj(y) : ''}</td>` : ''}</tr>` })}</tbody></table>${rec ? h`<p class="nota" style="margin-top:12px">«Podrías» es lo que harías a tope en un buen día. Sale de tu mejor marca de los últimos tres meses, ${dist(rec.base.km)} en ${reloj(rec.base.s)}, ${rec.larga ? h`y de cuánto bajas al alargar: ${dist(rec.larga.km)} en ${reloj(rec.larga.s)}.` : 'y de la fórmula de Riegel. Cuanto más lejos de esa distancia, más optimista.'}</p>` : ''}` : h`<p class="nota">Salen de las carreras de Strava, cuando está conectado.</p>`}${total && hechos < total ? h`<p class="nota" style="margin-top:12px">Revisadas ${nf(hechos)} de ${nf(total)} actividades de Strava. Se completa solo, poco a poco.</p>` : ''}</div>
<div><div class="cab"><h2>Marcas</h2></div><table><tbody>${marcas.map(([n, a, f]) => h`<tr data-id="${a.id}"><td>${n}</td><td class="n"><b>${f(a)}</b></td><td class="n gris"><button data-abre="${a.id}">${fecha(a.t).slice(4)}</button></td></tr>`)}<tr><td>Semana con más horas</td><td class="n"><b>${hm(ms[1])}</b></td><td class="n gris"><button data-sem="${ms[0]}">la del ${fecha(ms[0]).slice(4)}</button></td></tr></tbody></table></div></div></section>
${rec ? ritmosPie(rec) : ''}
${dorsales()}
${potencia()}
<section class="${edd.length ? 'dos' : ''}">${edd.length ? h`<div><div class="cab"><h2>Número de Eddington</h2><p>Si es 20, has hecho al menos 20 km en 20 días distintos. Cada punto cuesta más.</p></div><table><tbody>${edd.map(([f, e, q]) => h`<tr><td><span class="nom"><i style="background:var(--${f})"></i>${FAM[f]}</span></td><td class="n"><b>${e}</b></td><td class="n gris">${q} ${q === 1 ? 'día' : 'días'} de ${e + 1} km para el ${e + 1}</td></tr>`)}</tbody></table></div>` : ''}
<div><div class="cab"><h2>Hitos</h2><p>Todo lo que llevas acumulado.</p></div><ul class="metas">${hitos.map(([n, c, u, s, un]) => h`<li title="${u ? `${nf(u[0])}${un} el ${fecha(u[1])}` : ''}"><span>${n}</span><div class="barra"><i style="width:${s ? c / s * 100 : 100}%"></i></div><span><b>${nf(c)}</b>${s ? ' de ' + nf(s) : ''}</span></li>`)}</ul>${cerca ? h`<p class="nota" style="margin-top:18px">Lo más cerca: ${nf(cerca[0][3])} ${cerca[0][0].toLowerCase()}. A tu ritmo del último año, hacia el ${fecha(iso(NHOY + Math.ceil(cerca[1]))).slice(4)}.</p>` : ''}</div></section>
${material()}
${fz.length ? h`<section><div class="cab"><h2>Fuerza</h2><p>Mejor serie de cada ejercicio. Con peso, en kilos; sin él, los segundos o las repeticiones. «A una repetición» estima lo que levantarías una sola vez (fórmula de Epley). Pulsa un ejercicio para ver cómo has ido.</p></div><div class="desliza"><table class="fz"><thead><tr><th>Ejercicio</th><th>Evolución</th><th class="n">Primera</th><th class="n">Última</th><th class="n">Máximo</th><th class="n">A una repetición</th></tr></thead><tbody>${fz.slice(0, 20).map(([e, l]) => { const [c, u] = medida(l), b = Math.max(...l.map(q => q[c] || 0)), rm = Math.max(...l.filter(q => q[2] > 0 && q[2] <= 12).map(q => q[1] * (1 + q[2] / 30)), 0); return h`<tr><td><button class="nom" data-ej="${e}" aria-expanded="false">${e}</button></td><td>${chispa(l.map(q => q[c] || 0), 'var(--fuerza)')}</td><td class="n gris">${nf(l[0][c], 1)} ${u}</td><td class="n">${nf(l.at(-1)[c], 1)} ${u}</td><td class="n"><b>${nf(b, 1)} ${u}</b></td><td class="n gris">${rm ? nf(rm) + ' kg' : ''}</td></tr>` })}</tbody></table></div></section>` : ''}<section id="hab" hidden></section>`);
  habituales($('#hab', m)); vivosDorsales(m, recarga);
  m.onclick = e => {
    const g = e.target.closest('[data-g]'); if (g) return ir('actividades', { g: g.dataset.g, entre: null });
    const s = e.target.closest('[data-sem]')?.dataset.sem; if (s) return ir('actividades', { g: null, entre: [s, iso(num(s) + 6)] });
    const b = e.target.closest('[data-ej]'); if (!b) return; const tr = b.closest('tr'), ya = b.getAttribute('aria-expanded') === 'true'; b.setAttribute('aria-expanded', !ya); if (ya) return tr.nextElementSibling.remove();
    const l = sesiones(b.dataset.ej), [c, u] = medida(l), x = dias(l[0][0], HOY), y = Array(x.length).fill(null), mejor = l.reduce((a, q) => q[c] > a[c] ? q : a), ult = l.at(-1), serie = q => c === 1 ? `${nf(q[1], 1)} kg${q[2] ? ` × ${q[2]}` : ''}` : `${nf(q[c])} ${u}`; l.forEach(q => { const i = num(q[0]) - num(l[0][0]); y[i] = Math.max(y[i] ?? 0, q[c] || 0) });
    tr.insertAdjacentHTML('afterend', String(h`<tr class="abre"><td colspan="6"><p class="nota">${plural(l.length, 'sesión', 'sesiones')}. Mejor: ${serie(mejor)}, ${corta(mejor[0])} ${mejor[0].slice(0, 4)}. Última: ${serie(ult)}, ${relativo(ult[0])}${ult[3] ? `, ${nf(ult[3])} kg movidos` : ''}.</p><div></div></td></tr>`));
    bloque(tr.nextElementSibling.querySelector('div'), { titulo: b.dataset.ej, alto: 180, x, libre: true, hueco: 1e4, fmt: q => `${nf(q, 1)} ${u}`, eje: q => nf(q, 1), series: [{ n: 'Mejor serie', color: 'var(--fuerza)', y, tipo: 'linea' }, { n: '', color: 'var(--fuerza)', y, tipo: 'punto', r: 3, op: 1, mudo: true }] });
  };
}

const FU = { strava: 'Strava', intervals: 'intervals.icu', hevy: 'Hevy', archivo: 'Archivos importados' };
const cuando = s => { if (!s) return 'nunca'; const m = Math.round((Date.now() / 1000 - s) / 60); return m < 2 ? 'ahora mismo' : m < 60 ? `hace ${m} min` : m < 1410 ? `hace ${Math.round(m / 60)} h` : 'hace ' + plural(Math.round(m / 1440), 'día', 'días') };
const PARTES = { fuentes: 'Fuentes', revisar: 'Revisar', objetivos: 'Objetivos', privacidad: 'Privacidad' };
export async function datos(m, parte, recarga) {
  if (!PARTES[parte]) parte = 'fuentes';
  const [seg, oc] = await Promise.all([api('/api/seguridad'), api('/api/ocultas')]), conCoche = D.acts.filter(a => a.q.includes('coche')), dudas = D.acts.filter(a => a.q.some(k => k !== 'coche')), porVer = D.acts.filter(a => a.q.length).length, unidas = D.acts.filter(a => a.o.length > 1).length, reg = suma(Object.values(D.registros), x => x);
  if (!m.isConnected) return;     // te has ido antes de que llegara: aquí ya no hay nada que pintar
  const nm = { horas: 'Horas a la semana', dias: 'Días activos a la semana', fuerza: 'Sesiones de gimnasio a la semana', correr: 'Km corriendo al mes', ano: 'Horas al año', sueno: 'Horas de sueño' };
  pon(m, h`<section><div class="cab"><h1>Datos</h1><button class="boton" data-ac="sincroniza" ${D.trabajando ? h`disabled` : ''}>${D.trabajando ? 'Sincronizando' : 'Sincronizar ahora'}</button></div><nav class="sub" aria-label="Apartados de Datos">${Object.entries(PARTES).map(([k, n]) => h`<a href="#datos/${k}" ${k === parte ? h`aria-current="page"` : ''}>${n}${k === 'revisar' && porVer ? h` <b>${porVer}</b>` : ''}</a>`)}</nav></section>
<section data-p="fuentes">${fuentes()}</section>
${enMovil()}
<section id="imp" data-p="fuentes"><div class="cab"><h2>Importar archivos</h2><p>Para lo que no llega solo: entrenos sueltos (FIT, TCX, GPX) o el zip que descargas de tu marca. Completa lo que falta y nunca pisa lo que ya tienes.</p></div><div id="impe"></div>
${dondeZip()}</section>
${conCoche.length ? h`<section data-p="revisar"><div class="cab"><h2>Tramos en coche</h2><p>Parece que el reloj siguió grabando mientras ibas en coche. Abre la actividad para quitarlo o dejarla como está.</p></div><table><tbody>${conCoche.slice().reverse().map(a => h`<tr><td class="gris">${fecha(a.t)}</td><td>${nombre(a)}</td><td class="n">${nf(a.km, 1)} km</td></tr>`)}</tbody></table></section>` : ''}
<section data-p="revisar"><div class="cab"><h2>Duplicados</h2><p>${unidas ? `De ${nf(reg)} registros salen ${plural(D.acts.length, 'actividad', 'actividades')}: lo repetido se ha unido solo.` : 'De momento no hay nada repetido.'} ${dudas.length ? `En ${dudas.length} las fuentes no coinciden; mira cuál es la buena.` : unidas ? 'No queda ninguna duda por revisar.' : ''}</p></div>${dudas.slice(-12).reverse().map(a => h`<div class="duda" data-duda="${a.id}"><span class="gris">${fecha(a.t)}</span><h3>${nombre(a)}</h3><span class="gris">${a.q.filter(k => k !== 'coche').map(k => ({ seg: 'tiempo distinto', km: 'distancia distinta' })[k]).join(' y ')}</span><button class="boton" data-ac="revisa">Comparar</button><div class="cual"></div></div>`)}${dudas.length > 12 ? h`<p class="nota" style="margin-top:12px">Se muestran las 12 más recientes.</p>` : ''}
${oc.length ? h`<details style="margin-top:20px"><summary>${plural(oc.length, 'decisión tomada', 'decisiones tomadas')} a mano</summary><table><tbody>${oc.map(o => h`<tr><td class="gris">${fecha(o.inicio)}</td><td>${o.nombre || dep(o.deporte)}</td><td class="gris">${FU[o.fuente]}, ${o.cambios.oculta ? 'oculta' : o.cambios.descarta ? 'ignorado' : o.cambios.incluida ? 'incluida' : 'separada'}</td><td class="n"><button class="boton" data-ac="recupera" data-fuente="${o.fuente}" data-oid="${o.id}">Deshacer</button></td></tr>`)}</tbody></table></details>` : ''}</section>
<section data-p="revisar"><div class="cab"><h2>Fuente que manda</h2><p>Si eliges una, solo cuentan las actividades que están en ella; las demás fuentes la completan. Evita, por ejemplo, los paseos que el reloj detecta solo.</p></div>${modos('Manda', Object.values(MANDA), MANDA[D.manda] || MANDA[''])}${D.sueltas.length ? h`<details style="margin-top:16px"><summary>${D.sueltas.length} ${D.sueltas.length === 1 ? 'actividad fuera' : 'actividades fuera'} por no estar en ${MANDA[D.manda]}</summary><table><tbody>${D.sueltas.slice().reverse().map(s => h`<tr><td class="gris">${fecha(s.inicio)}</td><td>${s.nombre || dep(s.deporte)}</td><td class="n">${hm(s.seg || 0)}</td><td class="n">${s.km ? nf(s.km, 1) + ' km' : ''}</td><td class="n"><button class="boton" data-ac="incluye" data-fuente="${s.origenes[0][0]}" data-oid="${s.origenes[0][1]}">Incluir</button></td></tr>`)}</tbody></table></details>` : ''}</section>
<section data-p="objetivos"><div class="cab"><h2>Objetivos</h2><p>Pon 0 para no ver uno.</p></div><form class="form" data-f="metas">${Object.entries(nm).map(([k, n]) => h`<label>${n}<input type="number" name="${k}" min="0" max="10000" step="0.5" value="${D.metas[k]}" style="width:150px"></label>`)}<button class="boton lleno">Guardar</button></form></section>
<section data-p="objetivos"><div class="cab"><h2>Plan de entreno</h2><p>Lo que toca cada día, en un archivo que traes tú.</p></div><p><a class="boton" href="#plan">${D.plan ? 'Ver el plan' : 'Traer un plan'}</a></p></section>
<section data-p="objetivos"><div class="cab"><h2>Próxima cita</h2><p>Una carrera, una marcha o un torneo. Hoy te dirá cuánto falta y, si es correr, qué tiempo podrías hacer.</p></div><form class="form" data-f="cita"><label>Nombre<input name="nombre" required maxlength="80" value="${D.cita?.nombre || ''}" style="width:280px"></label><label>Día<input name="fecha" type="date" required min="${HOY}" value="${D.cita?.fecha || ''}"></label><label>Deporte<select name="f">${Object.entries(FAM).map(([k, n]) => h`<option value="${k}" ${k === (D.cita?.f || 'correr') ? h`selected` : ''}>${n}</option>`)}</select></label><label>Km, si los tiene<input name="km" type="number" min="0" max="2000" step="any" value="${D.cita?.km || ''}" style="width:130px"></label><button class="boton lleno">Guardar</button>${D.cita ? h`<button class="boton" type="button" data-ac="sincita">Quitar</button>` : ''}</form></section>
<section data-p="revisar"><div class="cab"><h2>Reglas de deporte</h2><p>Si tu reloj no tiene el modo que usas, escribe qué palabra del nombre lo delata y a qué deporte pasa.</p></div>${D.reglas.length ? h`<table><tbody>${D.reglas.map((r, i) => h`<tr><td>Si el nombre contiene <b class="parte">${r.si.replace(/\\(.)|(\|)|(\.[?*+]?)|[\^$()]/g, (_, c, o, p) => c || (o ? ' o ' : p ? '…' : '')) || 'cualquier cosa'}</b>${r.de ? h` <span class="gris">y era ${r.de.map(dep).join(', ')}</span>` : ''}${r.desde ? h` <span class="gris">desde ${fecha(r.desde)}</span>` : ''}${r.hasta ? h` <span class="gris">hasta ${fecha(r.hasta)}</span>` : ''}</td><td>${dep(r.a)}</td><td class="n"><button class="boton" data-ac="quita" data-i="${i}">Quitar</button></td></tr>`)}</tbody></table>` : ''}<form class="form" data-f="regla" style="margin-top:16px"><label>Palabra del nombre<input name="si" required maxlength="60" placeholder="padel"></label><label>Pasa a ser<select name="a">${Object.entries(DEPORTES()).map(([k, n]) => h`<option value="${k}">${n}</option>`)}</select></label><button class="boton">Añadir</button></form></section>
${D.navegador ? copias() : h`<section id="seg" data-p="privacidad"><div class="cab"><h2>Seguridad</h2><p>${seg.clave ? 'La contraseña se cambia desde el servidor, nunca desde aquí. Si la cambias, se cierran todas las sesiones.' : 'Entras con GitHub, sin contraseña.'}</p></div><table class="ses"><tbody>${seg.sesiones.map(s => h`<tr><td>${navegador(s.aparato)} ${s.esta ? h`<span class="verde">esta sesión</span>` : ''}</td><td class="gris parte">entró con ${s.metodo}, ${cuando(s.creada)}</td><td class="n gris">vista ${cuando(s.vista)}</td><td class="n">${s.esta ? '' : h`<button class="boton" data-ac="cierra" data-sid="${s.id}" aria-label="Cerrar la sesión de ${navegador(s.aparato)}, vista ${cuando(s.vista)}">Cerrar</button>`}</td></tr>`)}</tbody></table><div class="acciones">${seg.sesiones.length > 2 ? h`<button class="boton" data-ac="cierra">Cerrar las demás</button>` : ''}</div>
${seg.clave ? h`<div style="margin-top:28px"><h3>Segundo factor</h3>${seg.codigo ? h`<p class="nota"><span class="verde">Activado.</span> Al entrar con contraseña se pide el código de tu móvil.</p>` : h`<p class="nota">Pide un código de tu móvil además de la contraseña. Muy recomendable si el panel está en internet.</p><form class="form" data-f="codigo" style="margin-top:12px"><label>Tu contraseña<input type="password" name="clave" required autocomplete="current-password"></label><button class="boton">Activar</button></form>`}</div>` : ''}</section>
<section data-p="privacidad"><div class="cab"><h2>Copias de seguridad</h2><p>Folgo hace una al día y guarda las siete últimas. ${seg.copias?.length ? h`<span class="${num(seg.copias.at(-1)) < NHOY - 2 ? 'rojo' : ''}">La última, ${relativo(seg.copias.at(-1))}.</span>` : 'La primera se hace sola en unos minutos.'}</p></div><p class="nota">Están en el mismo disco que tus datos, así que no salvan si se rompe. De vez en cuando, ${enlace('https://github.com/odegaard12/folgo/blob/main/guias/cuidarlo.md', 'lleva una a otro sitio')}.</p></section>`}
${privacidad(seg)}`);
  $$('[data-p]', m).forEach(s => { s.hidden = s.dataset.p !== parte });
  importador(recarga); alConectar(m, recarga);
  alModo(m, async (_, v) => { if (await manda('/api/ajustes', { manda: Object.keys(MANDA).find(k => MANDA[k] === v) || null }, 'Guardado.')) recarga() });
  const manda = async (ruta, c, bien) => { try { const r = await api(ruta, c); if (bien) avisar(bien); return r } catch (e) { avisar(e.message); return null } };
  m.onclick = async e => {
    const b = e.target.closest('[data-ac]'); if (!b) return; const ac = b.dataset.ac;
    if (ac === 'baja' && D.demo) { e.preventDefault(); avisar('Esto es una demostración: aquí no hay datos de nadie que descargar.') }
    if (ac === 'sincroniza') { b.disabled = true; if (await manda('/api/sincronizar', {}, 'Sincronizando. Esta página se actualiza sola.')) { D.trabajando = true; vigila(m, recarga) } else b.disabled = false }
    if (ac === 'cierra' && await manda('/api/seguridad/cerrar-otras', b.dataset.sid ? { id: b.dataset.sid } : {}, b.dataset.sid ? 'Sesión cerrada.' : 'Las demás sesiones están cerradas.')) recarga();
    if (ac === 'recupera' && await manda('/api/correccion', { fuente: b.dataset.fuente, id: b.dataset.oid, cambios: { oculta: null, aparte: null, descarta: null, incluida: null } }, 'Recuperada.')) recarga();
    if (ac === 'incluye' && await manda('/api/correccion', { fuente: b.dataset.fuente, id: b.dataset.oid, cambios: { incluida: true } }, 'Incluida.')) recarga();
    if (ac === 'sincita' && await manda('/api/ajustes', { cita: null }, 'Cita quitada.')) recarga();
    if (ac === 'quita' && await manda('/api/ajustes', { reglas: D.reglas.filter((_, i) => i !== +b.dataset.i) }, 'Regla quitada.')) recarga();
    if (ac === 'fondo') { const sin = !guardado('sinFondo', false); recordar('sinFondo', sin); b.setAttribute('aria-checked', !sin); avisar(sin ? 'Los mapas ya no piden nada fuera: solo se ve la línea de la ruta.' : 'Los mapas vuelven a pedir el fondo a OpenStreetMap.') }
    const du = b.closest('[data-duda]'); if (!du) return; const a = D.porId.get(du.dataset.duda), [f, i] = a.o[0];
    if (ac === 'revisa') {
      const d = await api('/api/actividad/' + a.id).catch(x => avisar(x.message)); if (!d) return; b.hidden = true;
      pon($('.cual', du), h`<table class="fren"><thead><tr><th>Fuente</th><th class="n">Inicio</th><th class="n">Tiempo</th><th class="n">Distancia</th><td></td></tr></thead><tbody>${d.origenes.map((o, k) => h`<tr><td>${FU[o.fuente]} <span class="gris">${o.aparato || ''}</span></td><td class="n">${o.inicio.slice(11, 16)}</td><td class="n">${hm(o.seg)}</td><td class="n">${o.km ? nf(o.km, 2) + ' km' : ''}</td><td class="n">${k ? h`<button class="boton" data-ac="esta" data-seg="${o.seg}" data-km="${o.km || ''}">Usar esta</button> <button class="boton" data-ac="separa" data-fuente="${o.fuente}" data-oid="${o.id}">No es la misma</button> <button class="boton" data-ac="ignora" data-fuente="${o.fuente}" data-oid="${o.id}">Ignorar</button>` : h`<button class="boton lleno" data-ac="vale">Está bien así</button>`}</td></tr>`)}</tbody></table>`);
    }
    const c = ac === 'vale' ? [f, i, { vista: true }] : ac === 'esta' ? [f, i, { seg: +b.dataset.seg || null, km: +b.dataset.km || null, vista: true }] : ac === 'separa' ? [b.dataset.fuente, b.dataset.oid, { aparte: true }] : ac === 'ignora' ? [b.dataset.fuente, b.dataset.oid, { descarta: true }] : null;
    if (c && await manda('/api/correccion', { fuente: c[0], id: c[1], cambios: c[2] }, 'Corregido.')) recarga();
  };
  m.onsubmit = async e => {
    e.preventDefault(); const f = e.target, v = Object.fromEntries(new FormData(f));
    if (f.dataset.f === 'metas' && await manda('/api/ajustes', { metas: Object.fromEntries(Object.entries(v).map(([k, x]) => [k, +x])) }, 'Objetivos guardados.')) recarga();
    if (f.dataset.f === 'cita' && await manda('/api/ajustes', { cita: { ...v, km: +v.km } }, 'Cita guardada.')) recarga();
    if (f.dataset.f === 'regla' && await manda('/api/ajustes', { reglas: [...D.reglas, { si: v.si.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), a: v.a }] }, 'Regla añadida.')) recarga();
    if (f.dataset.f === 'borra') {
      const b = $('button', f), n = $('select', f).selectedOptions[0].textContent, calma = () => { delete b.dataset.seguro; b.textContent = 'Borrar' };
      if (!b.dataset.seguro) { b.dataset.seguro = 1; b.textContent = '¿Seguro? No se puede deshacer'; f.onchange = calma; return }
      b.disabled = true; const r = await manda('/api/borrar', v, `Borrado: ${n}.`); if (r) { if (r.aviso) avisar(`Borrado. ${r.aviso}`); await globalThis.caches?.delete('folgo'); sessionStorage.removeItem('previos'); recarga() } else { b.disabled = false; calma() }
    }
    if (f.dataset.f === 'codigo') { const r = await manda('/api/seguridad/codigo', { clave: v.clave }); if (r) pon(f.parentNode, h`<h3>Segundo factor</h3><p class="nota">Añade esta clave a tu aplicación de códigos o, desde el móvil, <a href="${r.url}">ábrela directamente</a>. Luego escribe el código que te dé.</p><p style="margin:12px 0;font-size:18px;overflow-wrap:anywhere"><code>${r.secreto.match(/.{4}/g).join(' ')}</code></p><form class="form" data-f="activa"><label>Código<input name="codigo" inputmode="numeric" autocomplete="one-time-code" required maxlength="12"></label><button class="boton lleno">Confirmar</button></form>`) }
    if (f.dataset.f === 'activa' && await manda('/api/seguridad/activar', { codigo: v.codigo }, 'Segundo factor activado.')) recarga();
  };
}

// --- sin servidor, la copia es cosa de quien lo usa
const copias = () => h`<section id="copias" data-p="privacidad"><div class="cab"><h2>Copia de seguridad</h2><p>Tus datos solo están en este navegador. Si borras los datos del sitio o cambias de aparato, se pierden; Safari los borra solo si pasas una semana sin entrar y no lo tienes en la pantalla de inicio. Guarda una copia de vez en cuando. Lleva también tus claves, así que no la compartas.</p></div><div class="acciones"><button class="boton lleno" data-local="copia">Guardar una copia</button><label class="suelta"><input type="file" accept=".db" data-local="recupera"><span class="boton">Recuperar una copia</span></label></div><p class="nota rojo" role="status" data-dice></p></section>`;

// --- privacidad: qué se guarda, qué sale, llevárselo y borrarlo
function privacidad(seg) {
  const hay = [...Object.entries(FU).filter(([k]) => k === 'hevy' ? D.fuerza.length : D.registros[k]).map(([k, n]) => [k, k === 'archivo' ? 'Los archivos importados' : `Lo que llegó de ${n}`]), ...(D.bienestar.length ? [['bienestar', 'Sueño, reposo, HRV, pasos y peso']] : []), ['todo', 'Todo, también las claves']];
  return h`<section id="privacidad" data-p="privacidad"><div class="cab"><h2>Privacidad</h2><p>${D.navegador ? 'Todo se guarda en este navegador y no pasa por ningún servidor de Folgo.' : 'Todo se guarda en tu servidor.'} Folgo no tiene estadísticas ni publicidad, y quien lo programa no recibe nada.</p></div>
<dl class="sale"><dt>${D.navegador ? 'intervals.icu y Hevy' : 'Strava, intervals.icu y Hevy'}</dt><dd>Solo las que conectes reciben tu clave, para leer tus datos. Folgo nunca cambia nada allí.</dd>
<dt>OpenStreetMap</dt><dd>Al ver un mapa, tu navegador le pide el dibujo: le llegan tu IP, esta dirección web y la zona que miras. La ruta no.</dd>
${seg.github ? h`<dt>GitHub</dt><dd>Sabe que entras aquí. Folgo solo lee tu número de usuario.</dd>` : ''}</dl>
<p class="llave"><button type="button" role="switch" data-ac="fondo" aria-checked="${!guardado('sinFondo', false)}" aria-labelledby="tfondo"></button><span id="tfondo">Fondo de OpenStreetMap en los mapas de este aparato</span></p>
${D.navegador ? h`<details><summary>Cookies y lo que queda en este aparato</summary><p class="nota">No hay cookies. En este navegador quedan tus actividades, las claves que pongas, el tema y las vistas que eliges. Se van si borras los datos del sitio. La página la sirve GitHub, que ve tu IP como cualquier web que visitas.</p></details>` : h`<details><summary>Cookies y lo que queda en este aparato</summary><p class="nota">Una cookie mantiene tu sesión 14 días como mucho. Otra dura 10 minutos y solo aparece al entrar con GitHub o conectar Strava. Son imprescindibles, por eso no te sale ningún aviso. El navegador recuerda además el tema, las vistas que eliges y los últimos datos cargados, para verlos sin conexión; al salir, esos datos se borran.</p></details>
<details><summary>Lo que apunta el servidor sobre quien entra</summary><p class="nota">De cada sesión, el navegador y las horas. De cada intento de entrar, la IP, que se borra sola, normalmente en media hora.</p></details>`}
<h3>Llevarte tus datos</h3><p class="nota">Un zip con tablas que abre cualquier hoja de cálculo. Lleva tus rutas y tu salud: guárdalo bien.</p><p class="acciones"><a class="boton" href="/api/mis-datos" download="folgo-mis-datos.zip" data-ac="baja">Descargar todo</a></p>
<h3>Borrar datos</h3><p class="nota">Se borran de aquí para siempre; en Strava y los demás siguen igual. La fuente que borres se desconecta. ${D.navegador ? 'Las copias que hayas guardado' : 'Se borran también las copias automáticas y, si borras todo, la que hicieras tú en el servidor. Las que hayas sacado fuera'} siguen donde estén.</p>
<form class="form" data-f="borra" style="margin-top:12px"><label>Qué<select name="que">${hay.map(([k, n]) => h`<option value="${k}">${n}</option>`)}</select></label>${seg.clave ? h`<label>Tu contraseña<input type="password" name="clave" required autocomplete="current-password"></label>` : ''}<button class="boton rojo">Borrar</button></form>
<p class="nota" style="margin-top:28px">Folgo es un proyecto personal y libre. No pertenece a Strava, intervals.icu, Hevy ni a ninguna marca de relojes, y sus consejos no son médicos.</p></section>`;
}

// --- conectar las fuentes
const enlace = (u, t) => h`<a href="${u}" target="_blank" rel="noopener">${t}</a>`;
const GUIA = {
  strava: ['Actividades, rutas, pulso y mejores marcas', () => ['Desde junio de 2026, Strava solo lo permite con suscripción de pago. Sin ella, conecta tu reloj a intervals.icu o importa su zip.', h`Abre ${enlace('https://www.strava.com/settings/api', 'los ajustes de API de Strava')} y crea una aplicación. El nombre y la categoría dan igual.`, h`En «Dominio de devolución de llamada» escribe <b>${location.hostname}</b>.`, 'Copia aquí los dos datos y autoriza a Folgo en la página de Strava.'], [['id', 'ID de cliente', 'text'], ['secreto', 'Secreto de cliente', 'password']], 'Seguir en Strava'],
  intervals: ['Gratis. Entrenos de tu reloj, sueño, HRV, pulso en reposo, pasos y carga', () => [h`Abre ${enlace('https://intervals.icu/settings', 'los ajustes de intervals.icu')} y baja hasta «Developer Settings».`, 'Copia aquí la clave de API.'], [['clave', 'Clave de API', 'password']], 'Conectar'],
  hevy: ['Ejercicios de gimnasio, peso y series', () => [h`Hace falta Hevy Pro. Abre ${enlace('https://hevy.com/settings?developer', 'los ajustes de Hevy')} y crea una clave.`, 'Cópiala aquí.'], [['clave', 'Clave de API', 'password']], 'Conectar'],
};
const fuentes = () => h`<ul class="fuentes">${Object.entries(GUIA).filter(([f]) => f !== 'strava' || !D.navegador).map(([f, [da]]) => {
  const e = D.estado[f], c = D.conexiones?.[f], falta = f === 'strava' && c && !e, n = f === 'hevy' ? D.fuerza.length : D.registros[f] || 0;
  return h`<li><div><b>${FU[f]}</b><span class="gris">${da}</span></div><div class="gris">${n ? f === 'hevy' ? plural(n, 'ejercicio', 'ejercicios') : plural(n, 'registro', 'registros') : ''}</div><div>${falta ? h`<span class="ambar">Falta autorizar</span>` : e?.error ? h`<span class="rojo">${e.error}</span>` : e?.bien ? h`<span class="verde">Al día</span> <span class="gris">${cuando(e.bien)}</span>` : c ? h`<span class="gris">Conectando</span>` : ''}</div><div class="acc">${falta || (f === 'strava' && e?.error?.startsWith('La clave')) ? h`<a class="boton lleno" href="/strava/conectar">Connect with Strava</a>` : ''}${!c ? h`<button class="boton" data-co="abre" data-f="${f}" aria-expanded="false">Conectar</button>` : c === 'web' ? h`<button class="plano" data-co="quita" data-f="${f}">Desconectar</button>` : ''}</div><div class="guia-f" id="co-${f}" hidden></div></li>`;
})}${D.registros.archivo ? h`<li><div><b>${FU.archivo}</b><span class="gris">Añadidos a mano</span></div><div class="gris">${plural(D.registros.archivo, 'registro', 'registros')}</div><div></div><div class="acc"></div></li>` : ''}</ul>`;
function alConectar(m, recarga) {
  m.addEventListener('click', async e => {
    const b = e.target.closest('[data-co]'); if (!b) return; const f = b.dataset.f, z = $('#co-' + f);
    if (b.dataset.co === 'quita') {
      if (b.dataset.seguro) { try { const r = await api('/api/conectar', { fuente: f, valores: null }); avisar(r.aviso || 'Desconectada. Lo que ya tenías se queda; puedes borrarlo más abajo.'); recarga() } catch (x) { avisar(x.message) } }
      else { b.dataset.seguro = 1; b.textContent = '¿Seguro? Pulsa otra vez'; setTimeout(() => { delete b.dataset.seguro; b.textContent = 'Desconectar' }, 4000) }
      return;
    }
    z.hidden = !z.hidden; b.setAttribute('aria-expanded', !z.hidden); b.textContent = z.hidden ? 'Conectar' : 'Cerrar'; if (z.hidden) return z.replaceChildren();     // con el formulario puesto se cree que estás escribiendo y no refresca
    const [, pasos, campos, boton] = GUIA[f];
    pon(z, h`<ol>${pasos().map(p => h`<li>${p}</li>`)}</ol><form class="form" data-co-form="${f}">${campos.map(([k, n, t]) => h`<label>${n}<input name="${k}" type="${t}" required maxlength="200" autocomplete="off" spellcheck="false"></label>`)}<button class="boton lleno">${boton}</button></form><p class="rojo" role="alert"></p>`); $('input', z).focus({ preventScroll: true });
  });
  m.addEventListener('submit', async e => {
    const f = e.target.dataset.coForm; if (!f) return; e.preventDefault(); e.stopImmediatePropagation(); const b = $('button', e.target), er = $('[role=alert]', e.target.parentNode); b.disabled = true; er.textContent = '';
    try { await api('/api/conectar', { fuente: f, valores: Object.fromEntries(new FormData(e.target)) }); if (f === 'strava') { location.href = '/strava/conectar'; return } avisar(`${FU[f]} conectado. Trayendo tus datos.`); D.trabajando = true; recarga() } catch (x) { er.textContent = x.message; b.disabled = false }
  });
  vigila(m, recarga);
}
/* mientras el servidor trae datos, se vuelve a mirar cada pocos segundos; si estás escribiendo una clave, espera */
let turno; async function vigila(m, recarga) {
  const yo = turno = {}; if (!D.trabajando) return;
  while (true) {
    await espera(4000); if (yo !== turno || !m.isConnected) return;
    const d = await api('/api/datos').catch(() => null); if (d && !d.trabajando && !$('[data-co-form]', m)) return recarga();
  }
}
export function empezar(m, recarga) {
  pon(m, D.trabajando && Object.values(D.conexiones || {}).some(c => c) && (D.estado.strava || D.conexiones.intervals)
    ? h`<section class="empezar"><h1>Trayendo tus actividades</h1><p class="lema" role="status">La primera vez tarda un minuto o dos. Aparecerán aquí solas.</p><div class="barra"><i class="late" style="width:100%"></i></div></section><section><div class="cab"><h2>Tus fuentes</h2></div>${fuentes()}</section>`
    : h`<section class="empezar"><h1>Conecta tu deporte</h1><p class="lema">Con una fuente basta para empezar. Las demás la completan, y lo que esté repetido se une solo.</p>${fuentes()}<p class="nota" style="margin-top:18px">Folgo solo lee: nunca cambia nada en estos servicios. Las claves se quedan en ${D.navegador ? 'este navegador' : 'tu servidor'}.</p></section>
<section id="imp"><div class="cab"><h2>${D.navegador ? 'Trae un archivo' : 'O trae un archivo'}</h2><p>El zip que descargas de Garmin, Strava, Xiaomi, Huawei o Amazfit, o entrenos sueltos en FIT, TCX o GPX.</p></div><div id="impe"></div>${dondeZip()}</section>${D.navegador ? enMovil() : ''}`);
  if ($('#imp')) importador(recarga); alConectar(m, recarga);
}
const dondeZip = () => h`<details style="margin-top:20px"><summary>Dónde se descarga el zip de cada marca</summary><table class="guia"><tbody>${ZIPS.map(([n, t]) => h`<tr><td><b>${n}</b></td><td>${t}</td></tr>`)}</tbody></table></details>`;

// --- instalar en el móvil
let instalar; addEventListener('beforeinstallprompt', e => { e.preventDefault(); instalar = e; $('#movil')?.replaceWith(document.createRange().createContextualFragment(String(enMovil()))) });
const enMovil = () => { const ios = /iPhone|iPad/.test(navigator.userAgent) || (/Mac/.test(navigator.userAgent) && navigator.maxTouchPoints > 1); return matchMedia('(display-mode:standalone)').matches || navigator.standalone ? '' : instalar || ios ? h`<section id="movil" data-p="fuentes"><div class="cab"><h2>Folgo como aplicación</h2>${instalar ? h`<button class="boton" data-instala>Instalar</button>` : ''}<p>${instalar ? 'Se abre a pantalla completa y, sin conexión, enseña lo último que se cargó.' : 'En Safari, pulsa Compartir y luego «Añadir a pantalla de inicio». Se abre a pantalla completa y, sin conexión, enseña lo último que se cargó.'}${D.navegador && !instalar ? ' Hazlo antes de traer nada: la aplicación empieza vacía, y Safari borra lo que guarda una web si pasas una semana sin abrirla.' : ''}</p></div></section>` : h`<i id="movil" hidden></i>` };
document.addEventListener('click', async e => { if (e.target.closest('[data-instala]') && instalar) { await instalar.prompt(); instalar = null } });

// --- importar archivos: la subida sigue aunque cambies de página
const ZIPS = [['Xiaomi', 'En la web de tu cuenta Xiaomi: Privacidad, Gestionar tus datos, Mi Fitness. Si el zip lleva clave, te la pediré.'], ['Huawei', 'En la app Salud: Yo, tu cuenta, Centro de privacidad, Solicitar tus datos. La clave es la que elegiste al pedirlo.'], ['Garmin', 'Cuenta de Garmin en la web: Gestión de datos, Exportar tus datos.'], ['Strava', 'En la web: Ajustes, Mi cuenta, Descargar o eliminar tu cuenta, Solicitar tu archivo. Solo descarga, no borra nada.'], ['Amazfit', 'Zepp: Perfil, Ajustes, Cuenta, Exportar datos.']];
const Q = { fase: 'nada' }, espera = ms => new Promise(s => setTimeout(s, ms));
const resumen = r => [r.nuevas ? plural(r.nuevas, 'entreno nuevo', 'entrenos nuevos') : 'Ningún entreno nuevo', r.actividades > r.nuevas ? `${nf(r.actividades - r.nuevas)} ya estaban` : '', r.dias ? plural(r.dias, 'día', 'días') + ' de sueño, pasos o pulso' : '', r.fuera ? `${plural(r.fuera, 'no está', 'no están')} en ${MANDA[D.manda] || 'la fuente que manda'} y ${r.fuera === 1 ? 'queda' : 'quedan'} fuera (en Revisar puedes incluir${r.fuera === 1 ? 'lo' : 'los'})` : '', r.errores ? plural(r.errores, 'fichero no se pudo leer', 'ficheros no se pudieron leer') : ''].filter(Boolean).join(', ') + '.';
/* Lo que llega desde el menú «Compartir» del teléfono lo guarda sw.js; al abrir un .fit desde el ordenador llega por launchQueue.
   Nunca se importa solo: otra web podría mandarlo. */
let llega = [];
const LLEGA = 'folgo-llega', mira = async () => { const c = await globalThis.caches?.open(LLEGA); for (const k of await c?.keys() || []) { const r = await c.match(k); llega.push(new File([await r.blob()], decodeURIComponent(r.headers.get('x-nombre')))) } await globalThis.caches?.delete(LLEGA) };
globalThis.launchQueue?.setConsumer(async p => { if (!p.files?.length) return; llega = await Promise.all(p.files.map(f => f.getFile())); location.hash = 'datos/fuentes'; verImporta() });
function verImporta(ultima) {
  const e = $('#impe'); if (!e) return;
  if (Q.fase === 'nada' && llega.length) return pon(e, h`<p style="margin:0 0 14px">Has traído <b class="parte">${llega.map(f => f.name).join(', ')}</b>.</p><div class="acciones"><button class="boton lleno" data-imp="llega">Importar</button><button class="boton" data-imp="fuera">Descartar</button></div>`);
  if (Q.fase === 'clave') { pon(e, h`<form class="form" data-f="clavezip"><label>Clave del zip<input type="password" name="clavezip" required maxlength="256" autocomplete="off"></label><button class="boton lleno">Abrir</button><button type="button" class="boton" data-imp="deja">Cancelar</button></form><p class="nota" style="margin-top:10px">${Q.mala ? h`<span class="rojo">Esa clave no abre el zip.</span> Prueba otra vez.` : 'Este zip está cifrado. La clave solo se usa para abrirlo; no se guarda.'}</p>`); $('input', e).focus({ preventScroll: true }); return }
  if (Q.fase === 'subiendo' || Q.fase === 'leyendo') return pon(e, h`<div role="status"><p style="margin:0 0 10px">${Q.fase === 'subiendo' ? `Subiendo ${Q.nombre}` : `Leyendo ${Q.nombre}${Q.leidos ? `, ${nf(Q.leidos)} ficheros` : ''}`}</p><div class="barra" style="max-width:420px"><i style="width:${Q.fase === 'subiendo' ? Q.p : 100}%" class="${Q.fase === 'leyendo' ? 'late' : ''}"></i></div><p class="nota" style="margin-top:10px">Puedes seguir usando el panel, pero no cierres esta pestaña.</p></div>`);
  pon(e, h`<label class="suelta"><input type="file" multiple accept=".zip,.fit,.tcx,.gpx,.gz,.csv,.json"><span class="boton lleno">Elegir archivos</span><span class="gris arrastra">o suéltalos aquí</span></label>${Q.dice ? h`<p class="nota" role="status" style="margin-top:12px">${Q.dice}</p>` : ultima ? h`<p class="nota" style="margin-top:12px">Última vez, ${cuando(ultima.cuando)}: ${resumen(ultima)}</p>` : ''}`);
}
async function importador(recarga) {
  const z = $('#imp'); verImporta(); mira().then(() => llega.length && (verImporta(), z.scrollIntoView({ block: 'center' }))).catch(() => { });
  if (Q.fase === 'nada' && !Q.dice) api('/api/importar').then(d => Q.fase === 'nada' && verImporta(d.ultima)).catch(() => {});
  z.addEventListener('change', e => { if (e.target.type === 'file' && e.target.files.length) sube([...e.target.files], recarga) });
  z.addEventListener('dragover', e => { e.preventDefault(); z.classList.add('encima') });
  z.addEventListener('dragleave', e => { if (!z.contains(e.relatedTarget)) z.classList.remove('encima') });
  z.addEventListener('drop', e => { e.preventDefault(); z.classList.remove('encima'); if (Q.fase === 'nada' && e.dataTransfer.files.length) sube([...e.dataTransfer.files], recarga) });
  z.addEventListener('submit', e => { if (e.target.dataset.f !== 'clavezip') return; e.preventDefault(); e.stopPropagation(); Q.clave?.(new FormData(e.target).get('clavezip')) });
  z.addEventListener('click', e => { const q = e.target.closest('[data-imp]')?.dataset.imp; if (q === 'deja') Q.clave?.(null); if (q === 'llega' || q === 'fuera') { const l = llega; llega = []; q === 'llega' ? sube(l, recarga) : verImporta() } });
}
async function sube(archivos, recarga) {
  if (Q.fase !== 'nada') return;
  const T = { nuevas: 0, actividades: 0, dias: 0, errores: 0, fuera: 0 }, mal = []; let clave = null, algo = false;
  const aviso = e => { e.preventDefault() }; addEventListener('beforeunload', aviso);
  for (const f of archivos) {
    try {
      Object.assign(Q, { fase: 'subiendo', nombre: f.name, p: 0, leidos: 0, dice: '' }); verImporta();
      const { id, trozo } = await api('/api/importar/nueva', { nombre: f.name, tam: f.size });
      for (let pos = 0; pos < f.size; pos += trozo) {
        const r = await fetch(`/api/importar/trozo?id=${id}&pos=${pos}`, { method: 'POST', headers: { 'content-type': 'application/octet-stream' }, body: f.slice(pos, pos + trozo) });
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'La subida se ha cortado.');
        Q.p = Math.min(100, (pos + trozo) / f.size * 100); verImporta();
      }
      for (let e; ;) {
        await api('/api/importar/empezar', { id, clave }); Q.fase = 'leyendo'; verImporta();
        do { await espera(700); e = await api('/api/importar'); if (e.leidos !== Q.leidos) { Q.leidos = e.leidos; verImporta() } } while (e.fase === 'leyendo');
        if (e.fase === 'clave') {
          Q.mala = e.mala; Q.fase = 'clave'; verImporta(); clave = await new Promise(s => Q.clave = s); Q.clave = null;
          if (clave == null) throw new Error('Cancelado.');
          continue;
        }
        if (e.fase !== 'hecho') throw new Error(e.error || 'No he podido leer ese fichero.');
        algo = true; Object.keys(T).forEach(k => T[k] += e[k] || 0); break;
      }
    } catch (e) { api('/api/importar/cancelar', {}).catch(() => {}); mal.push(archivos.length > 1 ? `${f.name}: ${e.message}` : e.message) }
  }
  removeEventListener('beforeunload', aviso);
  Q.fase = 'nada'; Q.dice = [algo ? resumen(T) + (T.dias ? ' Los días están en Cuerpo.' : '') : '', ...mal].filter(Boolean).join(' ');
  if (algo) recarga(); else verImporta();
}
import { DEP } from './util.js';
const DEPORTES = () => DEP, MANDA = { '': 'Todas por igual', strava: 'Strava', intervals: 'intervals.icu' };
const navegador = u => { const s = /iPhone|iPad/.test(u) ? 'iPhone o iPad' : /Android/.test(u) ? 'Android' : /Windows/.test(u) ? 'Windows' : /Mac/.test(u) ? 'Mac' : /Linux/.test(u) ? 'Linux' : 'Otro aparato', n = /Edg\//.test(u) ? 'Edge' : /Firefox/.test(u) ? 'Firefox' : /Chrome/.test(u) ? 'Chrome' : /Safari/.test(u) ? 'Safari' : ''; return n ? `${n} en ${s}` : s };
