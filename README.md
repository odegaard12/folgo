# folgo

Tu deporte en un solo sitio: un panel personal, autoalojado y privado que junta Strava, intervals.icu y Hevy, une los entrenos repetidos y te lo enseña de forma que apetezca mirarlo.

*Folgo* es «aliento» en gallego.

![Portada con el año en un círculo](docs/hoy.jpg)

## Qué hace

- **Importa directamente** de Strava, intervals.icu y Hevy cada 15 minutos, solo en lectura.
- **Lee archivos**: entrenos sueltos (FIT, TCX, GPX) y el zip que descargas de Garmin, Strava, Xiaomi, Huawei o Amazfit, aunque lleve clave.
- **Une los duplicados**: el mismo entreno grabado por dos relojes o llegado por dos fuentes cuenta una vez. Reconoce también registros con la hora desfasada. Si las fuentes no coinciden, te lo enseña para que decidas, y nunca toca el original.
- **Hoy**: qué te conviene hacer según tu carga, sueño y variabilidad; la semana, los objetivos y el año entero en un círculo que se recorre con el dedo.
- **Mapa** de todas tus rutas, con vista de calor y reproducción en el tiempo.
- **Tendencias**: volumen, forma, año contra año, comparación de periodos y eficiencia corriendo.
- **Cuerpo**: sueño por fases, HRV con tu rango normal, pulso en reposo, pasos y peso.
- **Récords**: mejores esfuerzos reales, número de Eddington, hitos y progreso de fuerza.
- **Ficha de cada actividad** con la ruta coloreada por pulso, ritmo o altitud, zonas, parciales y una imagen lista para compartir que no enseña dónde fue.

| | |
|---|---|
| ![Ficha de una actividad](docs/ficha.jpg) | ![Tendencias](docs/tendencias.jpg) |

Todas las capturas son de la demostración, con datos inventados.

## Probarlo sin conectar nada

```sh
pip install -r requisitos.txt
python -m folgo demo
```

Abre <http://localhost:8080>. La contraseña de la demostración sale en la consola.

## Instalarlo

```sh
cp .env.ejemplo .env          # rellena tus claves
mkdir -m 700 datos            # tiene que ser del usuario 1000
docker compose build
docker compose run --rm folgo contrasena
docker compose up -d
```

Pon delante un proxy con https (Caddy, Nginx, Cloudflare Tunnel…) que apunte al puerto 8080 e indica en `FOLGO_CABECERA_IP` la cabecera con la IP real del visitante. Después entra y pulsa **Datos → Conectar** para autorizar Strava. En los ajustes de tu aplicación de Strava, el dominio de retorno tiene que ser el de tu panel.

Para entrar con GitHub, crea una [OAuth App](https://github.com/settings/developers) con la dirección de retorno `https://TU_DOMINIO/acceso/github/vuelta` y rellena las tres variables `GITHUB_`.

### Importar archivos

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

### Si vienes de Dreeve o Statistics for Strava

```sh
docker compose run --rm -v /ruta/a/dreeve.db:/dreeve.db:ro folgo importar-dreeve /dreeve.db
```

## Seguridad

- Un solo dueño: no hay registro de usuarios. Sin sesión solo se ve la página de entrada.
- Contraseña con scrypt, segundo factor opcional (TOTP, cada código vale una vez) y GitHub con PKCE y lista de cuentas por número.
- Cinco intentos cada 15 minutos por IP. Sesiones revocables; en la base solo se guarda su huella.
- Política de contenido estricta, sin código de terceros en la página. Lo único externo son las teselas de OpenStreetMap, que reciben la zona del mapa que miras.
- Las claves van en `.env` y los datos en `datos/`; ambos están fuera del repositorio. **Son datos de salud: no subas esa carpeta a ningún sitio.**

Si pierdes el móvil del segundo factor: `docker compose run --rm folgo quitar-codigo`.

## Límites

- Strava deja 1.000 lecturas al día. Las calorías y los mejores esfuerzos se piden de 25 en 25, así que un historial largo tarda unas horas en completarse.
- Strava no permite reenviar sus datos a través de intervals.icu; por eso se conectan los dos.
- Los consejos son orientativos y no sustituyen a un profesional.

## Desarrollo

Python con Starlette y SQLite; la interfaz es JavaScript sin dependencias ni compilación.

```sh
pip install httpx pytest
python -m pytest pruebas
```

Licencia MIT. Mapas © colaboradores de OpenStreetMap.
