# Abrirlo desde el móvil

Fuera de `localhost`, Folgo solo funciona con https. Crea un fichero `.env` junto a `docker-compose.yml` con tu dirección:

```sh
FOLGO_URL=https://deporte.example.com
FOLGO_CABECERA_IP=X-Forwarded-For
```

Aplícalo con `docker compose up -d` y elige cómo llegar:

- **Tailscale**, solo para tus aparatos y sin abrir puertos: `tailscale serve --bg 8080`. `FOLGO_URL` es la dirección que te enseña.
- **Caddy**, con dominio propio: `deporte.example.com { reverse_proxy 127.0.0.1:8080 }` en el Caddyfile.
- **Cloudflare Tunnel**: apúntalo a `http://localhost:8080` y usa `FOLGO_CABECERA_IP=CF-Connecting-IP`.

La cabecera importa: lleva la IP real de quien entra y sin ella el límite de intentos sería común a todo el mundo.

Después, **instálalo como aplicación**: en Android, Datos → Instalar; en iPhone, Compartir → Añadir a pantalla de inicio. Sin conexión enseña lo último que cargó.

## Entrar con GitHub

Crea una [OAuth App](https://github.com/settings/developers) con la dirección de retorno `https://TU_DOMINIO/acceso/github/vuelta` y rellena en `.env` las tres variables `GITHUB_`. Los permitidos van por número, que no cambia aunque alguien se cambie el nombre: está en `https://api.github.com/users/TU_USUARIO`, en `id`.
