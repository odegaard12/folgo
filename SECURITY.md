# Seguridad

¿Has encontrado un fallo? Cuéntalo en privado desde [Security → Report a vulnerability](https://github.com/odegaard12/folgo/security/advisories/new), no en una incidencia pública. Se corrige siempre en la última versión.

## Cómo se protege

- Un solo dueño: no hay registro de usuarios. Sin sesión solo se ve la página de entrada.
- La primera contraseña pide el código que sale en la consola, así nadie se adelanta mientras lo instalas.
- Contraseña con scrypt, segundo factor opcional (TOTP, cada código vale una vez) y GitHub con PKCE y lista de cuentas por número.
- Cinco intentos cada 15 minutos por IP. Sesiones revocables; en la base solo se guarda su huella.
- Política de contenido estricta, sin código de terceros ni estadísticas. Lo único externo son las teselas de OpenStreetMap, que reciben la zona del mapa que miras.
- Las claves que conectas se guardan en tu base y no vuelven a salir hacia el navegador.
- Borrar datos vuelve a pedir la contraseña. La descarga de tus datos no lleva claves.
- La IP de cada intento de entrar se borra sola, normalmente en media hora.
- El modo sin conexión guarda la última vista en el móvil. Al salir de la sesión se borra.

## En el navegador

- El programa corre en la pestaña y no hay servidor que reciba nada. Python y sus piezas se sirven desde la misma página, con la huella comprobada al publicar.
- Las claves van directas a intervals.icu y Hevy por https.
- Al recuperar una copia solo pasan sus datos a una base nueva, que se prueba antes de cambiarla. Si está mal, no se toca nada.

## Qué no cubre

Folgo no cifra la base de datos. Quien pueda leer el disco de tu servidor puede leer tus datos y las claves conectadas. En el navegador, lo mismo quien use tu sesión de ese aparato.
