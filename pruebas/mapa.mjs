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
console.log('mapa: bien');
