import { color, guardado } from './util.js';

export function decodificar(s) {
  const p = []; let i = 0, a = 0, o = 0;
  const lee = () => { let r = 0, d = 0, b; do { b = s.charCodeAt(i++) - 63; r |= (b & 31) << d; d += 5 } while (b >= 32); return r & 1 ? ~(r >> 1) : r >> 1 };
  while (i < s.length) { a += lee(); o += lee(); p.push([a / 1e5, o / 1e5]) }
  return p;
}
const WX = o => (o + 180) / 360, WY = a => { const r = a * Math.PI / 180; return (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 };
export const aMundo = pts => pts.map(q => [WX(q[1]), WY(q[0])]);

/* Cuadros del mapa por los que pasa una ruta. Miden 1/16384 del mundo: unos 1,8 km de lado en España. */
const N = 2 ** 14;
export const ladoKm = y => 40075 / N / Math.cosh(Math.PI * (1 - 2 * y));
/* Puntos a los que se llega de un salto, en coche o sin GPS: más de 1 km y de la quinta parte de la salida. Ahí no se pinta una recta. */
export const saltos = (pts, km) => new Set(pts.flatMap((p, i) => { const a = pts[i - 1], d = a ? Math.hypot(p[0] - a[0], p[1] - a[1]) * N * ladoKm(p[1]) : 0; return d > 1 && d > km / 5 ? [i] : [] }));
/* Donde el reloj se quedó sin GPS y luego apareció más allá: más de 100 m y diez veces el paso normal. Solo vale con la grabación entera, no con la ruta resumida. */
export const huecos = pts => {
  const d = pts.map((p, i) => i ? Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) * N * ladoKm(p[1]) : 0), m = d.filter(Boolean).sort((a, b) => a - b), normal = m[m.length >> 1];
  return new Set(d.flatMap((q, i) => q > .1 && q > 10 * normal ? [i] : []));
};
export function cuadros(pts, cortes) {
  const s = new Set();
  pts.forEach((p, i) => {
    let a = pts[i - 1] || p; const n = Math.ceil(Math.max(Math.abs(p[0] - a[0]), Math.abs(p[1] - a[1])) * N * 16) || 1; if (n > 48 || cortes?.has(i)) a = p;      // salto de más de tres cuadros: ahí no hubo GPS
    for (let k = 0; k <= n; k++) s.add(Math.floor((a[0] + (p[0] - a[0]) * k / n) * N) * N + Math.floor((a[1] + (p[1] - a[1]) * k / n) * N));
  });
  return s;
}
/* El mayor cuadrado sin huecos: [lado, x, y] */
export function mayorBloque(s) {
  const l = new Map(); let m = [0, 0, 0];
  Float64Array.from(s).sort().forEach(k => { const v = 1 + Math.min(l.get(k - N) || 0, l.get(k - 1) || 0, l.get(k - N - 1) || 0); l.set(k, v); if (v > m[0]) m = [v, Math.floor(k / N) - v + 1, k % N - v + 1] });
  return m;
}

/* Mapa propio: teselas de OpenStreetMap debajo y las rutas en un lienzo encima. */
export class Mapa {
  constructor(el, { alElegir, fijo, virtual } = {}) {
    this.el = el; this.fondo = !virtual && !guardado('sinFondo', false); this.rutas = []; this.calor = false; this.vistos = null; this.sel = null; this.punto = null; this.x = .5; this.y = .5; this.z = 3; this.tes = new Map();
    el.classList.add('mapa'); el.innerHTML = `<div class="tes"></div><canvas ${fijo ? 'role="img" aria-label="Mapa de la ruta"' : 'tabindex="0" role="application" aria-label="Mapa. Se mueve con las flechas y se acerca con más y menos"'}></canvas>${fijo ? '' : '<div class="zoom"><button aria-label="Acercar">+</button><button aria-label="Alejar">&minus;</button></div>'}<a class="osm" ${this.fondo ? '' : 'hidden'} href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap</a>`;
    this.capa = el.children[0]; this.c = el.children[1]; new ResizeObserver(() => this.pinta()).observe(el);
    if (fijo) return;
    const [mas, menos] = el.querySelectorAll('.zoom button'); mas.onclick = () => this.zoom(1, el.clientWidth / 2, el.clientHeight / 2); menos.onclick = () => this.zoom(-1, el.clientWidth / 2, el.clientHeight / 2);
    this.c.onkeydown = e => {
      const f = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], z = { '+': .5, '-': -.5 }[e.key];
      if (e.ctrlKey || e.metaKey || e.altKey || !f && !z) return; e.preventDefault();
      if (z) return this.zoom(z, el.clientWidth / 2, el.clientHeight / 2); this.x += f[0] * 80 / this.S; this.y += f[1] * 80 / this.S; this.pide();
    };
    const ps = new Map(); let mov = 0;
    const pos = e => { const b = el.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top] };
    this.c.onpointerdown = e => { this.c.setPointerCapture(e.pointerId); ps.set(e.pointerId, pos(e)); if (ps.size === 1) mov = 0 };
    this.c.onpointermove = e => {
      if (!ps.has(e.pointerId)) return; const n = pos(e), v = ps.get(e.pointerId), S = this.S;
      if (ps.size === 2) { const o = [...ps].find(([k]) => k !== e.pointerId)[1], d0 = Math.hypot(v[0] - o[0], v[1] - o[1]), d1 = Math.hypot(n[0] - o[0], n[1] - o[1]); if (d0 > 5) this.zoom(Math.log2(d1 / d0), (n[0] + o[0]) / 2, (n[1] + o[1]) / 2) }
      this.x -= (n[0] - v[0]) / S / ps.size; this.y -= (n[1] - v[1]) / S / ps.size; mov += Math.hypot(n[0] - v[0], n[1] - v[1]); ps.set(e.pointerId, n); this.pide();
    };
    this.c.onpointerup = this.c.onpointercancel = e => { const toca = ps.size === 1 && mov < 6 && e.type === 'pointerup'; ps.delete(e.pointerId); if (toca) { this.sel = this.cerca(...pos(e)); this.pinta(); alElegir?.(this.sel) } };
    this.c.addEventListener('wheel', e => { e.preventDefault(); this.zoom(-e.deltaY / 400, ...pos(e)) }, { passive: false });
  }
  get S() { return 256 * 2 ** this.z }
  zoom(dz, px, py) { const W = this.el.clientWidth / 2, H = this.el.clientHeight / 2, a = this.S, z = Math.max(2, Math.min(18, this.z + dz)), b = 256 * 2 ** z; this.x += (px - W) * (1 / a - 1 / b); this.y += (py - H) * (1 / a - 1 / b); this.z = z; this.pide() }
  pide() { if (!this.cola) this.cola = requestAnimationFrame(() => { this.cola = 0; this.pinta() }) }
  /* parte = 1 encuadra todo; menos deja fuera los viajes sueltos para no alejar el mapa por uno solo */
  encuadra(rutas, parte = 1) {
    const cs = rutas.flatMap(r => { const p = r.pts; if (parte === 1) return p; const x = p.map(q => q[0]), y = p.map(q => q[1]); return [[Math.min(...x), Math.min(...y)], [Math.max(...x), Math.max(...y)]] }); if (!cs.length) return this.pinta();
    const q = (k, f) => { const v = cs.map(p => p[k]).sort((a, b) => a - b); return v[Math.min(v.length - 1, Math.floor(f * v.length))] }, m = (1 - parte) / 2;
    const [x0, x1, y0, y1] = [q(0, m), q(0, 1 - m), q(1, m), q(1, 1 - m)], W = this.el.clientWidth * .84, H = this.el.clientHeight * .8;
    this.x = (x0 + x1) / 2; this.y = (y0 + y1) / 2; this.z = Math.max(2, Math.min(16, Math.log2(Math.min(W / Math.max(x1 - x0, 1e-6), H / Math.max(y1 - y0, 1e-6)) / 256))); this.pinta();
  }
  cerca(px, py) {
    const S = this.S, W = this.el.clientWidth / 2, H = this.el.clientHeight / 2; let mejor = null, md = 14;
    this.rutas.forEach(r => { let a; r.pts.forEach((p, i) => { if (r.cortes?.has(i)) a = null; const b = [(p[0] - this.x) * S + W, (p[1] - this.y) * S + H]; if (a) { const dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy, t = l ? Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / l)) : 0, d = Math.hypot(px - a[0] - t * dx, py - a[1] - t * dy); if (d < md) { md = d; mejor = r } } a = b }) });
    return mejor;
  }
  pinta() {
    const W = this.el.clientWidth, H = this.el.clientHeight; if (!W) return;
    const S = this.S, zt = Math.max(0, Math.min(18, Math.round(this.z))), n = 2 ** zt, lado = S / n, ox = this.x * S - W / 2, oy = this.y * S - H / 2, usa = new Set();
    if (this.fondo) for (let ty = Math.max(0, Math.floor(oy / lado)); ty <= Math.min(n - 1, Math.floor((oy + H) / lado)); ty++) for (let tx = Math.floor(ox / lado); tx <= Math.floor((ox + W) / lado); tx++) {
      const k = `${zt}/${tx}/${ty}`; usa.add(k); let i = this.tes.get(k);
      if (!i) { i = new Image(); i.alt = ''; i.draggable = false; i.onload = () => i.classList.add('ya'); i.src = `https://tile.openstreetmap.org/${zt}/${((tx % n) + n) % n}/${ty}.png`; this.tes.set(k, i); this.capa.append(i) }
      i.style.width = i.style.height = Math.ceil(lado) + 'px'; i.style.transform = `translate(${Math.round(tx * lado - ox)}px,${Math.round(ty * lado - oy)}px)`;
    }
    this.tes.forEach((i, k) => { if (!usa.has(k)) { i.remove(); this.tes.delete(k) } });
    const d = devicePixelRatio || 1; if (this.c.width !== Math.round(W * d) || this.c.height !== Math.round(H * d)) { this.c.width = Math.round(W * d); this.c.height = Math.round(H * d) }
    const g = this.c.getContext('2d'), claro = document.documentElement.dataset.tema === 'claro'; g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, W, H); g.lineJoin = g.lineCap = 'round';
    const X = p => p[0] * S - ox, Y = p => p[1] * S - oy, traza = r => { g.beginPath(); let u = null; r.pts.forEach((p, i) => { const q = [X(p), Y(p)]; if (r.cortes?.has(i) || r.huecos?.has(i)) u = null; if (u && i < r.pts.length - 1 && Math.abs(q[0] - u[0]) + Math.abs(q[1] - u[1]) < 1.5) return; u ? g.lineTo(...q) : g.moveTo(...q); u = q }); g.stroke() };
    const cs = {}, col = f => cs[f] ||= color(f);
    if (this.vistos) {      // niebla con huecos por donde se ha pasado
      const l = S / N, cs = []; g.fillStyle = claro ? 'rgba(251,251,250,.82)' : 'rgba(16,18,20,.82)'; g.fillRect(0, 0, W, H);
      this.vistos.forEach(k => { const x = Math.floor(k / N) * l - ox, y = k % N * l - oy; if (x < -l || y < -l || x > W || y > H) return; const a = Math.round(x), b = Math.round(y), q = [a, b, Math.max(2, Math.round(x + l) - a), Math.max(2, Math.round(y + l) - b)]; g.clearRect(...q); cs.push(q) });
      if (l > 12) { g.lineWidth = 1; g.strokeStyle = claro ? 'rgba(16,18,20,.16)' : 'rgba(255,255,255,.16)'; cs.forEach(q => g.strokeRect(q[0] + .5, q[1] + .5, q[2], q[3])) }
      g.globalAlpha = .75; g.lineWidth = 1.5; this.rutas.forEach(r => { g.strokeStyle = col(r.f); traza(r) }); g.globalAlpha = 1;
      const [n, x, y] = this.bloque; if (n > 1) { g.lineWidth = 2.5; g.strokeStyle = claro ? '#101214' : '#fff'; g.strokeRect(x * l - ox, y * l - oy, n * l, n * l) }
    }
    else if (this.calor) { g.globalCompositeOperation = claro ? 'multiply' : 'lighter'; g.strokeStyle = claro ? 'rgba(236,70,40,.28)' : 'rgba(231,102,36,.24)'; g.lineWidth = 4; this.rutas.forEach(traza); g.globalCompositeOperation = 'source-over' }
    else { g.globalAlpha = this.rutas.length > 1 ? Math.max(.5, .85 - this.rutas.length / 900) : 1; g.lineWidth = 2.5; this.rutas.forEach(r => { if (r.tramos) return; g.strokeStyle = col(r.f); traza(r) }); g.globalAlpha = 1 }
    this.rutas.forEach(r => { if (!r.tramos) return; g.lineWidth = 7; g.strokeStyle = claro ? '#fff' : '#000'; traza(r); g.lineWidth = 4; for (let i = 1; i < r.pts.length; i++) { if (r.cortes?.has(i) || r.huecos?.has(i)) continue; g.strokeStyle = r.tramos[i]; g.beginPath(); g.moveTo(X(r.pts[i - 1]), Y(r.pts[i - 1])); g.lineTo(X(r.pts[i]), Y(r.pts[i])); g.stroke() } });
    this.rutas.forEach(r => { if (!r.huecos?.size) return; g.lineCap = 'round'; g.setLineDash([.1, 9]); g.beginPath(); r.huecos.forEach(i => { if (r.cortes?.has(i)) return; g.moveTo(X(r.pts[i - 1]), Y(r.pts[i - 1])); g.lineTo(X(r.pts[i]), Y(r.pts[i])) }); [[7, claro ? '#fff' : '#000'], [4, claro ? '#101214' : '#fff']].forEach(([w, c]) => { g.lineWidth = w; g.strokeStyle = c; g.stroke() }); g.setLineDash([]) });
    if (this.sel) { g.lineWidth = 8; g.strokeStyle = claro ? '#101214' : '#fff'; traza(this.sel); g.lineWidth = 4; g.strokeStyle = col(this.sel.f); traza(this.sel) }
    if (this.punto) { g.beginPath(); g.arc(X(this.punto), Y(this.punto), 8, 0, 7); g.fillStyle = '#fff'; g.fill(); g.lineWidth = 3; g.strokeStyle = '#101214'; g.stroke() }
  }
}
