<div align="center">

# folgo

**Todo tu deporte en un sitio tuyo**

Junta Strava, intervals.icu, Hevy y el zip de tu reloj en un panel personal, en tu navegador o en tu servidor.

[**Usarlo ahora**](https://odegaard12.github.io/folgo/app/) · [Ver la demostración](https://odegaard12.github.io/folgo/demo/) · [Instalarlo](#instalarlo)

[![Pruebas](https://github.com/odegaard12/folgo/actions/workflows/pruebas.yml/badge.svg?branch=main)](https://github.com/odegaard12/folgo/actions/workflows/pruebas.yml) [![Versión](https://img.shields.io/github/v/release/odegaard12/folgo?label=versi%C3%B3n&color=00b894)](https://github.com/odegaard12/folgo/releases) [![Licencia MIT](https://img.shields.io/badge/licencia-MIT-338ced)](LICENSE)

<img src="docs/portada.webp" alt="Folgo en el ordenador y en el móvil: el consejo del día y un año entero de entrenos dibujado como un círculo" width="100%">

</div>

*Folgo* es «aliento» en gallego. The interface is in Spanish only for now; issues in English are welcome.

## Qué hace

- **Te dice qué te conviene hoy** según tu carga, tu sueño y tu variabilidad.
- **Une los entrenos repetidos.** Lo mismo grabado por dos relojes o llegado por dos sitios cuenta una vez, aunque tenga la hora mal. Si las fuentes no coinciden, decides tú.
- **Ve cuándo se equivoca el reloj:** te ofrece quitar un tramo en coche, respeta lo que recortaste en Strava, dibuja con puntos lo que hiciste sin GPS y no cuenta las noches a medias. Lo que quites se puede deshacer.
- **Dibuja tu año en un círculo** que se recorre con el dedo, y lo convierte en seis láminas para compartir sin mapas ni datos de salud.
- **Guarda cada entreno entero:** ruta coloreada por pulso, ritmo o altitud, zonas, parciales, series de fuerza, las otras veces que hiciste esa misma ruta y, si quieres, una nota tuya.
- **Te cuenta lo que no se ve en una lista:** cómo amaneces después de cada deporte, si vas a más en tus carreras con dorsal, qué tiempo podrías hacer en la próxima y cuántos kilómetros llevan tus zapatillas.
- **Sigue tu plan de entreno:** qué toca hoy, qué llevas hecho, un calendario que puedes cambiar e imprimir y las sesiones de bici listas para el rodillo, que llegan solas a MyWhoosh por intervals.icu. También convierte una ruta tuya en un entreno de vatios.
- **Es tuyo.** Un solo dueño, sin cuentas, sin estadísticas y sin código de terceros. Solo lee: nunca cambia nada en tus servicios.

| | |
|:---:|:---:|
| ![Ficha de un entreno](docs/ficha.webp)<br>**Cada entreno** | ![Mapa que se destapa por donde has pasado](docs/mapa.webp)<br>**Mapa de rutas, de calor y de zonas exploradas** |
| ![Tendencias](docs/tendencias.webp)<br>**Tendencias** | ![Cuerpo](docs/cuerpo.webp)<br>**Sueño, HRV y peso** |

<div align="center"><img src="docs/lamina-1.webp" width="23%" alt="Lámina con el año en un círculo"> <img src="docs/lamina-2.webp" width="23%" alt="Lámina con las horas por deporte"> <img src="docs/lamina-3.webp" width="23%" alt="Lámina con las horas por mes"> <img src="docs/lamina-4.webp" width="23%" alt="Lámina con la forma de las rutas"></div>

Todas las capturas son de la demostración, con datos inventados.

## Usarlo sin instalar nada

Abre [Folgo en tu navegador](https://odegaard12.github.io/folgo/app/), conecta intervals.icu o Hevy, o suelta el zip de tu reloj. No hay cuenta: el programa entero corre en tu aparato y tus datos no salen de él.

A cambio, cada navegador lleva lo suyo, Strava entra con su zip y la copia de seguridad la guardas tú con un botón. En un iPhone, añádelo a la pantalla de inicio antes de traer nada.

## Instalarlo

Hace falta Docker con Compose 2.24 o posterior. Sirve para PC y para Raspberry Pi de 64 bits.

```sh
curl -O https://raw.githubusercontent.com/odegaard12/folgo/main/docker-compose.yml
docker compose up -d
docker compose logs folgo
```

1. La última orden enseña un código. Abre <http://localhost:8080>, escríbelo y pon tu contraseña.
2. Conecta una fuente desde la propia página. Folgo te guía paso a paso.
3. Espera un minuto o dos: tus actividades aparecen solas.

No hay que editar ningún fichero. Si Docker está en otro equipo, entra primero con un túnel: `ssh -L 8080:localhost:8080 tu-servidor`.

## Qué necesita cada fuente

| Fuente | Qué trae | Qué pide |
|---|---|---|
| **intervals.icu** | Entrenos de tu reloj, sueño, HRV, reposo, pasos y peso | Cuenta gratuita |
| **Strava** | Entrenos, rutas, pulso, mejores marcas y material | Suscripción de pago |
| **Hevy** | Ejercicios, series, kilos y repeticiones | Hevy Pro |
| **Archivos** | El zip de Garmin, Strava, Xiaomi, Huawei o Amazfit, y entrenos en FIT, TCX y GPX | Nada |

Desde junio de 2026 Strava exige suscripción para conectar aplicaciones propias. Para no pagar nada, conecta tu reloj directamente a intervals.icu y Folgo lo lee de ahí. Lo que intervals.icu recibe de Strava no se puede leer desde fuera.

## Guías

- [Abrirlo desde el móvil](guias/movil.md): https con Tailscale, Caddy o Cloudflare, instalarlo como aplicación y entrar con GitHub
- [Importar archivos](guias/archivos.md): qué se aprovecha de cada marca y cómo venir de Dreeve
- [Traer un plan y llevar entrenos al rodillo](guias/plan.md)
- [Actualizar, copiar y recuperar](guias/cuidarlo.md)
- [Llevarte o borrar tus datos](guias/cuidarlo.md#llevarte-o-borrar-tus-datos)
- [Privacidad y cookies](https://odegaard12.github.io/folgo/privacidad.html), [seguridad](SECURITY.md), [cambios](CHANGELOG.md) y [cómo colaborar](CONTRIBUTING.md)

## Límites

- Strava deja 1.000 lecturas al día. Las calorías y las mejores marcas se piden poco a poco, así que un historial largo tarda unas horas en completarse.
- El zip de Amazfit está sin comprobar con uno real.
- Los consejos son orientativos y no sustituyen a un médico.
- Es un proyecto independiente: no pertenece a Strava, intervals.icu, Hevy ni a ninguna marca de relojes.

Hecho con Python, Starlette y SQLite; la interfaz es JavaScript sin dependencias. Licencia [MIT](LICENSE). Mapas © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright).
