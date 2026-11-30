"""
historial.py
Guarda cada análisis en la base de datos (maracuya.db) para ir construyendo
un historial de muestras. Con muchas muestras se pueden buscar patrones:
por ejemplo, qué microorganismos son más comunes según la variedad,
el país o el estado de las plantas.

No se guardan el nombre del laboratorio, de la finca ni del lote:
los datos quedan anónimos.
"""
import sqlite3
from datetime import datetime

import pandas as pd

from reporte import FILAS_OTROS, calcular_semaforo, cargar_fichas

RUTA_DB = "resultados/maracuya.db"
RUTA_FICHAS = "referencias/fichas_generos.csv"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS historial_muestras (
    id_analisis        INTEGER PRIMARY KEY AUTOINCREMENT,
    muestra            TEXT,
    marcador           TEXT,
    fecha_analisis     TEXT,
    fecha_muestreo     TEXT,
    pais               TEXT,
    variedad           TEXT,
    tejido             TEXT,
    estado             TEXT,
    condiciones        TEXT,
    lecturas_totales   INTEGER,
    lecturas_limpias   INTEGER,
    lecturas_analizadas INTEGER,
    nivel_riesgo       TEXT,
    pct_amenazas       REAL,
    pct_aliados        REAL
);
CREATE TABLE IF NOT EXISTS historial_resultados (
    id_analisis         INTEGER REFERENCES historial_muestras(id_analisis),
    genero              TEXT,
    n_lecturas          INTEGER,
    abundancia_relativa REAL
);
"""


def guardar_en_historial(resultados, datos, resumen=None, ruta_db=RUTA_DB):
    """
    Guarda un análisis: una fila en historial_muestras con los datos de la
    muestra, y una fila por género en historial_resultados.
    Devuelve el número (id) que recibió el análisis.
    """
    resumen = resumen or {}
    fichas = cargar_fichas(RUTA_FICHAS)
    detectados = resultados[~resultados["genero"].isin(FILAS_OTROS)]
    tabla = detectados.merge(fichas[["genero", "tipo"]], on="genero", how="left")
    tabla["tipo"] = tabla["tipo"].fillna("neutro")
    semaforo = calcular_semaforo(tabla)

    fila = {
        "muestra": str(resultados["muestra"].iloc[0]),
        "marcador": str(resultados["marcador"].iloc[0]),
        "fecha_analisis": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "fecha_muestreo": datos.get("fecha", ""),
        "pais": datos.get("pais", ""),
        "variedad": datos.get("variedad", ""),
        "tejido": datos.get("tejido", ""),
        "estado": datos.get("estado", ""),
        "condiciones": datos.get("condiciones", ""),
        "lecturas_totales": resumen.get("lecturas_totales"),
        "lecturas_limpias": resumen.get("lecturas_limpias"),
        "lecturas_analizadas": int(resultados["n_lecturas"].sum()),
        "nivel_riesgo": semaforo["nivel"],
        "pct_amenazas": semaforo["amenazas"],
        "pct_aliados": semaforo["aliados"],
    }

    with sqlite3.connect(ruta_db) as conexion:
        conexion.executescript(ESQUEMA)
        columnas = ", ".join(fila)
        espacios = ", ".join("?" for _ in fila)
        cursor = conexion.execute(
            f"INSERT INTO historial_muestras ({columnas}) VALUES ({espacios})",
            list(fila.values()))
        id_analisis = cursor.lastrowid
        conexion.executemany(
            "INSERT INTO historial_resultados VALUES (?, ?, ?, ?)",
            [(id_analisis, g, int(n), float(a)) for g, n, a in
             resultados[["genero", "n_lecturas", "abundancia_relativa"]].itertuples(index=False)])
    return id_analisis


def leer_historial(ruta_db=RUTA_DB):
    """Devuelve (muestras, resultados) del historial, o tablas vacías si no hay nada."""
    try:
        with sqlite3.connect(ruta_db) as conexion:
            muestras = pd.read_sql("SELECT * FROM historial_muestras", conexion)
            resultados = pd.read_sql("SELECT * FROM historial_resultados", conexion)
        return muestras, resultados
    except Exception:
        return pd.DataFrame(), pd.DataFrame()


def patrones(muestras, resultados, por="variedad", generos=None):
    """
    Abundancia promedio de cada género según una variable (variedad, país,
    estado de las plantas...). Es la base para buscar patrones.
    Si un género no apareció en una muestra, cuenta como 0 % en el promedio.
    """
    datos = resultados[~resultados["genero"].isin(FILAS_OTROS)]
    if generos:
        datos = datos[datos["genero"].isin(generos)]
    por_muestra = datos.pivot_table(index="id_analisis", columns="genero",
                                    values="abundancia_relativa", aggfunc="sum")
    por_muestra = por_muestra.reindex(muestras["id_analisis"]).fillna(0)
    por_muestra[por] = muestras.set_index("id_analisis")[por]
    tabla = por_muestra.groupby(por).mean().round(2)
    tabla.insert(0, "n_muestras", muestras.groupby(por).size())
    return tabla


def borrar_historial(ruta_db=RUTA_DB):
    """Elimina todo el historial (por ejemplo, para empezar de cero antes de presentar)."""
    with sqlite3.connect(ruta_db) as conexion:
        conexion.execute("DROP TABLE IF EXISTS historial_resultados")
        conexion.execute("DROP TABLE IF EXISTS historial_muestras")
