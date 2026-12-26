const $ = s => document.querySelector(s);
// dibujo de fondo: valores al azar, sin ningún dato real (esta página la ve cualquiera)
const cs = ['#e76624', '#338ced', '#00a888', '#d28e05', '#9887ef']; let s = '', r = 7;
const az = () => (r = r * 16807 % 2147483647) / 2147483647;
for (let i = 0; i < 180; i++) { const g = i * Math.PI / 90, a = 92, b = a + 14 + az() * 95 * (az() < .3 ? .3 : 1), p = x => `${210 + x * Math.sin(g)},${210 - x * Math.cos(g)}`; s += `<path d="M${p(a)}L${p(b)}" stroke="${cs[Math.floor(az() * cs.length)]}"/>` }
$('#aro').innerHTML = s;
const o = await (await fetch('/acceso/opciones')).json();
$('#github').hidden = !o.github; $('#f').hidden = !o.clave; $('#p').hidden = !o.estrenar; $('#doble').hidden = !o.codigo; $('#codigo').required = o.codigo;
const e = new URLSearchParams(location.search).get('error');
if (e) $('#error').textContent = e === 'github' ? 'Esa cuenta de GitHub no tiene permiso o la entrada ha caducado.' : 'Demasiados intentos. Espera 15 minutos.';
if (matchMedia('(pointer:fine)').matches) $(o.estrenar ? '#inicial' : '#clave').focus();   // en el móvil taparía media pantalla con el teclado
const tapa = (b, ver) => { b.previousElementSibling.type = ver ? 'text' : 'password'; b.textContent = ver ? 'Ocultar' : 'Ver'; b.setAttribute('aria-pressed', ver) };
document.querySelectorAll('.ver button').forEach(b => b.onclick = () => { tapa(b, b.previousElementSibling.type === 'password'); b.previousElementSibling.focus() });
// lo pegado llega a veces con un espacio de más: se quita a la vista, no solo al enviar
addEventListener('input', e => { if (e.inputType === 'insertFromPaste' && e.target.matches('input') && e.target.value !== e.target.value.trim()) e.target.value = e.target.value.trim() });
const envia = (form, ruta, datos, alFallar) => form.onsubmit = async ev => {
  ev.preventDefault(); const b = form.querySelector('[type=submit]'), er = form.querySelector('.error'); tapa(form.querySelector('.ver button'), false); b.disabled = true; er.textContent = '';
  try {
    const r = await fetch(ruta, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(datos()) });
    if (r.ok) return location.replace('/');
    er.textContent = (await r.json()).error;
  } catch { er.textContent = 'No hay conexión con el servidor.' }
  b.disabled = false; alFallar();
};
envia($('#f'), '/acceso', () => ({ clave: $('#clave').value, codigo: $('#codigo').value }), () => { $('#codigo').value = ''; $('#clave').select() });
envia($('#p'), '/acceso/primera', () => ({ codigo: $('#inicial').value, clave: $('#nueva').value }), () => $('#inicial').select());
