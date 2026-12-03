
import gzip
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import estilo
import marca
from ficha_maracuya import (clasificar, generar_comparacion, leer_csv_robusto,
                            leer_datos_muestras)
from historial import guardar_en_historial, leer_historial, patrones
import hospedante
from reporte import FILAS_OTROS, calcular_semaforo, cargar_fichas, generar_reporte

CARPETA_SUBIDAS = Path("muestras/subidas")
CARPETA_RESULTADOS = Path("resultados")
BASE_BLAST = Path("referencias/blastdb/maracuya_ref")
FASTA_COMPRIMIDO = Path("referencias/procesadas/base_conjunta.fasta.gz")
RUTA_FICHAS = "referencias/fichas_generos.csv"

PAGINAS = ["Inicio", "Análisis de muestras", "Hospedante", "Informes", "Comparación",
           "Historial y patrones", "Metodología"]
ICONOS_MENU = {"Inicio": "◐", "Análisis de muestras": "⌬", "Hospedante": "❦", "Informes": "▤",
               "Comparación": "⇄", "Historial y patrones": "◷", "Metodología": "ⓘ"}
NOMBRES_TIPO = {"aliado": "Posible aliado", "amenaza": "Posible amenaza", "mixto": "Mixto",
                "inocuidad": "Inocuidad", "neutro": "Neutro", "otros": "Fuera del catálogo"}

st.set_page_config(page_title=f"{marca.MARCA} · {marca.NOMBRE}", page_icon="🧬",
                   layout="wide", initial_sidebar_state="expanded")
st.markdown(estilo.CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Funciones de apoyo (sin cambios en la lógica)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Preparando la base de referencia (solo la primera vez)...")
def preparar_base():
    """En el servidor construye la base de BLAST una sola vez; en el computador ya existe."""
    if list(BASE_BLAST.parent.glob(BASE_BLAST.name + ".n*")):
        return "La base ya existe"
    BASE_BLAST.parent.mkdir(parents=True, exist_ok=True)
    fasta = FASTA_COMPRIMIDO.with_suffix("")
    with gzip.open(FASTA_COMPRIMIDO, "rb") as origen, open(fasta, "wb") as destino:
        shutil.copyfileobj(origen, destino)
    subprocess.run(["makeblastdb", "-in", str(fasta), "-dbtype", "nucl",
                    "-out", str(BASE_BLAST)], check=True, capture_output=True)
    return "Base construida"


@st.cache_resource(show_spinner="Preparando la base de plantas (solo la primera vez)...")
def preparar_base_hospedante():
    """Igual que preparar_base, para la base de rbcL y matK de plantas."""
    base = Path(hospedante.BASE_HOSPEDANTE)
    if list(base.parent.glob(base.name + ".n*")):
        return True
    if not hospedante.FASTA_HOSPEDANTE.exists():
        return False
    base.parent.mkdir(parents=True, exist_ok=True)
    fasta = hospedante.FASTA_HOSPEDANTE.with_suffix("")
    with gzip.open(hospedante.FASTA_HOSPEDANTE, "rb") as origen, open(fasta, "wb") as destino:
        shutil.copyfileobj(origen, destino)
    subprocess.run(["makeblastdb", "-in", str(fasta), "-dbtype", "nucl",
                    "-out", str(base)], check=True, capture_output=True)
    return True


def nombre_seguro(texto):
    """Convierte un texto en un nombre de archivo sin espacios ni símbolos."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", texto).strip("_") or "muestra"


def html(texto):
    st.markdown(texto, unsafe_allow_html=True)


def ir_a(pagina):
    st.session_state["pagina"] = pagina


def elegir_marcador(clave):
    """Selección del marcador como botones (o círculos en versiones antiguas de Streamlit)."""
    formato = lambda m: "ITS · hongos" if m == "ITS" else "16S · bacterias"
    if hasattr(st, "segmented_control"):
        valor = st.segmented_control("Marcador", ["ITS", "16S"], default="ITS", key=clave,
                                     format_func=formato, label_visibility="collapsed")
        return valor or "ITS"
    return st.radio("Marcador", ["ITS", "16S"], horizontal=True, key=clave, format_func=formato,
                    label_visibility="collapsed")


def formulario_datos(clave):
    """Metadatos de la finca y la muestra (los mismos campos de siempre)."""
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


def mostrar_html(contenido, alto):
    if hasattr(st, "iframe"):
        st.iframe(contenido, height=alto)
    else:
        components.html(contenido, height=alto, scrolling=True)


# ---------------------------------------------------------------------------
# Panel de resultados (solo muestra datos reales de la tabla de resultados)
# ---------------------------------------------------------------------------
def panel_resultados(resultados, resumen=None):
    fichas = cargar_fichas(RUTA_FICHAS)
    tabla = resultados.merge(fichas[["genero", "tipo"]], on="genero", how="left")
    tabla.loc[tabla["genero"].isin(FILAS_OTROS), "tipo"] = "otros"
    tabla["tipo"] = tabla["tipo"].fillna("neutro")
    tabla["clase"] = tabla["tipo"].map(NOMBRES_TIPO)
    detectados = tabla[tabla["tipo"] != "otros"].sort_values("abundancia_relativa", ascending=False)
    semaforo = calcular_semaforo(detectados)
    asignado = 100 - tabla.loc[tabla["tipo"] == "otros", "abundancia_relativa"].sum()
    resumen = resumen or {}

    primera = ((f"{resumen['lecturas_totales']:,}".replace(",", " "), "Lecturas en el archivo")
               if resumen.get("lecturas_totales") else (len(detectados), "Géneros del catálogo identificados"))
    html(estilo.metricas([
        (primera[0], primera[1], False),
        (f"{int(resultados['n_lecturas'].sum()):,}".replace(",", " "), "Lecturas analizadas con BLAST", False),
        (f"{asignado:.1f} %", "Lecturas asignadas al catálogo", False),
        (semaforo["nivel"], "Nivel de riesgo (semáforo)", True),
    ]))

    colores = alt.Scale(domain=list(NOMBRES_TIPO.values()),
                        range=[marca.TIPOS[t] for t in NOMBRES_TIPO])
    izquierda, derecha = st.columns([1.6, 1])
    with izquierda.container(border=True):
        html(estilo.tarjeta("Abundancia relativa por género",
                            "Géneros del catálogo identificados en la muestra (% de las lecturas analizadas)."))
        grafico = (alt.Chart(detectados).mark_bar(cornerRadiusEnd=3, height=16)
                   .encode(x=alt.X("abundancia_relativa:Q", title="% de lecturas"),
                           y=alt.Y("genero:N", sort="-x", title=None,
                                   axis=alt.Axis(labelFontStyle="italic", labelFontSize=12,
                                                 labelOverlap=False, labelLimit=180)),
                           color=alt.Color("clase:N", scale=colores, legend=None),
                           tooltip=[alt.Tooltip("genero:N", title="Género"),
                                    alt.Tooltip("clase:N", title="Clasificación"),
                                    alt.Tooltip("n_lecturas:Q", title="Lecturas"),
                                    alt.Tooltip("abundancia_relativa:Q", title="%", format=".2f")])
                   .properties(height=max(160, 34 * len(detectados))))
        st.altair_chart(grafico, use_container_width=True)
        html(estilo.leyenda())
    with derecha.container(border=True):
        html(estilo.tarjeta("Composición funcional", "Toda la muestra (100 %), agrupada por clasificación."))
        composicion = tabla.groupby("clase", as_index=False)["abundancia_relativa"].sum()
        dona = (alt.Chart(composicion).mark_arc(innerRadius=62, outerRadius=100)
                .encode(theta="abundancia_relativa:Q",
                        color=alt.Color("clase:N", scale=colores,
                                        legend=alt.Legend(title=None, orient="bottom", columns=2)),
                        tooltip=[alt.Tooltip("clase:N", title="Clasificación"),
                                 alt.Tooltip("abundancia_relativa:Q", title="%", format=".1f")])
                .properties(height=300))
        st.altair_chart(dona, use_container_width=True)

    with st.container(border=True):
        html(estilo.tarjeta("Tabla de resultados", "Clasificación preliminar a nivel de género."))
        vista = tabla[["genero", "clase", "n_lecturas", "abundancia_relativa", "origen"]].fillna("").rename(
            columns={"genero": "Género", "clase": "Clasificación", "n_lecturas": "Lecturas",
                     "abundancia_relativa": "Abundancia (%)", "origen": "Puede provenir de"})
        st.dataframe(vista, hide_index=True, use_container_width=True,
                     column_config={"Abundancia (%)": st.column_config.ProgressColumn(
                         "Abundancia (%)", min_value=0, max_value=100, format="%.2f")})
    html(estilo.aviso("Las clasificaciones son <b>posibles</b> aliados y amenazas según la función conocida de "
                      "cada género. La identificación es a nivel de género y no confirma especies, cepas ni "
                      "enfermedad: los resultados deben validarse en campo y en laboratorio."))


def bloque_informe(contenido, resultados, nombre):
    with st.container(border=True):
        html(estilo.tarjeta("Informe para el agricultor",
                            "Use el botón verde «Guardar como PDF» dentro del informe, o descárguelo en HTML."))
        c1, c2 = st.columns(2)
        c1.download_button("Descargar informe (HTML)", contenido, file_name=f"informe_{nombre}.html",
                           mime="text/html", use_container_width=True)
        c2.download_button("Descargar resultados (CSV)", resultados.to_csv(index=False).encode("utf-8"),
                           file_name=f"resultados_{nombre}.csv", mime="text/csv",
                           use_container_width=True)
        mostrar_html(contenido, 3400)


# ---------------------------------------------------------------------------
# Barra lateral
# ---------------------------------------------------------------------------
with st.sidebar:
    html(estilo.lateral())
    pagina = st.radio("Navegación", PAGINAS, key="pagina", label_visibility="collapsed",
                      format_func=lambda p: f"{ICONOS_MENU[p]}   {p}")
    html(estilo.pie_lateral())


# ---------------------------------------------------------------------------
# Inicio
# ---------------------------------------------------------------------------
if pagina == "Inicio":
    html(estilo.portada())
    c1, c2, _ = st.columns([1, 1, 3])
    c1.button("Iniciar análisis", type="primary", on_click=ir_a, args=("Análisis de muestras",),
              use_container_width=True)
    c2.button("Ver un informe", on_click=ir_a, args=("Informes",), use_container_width=True)
    st.write("")
    html(estilo.encabezado("Qué hace", "Del archivo de secuencias al plan de manejo"))
    html(estilo.bloques())
    html(estilo.encabezado("Flujo de trabajo", "Cinco etapas automáticas"))
    html(estilo.flujo())


# ---------------------------------------------------------------------------
# Análisis de muestras
# ---------------------------------------------------------------------------
elif pagina == "Análisis de muestras":
    html(estilo.encabezado("Espacio de trabajo", "Análisis de muestras",
                           "Cargue el archivo de secuencias, indique el marcador y registre los datos de la muestra."))
    izquierda, derecha = st.columns([1.5, 1])
    with izquierda.container(border=True):
        html(estilo.tarjeta("1 · Archivo de secuencias",
                            "FASTQ (R1) o FASTA, sin comprimir o comprimido (.gz). En FASTQ se usa la "
                            "calidad de cada base para depurar las lecturas; un FASTA no la trae, así que "
                            "solo se filtra por longitud."))
        archivo = st.file_uploader("Archivo de secuencias", type=["fastq", "fq", "fasta", "fa", "fna", "fas", "gz"],
                                   label_visibility="collapsed")
    with derecha.container(border=True):
        html(estilo.tarjeta("2 · Marcador", "Cada archivo contiene un solo marcador."))
        marcador = elegir_marcador("marcador")
        nombre = st.text_input("Identificador de la muestra",
                               value=archivo.name.split("_")[0].split(".")[0] if archivo else "")

    with st.container(border=True):
        html(estilo.tarjeta("3 · Metadatos de la muestra", "Se incluyen en el informe."))
        datos = formulario_datos("analisis")
        autorizado = st.checkbox("Autorizo guardar los resultados de forma anónima (sin nombre de "
                                 "laboratorio, finca ni lote) para estudiar patrones del cultivo.")
        analizar = st.button("Ejecutar análisis", type="primary", disabled=archivo is None)

    if analizar:
        if shutil.which("blastn") is None:
            st.error("No se encontró BLAST en este computador. Instálelo y reinicie la aplicación.")
            st.stop()
        from analisis import analizar_muestra   # se importa aquí porque usa BLAST
        preparar_base()

        nombre = nombre_seguro(nombre)
        CARPETA_SUBIDAS.mkdir(parents=True, exist_ok=True)
        from analisis import formato_de
        extension = "." + formato_de(archivo.name) + (".gz" if archivo.name.lower().endswith(".gz") else "")
        ruta = CARPETA_SUBIDAS / f"{nombre}{extension}"
        ruta.write_bytes(archivo.getbuffer())

        with st.status("Analizando la muestra...", expanded=True) as estado:
            st.write("Depuración de lecturas · comparación con BLAST · conteo de géneros. "
                     "Puede tardar unos minutos.")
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
        st.session_state["analisis"] = (resultados, resumen, datos, nombre)
        if autorizado:
            numero = guardar_en_historial(resultados, datos, resumen)
            st.info(f"Resultados guardados en el historial (análisis n.º {numero}).")

    if "analisis" in st.session_state:
        resultados, resumen, datos_g, nombre_g = st.session_state["analisis"]
        html(estilo.encabezado("Resultados", f"Muestra {nombre_g}"))
        panel_resultados(resultados, resumen)
        bloque_informe(generar_reporte(resultados, datos_g, resumen), resultados, nombre_g)


# ---------------------------------------------------------------------------
# Informes
# ---------------------------------------------------------------------------
elif pagina == "Informes":
    html(estilo.encabezado("Informes", "Resultados e informes de muestras analizadas",
                           "Consulte los resultados de una muestra ya procesada y genere su informe, "
                           "sin volver a ejecutar BLAST."))
    disponibles = sorted(CARPETA_RESULTADOS.glob("*_resultados.csv"))
    if not disponibles:
        st.info("Todavía no hay muestras analizadas en la carpeta 'resultados'.")
    else:
        with st.container(border=True):
            elegido = st.selectbox("Muestra", disponibles,
                                   format_func=lambda r: r.name.replace("_resultados.csv", ""))
            with st.expander("Metadatos para el informe"):
                datos_ejemplo = formulario_datos("ejemplo")
            generar = st.button("Ver resultados e informe", type="primary")
        if generar:
            st.session_state["informe"] = (elegido, datos_ejemplo)
        if "informe" in st.session_state:
            elegido_g, datos_g = st.session_state["informe"]
            resultados = leer_csv_robusto(elegido_g)
            nombre_g = elegido_g.name.replace("_resultados.csv", "")
            html(estilo.encabezado("Resultados", f"Muestra {nombre_g}"))
            panel_resultados(resultados)
            bloque_informe(generar_reporte(resultados, datos_g), resultados, nombre_g)


# ---------------------------------------------------------------------------
# Comparación
# ---------------------------------------------------------------------------
elif pagina == "Comparación":
    html(estilo.encabezado("Comparación", "Comparar comunidades microbianas",
                           "Compare dos o más muestras, por ejemplo maracuyá amarillo frente a morado."))
    disponibles = sorted(CARPETA_RESULTADOS.glob("*_resultados.csv"))
    with st.container(border=True):
        elegidas = st.multiselect("Muestras", disponibles, default=disponibles[:2],
                                  format_func=lambda r: r.name.replace("_resultados.csv", ""))
        st.caption("La variedad de cada muestra se toma del archivo datos_muestras.csv, si existe.")
        comparar = st.button("Comparar muestras", type="primary", disabled=len(elegidas) < 2)
    if comparar:
        fichas = cargar_fichas(RUTA_FICHAS)
        tablas = [clasificar(leer_csv_robusto(r), fichas) for r in elegidas]
        nombres = [str(t["muestra"].iloc[0]) for t in tablas]
        contenido = generar_comparacion(tablas, nombres, leer_datos_muestras("datos_muestras.csv"))
        st.download_button("Descargar comparación (HTML)", contenido,
                           file_name="comparacion_muestras.html", mime="text/html")
        mostrar_html(contenido, 2800)


# ---------------------------------------------------------------------------
# Historial y patrones
# ---------------------------------------------------------------------------
elif pagina == "Historial y patrones":
    html(estilo.encabezado("Historial", "Historial y patrones",
                           "Cada análisis autorizado se registra de forma anónima. Con más muestras es posible "
                           "explorar tendencias según la variedad, el país o el estado de las plantas."))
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
        html(estilo.metricas([
            (len(muestras_h), "Análisis registrados", True),
            (muestras_h["pais"].replace("", pd.NA).nunique(), "Países", False),
            (muestras_h["variedad"].replace("", pd.NA).nunique(), "Variedades", False),
            (muestras_h["marcador"].nunique(), "Marcadores", False),
        ]))
        with st.container(border=True):
            html(estilo.tarjeta("Explorar patrones",
                                "Abundancia promedio de cada género según una variable de la muestra."))
            variables = {"variedad": "Variedad", "pais": "País", "estado": "Estado de las plantas",
                         "tejido": "Tipo de muestra", "nivel_riesgo": "Nivel de riesgo"}
            c1, c2 = st.columns([1, 2])
            por = c1.selectbox("Agrupar según", list(variables), format_func=variables.get)
            todos = sorted(set(resultados_h["genero"]) - FILAS_OTROS)
            sugeridos = [g for g in ["Trichoderma", "Fusarium"] if g in todos] or todos[:2]
            generos = c2.multiselect("Géneros", todos, default=sugeridos)
            if generos:
                tabla_p = patrones(muestras_h, resultados_h, por, generos)
                largo = tabla_p.drop(columns="n_muestras").reset_index().melt(
                    id_vars=por, var_name="genero", value_name="abundancia")
                tipos = cargar_fichas(RUTA_FICHAS).set_index("genero")["tipo"]
                largo["clase"] = largo["genero"].map(tipos).fillna("neutro").map(NOMBRES_TIPO)
                grafico = (alt.Chart(largo).mark_bar(cornerRadiusEnd=3)
                           .encode(y=alt.Y(f"{por}:N", title=None),
                                   x=alt.X("abundancia:Q", title="Abundancia promedio (%)"),
                                   yOffset="genero:N",
                                   color=alt.Color("genero:N", legend=alt.Legend(title=None, orient="bottom")),
                                   tooltip=["genero", "clase", alt.Tooltip("abundancia:Q", format=".2f")])
                           .properties(height=max(140, 40 * len(tabla_p) * len(generos) / 2)))
                st.altair_chart(grafico, use_container_width=True)
                st.dataframe(tabla_p, use_container_width=True)
                st.caption("n_muestras indica cuántos análisis respaldan cada promedio.")
        with st.expander("Ver todos los análisis registrados"):
            st.dataframe(muestras_h[["id_analisis", "muestra", "marcador", "pais", "variedad", "tejido",
                                     "estado", "nivel_riesgo", "pct_aliados", "pct_amenazas"]],
                         hide_index=True, use_container_width=True)
        html(estilo.aviso("Con pocas muestras los promedios son solo indicativos. En la versión publicada, el "
                          "historial se reinicia cuando el servidor se reinicia; guardarlo de forma permanente "
                          "requiere una base de datos en la nube (trabajo futuro)."))


# ---------------------------------------------------------------------------
# Hospedante (rbcL y matK)
# ---------------------------------------------------------------------------
elif pagina == "Hospedante":
    html(estilo.encabezado("Planta hospedante", "Identificación del hospedante",
                           "Confirma de qué planta viene la muestra con los códigos de barras de ADN de "
                           "cloroplasto rbcL y matK, secuenciados por Sanger."))
    with st.container(border=True):
        html(estilo.tarjeta("1 · Secuencias Sanger",
                            "Suba una o las dos. Se aceptan FASTA, texto o cromatogramas .ab1 "
                            "(los extremos de baja calidad se recortan solos)."))
        c1, c2 = st.columns(2)
        archivo_rbcl = c1.file_uploader("rbcL (≈ 550 pb)", type=["fasta", "fa", "fas", "txt", "ab1"],
                                        key="rbcl")
        archivo_matk = c2.file_uploader("matK (≈ 800 pb)", type=["fasta", "fa", "fas", "txt", "ab1"],
                                        key="matk")
        variedad = st.selectbox("Variedad declarada por el laboratorio",
                                list(hospedante.ESPECIE_DE_VARIEDAD))
        identificar = st.button("Identificar hospedante", type="primary",
                                disabled=not (archivo_rbcl or archivo_matk))

    if identificar:
        if shutil.which("blastn") is None:
            st.error("No se encontró BLAST en este computador. Instálelo y reinicie la aplicación.")
            st.stop()
        if not preparar_base_hospedante():
            st.error("Falta la base de plantas. Ejecute una vez «python construir_hospedante.py» "
                     "en un computador con internet y suba el archivo hospedante.fasta.gz.")
            st.stop()
        secuencias = {}
        try:
            for marcador, archivo in [("rbcL", archivo_rbcl), ("matK", archivo_matk)]:
                if archivo:
                    secuencias[marcador] = hospedante.leer_secuencia(archivo.getvalue(), archivo.name)
            st.session_state["hospedante"] = hospedante.identificar_hospedante(
                secuencias, variedad, carpeta="resultados/temporales")
        except Exception as error:
            st.error("No se pudo leer o analizar la secuencia.")
            st.exception(error)
            st.stop()

    if "hospedante" in st.session_state:
        r = st.session_state["hospedante"]
        final, comp = r["final"], r["comparacion"]
        html(estilo.metricas(
            [(final["taxon"], "Hospedante más probable", True), (final["nivel"], "Nivel de identificación", False)]
            + [(f"{p['identidad']:.1f} %" if p["identidad"] is not None else "—",
                f"Identidad con {p['marcador']}", False) for p in r["por_marcador"]]))
        avisos = {"coincide": st.success, "discrepa": st.error, "parcial": st.info}
        avisos.get(comp["estado"], st.warning)(comp["mensaje"])
        if final["advertencia"]:
            st.warning(final["advertencia"])
        for p in r["por_marcador"]:
            if p["empatadas"]:
                st.caption(f"{p['marcador']}: estas especies tienen identidades casi iguales y el marcador no "
                           f"las separa: {', '.join(p['empatadas'])}.")
        if not r["aciertos"].empty:
            with st.container(border=True):
                html(estilo.tarjeta("Mejores coincidencias en BLAST", "Hasta cinco especies por marcador."))
                vista = r["aciertos"][["marcador", "especie", "identidad", "longitud", "cobertura", "evalue"]].rename(
                    columns={"marcador": "Marcador", "especie": "Especie", "identidad": "Identidad (%)",
                             "longitud": "pb alineadas", "cobertura": "Cobertura (%)", "evalue": "E-value"})
                st.dataframe(vista, hide_index=True, use_container_width=True)
                st.download_button("Descargar coincidencias (CSV)",
                                   vista.to_csv(index=False).encode("utf-8"),
                                   file_name="hospedante_coincidencias.csv", mime="text/csv")
    html(estilo.aviso("rbcL suele confirmar el género y matK aporta la especie. Ninguno de los dos distingue "
                      "maracuyá amarillo, maracuyá morado y gulupa, porque son formas de la misma especie "
                      "(<i>Passiflora edulis</i>); para eso se necesitarían marcadores como microsatélites."))


# ---------------------------------------------------------------------------
# Metodología
# ---------------------------------------------------------------------------
else:
    html(estilo.encabezado("Metodología", "Cómo funciona " + marca.MARCA,
                           "De la secuencia al plan de manejo, en cinco etapas automáticas."))
    html(estilo.flujo())
    c1, c2 = st.columns(2)
    with c1.container(border=True):
        html(estilo.tarjeta("Fuentes de referencia"))
        st.markdown("""
- **UNITE 10.2** (eucariotas, con *singletons*): secuencias ITS de hongos y oomicetos.
- **SILVA 144** (SSU Ref NR99): secuencias 16S de bacterias, sin mitocondrias ni cloroplastos.
- **EPPO Global Database** (API v2): plagas registradas en *Passiflora edulis* y listas de cuarentena
  de las organizaciones regionales de protección de plantas.
- Base de referencia propia filtrada a los géneros del catálogo; umbrales de BLAST: identidad ≥ 97 %,
  cobertura ≥ 80 %, E-value ≤ 1e-10.
""")
    with c2.container(border=True):
        html(estilo.tarjeta("Validación y limitaciones"))
        st.markdown("""
- **Validación:** con datos públicos de rizosfera de maracuyá, la plataforma reproduce el hallazgo del
  estudio original: más *Trichoderma* en el maracuyá amarillo y más *Fusarium* en el morado.
- La identificación es a nivel de **género**: no distingue especies ni cepas.
- Con 16S e ITS **no** se detectan virus ni nematodos.
- Un microorganismo fuera del catálogo no debe considerarse automáticamente inocuo.
- Las recomendaciones provienen de manuales del ICA y de Corpoica (Agrosavia) y deben adaptarse a cada
  finca con un ingeniero agrónomo.
- **Hospedante:** rbcL y matK no separan maracuyá amarillo, maracuyá morado y gulupa (misma especie).
""")
    c3, c4 = st.columns(2)
    with c3.container(border=True):
        html(estilo.tarjeta("Identificación del hospedante"))
        st.markdown("""
- Códigos de barras de plantas del CBOL: **rbcL** (≈ 550 pb, confirma el género) y **matK**
  (≈ 800 pb, aporta la especie), secuenciados por Sanger.
- Cebadores: rbcLa-F `ATGTCACCACAAACAGAGACTAAAGC` / rbcLa-R `GTAAAATCAAGTCCACCRCG`;
  matK-KIM-3F `CGTACAGTACTTTTGTGTTTACGAG` / matK-KIM-1R `ACCCAGTCCATCTGGAAATCTTGGTTC`.
- Base de GenBank con Passifloraceae y, como contexto, otras familias del lote.
- Umbrales: especie con identidad ≥ 99 % y cobertura ≥ 90 %; si varias especies quedan a menos de
  0,5 %, solo se informa el género. Si rbcL y matK no concuerdan, se advierte.
""")
    with c4.container(border=True):
        html(estilo.tarjeta("Fuentes de las recomendaciones"))
        fuentes = pd.read_csv("referencias/fuentes_recomendaciones.csv", encoding="utf-8")
        st.markdown("\n".join(f"- {f.referencia}" for f in fuentes.itertuples()))
