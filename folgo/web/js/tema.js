document.documentElement.dataset.tema = localStorage.getItem('tema') || (matchMedia('(prefers-color-scheme: light)').matches ? 'claro' : 'oscuro');
// si la conexión falla a medias no se queda «cargando» para siempre
addEventListener('error', e => {
  const c = e.target.tagName === 'SCRIPT' && document.querySelector('.cargando'); if (!c) return;
  c.textContent = 'La conexión ha fallado a medias. '; const b = document.createElement('button'); b.className = 'boton'; b.textContent = 'Volver a cargar'; b.onclick = () => location.reload(); c.append(b);
}, true);
