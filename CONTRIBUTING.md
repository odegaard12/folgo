# Colaborar

Gracias por querer echar una mano. Issues and pull requests in English are welcome.

- **Un fallo:** abre una [incidencia](https://github.com/odegaard12/folgo/issues/new/choose) con lo que hiciste, lo que esperabas y lo que pasó.
- **Una idea grande:** cuéntala antes de programarla, para no trabajar en balde.
- **Nunca subas datos tuyos:** ni rutas, ni pulso, ni el zip de tu reloj, ni capturas con mapas de tu zona. Si un fichero falla, describe su estructura.

## Probar los cambios

```sh
pip install -r requisitos.txt httpx pytest ruff
python -m folgo demo          # http://localhost:8080 con datos inventados
python -m pytest pruebas
ruff check --select E9,F,B --ignore B905 folgo pruebas
```

## Cómo está organizado

| Carpeta | Qué hay |
|---|---|
| `folgo/` | El servidor: `app.py` (rutas web), `acceso.py` (entrada), `unir.py` (repetidos), `datos.py` (lo que ve el panel) |
| `folgo/fuentes/` | Una por servicio, y los lectores de archivos |
| `folgo/web/` | La interfaz: JavaScript sin dependencias ni compilación |
| `docs/` | La página de presentación |
| `guias/` | Las guías de uso |
| `pruebas/` | Las pruebas |

El código, los comentarios y los textos van en español. Cada arreglo lleva su prueba.
