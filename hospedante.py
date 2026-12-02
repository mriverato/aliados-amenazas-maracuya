"""
hospedante.py
Identificación de la planta hospedante con los códigos de barras de ADN
de cloroplasto recomendados por el CBOL: rbcL y matK.

Entrada: secuencias Sanger (FASTA o cromatogramas .ab1) de rbcL y/o matK.
Salida: la especie (o el género) más probable, su identidad y una
comparación con la variedad que declaró el laboratorio.

Qué se puede afirmar:
  - Passiflora edulis frente a P. ligularis (granadilla), P. tripartita
    (curuba) o P. quadrangularis (badea): sí, si matK lo resuelve.
  - Maracuyá amarillo frente a gulupa: NO. Son formas de la misma especie
    (P. edulis f. flavicarpa y P. edulis f. edulis) y sus secuencias de
    rbcL y matK son prácticamente idénticas.
"""
import io
import subprocess
from pathlib import Path

import pandas as pd
from Bio import SeqIO

BASE_HOSPEDANTE = "referencias/blastdb/hospedante_ref"
FASTA_HOSPEDANTE = Path("referencias/procesadas/hospedante.fasta.gz")

# Umbrales más estrictos que los de microorganismos: aquí se afirma especie
IDENTIDAD_ESPECIE = 99.0       # %
IDENTIDAD_GENERO = 97.0        # %
COBERTURA_MINIMA = 90.0        # % de la secuencia alineada
EMPATE = 0.5                   # especies a menos de 0,5 % del mejor acierto = empate
LONGITUD_MINIMA = 300          # pb alineadas, para no decidir con un pedacito

# Qué variedades del formulario corresponden a cada especie
ESPECIE_DE_VARIEDAD = {
    "Maracuyá amarillo": "Passiflora edulis",
    "Maracuyá morado": "Passiflora edulis",
    "Gulupa": "Passiflora edulis",
    "Granadilla": "Passiflora ligularis",
    "Curuba": "Passiflora tripartita",
    "Badea": "Passiflora quadrangularis",
}

COLUMNAS = ["consulta", "referencia", "identidad", "longitud", "evalue", "bitscore",
            "largo_consulta", "largo_referencia"]


def leer_secuencia(contenido, nombre_archivo):
    """
    Lee una secuencia Sanger subida como texto FASTA o como cromatograma .ab1.
    Del .ab1 se recortan los extremos de baja calidad (método de Mott).
    Devuelve la secuencia como texto en mayúsculas.
    """
    if nombre_archivo.lower().endswith(".ab1"):
        registro = SeqIO.read(io.BytesIO(contenido), "abi-trim")
    else:
        texto = contenido.decode("utf-8") if isinstance(contenido, bytes) else contenido
        if not texto.lstrip().startswith(">"):
            texto = ">secuencia\n" + texto            # texto plano sin encabezado
        registro = next(SeqIO.parse(io.StringIO(texto), "fasta"))
    return str(registro.seq).upper().replace("-", "")


def blast_hospedante(secuencia, marcador, carpeta, base=BASE_HOSPEDANTE):
    """Compara una secuencia contra la base de plantas y devuelve sus mejores aciertos."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    consulta = carpeta / f"hospedante_{marcador}.fasta"
    consulta.write_text(f">{marcador}\n{secuencia}\n", encoding="utf-8")
    salida = carpeta / f"hospedante_{marcador}.tsv"
    subprocess.run(["blastn", "-query", str(consulta), "-db", base,
                    "-outfmt", "6 qseqid sseqid pident length evalue bitscore qlen slen",
                    "-max_target_seqs", "500", "-out", str(salida)], check=True)
    if salida.stat().st_size == 0:
        return pd.DataFrame(columns=COLUMNAS + ["cobertura", "marcador_ref", "especie", "genero"])
    tabla = pd.read_csv(salida, sep="\t", names=COLUMNAS)
    # Cobertura sobre la secuencia MÁS CORTA de las dos. En GenBank muchas referencias
    # son parciales (solo la región del código de barras); si la cobertura se midiera
    # sobre la consulta, un gen completo nunca "cubriría" a una referencia parcial
    # aunque fueran idénticas, y ganaría otra especie solo por tener el gen completo.
    tabla["cobertura"] = (100 * tabla["longitud"]
                          / tabla[["largo_consulta", "largo_referencia"]].min(axis=1)).clip(upper=100).round(1)
    tabla = tabla[tabla["longitud"] >= LONGITUD_MINIMA]
    partes = tabla["referencia"].str.split("|", expand=True)
    tabla["marcador_ref"] = partes[1]
    tabla["especie"] = partes[2].str.replace("_", " ")
    tabla["genero"] = tabla["especie"].str.split().str[0]
    tabla = tabla[tabla["marcador_ref"] == marcador]
    # Una fila por especie: la de mayor IDENTIDAD (y, si empatan, la más larga).
    # Ordenar por puntaje (bitscore) favorecería a las referencias más largas,
    # no a las más parecidas.
    return (tabla.sort_values(["identidad", "longitud"], ascending=False)
                 .drop_duplicates("especie").reset_index(drop=True))


def interpretar(aciertos, marcador):
    """
    Decide hasta qué nivel se puede afirmar la identidad:
    especie, género o no concluyente. Si varias especies empatan, lo dice.
    """
    if aciertos.empty:
        return {"marcador": marcador, "nivel": "No concluyente", "taxon": "Sin coincidencias",
                "identidad": None, "cobertura": None, "empatadas": []}
    mejor = aciertos.iloc[0]
    if mejor["cobertura"] < COBERTURA_MINIMA or mejor["identidad"] < IDENTIDAD_GENERO:
        return {"marcador": marcador, "nivel": "No concluyente", "taxon": mejor["especie"],
                "identidad": mejor["identidad"], "cobertura": mejor["cobertura"], "empatadas": []}

    cercanas = aciertos[(aciertos["identidad"] >= mejor["identidad"] - EMPATE)
                        & (aciertos["cobertura"] >= COBERTURA_MINIMA)]
    especies = cercanas["especie"].tolist()
    generos = cercanas["genero"].unique().tolist()

    if mejor["identidad"] >= IDENTIDAD_ESPECIE and len(especies) == 1:
        nivel, taxon = "Especie", mejor["especie"]
    elif len(generos) == 1:
        nivel, taxon = "Género", f"{mejor['genero']} sp."
    else:
        nivel, taxon = "No concluyente", " / ".join(generos)
    return {"marcador": marcador, "nivel": nivel, "taxon": taxon,
            "identidad": float(mejor["identidad"]), "cobertura": float(mejor["cobertura"]),
            "empatadas": especies if len(especies) > 1 else []}


def combinar(resultados):
    """
    Combina rbcL y matK. rbcL suele confirmar el género y matK aporta la especie.
    Si los dos marcadores apuntan a géneros distintos, se advierte (posible
    contaminación o tubos intercambiados) en vez de dar un resultado.
    """
    validos = [r for r in resultados if r["nivel"] != "No concluyente"]
    if not validos:
        return {"nivel": "No concluyente", "taxon": "No fue posible identificar el hospedante",
                "advertencia": ""}
    generos = {r["taxon"].split()[0] for r in validos}
    if len(generos) > 1:
        return {"nivel": "No concluyente", "taxon": " / ".join(sorted(generos)),
                "advertencia": "rbcL y matK indican géneros distintos: revise posible contaminación "
                               "o intercambio de muestras."}
    a_especie = [r for r in validos if r["nivel"] == "Especie"]
    if len({r["taxon"] for r in a_especie}) > 1:
        return {"nivel": "Género", "taxon": f"{generos.pop()} sp.",
                "advertencia": "rbcL y matK indican especies distintas del mismo género."}
    elegido = a_especie[0] if a_especie else validos[0]
    return {"nivel": elegido["nivel"], "taxon": elegido["taxon"], "advertencia": ""}


def comparar_con_declarada(final, variedad):
    """Compara el hospedante detectado con la variedad que declaró el laboratorio."""
    esperada = ESPECIE_DE_VARIEDAD.get(variedad)
    if not esperada:
        return {"estado": "sin_referencia",
                "mensaje": f"No hay una especie de referencia para «{variedad}»."}
    genero_esperado = esperada.split()[0]
    if final["nivel"] == "Especie" and final["taxon"] == esperada:
        mensaje = f"Coincide con lo declarado: {variedad} es {esperada}."
        if esperada == "Passiflora edulis":
            mensaje += (" Estos marcadores no distinguen maracuyá amarillo, maracuyá morado ni gulupa, "
                        "porque son formas de la misma especie.")
        return {"estado": "coincide", "mensaje": mensaje}
    if final["nivel"] == "Especie":
        return {"estado": "discrepa",
                "mensaje": f"No coincide: se declaró {variedad} ({esperada}), pero la secuencia "
                           f"corresponde a {final['taxon']}. Revise la muestra."}
    if final["nivel"] == "Género" and final["taxon"].startswith(genero_esperado):
        return {"estado": "parcial",
                "mensaje": f"Confirma el género {genero_esperado}, pero no alcanza para confirmar "
                           f"la especie {esperada}."}
    return {"estado": "no_concluyente",
            "mensaje": "El resultado no permite comparar con la variedad declarada."}


def identificar_hospedante(secuencias, variedad, carpeta="resultados/temporales"):
    """
    Función principal.
    secuencias: diccionario {"rbcL": texto, "matK": texto} (puede faltar uno).
    Devuelve los resultados por marcador, el resultado combinado, la comparación
    con la variedad declarada y la tabla de aciertos.
    """
    por_marcador, tablas = [], []
    for marcador, secuencia in secuencias.items():
        if not secuencia:
            continue
        aciertos = blast_hospedante(secuencia, marcador, carpeta)
        por_marcador.append(interpretar(aciertos, marcador))
        tablas.append(aciertos.head(5).assign(marcador=marcador))
    final = combinar(por_marcador)
    comparacion = comparar_con_declarada(final, variedad)
    tabla = pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame()
    return {"por_marcador": por_marcador, "final": final,
            "comparacion": comparacion, "aciertos": tabla}
