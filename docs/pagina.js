const $ = s => document.querySelector(s), quieto = matchMedia('(prefers-reduced-motion: reduce)').matches, movil = matchMedia('(max-width: 860px)');

// --- las pantallas
const P = [['Hoy', 'hoy', 'Qué te conviene hacer hoy según tu carga, tu sueño y tu variabilidad. Debajo, la semana, los objetivos y el año.'],
['Cada entreno', 'ficha', 'La ruta coloreada por pulso, ritmo o altitud, las zonas, los parciales y las otras veces que has hecho ese mismo recorrido. Y tu nota, si quieres.'],
['Mapa', 'mapa', 'Todas tus rutas juntas, con vista de calor y una reproducción de cómo fuiste llenando el mapa.'],
['Tendencias', 'tendencias', 'Volumen, forma, intensidad y este año contra el anterior. Pulsas una barra y salen sus actividades.'],
['Cuerpo', 'cuerpo', 'Sueño por fases, HRV con tu rango normal, pulso en reposo, pasos y peso. Y cómo amaneces después de cada deporte.'],
['Récords', 'records', 'Tus mejores tiempos por distancia, tus carreras con dorsal, los hitos, el progreso de cada ejercicio de fuerza y los kilómetros de tus zapatillas.']];
const T = $('.pestanas'), foto = $('#pantalla'); let puesta = 0;
const cual = i => (movil.matches ? 'm-' : '') + P[i][1] + '.webp';
function pone(i, foco) {
  puesta = i; [...T.children].forEach((b, j) => { b.setAttribute('aria-selected', i === j); b.tabIndex = i === j ? 0 : -1 });
  foto.src = cual(i); foto.alt = `Pantalla ${P[i][0]} de Folgo, con datos inventados`; $('#explica').textContent = P[i][2];
  if (!quieto) foto.animate([{ opacity: .2 }, { opacity: 1 }], 280); if (foco) T.children[i].focus();
}
P.forEach(([n], i) => { const b = document.createElement('button'); b.type = 'button'; b.role = 'tab'; b.textContent = n; b.setAttribute('aria-controls', 'pantalla'); b.onclick = () => pone(i); T.append(b) });
T.onkeydown = e => { const d = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); pone((puesta + d + P.length) % P.length, true) } };
pone(0); movil.onchange = () => pone(puesta);

// --- el año: el mismo círculo del panel, con los datos de la demostración
const C = { raqueta: '#338ced', correr: '#e76624', caminar: '#00a888', bici: '#d28e05', fuerza: '#9887ef', suave: '#e24d8b' }, MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const hm = s => { const m = Math.round(s / 60); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}` };
try {
  const { acts } = await (await fetch('demo/api/datos.json')).json(), anio = +acts.at(-1).t.slice(0, 4), n0 = Date.UTC(anio, 0, 1), N = (Date.UTC(anio + 1, 0, 1) - n0) / 864e5;
  const dia = new Map(), A = acts.filter(a => +a.t.slice(0, 4) === anio); A.forEach(a => { const n = (Date.parse(a.t.slice(0, 10)) - n0) / 864e5; (dia.get(n) || dia.set(n, []).get(n)).push(a) });
  const xy = (r, n) => { const g = (n + .5) / N * 2 * Math.PI; return `${(400 + r * Math.sin(g)).toFixed(1)} ${(400 - r * Math.cos(g)).toFixed(1)}` };
  const rayos = [...dia].map(([n, l]) => { let r = 158; return `<g data-n="${n}">${l.map(a => { const b = r + 8 + 37 * Math.sqrt(a.m / 900); const p = `<path d="M${xy(r, n)}L${xy(b, n)}" stroke="${C[a.f] || '#858c93'}"/>`; r = b + 5; return p }).join('')}</g>` }).join('');
  const meses = MES.map((m, i) => { const g = (Date.UTC(anio, i, 15) - n0) / 864e5; const [x, y] = xy(376, g).split(' '); return `<text class="mes" x="${x}" y="${+y + 6}">${m}</text>` }).join('');
  $('#ano').innerHTML = `<svg viewBox="0 0 800 800" role="img" aria-label="Un año de deporte inventado: ${A.length} actividades. Cada raya es un día."><circle cx="400" cy="400" r="390" fill="transparent"/><g class="rayos">${rayos}</g>${meses}<text class="g" x="400" y="404"></text><text class="p" x="400" y="438"></text><text class="p" x="400" y="464"></text></svg>`;
  const svg = $('#ano svg'), t = svg.querySelectorAll('.g,.p'), R = svg.querySelector('.rayos');
  const dice = (...l) => l.forEach((x, i) => { t[i].textContent = x }), todo = () => { R.classList.remove('mira'); R.querySelectorAll('.sel').forEach(p => p.classList.remove('sel')); dice(`${Math.round(A.reduce((s, a) => s + a.m, 0) / 3600)} h`, `${A.length} actividades`, 'recorre el año') };
  const mira = e => {
    const q = svg.getBoundingClientRect(), x = e.clientX - q.x - q.width / 2, y = e.clientY - q.y - q.height / 2, d = Math.hypot(x, y) / q.width * 800; if (d < 110 || d > 400) return todo();
    const n = Math.floor(((Math.atan2(x, -y) / 2 / Math.PI) + 1) % 1 * N), l = dia.get(n) || [], f = new Date(n0 + n * 864e5); R.querySelectorAll('.sel').forEach(p => p.classList.remove('sel')); R.classList.add('mira'); R.querySelectorAll(`[data-n="${n}"] path`).forEach(p => p.classList.add('sel'));
    dice(l.length ? hm(l.reduce((s, a) => s + a.m, 0)) : 'Descanso', `${f.getUTCDate()} ${MES[f.getUTCMonth()]}`, l.length > 1 ? `${l.length} actividades` : l[0]?.n || '');
  };
  todo(); svg.onpointermove = mira; svg.onpointerdown = mira; svg.onpointerleave = todo;
  if (!quieto) R.querySelectorAll('g').forEach((g, i) => g.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, delay: 200 + i * 5, fill: 'backwards' }));
} catch { /* sin demostración se queda la imagen */ }

// --- copiar las órdenes
const copia = $('.ordenes button');
if (navigator.clipboard) { copia.hidden = false; copia.onclick = async () => { try { await navigator.clipboard.writeText($('.ordenes code').textContent); copia.textContent = 'Copiado' } catch { copia.textContent = 'No se pudo' } setTimeout(() => copia.textContent = 'Copiar', 2000) } }

// --- entradas: solo si el navegador puede; sin esto todo se ve igual
if (!quieto && 'IntersectionObserver' in window) {
  const o = new IntersectionObserver(l => l.forEach(e => { if (e.isIntersecting) { e.target.classList.add('ya'); o.unobserve(e.target) } }), { rootMargin: '0px 0px -8% 0px' });
  document.querySelectorAll('main section:not(.portada)').forEach(s => { let i = 0; s.querySelectorAll('h2, .cab p, dt, dd, .fallos img, .pestanas, figcaption, tbody tr, .disco, .pie, .tira img, li, details, .instalar p, pre, .instalar img').forEach(e => { if (e.getBoundingClientRect().top < innerHeight) return; e.classList.add('sube'); e.style.setProperty('--d', Math.min(i++, 7) * 70 + 'ms'); o.observe(e) }) });
}
