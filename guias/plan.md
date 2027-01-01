# Traer un plan y llevar entrenos al rodillo

## El plan

En **Plan** pulsas «Traer un plan» y eliges un archivo `.json`. Sustituye al que hubiera. Se guarda en tu servidor, va dentro de la copia de tus datos y se quita desde la misma página. También puedes empezarlo a mano, sin archivo.

Plan tiene cuatro apartados: **Semana** (lo que toca y tus reglas), **Calendario**, **Progreso** y **Ajustes** (rodillo, FTP, archivo).

En el **Calendario** arrastras una sesión a otro día, la pulsas para cambiarla o quitarla y añades otras con el «+» de cada día. En «Repetir sesiones o semanas» coges una sesión que ya hiciste y la sueltas en el día que quieras, y guardas semanas enteras para repetirlas. Si te equivocas, «Deshacer», también después de recargar la página. En «Diseño e imprimir» eliges cuántas semanas, tamaño, color, datos y deportes, y «Imprimir» saca justo lo que estés viendo. En Ajustes cambias un deporte de día en todas las semanas que quedan.

```json
{
  "n": "Ocho semanas de base",
  "b": [{ "d": "2027-01-04", "n": "Base", "x": "Coger el hábito." }],
  "s": [
    { "d": "2027-01-05", "f": "bici", "n": "Umbral 2 × 8", "m": 47, "x": "Fuerte pero controlado.",
      "p": [[600, 45, 65, 85, "Calienta"], [480, 90, 90, 90, "Bloque 1"], [300, 55, 55, 85, ""], [480, 90, 90, 90, "Bloque 2"], [420, 60, 45, 85, "Suelta"]] },
    { "d": "2027-01-07", "f": "correr", "n": "Rodaje suave", "m": 40, "x": "A ritmo de hablar.", "si": "ayer no te dolió nada" }
  ],
  "r": [{ "t": "Un día perdido", "x": "No se recupera." }]
}
```

| Campo | Qué es |
|---|---|
| `n` | Nombre del plan, del bloque o de la sesión |
| `b` | Bloques del plan, cada uno con el día en que empieza (`d`) y una explicación (`x`) |
| `s` | Sesiones: día (`d`), deporte (`f`), minutos (`m`), explicación (`x`) y, si hace falta, una condición (`si`) |
| `f` | `raqueta`, `correr`, `caminar`, `bici`, `suave`, `agua`, `fuerza` u `otros`. Lo que va como `otros`, por ejemplo una cita con el fisio, sale en su día pero no suma horas ni carga |
| `e` | `si` si la diste por hecha a mano y `no` si la saltaste. Lo pone Folgo |
| `p` | Tramos de bici: segundos, potencia al empezar y al acabar en % del FTP, cadencia (0 si da igual) y el texto que sale en pantalla |
| `r` | Reglas que quieres tener a la vista: título (`t`) y texto (`x`) |

Hasta 500 sesiones y 512 KB. Folgo da una sesión por hecha si ese día hay un entreno de ese deporte; si no, si lo hay en la misma semana y no cuenta ya para otra.

Desde la propia página puedes pasar una sesión a otro día, marcarla como hecha si no la grabaste, o saltarla.

## Lo de cada día

Unos ejercicios, estirar o tomarte la tensión no son una sesión: en Semana, dentro de «Cada día», les pones nombre y salen en Hoy con una casilla. Ves cuántos de los últimos 7 días lo has hecho y puedes tachar uno que se te olvidó. No suma horas ni carga, y sigue ahí aunque cambies de plan.

## Al rodillo, solo

Con intervals.icu conectado en Datos, abre Plan, Ajustes, y pulsa «Enviar a intervals.icu». Folgo pone en su calendario las sesiones de bici con tramos que faltan. MyWhoosh las lee de ahí si lo conectas una vez en su apartado Connections, y enseña las de los próximos 7 días. Guarda ahí mismo tu FTP: cambia también en intervals.icu y cada entreno te dice sus vatios. En MyWhoosh ponlo tú, porque usa el suyo. Cuando hagas un entreno del plan, su ficha dibuja los vatios que pedía junto a los tuyos. Después de una prueba de FTP, abre esa salida: la ficha calcula el nuevo y lo guarda con un botón.

Las rampas van en escalones y los tramos sin texto, porque MyWhoosh no las lee bien de otra forma. Si mueves o saltas una sesión en Folgo, también cambia allí. Folgo solo toca los entrenos que ha puesto él.

## Al rodillo, a mano

Cada sesión de bici con tramos se descarga en `.zwo`, el formato de entrenos de Zwift, que también leen MyWhoosh y otros programas. Los vatios salen de tu FTP en ese programa, así que ponlo al día allí.

En **MyWhoosh**: entra en workout.mywhoosh.com con tu cuenta, sube el archivo, pulsa «Export to MyWhoosh» y búscalo entre tus entrenos. Si tenías el juego abierto, ciérralo y vuelve a entrar.

## Una ruta tuya

Abre una salida en bici que tenga altitud y, en «Al rodillo», elige los minutos. Las cuestas arriba piden más potencia y las bajadas dejan recuperar, sin pasar del 100 % del FTP. No es una simulación: no cuenta el viento ni tu peso. Para seguir el trazado en un programa que admita rutas, descarga el GPX.
