// Zonas del mapa «Explorado»: node pruebas/mapa.mjs
import assert from 'node:assert/strict';
Object.assign(globalThis, { document: { documentElement: { dataset: {} } }, localStorage: { getItem: () => null }, addEventListener() {} });
const { cuadros, mayorBloque, ladoKm, saltos, huecos } = await import('../folgo/web/js/mapa.js');
const N = 2 ** 14, k = (x, y) => x * N + y, p = (x, y) => [x / N, y / N];
assert.deepEqual([...cuadros([p(10.5, 10.5), p(12.5, 10.5)])], [k(10, 10), k(11, 10), k(12, 10)]);
assert.equal(cuadros([p(10.5, 10.5), p(90.5, 10.5)]).size, 2, 'un salto del GPS no destapa lo que hay en medio');
const v = [p(10.5, 8000.5), p(10.6, 8000.5), p(12.6, 8000.5), p(12.7, 8000.5)];      // cuadros de unos 2,4 km
assert.deepEqual([...saltos(v, 3)], [2], 'el tramo en coche no se pinta'); assert.equal(saltos(v, 60).size, 0, 'una recta en una salida larga sí');
assert.equal(cuadros(v, saltos(v, 3)).size, 2, 'ni destapa lo que hay en medio');
const paso = (...m) => m.map(q => p(10.5 + q / 2000, 8000.5));      // en metros, más o menos
assert.deepEqual([...huecos(paso(0, 3, 6, 9, 9, 9, 500, 503, 506))], [6], 'el GPS se congela y aparece lejos');
assert.equal(huecos(paso(0, 90, 180, 330, 420)).size, 0, 'en bici, con pocos puntos, no es un hueco'); assert.equal(huecos(paso(0, 3, 6, 60, 63)).size, 0); assert.equal(huecos([]).size, 0);
const s = new Set(); for (let x = 5; x < 9; x++) for (let y = 20; y < 24; y++) s.add(k(x, y));
assert.deepEqual(mayorBloque(s), [4, 5, 20]);
s.delete(k(8, 20)); assert.deepEqual(mayorBloque(s), [3, 5, 20]); assert.equal(mayorBloque(new Set())[0], 0);
assert.equal(ladoKm(.5).toFixed(2), '2.45');      // en el ecuador
// lo que llega de fuera se escapa, y un botón sin pulsar lo dice
const { h, relativo, ponHoy, iso, NHOY } = await import('../folgo/web/js/util.js');
assert.equal(String(h`<b aria-pressed="${false}" title="${'"<'}">${false}</b>`), '<b aria-pressed="false" title="&#34;&#60;"></b>');
const ayer = iso(NHOY - 1), manana = iso(NHOY + 1);
assert.equal(relativo(ayer), 'ayer'); assert.ok(!relativo(manana).startsWith('hace'), 'un reloj adelantado');
globalThis.FOLGO_HOY = new Date(manana + 'T12:00').getTime(); ponHoy(); assert.equal(relativo(manana), 'hoy', 'cambia de día con el panel abierto');
globalThis.FOLGO_HOY = '2027-01-02T12:00'; ponHoy(); assert.equal(relativo('2026-12-23'), 'mié 23 dic', 'en enero, lo de hace unos días no lleva año'); assert.equal(relativo('2026-10-01'), 'jue 1 oct 2026');
// una ruta hecha entreno de rodillo
const { ics, rutaZwo, zwo, cargaDe, proyecta, predice, empujon } = await import('../folgo/web/js/rodillo.js');
assert.equal(Math.round(cargaDe({ f: 'bici', m: 60, p: [[3600, 100, 100, 0, '']] })), 100, 'una hora al FTP son 100'); assert.equal(cargaDe({ f: 'correr', m: 30 }, { correr: 80 }), 40, 'manda lo que te carga a ti'); assert.equal(cargaDe({ f: 'otros', m: 60 }), 0);
assert.ok(Math.abs(proyecta(0, 0, Array(300).fill(50)).at(-1)[0] - 50) < .1 && proyecta(40, 60, [0])[0][0] < 40, 'el fondo va hacia la carga diaria y baja si paras');
const r = { time: [], distance: [], altitude: [] }; for (let i = 0; i < 400; i++) { r.time.push(i * 15); r.distance.push(i * 75); r.altitude.push(200 - Math.abs(i - 200)) }      // sube y baja al 1,3 %
const dura = p => p.reduce((a, q) => a + q[0], 0) / 60, entera = rutaZwo(r, 0), media = rutaZwo(r, 45);
assert.ok(Math.abs(dura(entera) - 100) < 2 && Math.abs(dura(media) - 45) < 2, 'dura lo que pides'); assert.ok(entera[0][1] > 65 && entera.at(-1)[1] < 55, 'subir cuesta más que bajar');
assert.ok(entera.every(q => q[1] >= 45 && q[1] <= 100)); assert.equal(rutaZwo({ ...r, altitude: r.altitude.map(() => null) }, 45).length, 0, 'sin altitud no hay entreno');
const parada = { ...r, time: r.time.map((t, i) => i < 200 ? t : t + 3600) }; assert.ok(dura(rutaZwo(parada, 0)) < 103, 'la hora del café no se pedalea');
const x = zwo('Umbral <1>', 'a & b', [[300, 50, 70, 85, ''], [60, 90, 90, 0, 'di "hola"'], [300, 60, 40, 0, '']]);
assert.match(x, /^<\?xml/); assert.match(x, /<Warmup Duration="300" PowerLow="0.500" PowerHigh="0.700" Cadence="85">/); assert.match(x, /<SteadyState Duration="60" Power="0.900">/); assert.match(x, /<Cooldown/); assert.ok(!x.includes('<1>') && !x.includes('a & b'));
const c = ics('Mi, plan', [{ d: '2027-02-28', n: 'Media; larga', m: 90, x: 'Uno\ndos ' + 'ñ'.repeat(90), si: 'puedes' }]), junto = c.replace(/\r\n /g, '');
assert.ok(c.split('\r\n').every(l => new TextEncoder().encode(l).length <= 75), 'líneas cortas'); assert.match(junto, /DTEND;VALUE=DATE:20270301/); assert.match(junto, /SUMMARY:Media\\; larga \(1 h 30\)/); assert.match(junto, /DESCRIPTION:Solo si puedes\.\\nUno\\ndos/);
// lo que harías a pie en otra distancia
const M = 21.0975, solo = predice([[5, 1500, false], [10, 3000, false]]), con = predice([[10, 3000, true], [M, 7200, true]]), rodaje = predice([[10, 3000, true], [M, 8400, false]]);
assert.equal(predice([]), null); assert.equal(solo.base.km, 10, 'manda la mejor, no la más corta'); assert.equal(Math.round(solo.en(M)), Math.round(3000 * 2.10975 ** 1.06));
assert.equal(Math.round(con.en(M)), 7200, 'lo que ya has hecho no se adorna'); assert.ok(con.en(42.195) > 2 * 7200 && Math.round(con.en(10)) === 3000); assert.equal(rodaje.larga, undefined, 'un rodaje suave no dice cuánto aguantas');
assert.ok(con.umbral > 300 && con.umbral < 310, 'lo que aguantas una hora, algo más lento que tu 10K de 50 min');
assert.equal(empujon([...Array(41).fill(40), 420])[0], 10); assert.equal(empujon([420, ...Array(50).fill(0)])[0], 0, 'lo de hace más de seis semanas ya no pesa');
console.log('mapa: bien');
