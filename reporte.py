"""
reporte.py
Genera el reporte para el agricultor a partir de la tabla de resultados
de analisis.py. El reporte es una página HTML que se puede ver en la
página web, descargar e imprimir (o guardar como PDF desde el navegador).
"""
import sqlite3
from datetime import date

import pandas as pd
from jinja2 import Environment, FileSystemLoader

# Umbrales del semáforo (% de lecturas de la muestra). Son valores iniciales:
# deben ajustarse con más muestras y con asesoría agronómica.
UMBRAL_ALTO = 5.0
UMBRAL_MODERADO = 1.0

FILAS_OTROS = {"Sin clasificar", "Otros (fuera del catálogo)"}
import marca

COLORES = {t: marca.TIPOS[t] for t in ["amenaza", "aliado", "mixto", "neutro", "inocuidad"]}
NOMBRES_TIPO = {"amenaza": "Amenaza", "aliado": "Aliado", "mixto": "Mixto",
                "neutro": "Neutro", "inocuidad": "Inocuidad"}


def cargar_fichas(ruta_fichas):
    """Lee la información de cada género escrita para agricultores."""
    return pd.read_csv(ruta_fichas, encoding="utf-8").fillna("")


def cargar_cuarentena(ruta_db):
    """Devuelve {género: organizaciones que regulan especies de ese género}."""
    try:
        with sqlite3.connect(ruta_db) as conexion:
            tabla = pd.read_sql("SELECT genero, organizaciones FROM eppo_cuarentena_por_genero",
                                conexion)
        return dict(zip(tabla["genero"], tabla["organizaciones"]))
    except Exception:
        return {}  # si la tabla no existe, el reporte se genera sin esa información


def calcular_semaforo(tabla):
    """Decide el nivel de riesgo según cuánto hay de amenazas y de aliados."""
    amenazas = tabla.loc[tabla["tipo"] == "amenaza", "abundancia_relativa"].sum()
    aliados = tabla.loc[tabla["tipo"] == "aliado", "abundancia_relativa"].sum()

    if amenazas >= UMBRAL_ALTO:
        nivel, color = "ALTO", "#B3261E"
        mensaje = ("Hay una cantidad importante de microorganismos que causan enfermedades. "
                   "Revise las plantas y aplique las recomendaciones de este reporte.")
    elif amenazas >= UMBRAL_MODERADO:
        nivel, color = "MODERADO", "#8A6100"
        mensaje = "Hay microorganismos que causan enfermedades, en baja cantidad. Vigile el cultivo."
        if aliados >= 3 * amenazas:
            mensaje += (" Los microorganismos aliados son varias veces más abundantes, "
                        "lo que ayuda a proteger la planta.")
    else:
        nivel, color = "BAJO", "#2F6B4F"
        mensaje = ("No se detectaron amenazas importantes. "
                   "Mantenga las buenas prácticas y repita el análisis periódicamente.")
    return {"nivel": nivel, "color": color, "mensaje": mensaje,
            "amenazas": round(amenazas, 1), "aliados": round(aliados, 1)}


def sin_repetir(textos):
    """Quita textos vacíos y repetidos, conservando el orden."""
    vistos = []
    for t in textos:
        if t and t not in vistos:
            vistos.append(t)
    return vistos


def generar_reporte(resultados, datos, resumen=None,
                    ruta_db="resultados/maracuya.db",
                    ruta_fichas="referencias/fichas_generos.csv",
                    carpeta_plantillas="templates"):
    """
    resultados: tabla de analisis.py (muestra, marcador, genero, n_lecturas,
                abundancia_relativa, origen, incluye_cuarentenarios)
    datos:      diccionario con los datos de la finca y la muestra
    resumen:    diccionario de limpiar_lecturas (opcional)
    Devuelve el reporte como texto HTML.
    """
    fichas = cargar_fichas(ruta_fichas)
    cuarentena = cargar_cuarentena(ruta_db)

    otros = resultados[resultados["genero"].isin(FILAS_OTROS)]
    detectados = resultados[~resultados["genero"].isin(FILAS_OTROS)]
    tabla = detectados.merge(fichas, on="genero", how="left")
    tabla["tipo"] = tabla["tipo"].fillna("neutro")
    tabla = tabla.fillna("").sort_values("abundancia_relativa", ascending=False)
    tabla["regulado_en"] = tabla["genero"].map(cuarentena).fillna("")

    semaforo = calcular_semaforo(tabla)
    amenazas = tabla[tabla["tipo"] == "amenaza"].to_dict("records")
    aliados = tabla[tabla["tipo"] == "aliado"].to_dict("records")
    inocuidad = tabla[tabla["tipo"] == "inocuidad"].to_dict("records")
    mixtos = tabla[tabla["tipo"] == "mixto"].to_dict("records")

    # Barras de composición (el más abundante ocupa todo el ancho)
    maximo = tabla["abundancia_relativa"].max() if len(tabla) else 1
    barras = [{"genero": f["genero"], "pct": f["abundancia_relativa"],
               "ancho": 100 * f["abundancia_relativa"] / maximo,
               "color": COLORES.get(f["tipo"], COLORES["neutro"]),
               "tipo": NOMBRES_TIPO.get(f["tipo"], "Neutro")}
              for f in tabla.head(12).to_dict("records")]

    # Plan de manejo: primero lo cultural, luego lo biológico, lo químico al final
    culturales = sin_repetir(a["manejo_cultural"] for a in amenazas + inocuidad)
    biologicos = sin_repetir(a["manejo_biologico"] for a in amenazas)
    if aliados:
        biologicos.append("Proteja a los aliados presentes: " +
                          ", ".join(a["genero"] for a in aliados) +
                          ". Evite fungicidas y bactericidas innecesarios.")

    principal = amenazas[0] if amenazas else None
    total_analizadas = int(resultados["n_lecturas"].sum())

    entorno = Environment(loader=FileSystemLoader(carpeta_plantillas), autoescape=True)
    entorno.globals.update(marca=marca)          # nombre y colores de la plataforma
    plantilla = entorno.get_template("reporte.html")
    return plantilla.render(
        datos={k: (v or "No indicado") for k, v in datos.items()},
        muestra=resultados["muestra"].iloc[0],
        marcador=resultados["marcador"].iloc[0],
        fecha_reporte=date.today().strftime("%d/%m/%Y"),
        semaforo=semaforo, amenazas=amenazas, aliados=aliados,
        inocuidad=inocuidad, mixtos=mixtos, barras=barras,
        otros_pct=round(otros["abundancia_relativa"].sum(), 1),
        n_generos=len(tabla), culturales=culturales, biologicos=biologicos,
        principal=principal, resumen=resumen or {},
        total_analizadas=total_analizadas,
        tabla_completa=resultados.fillna({"origen": ""}).to_dict("records"),
    )


def guardar_reporte(html, ruta):
    """Guarda el reporte en un archivo .html."""
    with open(ruta, "w", encoding="utf-8") as archivo:
        archivo.write(html)
