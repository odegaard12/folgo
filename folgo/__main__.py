"""Órdenes: servir, contrasena, quitar-codigo, copia, recuperar [DÍA], sincronizar, importar RUTA, importar-dreeve RUTA, demo, demo-web RUTA,
navegador-web RUTA [PIEZAS]."""
import getpass
import logging
import os
import sqlite3
import sys


def servir(puerto=None, sincronizar=True):
    import uvicorn

    from . import acceso, app, config, sincro
    try:
        a = app.crear()
    except (PermissionError, sqlite3.OperationalError) as e:
        sys.exit(f"No puedo escribir en {config.DATOS} ({e}).\n"
                 "Esa carpeta tiene que ser del usuario 1000: sudo chown -R 1000:1000 datos")
    if acceso.sin_estrenar():
        print(f"\n  Primer arranque. Abre {config.URL}\n  Código de instalación: {acceso.codigo_inicial()}\n", flush=True)
    if sincronizar:
        sincro.arrancar()
    uvicorn.run(a, host=os.environ.get("FOLGO_ESCUCHA", "127.0.0.1"), port=puerto or int(os.environ.get("FOLGO_PUERTO", "8080")),
                server_header=False, access_log=False, proxy_headers=False)
    return config


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    orden = sys.argv[1] if len(sys.argv) > 1 else "servir"
    if orden == "servir":
        return servir()
    if orden == "demo":
        from . import demo
        demo.preparar()
        return servir(sincronizar=False)
    if orden == "demo-web" and len(sys.argv) == 3:
        from . import demo
        return demo.web(sys.argv[2])
    if orden == "navegador-web" and len(sys.argv) in (3, 4):
        from . import navegador
        return navegador.web(*sys.argv[2:])
    from . import acceso, bd, conexiones
    try:
        bd.preparar()
        conexiones.aplicar()
    except sqlite3.DatabaseError as e:
        if isinstance(e, sqlite3.OperationalError):
            raise
        if orden != "recuperar":
            sys.exit(f"La base de datos está estropeada. Vuelve a una copia con «recuperar DÍA». Hay de: {', '.join(bd.copias()) or 'ninguno'}")
    if orden == "contrasena":
        c = getpass.getpass("Contraseña nueva (mínimo 12 caracteres): ")
        if c != getpass.getpass("Repítela: "):
            sys.exit("No coinciden.")
        try:
            acceso.poner_clave(c)
        except ValueError as e:
            sys.exit(str(e))
        print("Contraseña guardada. Las sesiones abiertas se han cerrado.")
    elif orden == "quitar-codigo":
        bd.guardar("totp", None)
        print("Segundo factor quitado.")
    elif orden == "copia":
        print("Copia hecha en", bd.copia())
    elif orden == "recuperar":
        from . import unir
        if len(sys.argv) != 3:
            sys.exit(f"Escribe el día detrás. Hay copia de: {', '.join(bd.copias() + bd.deshacer()) or 'ninguno'}")
        try:
            antes = bd.recuperar(sys.argv[2])
        except ValueError as e:
            sys.exit(str(e))
        print("%s registros -> %s actividades" % unir.recalcular())
        print("Recuperado. Hay que volver a entrar.")
        if antes.stem.startswith("antes"):
            print("Para deshacerlo: recuperar", antes.stem)
        else:
            print(f"La base de antes no se podía leer: está apartada en copias/{antes.name}. "
                  "Valen la contraseña y las conexiones del día recuperado.")
    elif orden == "sincronizar":
        from . import sincro
        sincro.ciclo()
    elif orden == "importar" and len(sys.argv) == 3:
        from . import unir
        from .fuentes import archivos
        clave = None
        while True:
            try:
                r = archivos.importar(sys.argv[2], os.path.basename(sys.argv[2]), clave)
                break
            except archivos.ClaveMala:
                clave = getpass.getpass("Clave del zip: ")
            except archivos.NoSirve as e:
                sys.exit(str(e))
        print(r)
        print("%s registros -> %s actividades" % unir.recalcular())
    elif orden == "importar-dreeve" and len(sys.argv) == 3:
        from . import unir
        from .fuentes import dreeve
        print(dreeve.importar(sys.argv[2]), "registros importados")
        print("%s registros -> %s actividades" % unir.recalcular())
    else:
        sys.exit(__doc__)


main()
