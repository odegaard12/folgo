"""Órdenes: servir, contrasena, quitar-codigo, sincronizar, importar RUTA, importar-dreeve RUTA, demo."""
import getpass
import logging
import os
import sys


def servir(puerto=None, sincronizar=True):
    import uvicorn

    from . import app, config, sincro
    a = app.crear()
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
    from . import acceso, bd
    bd.preparar()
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
