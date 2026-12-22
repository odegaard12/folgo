# Importar archivos

Desde **Datos → Importar archivos** puedes soltar entrenos sueltos (FIT, TCX, GPX) o el zip entero que descargas de tu marca, aunque lleve clave. Allí mismo pone dónde se descarga cada uno.

| De | Entrenos | Ruta y pulso | Sueño, pasos y reposo | Comprobado con |
|---|---|---|---|---|
| FIT, TCX, GPX | sí | sí | | ficheros reales |
| Garmin | sí | sí | sí | exportación real |
| Strava | sí | sí | | exportación real |
| Xiaomi (Mi Fitness) | sí | no vienen | sí, y peso | exportación real |
| Huawei Salud | sí | sí | todavía no | documentación de terceros |
| Amazfit (Zepp) | sí | no vienen | sueño y pasos | sin comprobar |

Lo importado completa lo que falta y nunca pisa lo que llega de Strava, intervals.icu o Hevy. Importar dos veces lo mismo no duplica nada. El archivo subido se borra al terminar y la clave no se guarda.

## Si pesa mucho

Hazlo en el servidor:

```sh
docker compose run --rm -v /ruta/exportacion.zip:/e.zip:ro folgo importar /e.zip
```

## Si vienes de Dreeve o Statistics for Strava

```sh
docker compose run --rm -v /ruta/a/dreeve.db:/dreeve.db:ro folgo importar-dreeve /dreeve.db
```
