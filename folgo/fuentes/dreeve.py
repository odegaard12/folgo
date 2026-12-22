"""Trae una vez el histórico de una base de Dreeve (antes «Statistics for Strava»)."""
import sqlite3

from .. import bd


def importar(ruta):
    c = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    q = c.execute("SELECT activityId,startDateTime,sportType,name,movingTimeInSeconds,elapsedTimeInSeconds,distance,"
                  "elevation,calories,averageHeartRate,maxHeartRate,polyline,deviceName FROM Activity")
    filas = [{"fuente": "archivo", "id": r[0], "inicio": r[1].replace(" ", "T")[:19], "deporte": r[2], "nombre": r[3],
              "seg": r[4] or r[5], "total": r[5] or r[4], "km": round((r[6] or 0) / 1000, 3) or None,
              "desnivel": r[7] or None, "kcal": r[8] or None, "pulso": r[9] or None, "pulso_max": r[10] or None,
              "traza": r[11] or None, "aparato": r[12]} for r in q]
    c.close()
    bd.guardar_origen(filas)
    return len(filas)
