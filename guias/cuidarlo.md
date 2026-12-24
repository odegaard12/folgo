# Actualizar, copiar y recuperar

| Para | Orden |
|---|---|
| Actualizar | `docker compose pull && docker compose up -d` |
| Volver a los datos de otro día | `docker compose exec folgo python -m folgo recuperar 2026-12-31` |
| Sacar una copia fuera | `docker compose exec folgo python -m folgo copia` y `docker compose cp folgo:/datos/copia.db .` |
| Cambiar la contraseña | `docker compose exec folgo python -m folgo contrasena` |
| Quitar el segundo factor si pierdes el móvil | `docker compose exec folgo python -m folgo quitar-codigo` |
| Ver qué pasa | `docker compose logs folgo` |

Folgo hace una copia al día y guarda las siete últimas. Sin día, `recuperar` dice de cuáles hay. No hace falta parar nada, la contraseña y las conexiones se quedan como están, y lo que había antes se guarda: al acabar te dice cómo deshacerlo. Vale también si la base se ha estropeado y Folgo no arranca; entonces usa `docker compose run --rm folgo recuperar 2026-12-31`, y la contraseña vuelve a ser la de ese día.

Esas copias están en el mismo disco que tus datos: si se rompe, se van con él. Saca una fuera de vez en cuando.

La copia lleva tus datos de salud y las claves que hayas conectado: guárdala como guardarías una contraseña.

En [`.env.ejemplo`](../.env.ejemplo) están todas las opciones, como entrar con GitHub, la zona horaria o dejar las claves fijas en el servidor. Lo que pongas ahí manda sobre lo que se conecte desde la web.

## Llevarte o borrar tus datos

En Datos, Privacidad:

- **Descargar todo** da un zip con tablas CSV y tus ajustes, sin contraseñas ni claves. Sirve para usarlo en otro sitio; para restaurar Folgo, usa la copia de arriba.
- **Borrar** quita una fuente, lo del cuerpo o todo, y desconecta lo que borres. En Strava y los demás no cambia nada.

Al borrar se eliminan las copias automáticas y, si borras todo, también `copia.db`. Las copias que hayas sacado fuera las borras tú.

## Si vienes de la 1.0

Tus datos estaban en la carpeta `datos/` y ahora van en un volumen de Docker. Para seguir con la carpeta, crea `docker-compose.override.yml` con `services: {folgo: {volumes: ["./datos:/datos"]}}`.

## Recuperar una copia que sacaste fuera

```sh
docker compose stop folgo
docker compose cp copia.db folgo:/datos/folgo.db
docker compose run --rm --user root --cap-add CHOWN --cap-add DAC_OVERRIDE --entrypoint sh folgo -c "rm -f /datos/folgo.db-wal /datos/folgo.db-shm; chown 1000:1000 /datos/folgo.db"
docker compose up -d
```
