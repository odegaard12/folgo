import { h, hm, iso, num, suma } from './util.js';

/* Entreno para el rodillo en .zwo, que leen MyWhoosh, Zwift y casi todos. */
export function zwo(n, x, p) {
  const t = v => (v / 100).toFixed(3), u = p.length - 1;
  const l = p.map(([s, a, b, c, q], i) => { const e = [c ? h` Cadence="${c}"` : '', q ? h`<textevent timeoffset="0" message="${q}"/>` : '']; return a === b ? h`<SteadyState Duration="${s}" Power="${t(a)}"${e[0]}>${e[1]}</SteadyState>` : !i ? h`<Warmup Duration="${s}" PowerLow="${t(a)}" PowerHigh="${t(b)}"${e[0]}>${e[1]}</Warmup>` : i === u ? h`<Cooldown Duration="${s}" PowerLow="${t(a)}" PowerHigh="${t(b)}"${e[0]}>${e[1]}</Cooldown>` : h`<Ramp Duration="${s}" PowerLow="${t(a)}" PowerHigh="${t(b)}"${e[0]}>${e[1]}</Ramp>` });
  return String(h`<?xml version="1.0" encoding="UTF-8"?>\n<workout_file><author>Folgo</author><name>${n}</name><description>${x}</description><sportType>bike</sportType><tags/><workout>${l}</workout></workout_file>`);
}

/* El plan para el calendario del teléfono o del ordenador: un aviso de día entero por sesión. */
export function ics(nombre, s) {
  const t = v => v.replace(/\\/g, '\\\\').replace(/([,;])/g, '\\$1').replace(/\r?\n/g, '\\n'), dia = d => d.replace(/-/g, ''), l = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Folgo//Plan//ES', 'X-WR-CALNAME:' + t(nombre)], sello = new Date().toISOString().replace(/[-:]|\.\d+/g, '');
  s.forEach((x, i) => l.push('BEGIN:VEVENT', `UID:folgo-${dia(x.d)}-${i}@folgo`, 'DTSTAMP:' + sello, 'DTSTART;VALUE=DATE:' + dia(x.d), 'DTEND;VALUE=DATE:' + dia(iso(num(x.d) + 1)), 'SUMMARY:' + t(`${x.n} (${hm(x.m * 60)})`), 'DESCRIPTION:' + t((x.si ? `Solo si ${x.si}.\n` : '') + x.x), 'TRANSP:TRANSPARENT', 'END:VEVENT'));
  return [...l, 'END:VCALENDAR'].map(q => q.replace(/(.{36})(?=.)/gu, '$1\r\n ')).join('\r\n') + '\r\n';      // ninguna línea pasa de 75 bytes
}

/* Una ruta tuya hecha entreno: cuesta arriba aprietas, cuesta abajo sueltas. El tiempo es el que tardaste, sin paradas, encogido a los minutos pedidos.
   ponytail: la fuerza sale solo de la pendiente (60 % en llano, +7 por punto), sin viento ni peso. */
export function rutaZwo(s, min) {
  const t = [], paso = 100; let i = 0;
  for (let m = paso; m <= s.distance.at(-1); m += paso) {
    const j = i; let mueve = 0; while (i < s.distance.length - 1 && s.distance[i] < m) { i++; const dt = s.time[i] - s.time[i - 1], dx = s.distance[i] - s.distance[i - 1]; mueve += Math.min(dt, dx / 1.2) }
    if (i > j && s.altitude[i] != null && s.altitude[j] != null) t.push([mueve, (s.altitude[i] - s.altitude[j]) / Math.max(50, s.distance[i] - s.distance[j]) * 100]);
  }
  const pend = t.map((_, k) => { const v = t.slice(Math.max(0, k - 2), k + 3); return suma(v, q => q[1]) / v.length }), total = suma(t, q => q[0]), k = min ? Math.min(1, min * 60 / total) : 1, sale = [];
  let seg = 0, peso = 0; const cierra = () => { if (seg < 1) return; const w = Math.round(peso / seg), u = sale.at(-1), d = Math.round(seg); if (u && Math.abs(u[1] - w) < 5) { u[1] = u[2] = Math.round((u[1] * u[0] + w * d) / (u[0] + d)); u[0] += d } else sale.push([d, w, w, 0, '']); seg = peso = 0 };
  t.forEach(([dt], n) => { const w = Math.min(100, Math.max(45, 60 + 7 * pend[n])); seg += dt * k; peso += dt * k * w; if (seg >= 60) cierra() }); cierra();
  return sale;
}

/* La carga que daría una sesión: con tramos, por su potencia; si no, por lo que te suele cargar una hora de ese deporte. */
const POR_HORA = { correr: 60, bici: 55, raqueta: 45, fuerza: 30, caminar: 20, suave: 12 };
export const cargaDe = (x, tuya = {}) => x.p?.length ? x.p.reduce((a, [s, i, j]) => a + s / 36 * ((i + j) / 200) ** 2, 0) : x.f === 'otros' ? 0 : x.m / 60 * (tuya[x.f] ?? POR_HORA[x.f] ?? 0);
/* Fondo y fatiga día a día, con las mismas medias de 42 y 7 días que la gráfica de Forma. */
export const proyecta = (F, T, cargas) => cargas.map(c => [F += (c - F) / 42, T += (c - T) / 7]);

/* Lo que harías a pie en otra distancia. Las marcas son [km, segundos, si fue una carrera]. Manda la mejor por la fórmula de Riegel; hacia arriba, si hay una carrera más larga,
   se usa cuánto bajas tú de verdad al alargar. Un rodaje largo no cuenta: no ibas a tope. */
export function predice(marcas) {
  const v = marcas.map(([km, s, r]) => ({ km, s, r })).sort((a, b) => a.s / a.km ** 1.06 - b.s / b.km ** 1.06), base = v[0]; if (!base) return null;
  const larga = v.filter(q => q.r && q.km >= base.km * 1.4).sort((a, b) => b.km - a.km)[0], e = larga ? Math.min(1.25, Math.log(larga.s / base.s) / Math.log(larga.km / base.km)) : 1.06;
  const formula = km => base.s * (km / base.km) ** 1.06;
  return { base, larga, e, formula, en: km => km > base.km ? base.s * (km / base.km) ** e : formula(km), umbral: 3600 / (base.km * (3600 / base.s) ** (1 / 1.06)) };
}
/* Lo que queda en el fondo de hoy de un solo día muy grande: [cuánto, qué día]. Las cargas acaban hoy. */
export const empujon = cargas => cargas.slice(-42).reduce((m, c, i, v) => { const q = c / 42 * (41 / 42) ** (v.length - 1 - i); return q > m[0] ? [q, v.length - 1 - i] : m }, [0, 0]);
