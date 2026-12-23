// Zonas del mapa «Explorado»: node pruebas/mapa.mjs
import assert from 'node:assert/strict';
Object.assign(globalThis, { document: { documentElement: { dataset: {} } }, localStorage: { getItem: () => null }, addEventListener() {} });
const { cuadros, mayorBloque, ladoKm } = await import('../folgo/web/js/mapa.js');
const N = 2 ** 14, k = (x, y) => x * N + y, p = (x, y) => [x / N, y / N];
assert.deepEqual([...cuadros([p(10.5, 10.5), p(12.5, 10.5)])], [k(10, 10), k(11, 10), k(12, 10)]);
assert.equal(cuadros([p(10.5, 10.5), p(90.5, 10.5)]).size, 2, 'un salto del GPS no destapa lo que hay en medio');
const s = new Set(); for (let x = 5; x < 9; x++) for (let y = 20; y < 24; y++) s.add(k(x, y));
assert.deepEqual(mayorBloque(s), [4, 5, 20]);
s.delete(k(8, 20)); assert.deepEqual(mayorBloque(s), [3, 5, 20]); assert.equal(mayorBloque(new Set())[0], 0);
assert.equal(ladoKm(.5).toFixed(2), '2.45');      // en el ecuador
console.log('mapa: bien');
