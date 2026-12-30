export const $ = (s, en = document) => en.querySelector(s), $$ = (s, en = document) => [...en.querySelectorAll(s)];

// Plantilla que escapa sola: los nombres de las actividades vienen de fuera.
class Html { constructor(t) { this.t = t } toString() { return this.t } }
const esc = v => v == null || v === false ? '' : v instanceof Html ? v.t : Array.isArray(v) ? v.map(esc).join('')
  : String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const val = (v, antes) => typeof v === 'boolean' && /aria-\w+="$/.test(antes) ? String(v) : esc(v);     // aria-pressed="" no significa «no»
export const h = (s, ...v) => new Html(s.reduce((a, t, i) => a + val(v[i - 1], s[i - 1]) + t));
/* al repintar se devuelve el foco al mismo botón: con teclado, si no, habría que volver a empezar */
export const foco = el => { const f = document.activeElement; return f !== el && el.contains(f) ? Object.entries(f.dataset).map(([k, v]) => `[data-${k}="${CSS.escape(v)}"]`).join('') : '' };
export const pon = (el, x) => {
  el = typeof el === 'string' ? $(el) : el; const q = foco(el);
  el.innerHTML = esc(x); if (q) $(q, el)?.focus({ preventScroll: true });
};

export async function api(ruta, cuerpo) {
  const r = await fetch(ruta, cuerpo ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(cuerpo) } : {}).catch(() => { throw new Error('No hay conexión con el servidor.') });
  if (r.status === 401 && !ruta.startsWith('/acceso')) { location.href = '/acceso'; throw new Error('Sesión cerrada') }
  const d = await r.json().catch(() => ({ error: 'El servidor no responde bien' }));
  if (!r.ok) throw new Error(d.error || 'Error');
  return d;
}

// --- fechas: siempre la hora local en que se hizo, sin conversiones
export const DIA = 864e5, MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'],
  SEM = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom'];
export const num = s => Date.UTC(+s.slice(0, 4), s.slice(5, 7) - 1, +s.slice(8, 10)) / DIA;
export const iso = n => new Date(n * DIA).toISOString().slice(0, 10);
/* se vuelve a mirar con cada carga de datos: el panel puede quedarse abierto de un día para otro */
export const queDia = () => { const d = new Date(globalThis.FOLGO_HOY ?? Date.now()); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` };   // la demostración publicada tiene la fecha fija
export let HOY, NHOY; export const ponHoy = () => { HOY = queDia(); NHOY = num(HOY) }; ponHoy();
export const ds = n => (n + 3) % 7;                       // día de la semana, lunes = 0
export const lunes = n => n - ds(n);
export const fecha = s => `${SEM[ds(num(s))]} ${+s.slice(8, 10)} ${MES[s.slice(5, 7) - 1]}${s.slice(0, 4) === HOY.slice(0, 4) ? '' : ' ' + s.slice(0, 4)}`;
export const corta = s => `${+s.slice(8, 10)} ${MES[s.slice(5, 7) - 1]}`;
export const relativo = s => { const d = NHOY - num(s); return d === 0 ? 'hoy' : d === 1 ? 'ayer' : d > 0 && d < 7 ? `hace ${d} días` : d > 0 && d < 60 ? `${SEM[ds(num(s))]} ${corta(s)}` : fecha(s) }     // en enero, diciembre no necesita el año;

// --- números
const FN = [];      // uno por número de decimales: crear el formateador en cada cifra costaba más que dibujar las gráficas
export const nf = (x, d = 0) => (FN[d] ||= new Intl.NumberFormat('es-ES', { maximumFractionDigits: d, useGrouping: 'always' })).format(x ?? 0);
export const hm = s => { const m = Math.round(s / 60); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}` };
export const reloj = s => { s = Math.round(s); const H = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0'); return H ? `${H}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}` };
export const suma = (l, f) => l.reduce((a, x) => a + f(x), 0), media = l => l.length ? suma(l, x => x) / l.length : 0;
export const ritmo = a => !a.km || !a.m || !['correr', 'caminar', 'bici', 'agua'].includes(a.f) ? '' : a.f === 'bici' ? nf(a.km / a.m * 3600, 1) + ' km/h' : reloj(a.m / a.km) + ' /km';

// --- deportes
export const FAM = { raqueta: 'Raqueta', correr: 'Correr', caminar: 'Caminar', bici: 'Bici', suave: 'Pilates y yoga', agua: 'Agua', fuerza: 'Gimnasio', otros: 'Otros' };
export const DEP = { Run: 'Carrera', TrailRun: 'Trail', VirtualRun: 'Cinta', Walk: 'Caminata', Hike: 'Senderismo', Ride: 'Bici', GravelRide: 'Gravel',
  MountainBikeRide: 'Bici de montaña', EBikeRide: 'Bici eléctrica', VirtualRide: 'Bici estática', Padel: 'Pádel', Tennis: 'Tenis', Squash: 'Squash',
  Badminton: 'Bádminton', Pickleball: 'Pickleball', WeightTraining: 'Fuerza', Crossfit: 'Crossfit', HighIntensityIntervalTraining: 'HIIT', Core: 'Core',
  Clase: 'Clase dirigida', Swim: 'Natación', Canoeing: 'Piragua', Kayaking: 'Kayak', Rowing: 'Remo', StandUpPaddling: 'Paddle surf', Surfing: 'Surf',
  Pilates: 'Pilates', Yoga: 'Yoga', Soccer: 'Fútbol', RockClimbing: 'Escalada', Workout: 'Entreno' };
export const dep = s => DEP[s] || s;
export const color = f => getComputedStyle(document.documentElement).getPropertyValue('--' + f).trim();

export const quieto = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
/* la ficha se abre por encima de todo: para verse, esto tiene que subir después que ella */
const sube = e => { if (e.matches(':popover-open')) e.hidePopover(); e.showPopover() }, porEncima = e => { try { sube(e) } catch { /* navegador sin popover: queda debajo, como antes */ } };
let tA; export const avisar = t => {
  const a = $('#aviso'), f = $('#ficha[open]'); porEncima(a); a.textContent = t;
  if (f) { let o = $('.oir', f); if (!o) { o = document.createElement('p'); o.className = 'oir'; o.setAttribute('role', 'alert'); f.append(o) } o.textContent = t }     // fuera de la ficha abierta, un lector de pantalla no oye nada
  a.classList.add('ve'); clearTimeout(tA); tA = setTimeout(() => a.classList.remove('ve'), 4500);
};
export const globo = (e, x) => {
  const g = $('#globo'); if (!x) { g.classList.remove('ve'); return }
  if (!g.classList.contains('ve')) porEncima(g);
  pon(g, x); g.classList.add('ve');
  const w = g.offsetWidth, a = g.offsetHeight, iz = e.clientX + 16 + w > innerWidth ? e.clientX - w - 16 : e.clientX + 16;
  g.style.transform = `translate(${Math.max(8, iz)}px,${Math.max(8, Math.min(innerHeight - a - 8, e.clientY - a - 14))}px)`;
};
export const baja = (b, nombre) => { const l = document.createElement('a'); l.href = URL.createObjectURL(b); l.download = nombre; l.click(); setTimeout(() => URL.revokeObjectURL(l.href), 1000) };
export const guardado = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d } catch { return d } };
export const recordar = (k, v) => localStorage.setItem(k, JSON.stringify(v));
export const plural = (n, a, b) => `${nf(n)} ${n === 1 ? a : b}`;
