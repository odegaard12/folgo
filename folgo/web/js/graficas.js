import { h, pon, globo, nf, MES, num, iso, lunes, corta, fecha } from './util.js';

const vivas = new Map();
const vigia = new ResizeObserver(es => es.forEach(e => { const v = vivas.get(e.target); if (!e.target.isConnected) { vigia.unobserve(e.target); vivas.delete(e.target) } else if (v && e.contentRect.width && Math.abs(v.w - e.contentRect.width) > 2) v.pinta() }));
export const olvidar = () => { vivas.forEach((_, el) => vigia.unobserve(el)); vivas.clear() };

const bonito = (max, n = 3) => { const b = max / n || 1, p = 10 ** Math.floor(Math.log10(b)), u = [1, 2, 2.5, 5, 10].find(k => k * p >= b) * p; return u };

/* Gráfica de tiempo. series: [{n, color, y, tipo: barra|linea|area|punto}]; x: etiquetas (días ISO o texto).
   Las barras se apilan. Con ratón, dedo o flechas se recorre punto a punto. */
export function graf(el, o) {
  const pinta = () => {
    const W = Math.max(260, el.clientWidth), H = o.alto || 220, L = 44, B = 22, T = 10, R = 6, n = o.x.length;
    v.w = el.clientWidth;
    const bars = o.series.filter(s => s.tipo === 'barra'), rest = o.series.filter(s => s.tipo !== 'barra');
    const tot = o.x.map((_, i) => bars.reduce((a, s) => a + (s.y[i] || 0), 0)), vs = rest.flatMap(s => s.y.filter(y => y != null));
    if (o.banda) vs.push(...o.banda.lo.filter(y => y != null), ...o.banda.hi.filter(y => y != null));
    let max = Math.max(...tot, ...vs, o.meta || 0), min = o.libre && vs.length ? Math.min(...vs) : Math.min(0, ...vs);
    if (!isFinite(max) || max === min) max = min + 1;
    const u = bonito(max - min), lo = o.libre ? Math.floor(min / u) * u : min < 0 ? Math.floor(min / u) * u : 0, hi = Math.ceil(max / u) * u;
    const paso = (W - L - R) / n, X = i => L + paso * (i + .5), Y = y => T + (hi - y) / (hi - lo) * (H - T - B);
    let s = '';
    for (let y = lo; y <= hi + u / 9; y += u) s += `<line class="${Math.abs(y) < u / 9 ? 'eje' : 'reja'}" x1="${L}" x2="${W - R}" y1="${Y(y)}" y2="${Y(y)}"/><text x="${L - 8}" y="${Y(y) + 4}" text-anchor="end">${(o.eje || (q => nf(q, u < 1 ? 1 : 0)))(y)}</text>`;
    const cada = Math.max(1, Math.ceil(n / ((W - L) / 62))), esDia = !o.marcas && /^\d{4}-/.test(o.x[0]);
    // meses: siempre a saltos iguales (todos, uno sí y uno no, por trimestres...), nunca los que casualmente quepan
    const cambio = esDia ? o.x.map((_, i) => i).filter(i => i ? o.x[i].slice(0, 7) !== o.x[i - 1].slice(0, 7) : +o.x[0].slice(8) <= 8) : [], junto = Math.min(...cambio.slice(1).map((i, k) => X(i) - X(cambio[k]))), salto = [1, 2, 3, 6].find(k => junto * k >= 38) || 12;
    cambio.forEach(i => { const k = o.x[i].slice(5, 7) - 1, enero = !k && !o.sinAnio; if (k % salto || X(i) + 24 > W) return; s += `<text x="${X(i)}" y="${H - 5}" class="${enero ? 'fuerte' : ''}">${enero ? o.x[i].slice(0, 4) : MES[k]}</text>` });
    let ult = -99; o.marcas?.forEach(([i, t]) => { const x = X(i), fin = x > W - 20; if (x - ult < 40) return; ult = x; s += `<text x="${fin ? W : x}" y="${H - 5}" text-anchor="${fin ? 'end' : 'middle'}">${t}</text>` });      // tras un hueco del GPS caen varias en el mismo sitio
    o.x.forEach((x, i) => {
      if (!esDia && !o.marcas && i % cada === 0) s += `<text x="${X(i)}" y="${H - 5}" text-anchor="middle">${x}</text>`;
    });
    // un trozo por cada tirada con datos: la franja no cruza los huecos
    if (o.banda) { const T = []; o.banda.lo.forEach((q, i) => { if (q == null) return; if (i && o.banda.lo[i - 1] != null) T.at(-1).push(i); else T.push([i]) }); s += T.map(p => `<path class="banda" d="M${p.map(i => X(i).toFixed(1) + ',' + Y(o.banda.hi[i]).toFixed(1)).join('L')}L${p.reverse().map(i => X(i).toFixed(1) + ',' + Y(o.banda.lo[i]).toFixed(1)).join('L')}Z"/>`).join('') }
    const an = Math.max(1, Math.min(26, paso - (paso > 5 ? 2 : .6)));
    if (bars.length) o.x.forEach((_, i) => {
      let b = 0; const con = bars.filter(q => q.y[i] > 0);
      con.forEach((q, k) => { const y1 = Y(b), y2 = Y(b += q.y[i]), ult = k === con.length - 1, r = ult ? Math.min(4, an / 2, y1 - y2) : 0, hu = !ult && y1 - y2 > 4 ? 1.5 : 0, x = X(i) - an / 2;
        s += `<path fill="${q.color}" d="M${x},${y1}V${y2 + r + hu}${r ? `q0,${-r} ${r},${-r}h${an - 2 * r}q${r},0 ${r},${r}` : `h${an}`}V${y1}Z"/>` });
    });
    rest.forEach(q => {
      if (q.tipo === 'punto') { q.y.forEach((y, i) => { if (y != null) s += `<circle cx="${X(i)}" cy="${Y(y)}" r="${q.r || (q.y.length < 45 ? 3 : 2)}" fill="${q.color}" opacity="${q.op || (q.y.length < 45 ? .7 : .45)}"/>` }); return }
      let d = '', abre = true, prev = -1; const hueco = o.hueco || 1;
      q.y.forEach((y, i) => { if (y == null) return; if (i - prev > hueco) abre = true; d += `${abre ? 'M' : 'L'}${X(i).toFixed(1)},${Y(y).toFixed(1)}${abre ? 'h0' : ''}`;   // el h0 deja un punto si el día está suelto
        abre = false; prev = i });
      if (q.tipo === 'area') s += `<path d="${d}L${X(prev)},${Y(Math.max(lo, 0))}L${X(q.y.findIndex(y => y != null))},${Y(Math.max(lo, 0))}Z" fill="${q.color}" opacity=".14"/>`;
      s += `<path d="${d}" fill="none" stroke="${q.color}" stroke-width="${q.ancho || 2}" stroke-linejoin="round" stroke-linecap="round" ${q.raya ? 'stroke-dasharray="2 6"' : ''} ${q.op ? `opacity="${q.op}"` : ''}/>`;
    });
    if (o.meta) s += `<line class="meta" x1="${L}" x2="${W - R}" y1="${Y(o.meta)}" y2="${Y(o.meta)}"/>`;
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" tabindex="0" role="img" aria-label="${o.titulo || 'Gráfica'}. Usa las flechas para recorrerla.">${s}<g class="cruz" visibility="hidden"><line y1="${T}" y2="${H - B}"/>${rest.map(q => `<circle r="4.5" fill="${q.color}"/>`).join('')}</g></svg>`;
    const svg = el.firstChild, g = svg.lastChild; let act = -1;
    const marca = (i, ev) => {
      if (i == null || i < 0 || i >= n) { g.setAttribute('visibility', 'hidden'); globo(); act = -1; o.alPasar?.(null); return }
      act = i; g.setAttribute('visibility', 'visible'); const l = g.firstChild; l.setAttribute('x1', X(i)); l.setAttribute('x2', X(i));
      rest.forEach((q, k) => { const c = g.children[k + 1], y = q.y[i]; c.setAttribute('visibility', y == null || q.mudo ? 'hidden' : 'inherit'); if (y != null) { c.setAttribute('cx', X(i)); c.setAttribute('cy', Y(y)) } });
      const caja = svg.getBoundingClientRect(), pos = ev || { clientX: caja.left + X(i), clientY: caja.top + H / 3 };
      const ff = o.fmt || (y => nf(y, 1)), filas = o.series.filter(q => q.y[i] != null && !q.mudo && (q.tipo !== 'barra' || q.y[i] > 0));
      globo(pos, h`<b>${o.rotulo ? o.rotulo(i) : esDia ? fecha(o.x[i]) : o.x[i]}</b>${filas.map(q => h`<span><i style="background:${q.color}"></i>${q.n}<em>${(q.fmt || ff)(q.y[i])}</em></span>`)}${bars.length > 1 && filas.length > 1 ? h`<span class="tot">Total<em>${ff(tot[i])}</em></span>` : ''}${filas.length ? '' : h`<span>Sin datos</span>`}`);
      o.alPasar?.(i);
    };
    const donde = e => Math.floor((e.clientX - svg.getBoundingClientRect().left - L) / paso);
    svg.onpointermove = svg.onpointerdown = e => marca(Math.max(0, Math.min(n - 1, donde(e))), e);
    svg.onpointerleave = svg.onblur = () => marca(null);
    svg.onkeydown = e => { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); marca(Math.max(0, Math.min(n - 1, act < 0 ? n - 1 : act + (e.key === 'ArrowRight' ? 1 : -1)))) } else if (e.key === 'Enter' && act >= 0) o.alPulsar?.(act) };
    if (o.alPulsar) { svg.style.cursor = 'pointer'; svg.onclick = e => { const i = donde(e); if (i >= 0 && i < n) { globo(); o.alPulsar(i) } } }
    v.marca = marca;
  };
  const v = { pinta, w: 0 }; vivas.set(el, v); pinta(); vigia.observe(el); return v;
}

/* Los mismos números en una tabla, para quien no pueda usar la gráfica. Se escribe al abrirla: cientos de filas ocultas hacían lenta la página. */
export const tabla = o => {
  const ss = o.series.filter(s => !s.mudo), f = (s, y) => y == null || (s.tipo === 'barra' && !y) ? '' : (s.fmt || o.fmt || (q => nf(q, 1)))(y), junto = ss.length > 1 && ss.every(s => s.tipo === 'barra');
  const filas = o.x.map((x, i) => [x, i]).filter(([, i]) => o.sinAnio ? ss.at(-1).y[i] != null : ss.some(s => s.y[i] != null)).reverse().slice(0, 120);
  return h`<div class="desliza"><table><thead><tr><th>Fecha</th>${junto ? h`<th class="n">Total</th>` : ''}${ss.map(s => h`<th class="n">${s.n}</th>`)}</tr></thead><tbody>${filas.map(([x, i]) => h`<tr><td>${o.dia ? o.dia(x) : o.sinAnio ? corta(x) : /^\d{4}-/.test(x) ? fecha(x) : x}</td>${junto ? h`<td class="n"><b>${f(ss[0], ss.reduce((a, s) => a + (s.y[i] || 0), 0))}</b></td>` : ''}${ss.map(s => h`<td class="n">${f(s, s.y[i])}</td>`)}</tr>`)}</tbody></table></div>`;
};

export const leyenda = ss => h`<ul class="leyenda">${ss.map(s => h`<li><i class="${s.tipo}${s.raya ? ' raya' : ''}" style="background:${s.color};color:${s.color}"></i>${s.n}</li>`)}</ul>`;
/* Un día por barra, si caben. Si quedarían como un código de barras, la media de cada semana o de cada mes. */
export function porTramos(o, ancho) {
  if (ancho / o.x.length >= 4) return o;
  const mes = ancho / (o.x.length / 7) < 4, T = new Map();
  o.x.forEach((d, i) => { const k = mes ? d.slice(0, 7) + '-01' : iso(lunes(num(d))); if (!T.has(k)) T.set(k, []); if (o.series.some(s => s.y[i] > 0)) T.get(k).push(i) });
  const x = [...T.keys()], media = (y, l) => l.length ? l.reduce((a, i) => a + (y[i] || 0), 0) / l.length : 0;
  return { ...o, x, rotulo: i => mes ? `Media de ${MES[x[i].slice(5, 7) - 1]} ${x[i].slice(0, 4)}` : `Media de la semana del ${corta(x[i])}`, nota: `Cada barra es la media de ${mes ? 'un mes' : 'una semana'}.`, series: o.series.map(s => ({ ...s, y: x.map(k => media(s.y, T.get(k))) })) };
}
export function bloque(el, o) { if (o.tramos) o = porTramos(o, el.clientWidth || 600); pon(el, h`${o.series.filter(s => !s.mudo).length > 1 ? leyenda(o.series.filter(s => !s.mudo)) : ''}<div class="graf"></div>${o.nota ? h`<p class="nota">${o.nota}</p>` : ''}<details class="tabla"><summary>Ver en tabla</summary><div></div></details>`); el.lastElementChild.addEventListener('toggle', e => pon(e.target.lastElementChild, tabla(o)), { once: true }); return graf(el.querySelector('.graf'), o) }

export const chispa = (ys, c, w = 120, a = 28) => {
  const lo = Math.min(...ys), hi = Math.max(...ys), X = i => 3 + i / Math.max(1, ys.length - 1) * (w - 6), Y = y => a - 4 - (y - lo) / (hi - lo || 1) * (a - 8);
  return h`<svg class="chispa" width="${w}" height="${a}" aria-hidden="true"><polyline points="${ys.map((y, i) => X(i).toFixed(1) + ',' + Y(y).toFixed(1)).join(' ')}" fill="none" stroke="${c}" stroke-width="2" stroke-linejoin="round"/><circle cx="${X(ys.length - 1)}" cy="${Y(ys.at(-1))}" r="3" fill="${c}"/></svg>`;
};
export const suaviza = (ys, k) => ys.map((_, i) => { const v = ys.slice(Math.max(0, i - k + 1), i + 1).filter(y => y != null); return v.length >= Math.min(k, 4) / 2 ? v.reduce((a, b) => a + b, 0) / v.length : null });
export { num };
