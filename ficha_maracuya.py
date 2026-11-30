"""
ficha_maracuya.py
Proyecto: BioPassiflora (BioPa)

Versión mejorada del script de análisis de resultados (primera versión:
analisis_hongos_maracuya.py). Ahora:
  - Es un solo programa para todas las muestras (ya no una copia por muestra).
  - Clasifica cada microorganismo con las fichas del proyecto
    (referencias/fichas_generos.csv), no con reglas escritas a mano.
  - Funciona con hongos (ITS) y bacterias (16S).
  - Genera, para cada muestra, la ficha del agricultor con el diseño del
    proyecto, y si hay varias muestras, un informe que las compara con gráficos.
  - Los gráficos van dentro del HTML, así la ficha se puede enviar por correo.

Uso (Terminal de PyCharm, desde Proyecto_maracuya):
    python ficha_maracuya.py
        -> analiza todos los archivos resultados/*_resultados.csv
    python ficha_maracuya.py resultados/SRR15166799_resultados.csv resultados/SRR15166804_resultados.csv
        -> analiza solo esos archivos
    python ficha_maracuya.py --datos datos_muestras.csv
        -> agrega los datos de la finca de cada muestra (variedad, lote, etc.)
"""
import argparse
import base64
import csv
import io
import unicodedata
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # dibuja sin abrir ventanas
import matplotlib.pyplot as plt
import pandas as pd
from jinja2 import Environment, FileSystemLoader

import marca

from reporte import (COLORES, FILAS_OTROS, NOMBRES_TIPO, calcular_semaforo,
                     cargar_fichas, generar_reporte, guardar_reporte)

CARPETA_RESULTADOS = Path("resultados")
CARPETA_REPORTES = Path("reportes")
RUTA_FICHAS = "referencias/fichas_generos.csv"
ORDEN_TIPOS = ["aliado", "amenaza", "inocuidad", "mixto", "neutro", "otros"]
COLOR_OTROS = "#D9D6CC"
COLORES_MUESTRAS = ["#F2B91F", "#6E4A9E", "#3F8F5A", "#B5382B", "#4A7FB5", "#8A6100"]


# ------------------------------------------------------------
# 1. LEER LOS ARCHIVOS (lectura robusta de la primera versión)
# ------------------------------------------------------------

def normalizar(texto):
    """Pasa el texto a minúsculas y elimina tildes."""
    texto = str(texto or "").strip().lower()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def leer_csv_robusto(ruta):
    """
    Lee el CSV de resultados y corrige filas encerradas entre comillas
    de forma irregular. Devuelve una tabla de pandas.
    """
    ruta = Path(ruta)
    with ruta.open("r", encoding="utf-8-sig", newline="") as archivo:
        lineas = archivo.readlines()
    if not lineas:
        raise ValueError(f"El archivo {ruta} está vacío.")

    encabezado = next(csv.reader([lineas[0]]))
    filas = []
    for numero, linea in enumerate(lineas[1:], start=2):
        linea = linea.strip()
        if not linea:
            continue
        campos = next(csv.reader([linea]))
        if len(campos) == 1 and linea.startswith('"') and linea.endswith('"'):
            campos = next(csv.reader([linea[1:-1].replace('""', '"')]))
        if len(campos) != len(encabezado):
            print(f"Advertencia: {ruta.name}, fila {numero} ignorada "
                  f"(se esperaban {len(encabezado)} columnas y hay {len(campos)}).")
            continue
        filas.append(dict(zip(encabezado, campos)))

    tabla = pd.DataFrame(filas)
    tabla["n_lecturas"] = pd.to_numeric(tabla["n_lecturas"]).astype(int)
    tabla["abundancia_relativa"] = pd.to_numeric(
        tabla["abundancia_relativa"].astype(str).str.replace(",", "."))
    tabla["incluye_cuarentenarios"] = tabla["incluye_cuarentenarios"].map(
        lambda v: normalizar(v) in ("true", "1", "si", "yes"))
    tabla["origen"] = tabla["origen"].replace("", pd.NA)
    return tabla


def leer_datos_muestras(ruta):
    """Lee el archivo opcional con los datos de la finca de cada muestra."""
    if not ruta or not Path(ruta).exists():
        return {}
    datos = pd.read_csv(ruta, encoding="utf-8-sig").fillna("")
    return {fila["muestra"]: fila.to_dict() for _, fila in datos.iterrows()}


# ------------------------------------------------------------
# 2. CLASIFICAR CON LAS FICHAS DEL PROYECTO
# ------------------------------------------------------------

def clasificar(tabla, fichas):
    """Agrega a cada género su tipo (aliado, amenaza...) y su recomendación."""
    tabla = tabla.merge(fichas[["genero", "tipo", "problema", "manejo_cultural"]],
                        on="genero", how="left")
    tabla.loc[tabla["genero"].isin(FILAS_OTROS), "tipo"] = "otros"
    tabla["tipo"] = tabla["tipo"].fillna("neutro")
    tabla["categoria"] = tabla["tipo"].map(NOMBRES_TIPO).fillna("Fuera del catálogo")
    return tabla.fillna({"problema": "", "manejo_cultural": ""})


def balance(tabla):
    """Suma la abundancia de cada tipo de microorganismo en una muestra."""
    return {tipo: tabla.loc[tabla["tipo"] == tipo, "abundancia_relativa"].sum()
            for tipo in ORDEN_TIPOS}


# ------------------------------------------------------------
# 3. GRÁFICOS (se guardan dentro del HTML como imagen)
# ------------------------------------------------------------

def a_base64(figura):
    """Convierte un gráfico de matplotlib en texto para meterlo en el HTML."""
    memoria = io.BytesIO()
    figura.savefig(memoria, format="png", dpi=150, bbox_inches="tight")
    plt.close(figura)
    return base64.b64encode(memoria.getvalue()).decode("ascii")


def estilo(ax):
    """Estilo común: sin bordes de arriba ni de la derecha."""
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors="#4A524D")


def grafico_balance(tablas, etiquetas):
    """Barras apiladas: qué parte de cada muestra es aliado, amenaza, etc."""
    nombres = {"aliado": "Aliados", "amenaza": "Amenazas", "inocuidad": "Inocuidad",
               "mixto": "Mixtos", "neutro": "Neutros", "otros": "Fuera del catálogo"}
    figura, ax = plt.subplots(figsize=(8, 0.9 * len(tablas) + 1.4))
    izquierda = [0.0] * len(tablas)
    for tipo in ORDEN_TIPOS:
        valores = [balance(t)[tipo] for t in tablas]
        color = COLOR_OTROS if tipo == "otros" else COLORES[tipo]
        ax.barh(etiquetas, valores, left=izquierda, color=color, label=nombres[tipo],
                edgecolor="white", height=0.6)
        for i, v in enumerate(valores):
            if v >= 4:
                ax.text(izquierda[i] + v / 2, i, f"{v:.0f} %", ha="center", va="center",
                        color="white" if tipo != "otros" else "#4A524D",
                        fontsize=9, fontweight="bold")
        izquierda = [a + b for a, b in zip(izquierda, valores)]
    ax.set_xlim(0, 100)
    ax.set_xlabel("% de la muestra")
    ax.invert_yaxis()
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.32), ncol=3, frameon=False)
    estilo(ax)
    return a_base64(figura)


def grafico_generos(tablas, etiquetas, maximo=10):
    """Barras agrupadas: abundancia de cada género del catálogo en cada muestra."""
    juntas = pd.concat([t.assign(etiqueta=e) for t, e in zip(tablas, etiquetas)])
    juntas = juntas[juntas["tipo"] != "otros"]
    orden = (juntas.groupby("genero")["abundancia_relativa"].max()
                   .sort_values(ascending=False).head(maximo).index.tolist())
    tipos = juntas.drop_duplicates("genero").set_index("genero")["tipo"]

    figura, ax = plt.subplots(figsize=(9, 0.55 * len(orden) + 1.5))
    alto = 0.8 / len(tablas)
    for j, (tabla, etiqueta) in enumerate(zip(tablas, etiquetas)):
        valores = tabla.set_index("genero")["abundancia_relativa"].reindex(orden).fillna(0)
        posiciones = [i + j * alto for i in range(len(orden))]
        ax.barh(posiciones, valores, height=alto, label=etiqueta,
                color=COLORES_MUESTRAS[j % len(COLORES_MUESTRAS)])
        for p, v in zip(posiciones, valores):
            if v > 0:
                ax.text(v + 0.2, p, f"{v:.1f} %", va="center", fontsize=8, color="#4A524D")
    ax.set_yticks([i + alto * (len(tablas) - 1) / 2 for i in range(len(orden))])
    ax.set_yticklabels([f"{g}  ({NOMBRES_TIPO.get(tipos.get(g), 'Neutro')})" for g in orden],
                       fontstyle="italic")
    for etiqueta_y, genero in zip(ax.get_yticklabels(), orden):
        etiqueta_y.set_color(COLORES.get(tipos.get(genero), "#4A524D"))
    ax.invert_yaxis()
    ax.set_xlabel("% de la muestra")
    ax.legend(frameon=False, loc="lower right")
    estilo(ax)
    return a_base64(figura)


def grafico_clave(tablas, etiquetas, aliado="Trichoderma", amenaza="Fusarium"):
    """El hallazgo clave: el principal aliado frente a la principal amenaza."""
    figura, ax = plt.subplots(figsize=(7, 3.6))
    ancho = 0.35
    x = range(len(tablas))
    for desplazamiento, genero, color in [(-ancho / 2, aliado, COLORES["aliado"]),
                                          (ancho / 2, amenaza, COLORES["amenaza"])]:
        valores = [t.set_index("genero")["abundancia_relativa"].get(genero, 0) for t in tablas]
        barras = ax.bar([i + desplazamiento for i in x], valores, ancho, color=color,
                        label=f"{genero} ({'aliado' if genero == aliado else 'amenaza'})")
        ax.bar_label(barras, fmt="%.1f %%", fontsize=9, padding=2)
    ax.set_xticks(list(x))
    ax.set_xticklabels(etiquetas)
    ax.set_ylabel("% de la muestra")
    ax.legend(frameon=False)
    estilo(ax)
    return a_base64(figura)


# ------------------------------------------------------------
# 4. INFORMES
# ------------------------------------------------------------

def etiqueta_muestra(nombre, datos):
    """Nombre corto para los gráficos, por ejemplo 'SRR15166799 · Maracuyá amarillo'."""
    variedad = datos.get(nombre, {}).get("variedad", "")
    return f"{nombre}\n{variedad}" if variedad else nombre


def interpretar(tablas, etiquetas):
    """Frases automáticas para explicar la comparación."""
    frases = []
    aliados = [(balance(t)["aliado"], e) for t, e in zip(tablas, etiquetas)]
    amenazas = [(balance(t)["amenaza"], e) for t, e in zip(tablas, etiquetas)]
    mas_aliados, menos_aliados = max(aliados), min(aliados)
    mas_amenazas, menos_amenazas = max(amenazas), min(amenazas)
    if mas_aliados[1] != menos_aliados[1]:
        frases.append(f"La muestra {mas_aliados[1]} tiene más microorganismos aliados "
                      f"({mas_aliados[0]:.1f} %) que {menos_aliados[1]} ({menos_aliados[0]:.1f} %).")
    if mas_amenazas[1] != menos_amenazas[1]:
        frases.append(f"La muestra {mas_amenazas[1]} tiene más amenazas "
                      f"({mas_amenazas[0]:.1f} %) que {menos_amenazas[1]} ({menos_amenazas[0]:.1f} %).")
    if mas_aliados[1] == menos_amenazas[1] and len(tablas) > 1:
        frases.append(f"En la muestra {mas_aliados[1]}, el suelo alrededor de la raíz parece "
                      "más protegido: más aliados y menos amenazas.")
    return frases


def generar_comparacion(tablas, nombres, datos, carpeta_plantillas="templates"):
    """Arma el informe HTML que compara varias muestras."""
    etiquetas = [etiqueta_muestra(n, datos) for n in nombres]
    etiquetas_cortas = [e.replace("\n", " · ") for e in etiquetas]
    resumen = []
    for tabla, nombre in zip(tablas, nombres):
        semaforo = calcular_semaforo(tabla)
        b = balance(tabla)
        resumen.append({"muestra": nombre,
                        "variedad": datos.get(nombre, {}).get("variedad", "No indicada"),
                        "nivel": semaforo["nivel"], "color": semaforo["color"],
                        "aliados": b["aliado"], "amenazas": b["amenaza"],
                        "otros": b["otros"]})
    entorno = Environment(loader=FileSystemLoader(carpeta_plantillas), autoescape=True)
    entorno.globals.update(marca=marca)
    plantilla = entorno.get_template("comparacion.html")
    return plantilla.render(
        fecha=date.today().strftime("%d/%m/%Y"), resumen=resumen,
        frases=interpretar(tablas, etiquetas_cortas),
        img_balance=grafico_balance(tablas, etiquetas),
        img_generos=grafico_generos(tablas, etiquetas_cortas),
        img_clave=grafico_clave(tablas, etiquetas),
    )


# ------------------------------------------------------------
# 5. EJECUTAR EL PROGRAMA
# ------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Genera las fichas del maracuyá.")
    parser.add_argument("archivos", nargs="*", help="CSV de resultados (por defecto, todos)")
    parser.add_argument("--datos", default="datos_muestras.csv",
                        help="CSV opcional con los datos de la finca de cada muestra")
    argumentos = parser.parse_args()

    rutas = [Path(a) for a in argumentos.archivos] or sorted(
        CARPETA_RESULTADOS.glob("*_resultados.csv"))
    if not rutas:
        print("No se encontraron archivos de resultados en la carpeta 'resultados'.")
        return

    fichas = cargar_fichas(RUTA_FICHAS)
    datos = leer_datos_muestras(argumentos.datos)
    CARPETA_REPORTES.mkdir(exist_ok=True)

    tablas, nombres = [], []
    for ruta in rutas:
        crudo = leer_csv_robusto(ruta)
        nombre = str(crudo["muestra"].iloc[0])
        tabla = clasificar(crudo, fichas)

        tabla.drop(columns=["tipo", "problema"]).to_csv(
            CARPETA_REPORTES / f"clasificado_{nombre}.csv", index=False, encoding="utf-8-sig")
        datos_muestra = {k: str(v) for k, v in datos.get(nombre, {}).items() if k != "muestra"}
        guardar_reporte(generar_reporte(crudo, datos_muestra, ruta_fichas=RUTA_FICHAS),
                        CARPETA_REPORTES / f"ficha_{nombre}.html")
        print(f"Ficha del agricultor: {CARPETA_REPORTES / f'ficha_{nombre}.html'}")
        tablas.append(tabla)
        nombres.append(nombre)

    if len(tablas) > 1:
        guardar_reporte(generar_comparacion(tablas, nombres, datos),
                        CARPETA_REPORTES / "comparacion_muestras.html")
        print(f"Comparación: {CARPETA_REPORTES / 'comparacion_muestras.html'}")

    print("\nListo. Abra los archivos .html con doble clic para verlos en el navegador.")


if __name__ == "__main__":
    main()
