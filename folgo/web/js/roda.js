import { h, pon, $, num, iso, NHOY, HOY, MES, FAM, color, hm, fecha, suma, nf, plural } from './util.js';

/* La roda: un año entero en un círculo. Cada radio es un día y su largo, el tiempo de deporte. En enero, hasta la primera
   actividad, se abre por el año que acaba de terminar. */
export function roda(el, acts, abrir, alAnio) {
  let anio = Math.min(HOY.slice(0, 4), acts.at(-1).t.slice(0, 4)), solo = null, sel = null;
  const primero = +acts[0].t.slice(0, 4), porDia = new Map();
  acts.forEach(a => { const n = num(a.t); porDia.has(n) ? porDia.get(n).push(a) : porDia.set(n, [a]) });
  const R0 = 96, R1 = 188, C = 210, orden = Object.keys(FAM);
  const tope = Math.max(90, [...porDia.values()].map(l => suma(l, a => a.m / 60)).sort((a, b) => a - b)[Math.floor(porDia.size * .985)]), largo = m => Math.sqrt(Math.min(m, tope) / tope) * (R1 - R0), P = (r, g) => `${(C + r * Math.sin(g)).toFixed(1)},${(C - r * Math.cos(g)).toFixed(1)}`;
  pon(el, h`<div class="roda-cab"><button class="plano" data-a="-1" aria-label="Año anterior">&lsaquo;</button><strong></strong><button class="plano" data-a="1" aria-label="Año siguiente">&rsaquo;</button></div><svg viewBox="0 0 420 420" tabindex="0" role="img"></svg><div class="chips"></div><p class="nota engris" hidden></p><p class="abajo"><button class="boton" data-anio></button></p>`);
  const svg = $('svg', el);
  /* con cuatro actividades no hay año que contar: en enero se ofrece el que acaba de terminar */
  let enImagenes; const deImagenes = y => { const b = $('[data-anio]', el); enImagenes = [y, y === +HOY.slice(0, 4) && y - 1].find(k => k && acts.filter(a => +a.t.slice(0, 4) === k).length >= 5); b.hidden = !enImagenes; b.textContent = `Tu ${enImagenes} en imágenes` };
  function pinta(anima) {
    const n0 = num(anio + '-01-01'), N = num(anio + 1 + '-01-01') - n0, G = 2 * Math.PI / N, cols = Object.fromEntries(orden.map(f => [f, color(f)]));
    $('strong', el).textContent = anio; deImagenes(anio); $('[data-a="-1"]', el).disabled = anio <= primero; $('[data-a="1"]', el).disabled = anio >= +HOY.slice(0, 4);
    let s = `<circle class="aro" cx="${C}" cy="${C}" r="${R0 - 4}"/>`; const delAnio = [];
    /* lo que queda de año lleva en gris lo que hiciste el anterior esos mismos días; en las dos últimas semanas ya no aporta */
    const deAntes = new Map(), quedan = anio === +HOY.slice(0, 4) ? n0 + N - 1 - NHOY : 0;
    if (quedan > 14) for (let d = NHOY - n0 + 1; d < N; d++) {
      const k = `${anio - 1}${iso(n0 + d).slice(4)}`, l = iso(num(k)) === k && porDia.get(num(k)); if (!l) continue; deAntes.set(d, num(k));
      const t = suma(l.filter(a => !solo || a.f === solo), a => a.m / 60), g = G * (d + .5); if (t) s += `<path class="antes" d="M${P(R0, g)}L${P(R0 + largo(t), g)}"/>`;
    }
    const enGris = $('.engris', el); enGris.hidden = !deAntes.size; enGris.textContent = `En gris, lo que hiciste en ${anio - 1} los días que quedan.`;
    for (let d = 0; d < N; d++) {
      const l = (porDia.get(n0 + d) || []); delAnio.push(...l);
      const v = l.filter(a => !solo || a.f === solo); if (!v.length) continue;
      const tot = suma(v, a => a.m / 60), L = largo(tot), g = G * (d + .5); let r = R0;
      orden.forEach(f => { const m = suma(v.filter(a => a.f === f), a => a.m / 60); if (!m) return; const r2 = r + L * m / tot; s += `<path data-d="${d}" d="M${P(r, g)}L${P(r2, g)}" stroke="${cols[f]}"/>`; r = r2 });
    }
    MES.forEach((m, i) => { const g = (num(`${anio}-${String(i + 1).padStart(2, '0')}-01`) - n0) * G, k = g + 15 * Math.PI / 180, [x, y] = P(202, k).split(','); s += `<path class="mes" d="M${P(R0 - 4, g)}L${P(R0 - 10, g)}"/><text x="${x}" y="${+y + 4}" text-anchor="middle">${m}</text>` });
    if (n0 + N > NHOY && n0 <= NHOY) { const g = (NHOY - n0 + .5) * G; s += `<circle class="hoy" cx="${P(R0 - 4, g).split(',')[0]}" cy="${P(R0 - 4, g).split(',')[1]}" r="4"/>` }
    svg.innerHTML = s + '<path class="aguja" visibility="hidden"/><g class="centro"></g>';
    svg.setAttribute('aria-label', `Año ${anio}: ${plural(delAnio.length, 'actividad', 'actividades')}. Usa las flechas para recorrer los días.`);
    svg.classList.remove('entra'); if (anima) { void svg.offsetWidth; svg.classList.add('entra') }
    const fs = orden.filter(f => delAnio.some(a => a.f === f));
    pon($('.chips', el), fs.map(f => h`<button data-f="${f}" aria-pressed="${solo === f}"><i style="background:${cols[f]}"></i>${FAM[f]}</button>`));
    centro(null, delAnio);
    svg.onpointermove = svg.onpointerdown = e => { const b = svg.getBoundingClientRect(), x = e.clientX - b.left - b.width / 2, y = e.clientY - b.top - b.height / 2; if (Math.hypot(x, y) < b.width * .1) return ve(null); let g = Math.atan2(x, -y); if (g < 0) g += 2 * Math.PI; ve(Math.floor(g / G)) };
    svg.onpointerleave = e => { if (e.pointerType === 'mouse') ve(null) };
    svg.onclick = () => { const a = sel != null && porDia.get(deAntes.get(sel) ?? n0 + sel)?.find(q => !solo || q.f === solo); if (a) abrir(a.id) };
    svg.onkeydown = e => { const p = { ArrowRight: 1, ArrowLeft: -1, ArrowUp: 7, ArrowDown: -7 }[e.key]; if (p) { e.preventDefault(); ve(((sel ?? NHOY - n0) + p + N) % N) } else if (e.key === 'Enter') svg.onclick() };
    function ve(d) {
      sel = d; const a = $('.aguja', svg); if (d == null) { a.setAttribute('visibility', 'hidden'); return centro(null, delAnio) }
      const g = (d + .5) * G; a.setAttribute('d', `M${P(R0 - 4, g)}L${P(R1 + 4, g)}`); a.setAttribute('visibility', 'visible'); const n = deAntes.get(d) ?? n0 + d; centro(n, porDia.get(n) || []);
    }
  }
  function centro(n, l) {
    const v = l.filter(a => !solo || a.f === solo), t = suma(v, a => a.m), km = suma(v, a => a.km);
    const lin = n == null ? [t < 36000 ? hm(t) : `${nf(t / 3600)} h`, plural(v.length, 'actividad', 'actividades'), km ? `${nf(km)} km` : ''] : [v.length ? hm(t) : 'Descanso', fecha(iso(n)), v.length === 1 ? v[0].n.slice(0, 22) : v.length ? `${v.length} actividades` : ''];
    pon($('.centro', svg), h`<text class="gordo" x="${C}" y="${C + 4}" text-anchor="middle">${lin[0]}</text><text x="${C}" y="${C + 28}" text-anchor="middle">${lin[1]}</text><text x="${C}" y="${C + 46}" text-anchor="middle">${lin[2]}</text>`);
  }
  el.onclick = e => { if (e.target.closest('[data-anio]')) return alAnio(enImagenes); const a = e.target.closest('[data-a]'), f = e.target.closest('[data-f]'); if (a) { anio += +a.dataset.a; sel = null; pinta(true) } if (f) { solo = solo === f.dataset.f ? null : f.dataset.f; pinta() } };
  pinta(!!el.closest('.nueva'));
}
