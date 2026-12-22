const $ = s => document.querySelector(s);
// dibujo de fondo: valores al azar, sin ningún dato real (esta página la ve cualquiera)
const cs = ['#e76624', '#338ced', '#00a888', '#d28e05', '#9887ef']; let s = '', r = 7;
const az = () => (r = r * 16807 % 2147483647) / 2147483647;
for (let i = 0; i < 180; i++) { const g = i * Math.PI / 90, a = 92, b = a + 14 + az() * 95 * (az() < .3 ? .3 : 1), p = x => `${210 + x * Math.sin(g)},${210 - x * Math.cos(g)}`; s += `<path d="M${p(a)}L${p(b)}" stroke="${cs[Math.floor(az() * cs.length)]}"/>` }
$('#aro').innerHTML = s;
const o = await (await fetch('/acceso/opciones')).json();
$('#github').hidden = !o.github; $('#falta').hidden = o.clave; $('#f').hidden = !o.clave; $('#doble').hidden = !o.codigo; $('#codigo').required = o.codigo;
const e = new URLSearchParams(location.search).get('error');
if (e) $('#error').textContent = e === 'github' ? 'Esa cuenta de GitHub no tiene permiso o la entrada ha caducado.' : 'Demasiados intentos. Espera 15 minutos.';
if (o.clave && matchMedia('(pointer:fine)').matches) $('#clave').focus();   // en el móvil taparía media pantalla con el teclado
$('#ver').onclick = () => { const c = $('#clave'), v = c.type === 'password'; c.type = v ? 'text' : 'password'; $('#ver').textContent = v ? 'Ocultar' : 'Ver'; $('#ver').setAttribute('aria-pressed', v); c.focus() };
$('#f').onsubmit = async ev => {
  ev.preventDefault(); const b = $('[type=submit]'); $('#clave').type = 'password'; $('#ver').textContent = 'Ver'; b.disabled = true; $('#error').textContent = '';
  try {
    const r = await fetch('/acceso', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ clave: $('#clave').value, codigo: $('#codigo').value }) });
    if (r.ok) return location.replace('/');
    $('#error').textContent = (await r.json()).error;
  } catch { $('#error').textContent = 'No hay conexión con el servidor.' }
  b.disabled = false; $('#codigo').value = ''; $('#clave').select();
};
