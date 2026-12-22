# folgo

**Todo tu deporte en un sitio tuyo.** Panel personal y autoalojado que junta Strava, intervals.icu, Hevy y el zip de tu reloj, une los entrenos repetidos y te lo enseña de forma que apetezca mirarlo.

[Ver la web](https://odegaard12.github.io/folgo/) · [Probar la demostración](https://odegaard12.github.io/folgo/demo/) · [Instalarlo](#instalarlo)

![Portada con el año en un círculo](docs/hoy.webp)

*Folgo* es «aliento» en gallego. The interface is in Spanish only for now; issues in English are welcome.

## Instalarlo

Hace falta Docker con Compose 2.24 o posterior. Sirve para PC y para Raspberry Pi de 64 bits.

```sh
curl -O https://raw.githubusercontent.com/odegaard12/folgo/main/docker-compose.yml
docker compose up -d
docker compose logs folgo
```

1. La última orden enseña un código de instalación. Abre <http://localhost:8080>, escríbelo y pon tu contraseña.
2. Conecta una fuente desde la propia página. Folgo te guía y comprueba que la clave vale.
3. Espera un minuto o dos: tus actividades aparecen solas.

No hay que editar ningún fichero. Si Docker está en otro equipo, entra primero con un túnel (`ssh -L 8080:localhost:8080 tu-servidor`) o ponle https como se explica abajo.

### Qué necesita cada fuente

| Fuente | Qué trae | Qué pide |
|---|---|---|
| intervals.icu | Entrenos de tu reloj, sueño, HRV, reposo, pasos y peso | Cuenta gratuita |
| Strava | Entrenos, rutas, pulso y mejores marcas | Suscripción: desde junio de 2026 Strava la exige para conectar aplicaciones propias |
| Hevy | Ejercicios, series, kilos y repeticiones | Hevy Pro |
| Archivos | Lo que traiga el zip de tu marca, o entrenos en FIT, TCX y GPX | Nada |

Sin pagar nada: conecta tu reloj a intervals.icu y Folgo lo lee de ahí. Lo que intervals.icu recibe de Strava no se puede leer desde fuera; por eso conviene conectar el reloj directamente.

### Abrirlo desde el móvil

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

## Qué hace

| | |
|---|---|
| ![Ficha de una actividad](docs/ficha.webp) | ![Tendencias](docs/tendencias.webp) |
| ![Mapa de rutas](docs/mapa.webp) | ![Cuerpo](docs/cuerpo.webp) |

- **Hoy**: qué te conviene hacer según tu carga, sueño y variabilidad; la semana, los objetivos y el año entero en un círculo que se recorre con el dedo.
- **Une los repetidos**: el mismo entreno grabado por dos relojes o llegado por dos sitios cuenta una vez, aunque tenga la hora desfasada. Si las fuentes no coinciden, te lo enseña para que decidas. El original no se toca.
- **Mapa** de todas tus rutas, con vista de calor y reproducción en el tiempo.
- **Tendencias**: volumen, forma, intensidad por zonas de pulso, año contra año, comparación de periodos y eficiencia corriendo.
- **Cuerpo**: sueño por fases, HRV con tu rango normal, pulso en reposo, pasos y peso.
- **Récords**: mejores esfuerzos, número de Eddington, hitos y progreso de fuerza.
- **Ficha de cada actividad**: ruta coloreada por pulso, ritmo o altitud, zonas, parciales, ejercicios de Hevy y las otras veces que has hecho esa misma ruta.
- **Tu año en imágenes**: seis láminas verticales para compartir, sin mapas ni datos de salud.

Todas las capturas son de la demostración, con datos inventados. Para verla en tu equipo: `docker run --rm -p 127.0.0.1:8080:8080 ghcr.io/odegaard12/folgo:1 demo`. La contraseña sale en la consola.

## Importar archivos

Desde **Datos → Importar archivos**, o en el servidor si pesan mucho:

```sh
docker compose run --rm -v /ruta/exportacion.zip:/e.zip:ro folgo importar /e.zip
```

| De | Entrenos | Ruta y pulso | Sueño, pasos y reposo | Comprobado con |
|---|---|---|---|---|
| FIT, TCX, GPX | sí | sí | | ficheros reales |
| Garmin | sí | sí | sí | exportación real |
| Strava | sí | sí | | exportación real |
| Xiaomi (Mi Fitness) | sí | no vienen | sí, y peso | exportación real |
| Huawei Salud | sí | sí | todavía no | documentación de terceros |
| Amazfit (Zepp) | sí | no vienen | sueño y pasos | sin comprobar |

Lo importado completa lo que falta y nunca pisa lo que llega de Strava, intervals.icu o Hevy. Importar dos veces lo mismo no duplica nada. El archivo subido se borra al terminar y la clave no se guarda.

Si vienes de Dreeve o Statistics for Strava:

```sh
docker compose run --rm -v /ruta/a/dreeve.db:/dreeve.db:ro folgo importar-dreeve /dreeve.db
```

## Cuidarlo

| Para | Orden |
|---|---|
| Actualizar | `docker compose pull && docker compose up -d` |
| Hacer una copia | `docker compose exec folgo python -m folgo copia` y `docker compose cp folgo:/datos/copia.db .` |
| Cambiar la contraseña | `docker compose exec folgo python -m folgo contrasena` |
| Quitar el segundo factor si pierdes el móvil | `docker compose exec folgo python -m folgo quitar-codigo` |
| Ver qué pasa | `docker compose logs folgo` |

La copia lleva tus datos de salud y las claves que hayas conectado: guárdala como guardarías una contraseña.

En [`.env.ejemplo`](.env.ejemplo) están todas las opciones, como entrar con GitHub, la zona horaria o dejar las claves fijas en el servidor. Lo que pongas ahí manda sobre lo que se conecte desde la web.

**Si vienes de la 1.0**, tus datos estaban en la carpeta `datos/` y ahora van en un volumen de Docker. Para seguir con la carpeta, crea `docker-compose.override.yml` con `services: {folgo: {volumes: ["./datos:/datos"]}}`.

## Seguridad

- Un solo dueño: no hay registro de usuarios. Sin sesión solo se ve la página de entrada.
- La primera contraseña pide el código que sale en la consola, así nadie se adelanta mientras lo instalas.
- Contraseña con scrypt, segundo factor opcional (TOTP, cada código vale una vez) y GitHub con PKCE y lista de cuentas por número.
- Cinco intentos cada 15 minutos por IP. Sesiones revocables; en la base solo se guarda su huella.
- Política de contenido estricta, sin código de terceros ni estadísticas. Lo único externo son las teselas de OpenStreetMap, que reciben la zona del mapa que miras.
- Las claves que conectas se guardan en tu base y no vuelven a salir hacia el navegador.
- El modo sin conexión guarda la última vista en el móvil. Al salir de la sesión se borra.

¿Has encontrado un fallo de seguridad? Cuéntalo en privado desde [Security](https://github.com/odegaard12/folgo/security/advisories/new).

## Límites

- Strava deja 1.000 lecturas al día. Las calorías y los mejores esfuerzos se piden de 25 en 25, así que un historial largo tarda unas horas en completarse.
- Los consejos son orientativos y no sustituyen a un profesional.

## Desarrollo

Python con Starlette y SQLite; la interfaz es JavaScript sin dependencias ni compilación.

```sh
pip install -r requisitos.txt httpx pytest
python -m folgo demo          # http://localhost:8080 con datos inventados
python -m pytest pruebas
docker compose build          # la imagen, desde tu copia
```

Licencia MIT. Mapas © colaboradores de OpenStreetMap.
