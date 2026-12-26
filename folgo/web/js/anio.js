import { h, plural, pon, $, num, iso, ds, MES, FAM, dep, color, suma, nf, hm, corta, HOY, quieto, avisar, lunes, baja } from './util.js';

/* El año en imágenes de 1080 × 1920. Lo que se ve es lo que se comparte: ni mapas, ni pulso, ni peso, ni sueño. */
const F = 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif', T = '#f1f2f3', A = '#a0a5ab', L = '#2a2e32', dia = $('#anio');
const MESES = MES.map((_, i) => new Date(2024, i, 1).toLocaleString('es-ES', { month: 'long' })), DIAS = ['los lunes', 'los martes', 'los miércoles', 'los jueves', 'los viernes', 'los sábados', 'los domingos'];
const mayus = s => s[0].toUpperCase() + s.slice(1), sale = p => 1 - (1 - p) ** 3;

function laminas(D, anio, rutas) {
  const de = y => D.acts.filter(a => a.t.slice(0, 4) === String(y)), l = de(anio), curso = String(anio) === HOY.slice(0, 4), n0 = num(anio + '-01-01'), N = num(anio + 1 + '-01-01') - n0;
  const por = (f, v = a => a.m) => { const o = {}; l.forEach(a => { const k = f(a); o[k] = (o[k] || 0) + v(a) }); return o }, col = Object.fromEntries(Object.keys(FAM).map(f => [f, color(f)])), horas = s => plural(Math.round(s / 3600), 'hora', 'horas'), hs = s => nf(s / 3600);
  const t = (g, s, x, y, tam, c = T, peso = 400, ancho = 920, lado = 'left') => { do g.font = `${peso} ${tam}px ${F}`; while (g.measureText(s).width > ancho && (tam -= 2) > 20); g.fillStyle = c; g.textAlign = lado; g.fillText(s, x, y) };
  const titulo = (g, a, b) => { t(g, a, 80, 330, 92, T, 720); if (b) t(g, b, 80, 400, 40, A) };
  /* un nombre largo se corta: encogerlo hasta que quepa lo dejaba ilegible */
  const cabe = (g, s, z) => { g.font = `500 36px ${F}`; const q = [...s]; let x = s; while (q.length > 1 && g.measureText(x + z).width > 580) { q.pop(); x = q.join('').trim() + '…' } return x + z };
  const barra = (g, x, y, w, al, c) => { g.fillStyle = c; g.beginPath(); g.roundRect(x, y, Math.max(w, 6), al, 10); g.fill() };
  const dias = por(a => a.t.slice(0, 10)), km = suma(l, a => a.km), sub = suma(l, a => a.d), tot = suma(l, a => a.m), hasta = curso ? ` hasta el ${corta(HOY)}` : '', R = [];

  R.push([`${horas(tot)} de deporte en ${plural(l.length, 'actividad', 'actividades')}`, (g, p) => {
    const G = 2 * Math.PI / N, orden = Object.values(dias).sort((a, b) => a - b), tope = orden[Math.floor(orden.length * .985)], k = sale(p); g.lineCap = 'butt'; g.lineWidth = 6;
    l.reduce((r, a) => { const d = num(a.t) - n0, tod = dias[a.t.slice(0, 10)], b = r.get(d) || 210, e = b + Math.sqrt(Math.min(1, tod / tope)) * 230 * a.m / (tod || 1), an = G * (d + .5); if (d / N <= k) { g.strokeStyle = col[a.f]; g.beginPath(); g.moveTo(540 + b * Math.sin(an), 760 - b * Math.cos(an)); g.lineTo(540 + e * Math.sin(an), 760 - e * Math.cos(an)); g.stroke() } return r.set(d, e) }, new Map());
    t(g, `${nf(tot / 3600 * k)} h`, 540, 775, 118, T, 720, 370, 'center'); t(g, 'de deporte', 540, 830, 38, A, 400, 360, 'center');
    t(g, `Tu ${anio}`, 80, 1400, 120, T, 720); if (hasta) t(g, hasta.trim(), 80, 1462, 40, A);
    [[l.length, l.length === 1 ? 'actividad' : 'actividades'], [Object.keys(dias).length, Object.keys(dias).length === 1 ? 'día activo' : 'días activos'], [km, 'kilómetros']].forEach(([v, n], i) => { t(g, nf(v), 80 + i * 320, 1600, 70, T, 680, 290); t(g, n, 80 + i * 320, 1650, 36, A, 400, 290) });
  }]);

  const fam = Object.entries(por(a => a.f)).sort((a, b) => b[1] - a[1]);
  R.push([`Lo que más hiciste: ${FAM[fam[0][0]]}`, (g, p) => {
    titulo(g, FAM[fam[0][0]], `lo que más hiciste, ${horas(fam[0][1])}`);
    fam.slice(0, 8).forEach(([f, v], i) => { const y = 520 + i * 142, n = l.filter(a => a.f === f).length; t(g, FAM[f], 80, y, 44, T, 600, 500); t(g, `${hs(v)} h · ${n} ${n === 1 ? 'vez' : 'veces'}`, 1000, y, 38, A, 400, 400, 'right'); barra(g, 80, y + 24, 920, 26, L); barra(g, 80, y + 24, 920 * v / fam[0][1] * sale(p), 26, col[f]) });
  }]);

  const mes = por(a => +a.t.slice(5, 7) - 1), mm = Object.entries(mes).sort((a, b) => b[1] - a[1])[0], sem = por(a => ds(num(a.t)), () => 1), ms = Object.entries(sem).sort((a, b) => b[1] - a[1])[0], ho = por(a => a.t.slice(11, 13) < 13 ? 'por la mañana' : a.t.slice(11, 13) < 20 ? 'por la tarde' : 'por la noche', () => 1), mh = Object.entries(ho).sort((a, b) => b[1] - a[1])[0];
  R.push([`Tu mejor mes: ${MESES[mm[0]]}`, (g, p) => {
    titulo(g, mayus(MESES[mm[0]]), `tu mejor mes, ${horas(mm[1])}`);
    for (let i = 0; i < 12; i++) { const v = (mes[i] || 0) / mm[1] * 640 * sale(Math.min(1, Math.max(0, p * 1.6 - i * .05))), x = 80 + i * 78; if (v > 1) { g.fillStyle = i === +mm[0] ? T : '#565d64'; g.beginPath(); g.roundRect(x, 1160 - v, 58, v, [10, 10, 0, 0]); g.fill() } t(g, MES[i][0].toUpperCase(), x + 29, 1212, 34, i === +mm[0] ? T : A, 500, 60, 'center') }
    g.fillStyle = L; g.fillRect(80, 1160, 916, 3);
    t(g, `Sobre todo ${DIAS[ms[0]]}`, 80, 1400, 60, T, 680); t(g, `${ms[1]} de tus ${l.length} actividades`, 80, 1456, 38, A);
    t(g, mayus(mh[0]), 80, 1580, 60, T, 680); t(g, `${nf(mh[1] / l.length * 100)} % de las veces`, 80, 1636, 38, A);
  }]);

  const rt = rutas.filter(r => r.a.t.slice(0, 4) === String(anio)).sort((a, b) => b.a.km - a.a.km), vistas = [];
  rt.forEach(r => { if (vistas.length < 30 && !vistas.some(v => v.f === r.f && Math.abs(v.a.km / r.a.km - 1) < .08 && Math.hypot(v.pts[0][0] - r.pts[0][0], v.pts[0][1] - r.pts[0][1]) < 1e-5)) vistas.push(r) });      // la vuelta de siempre, una sola vez
  const cab = vistas.sort((a, b) => a.a.t < b.a.t ? -1 : 1);
  if (cab.length > 5) R.push([`${rt.length} rutas, ${nf(suma(rt, r => r.a.km))} kilómetros`, (g, p) => {
    titulo(g, `${nf(suma(rt, r => r.a.km))} km`, rt.length > cab.length ? `en ${rt.length} rutas; aquí, ${cab.length} de las más largas` : `en ${rt.length} rutas`);
    const c = Math.min(5, Math.ceil(Math.sqrt(cab.length / 1.3))), lado = 920 / c; g.lineWidth = 8; g.lineJoin = g.lineCap = 'round';
    cab.forEach((r, i) => { if (i / cab.length > sale(p)) return; const xs = r.pts.map(q => q[0]), ys = r.pts.map(q => q[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), k = lado * .74 / Math.max(x1 - x0, y1 - y0, 1e-9), cx = 80 + lado * (i % c + .5), cy = 480 + lado * (Math.floor(i / c) + .5); g.strokeStyle = col[r.f]; g.beginPath(); r.pts.forEach((q, j) => g[j && !r.cortes?.has(j) ? 'lineTo' : 'moveTo'](cx + (q[0] - (x0 + x1) / 2) * k, cy + (q[1] - (y0 + y1) / 2) * k)); g.stroke() });
  }]);

  const mx = (q, f) => q.reduce((b, a) => f(a) > (b ? f(b) : 0) ? a : b, null), F_ = f => l.filter(a => a.f === f), se = Object.entries(por(a => iso(lunes(num(a.t))))).sort((a, b) => b[1] - a[1])[0];
  const mar = [['Carrera más larga', mx(F_('correr'), a => a.km), a => nf(a.km, 1) + ' km'], ['Bici más larga', mx(F_('bici'), a => a.km), a => nf(a.km, 1) + ' km'], ['Más desnivel', mx(l, a => a.d), a => nf(a.d) + ' m'], ['Partido más largo', mx(F_('raqueta'), a => a.m), a => hm(a.m)], ['Caminata más larga', mx(F_('caminar'), a => a.km), a => nf(a.km, 1) + ' km']].filter(q => q[1]).slice(0, 4);
  R.push(['Tus marcas del año', (g, p) => {
    titulo(g, 'Tus marcas', `de ${anio}`);
    [...mar.map(([n, a, f]) => [n, f(a), a.n || dep(a.s), `, ${corta(a.t)}`]), ['Semana más movida', hm(se[1]), `la del ${corta(se[0])}`, '']].forEach(([n, v, d, z], i) => { if (p < i * .15) return; const y = 560 + i * 220; g.fillStyle = L; g.fillRect(80, y - 96, 920, 3); t(g, n, 80, y - 22, 38, A, 400, 500); t(g, cabe(g, d, z), 80, y + 40, 36, T, 500, 580); t(g, v, 1000, y + 28, 78, T, 700, 340, 'right') });
  }]);

  /* contra el año anterior: los mismos días si este aún no ha terminado. Si de aquel casi no hay nada grabado, no se compara */
  const an = de(anio - 1).filter(a => !curso || a.t.slice(5, 10) <= HOY.slice(5)), filas = [['Horas', a => a.m / 3600], ['Actividades', () => 1], ['Kilómetros', a => a.km], ['Metros subidos', a => a.d]].map(([n, f]) => [n, suma(l, f), suma(an, f)]).filter(q => q[2]);
  if (an.length > 20 && filas[0][1] < 5 * filas[0][2]) R.push([`${anio} frente a ${anio - 1}: ` + filas.map(([n, a, b]) => `${n} ${nf(a)} y ${nf(b)}`).join(', '), (g, p) => {
    const c = filas[0][1] / filas[0][2] - 1; titulo(g, Math.abs(c) < .01 ? 'Igual que antes' : c >= 1 ? `${nf(c + 1, 1)} veces` : `${nf(Math.abs(c) * 100)} % ${c > 0 ? 'más' : 'menos'}`, `${c >= 1 ? 'las horas de' : 'horas que en'} ${anio - 1}${curso ? ', a estas alturas' : ''}`);
    filas.forEach(([n, a, b], i) => { const y = 560 + i * 285, m = Math.max(a, b); t(g, n, 80, y, 44, T, 600); [[anio, a, T], [anio - 1, b, '#565d64']].forEach(([k, v, co], j) => { const yy = y + 34 + j * 76; barra(g, 80, yy, 640 * v / m * sale(p), 52, co); t(g, nf(v), 1000, yy + 42, 46, j ? A : T, j ? 400 : 680, 250, 'right') }) });
    [[anio, T], [anio - 1, '#565d64']].forEach(([k, co], i) => { barra(g, 80 + i * 200, 1690, 30, 30, co); t(g, String(k), 126 + i * 200, 1718, 36, A) });
  }]);
  return R;
}

export async function verAnio(D, anio, pide) {
  if (!D.acts.some(a => a.t.slice(0, 4) === String(anio))) return avisar(`No hay actividades en ${anio}.`);
  const R = laminas(D, anio, await pide().catch(() => [])); let i = 0, cron, listo = true;
  pon(dia, h`<div class="fcab"><div class="pasos" aria-hidden="true">${R.map(() => h`<i></i>`)}</div><button class="plano" data-x>Cerrar</button></div><canvas width="1080" height="1920" role="img"></canvas><div class="pie"><button class="boton" data-p="-1">Anterior</button><button class="boton lleno" data-comparte>Compartir</button><button class="boton" data-p="1">Siguiente</button></div>`);
  const c = $('canvas', dia), g = c.getContext('2d');
  const dibuja = p => { g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = '#101214'; g.fillRect(0, 0, 1080, 1920); R[i][1](g, p); g.textAlign = 'left'; g.fillStyle = T; g.font = `720 48px ${F}`; g.fillText('folgo', 80, 1830); g.textAlign = 'right'; g.fillStyle = A; g.font = `400 36px ${F}`; g.fillText(String(anio), 1000, 1830) };
  const ve = n => {
    if (n < 0) return; if (n >= R.length) return dia.close(); i = n; cancelAnimationFrame(cron); c.setAttribute('aria-label', R[i][0]);
    dia.querySelectorAll('.pasos i').forEach((e, k) => e.classList.toggle('ya', k <= i)); $('[data-p="-1"]', dia).disabled = !i; $('[data-p="1"]', dia).textContent = i === R.length - 1 ? 'Terminar' : 'Siguiente';
    if (quieto()) return dibuja(1); const t0 = performance.now(), paso = t => { const p = Math.min(1, Math.max(0, (t - t0) / 900)); dibuja(p); if (p < 1 && dia.open) cron = requestAnimationFrame(paso) }; paso(t0);
  };
  dia.onclick = e => {
    const p = e.target.closest('[data-p]'); if (p) return ve(i + +p.dataset.p); if (e.target.closest('[data-x]')) return dia.close();
    if (e.target === c) return ve(i + (e.offsetX < c.clientWidth / 3 ? -1 : 1));
    if (e.target.closest('[data-comparte]')) { cancelAnimationFrame(cron); dibuja(1); comparteLienzo(c, `folgo-${anio}-${i + 1}.png`) }
  };
  dia.onkeydown = e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); ve(i + d) } };
  // como la ficha: el gesto de volver lo cierra, no te saca de la página
  history.pushState({ anio: 1 }, ''); dia.onclose = () => { if (history.state?.anio) history.back() };
  dia.showModal(); ve(0);
}

addEventListener('popstate', () => { if (!history.state?.anio) $('#anio').close() });
export const comparteLienzo = (c, nombre) => c.toBlob(async b => {
  const f = new File([b], nombre, { type: 'image/png' }); if (navigator.canShare?.({ files: [f] })) return navigator.share({ files: [f] }).catch(() => { });
  baja(b, nombre);
});
