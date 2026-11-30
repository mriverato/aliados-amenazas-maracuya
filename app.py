"""
app.py
Página web de "Aliados y amenazas del maracuyá".

Para abrirla, en la Terminal de PyCharm (desde Proyecto_maracuya):
    streamlit run app.py
Se abre sola en el navegador, en http://localhost:8501
"""
import gzip
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from ficha_maracuya import (clasificar, generar_comparacion, leer_csv_robusto,
                            leer_datos_muestras)
from historial import guardar_en_historial, leer_historial, patrones
from reporte import cargar_fichas, generar_reporte

CARPETA_SUBIDAS = Path("muestras/subidas")
BASE_BLAST = Path("referencias/blastdb/maracuya_ref")
FASTA_COMPRIMIDO = Path("referencias/procesadas/base_conjunta.fasta.gz")
CARPETA_RESULTADOS = Path("resultados")

st.set_page_config(page_title="Aliados y amenazas del maracuyá", page_icon="🌱", layout="wide")

# ---------------------------------------------------------------------------
# Estilo visual
# ---------------------------------------------------------------------------
st.markdown("""
<style>
  .hero { background: #24473D; color: #fff; border-radius: 18px; padding: 34px 38px; margin-bottom: 22px; }
  .hero h1, .hero h1 span { color: #fff; margin: 0 0 6px; font-size: 38px; }
  .hero h1 .acento { color: #E9B82E; }
  .hero p { color: #DDE6D8; font-size: 18px; margin: 0; }
  .pasos { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 18px; }
  .paso { background: #F4F2EC; border-radius: 14px; padding: 16px 18px; }
  .paso b { display: block; color: #24473D; font-size: 17px; }
  .paso small { color: #2F6B4F; font-weight: 700; letter-spacing: 1px; }
  @media (max-width: 700px) { .pasos { grid-template-columns: 1fr; } }
</style>
<div class="hero">
  <h1>Aliados y <span class="acento">amenazas</span> del maracuyá</h1>
  <p>Suba la secuencia de su muestra y reciba un reporte claro para el agricultor:
     qué microorganismos hay, cuáles ayudan, cuáles dañan y qué hacer.</p>
</div>
<div class="pasos">
  <div class="paso"><small>PASO 1</small><b>Suba la secuencia</b>Archivo FASTQ de 16S (bacterias) o ITS (hongos).</div>
  <div class="paso"><small>PASO 2</small><b>Complete los datos</b>Finca, variedad y estado de las plantas.</div>
  <div class="paso"><small>PASO 3</small><b>Reciba el reporte</b>Semáforo de riesgo, aliados, amenazas y plan de manejo.</div>
</div>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Funciones de la página
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Preparando la base de referencia (solo la primera vez)...")
def preparar_base():
    """
    En el servidor de internet la base de BLAST no existe al principio:
    se construye una sola vez a partir del FASTA comprimido del repositorio.
    En el computador local ya existe, así que no hace nada.
    """
    if list(BASE_BLAST.parent.glob(BASE_BLAST.name + ".n*")):
        return "La base ya existe"
    BASE_BLAST.parent.mkdir(parents=True, exist_ok=True)
    fasta = FASTA_COMPRIMIDO.with_suffix("")             # base_conjunta.fasta
    with gzip.open(FASTA_COMPRIMIDO, "rb") as origen, open(fasta, "wb") as destino:
        shutil.copyfileobj(origen, destino)
    subprocess.run(["makeblastdb", "-in", str(fasta), "-dbtype", "nucl",
                    "-out", str(BASE_BLAST)], check=True, capture_output=True)
    return "Base construida"


def nombre_seguro(texto):
    """Convierte un texto en un nombre de archivo sin espacios ni símbolos."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", texto).strip("_") or "muestra"


def formulario_datos(clave):
    """Pide los datos de la finca y la muestra. 'clave' evita choques entre pestañas."""
    c1, c2, c3 = st.columns(3)
    datos = {
        "laboratorio": c1.text_input("Laboratorio", key=f"lab_{clave}"),
        "finca": c2.text_input("Finca", key=f"finca_{clave}"),
        "lote": c3.text_input("Lote", key=f"lote_{clave}"),
        "pais": c1.text_input("País", key=f"pais_{clave}"),
        "variedad": c2.selectbox("Variedad", ["Maracuyá amarillo", "Maracuyá morado", "Gulupa",
                                              "Granadilla", "Otra"], key=f"var_{clave}"),
        "tejido": c3.selectbox("Tipo de muestra", ["Rizosfera", "Raíz", "Fruto", "Suelo"],
                               key=f"tej_{clave}"),
        "fecha": c1.date_input("Fecha de muestreo", value=date.today(),
                               key=f"fecha_{clave}").strftime("%d/%m/%Y"),
        "estado": c2.selectbox("Estado de las plantas", ["Sanas", "Con marchitez",
                               "Con manchas en hojas o frutos", "Otro"], key=f"est_{clave}"),
        "condiciones": c3.text_input("Condiciones del lote",
                                     placeholder="Ej.: suelo encharcado, 5 años de cultivo",
                                     key=f"cond_{clave}"),
    }
    if not datos["condiciones"]:
        datos["condiciones"] = "Revise drenaje, humedad y años de cultivo continuo"
    return datos


def mostrar_reporte(html, resultados, nombre):
    """Muestra el reporte en la página y ofrece descargarlo."""
    st.success("¡Reporte listo! Use el botón verde «Guardar como PDF» del reporte, o descárguelo en HTML.")
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ Descargar reporte (HTML)", html, file_name=f"reporte_{nombre}.html",
                       mime="text/html", use_container_width=True)
    c2.download_button("⬇️ Descargar resultados (CSV)", resultados.to_csv(index=False).encode("utf-8"),
                       file_name=f"resultados_{nombre}.csv", mime="text/csv",
                       use_container_width=True)
    if hasattr(st, "iframe"):            # versiones nuevas de Streamlit
        st.iframe(html, height=3400)
    else:                                # versiones anteriores
        components.html(html, height=3400, scrolling=True)


# ---------------------------------------------------------------------------
# Pestañas
# ---------------------------------------------------------------------------
pestana_analisis, pestana_ejemplo, pestana_comparar, pestana_historial, pestana_info = st.tabs(
    ["🔬 Analizar una muestra", "📄 Ver un ejemplo", "📊 Comparar muestras",
     "📚 Historial y patrones", "ℹ️ Cómo funciona"])

with pestana_analisis:
    st.subheader("1. Suba la secuencia")
    archivo = st.file_uploader("Archivo FASTQ (R1). Se aceptan archivos comprimidos (.gz).",
                               type=["fastq", "fq", "gz"])
    marcador = st.radio("¿Qué se secuenció?", ["ITS", "16S"], horizontal=True,
                        format_func=lambda m: "ITS · hongos" if m == "ITS" else "16S · bacterias")
    nombre = st.text_input("Nombre de la muestra",
                           value=archivo.name.split("_")[0].split(".")[0] if archivo else "")

    st.subheader("2. Complete los datos")
    datos = formulario_datos("analisis")

    st.subheader("3. Reciba el reporte")
    autorizado = st.checkbox("Autorizo guardar los resultados de forma anónima (sin nombre de "
                             "laboratorio, finca ni lote) para estudiar patrones del cultivo.")
    if st.button("Analizar muestra", type="primary", disabled=archivo is None):
        if shutil.which("blastn") is None:
            st.error("No se encontró BLAST en este computador. Instálelo y reinicie la aplicación.")
            st.stop()
        from analisis import analizar_muestra   # se importa aquí porque usa BLAST
        preparar_base()

        nombre = nombre_seguro(nombre)
        CARPETA_SUBIDAS.mkdir(parents=True, exist_ok=True)
        extension = ".fastq.gz" if archivo.name.endswith(".gz") else ".fastq"
        ruta = CARPETA_SUBIDAS / f"{nombre}{extension}"
        ruta.write_bytes(archivo.getbuffer())

        with st.status("Analizando la muestra...", expanded=True) as estado:
            st.write("Limpiando las secuencias y comparándolas con la base de referencia. "
                     "Esto puede tardar unos minutos.")
            try:
                resultados, resumen = analizar_muestra(str(ruta), marcador, nombre)
            except Exception as error:
                estado.update(label="Ocurrió un error", state="error")
                st.exception(error)
                st.stop()
            estado.update(label="Análisis terminado", state="complete")

        CARPETA_RESULTADOS.mkdir(exist_ok=True)
        resultados.to_csv(CARPETA_RESULTADOS / f"{nombre}_resultados.csv", index=False,
                          encoding="utf-8")
        st.session_state["reporte"] = (generar_reporte(resultados, datos, resumen),
                                       resultados, nombre)
        if autorizado:
            numero = guardar_en_historial(resultados, datos, resumen)
            st.info(f"Resultados guardados en el historial (análisis n.º {numero}). ¡Gracias!")

    if "reporte" in st.session_state:
        mostrar_reporte(*st.session_state["reporte"])

with pestana_ejemplo:
    st.write("Genere el reporte de una muestra que ya fue analizada, sin volver a correr BLAST.")
    disponibles = sorted(CARPETA_RESULTADOS.glob("*_resultados.csv"))
    if not disponibles:
        st.info("Todavía no hay muestras analizadas en la carpeta 'resultados'.")
    else:
        elegido = st.selectbox("Muestra", disponibles,
                               format_func=lambda r: r.name.replace("_resultados.csv", ""))
        datos_ejemplo = formulario_datos("ejemplo")
        if st.button("Generar reporte", type="primary"):
            resultados = leer_csv_robusto(elegido)
            html = generar_reporte(resultados, datos_ejemplo)
            mostrar_reporte(html, resultados, elegido.name.replace("_resultados.csv", ""))

with pestana_comparar:
    st.write("Compare dos o más muestras ya analizadas, por ejemplo maracuyá amarillo frente a morado.")
    disponibles = sorted(CARPETA_RESULTADOS.glob("*_resultados.csv"))
    elegidas = st.multiselect("Muestras", disponibles, default=disponibles[:2],
                              format_func=lambda r: r.name.replace("_resultados.csv", ""))
    st.caption("La variedad de cada muestra se toma del archivo datos_muestras.csv, si existe.")
    if st.button("Comparar", type="primary", disabled=len(elegidas) < 2):
        fichas = cargar_fichas("referencias/fichas_generos.csv")
        tablas = [clasificar(leer_csv_robusto(r), fichas) for r in elegidas]
        nombres = [str(t["muestra"].iloc[0]) for t in tablas]
        html = generar_comparacion(tablas, nombres, leer_datos_muestras("datos_muestras.csv"))
        st.download_button("⬇️ Descargar comparación (HTML)", html,
                           file_name="comparacion_muestras.html", mime="text/html")
        if hasattr(st, "iframe"):
            st.iframe(html, height=2800)
        else:
            components.html(html, height=2800, scrolling=True)

with pestana_historial:
    st.write("Cada análisis autorizado se guarda en la base de datos. Con muchas muestras se pueden "
             "buscar patrones: por ejemplo, qué microorganismos son más comunes según la variedad, "
             "el país o el estado de las plantas.")
    muestras_h, resultados_h = leer_historial()

    if st.button("Agregar al historial las muestras de ejemplo"):
        datos_ej = leer_datos_muestras("datos_muestras.csv")
        ya_guardadas = set(muestras_h["muestra"]) if not muestras_h.empty else set()
        agregadas = 0
        for ruta in sorted(CARPETA_RESULTADOS.glob("*_resultados.csv")):
            tabla = leer_csv_robusto(ruta)
            muestra = str(tabla["muestra"].iloc[0])
            if muestra not in ya_guardadas:
                guardar_en_historial(tabla, {k: str(v) for k, v in datos_ej.get(muestra, {}).items()})
                agregadas += 1
        st.success(f"Se agregaron {agregadas} muestras al historial.")
        muestras_h, resultados_h = leer_historial()

    if muestras_h.empty:
        st.info("Todavía no hay análisis en el historial.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Análisis guardados", len(muestras_h))
        c2.metric("Países", muestras_h["pais"].replace("", pd.NA).nunique())
        c3.metric("Variedades", muestras_h["variedad"].replace("", pd.NA).nunique())

        st.markdown("**Muestras en el historial**")
        st.dataframe(muestras_h[["id_analisis", "muestra", "marcador", "pais", "variedad", "tejido",
                                 "estado", "nivel_riesgo", "pct_aliados", "pct_amenazas"]],
                     hide_index=True, use_container_width=True)

        st.markdown("**Buscar patrones**")
        variables = {"variedad": "Variedad", "pais": "País", "estado": "Estado de las plantas",
                     "tejido": "Tipo de muestra", "nivel_riesgo": "Nivel de riesgo"}
        por = st.selectbox("Comparar según", list(variables), format_func=variables.get)
        todos = sorted(set(resultados_h["genero"]) - {"Sin clasificar", "Otros (fuera del catálogo)"})
        sugeridos = [g for g in ["Trichoderma", "Fusarium"] if g in todos] or todos[:2]
        generos = st.multiselect("Microorganismos", todos, default=sugeridos)
        if generos:
            tabla_p = patrones(muestras_h, resultados_h, por, generos)
            st.caption("Abundancia promedio (%) de cada microorganismo. "
                       "n_muestras indica cuántos análisis hay en cada grupo.")
            st.dataframe(tabla_p, use_container_width=True)
            try:
                st.bar_chart(tabla_p.drop(columns="n_muestras"), stack=False)
            except TypeError:                      # versiones antiguas de Streamlit
                st.bar_chart(tabla_p.drop(columns="n_muestras"))
        st.caption("Con pocas muestras los promedios son solo indicativos. En la versión publicada en "
                   "internet, el historial se reinicia cuando el servidor se reinicia; guardarlo de forma "
                   "permanente requiere una base de datos en la nube (trabajo futuro).")

with pestana_info:
    st.markdown("""
**¿Para quién es?** Para laboratorios, asistentes técnicos y entidades que ya tienen muestras
secuenciadas de cultivos de pasifloras. El reporte está escrito para que lo entienda el agricultor.

**¿Qué hace el programa?**
1. Limpia las secuencias y toma una muestra de 2000 lecturas.
2. Las compara con BLAST contra una base de referencia propia, construida con UNITE (hongos)
   y SILVA (bacterias), filtrada a los géneros de interés para el maracuyá.
3. Cuenta los microorganismos y los clasifica como aliados, amenazas, mixtos o de riesgo para la inocuidad.
4. Consulta las listas de cuarentena de las organizaciones regionales de protección de plantas (EPPO).
5. Genera el reporte con un semáforo de riesgo y un plan de manejo.

**Limitaciones:** la identificación es a nivel de género, no detecta virus ni nematodos, y las
recomendaciones son generales: deben validarse con un asistente técnico.
""")
