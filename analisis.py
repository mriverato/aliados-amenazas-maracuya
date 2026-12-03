import gzip
import random
from statistics import mean
import sqlite3
import subprocess
from pathlib import Path

import pandas as pd

from Bio import SeqIO

import config


def abrir(ruta):
    """Abre un archivo de texto, esté comprimido (.gz) o no."""
    ruta = str(ruta)
    if ruta.endswith(".gz"):
        return gzip.open(ruta, "rt", encoding="utf-8")
    return open(ruta, encoding="utf-8")


EXTENSIONES_FASTA = (".fasta", ".fa", ".fna", ".fas")


def formato_de(ruta):
    """'fasta' o 'fastq' según la extensión del archivo (con o sin .gz)."""
    nombre = str(ruta).lower().removesuffix(".gz")
    return "fasta" if nombre.endswith(EXTENSIONES_FASTA) else "fastq"


def limpiar_lecturas(ruta_lecturas, calidad_minima, longitud_minima):
    """Devuelve las lecturas que cumplen la calidad y la longitud mínimas,
    junto con un resumen de cuántas había y cuántas quedaron.
    Un FASTA no trae la calidad de cada base: en ese caso solo se filtra por
    longitud, y el resumen lo indica."""
    formato = formato_de(ruta_lecturas)
    buenas = []
    total = 0
    with abrir(ruta_lecturas) as archivo:
        for registro in SeqIO.parse(archivo, formato):
            total += 1
            if len(registro.seq) < longitud_minima:
                continue
            if formato == "fastq" and mean(registro.letter_annotations["phred_quality"]) < calidad_minima:
                continue
            buenas.append(registro)
    resumen = {"lecturas_totales": total, "lecturas_limpias": len(buenas), "formato": formato,
               "filtro_calidad": formato == "fastq"}
    return buenas, resumen


def submuestrear(lecturas, n, semilla, ruta_fasta):
    """Escoge n lecturas al azar y las guarda en FASTA para BLAST."""
    random.seed(semilla)
    if len(lecturas) > n:
        lecturas = random.sample(lecturas, n)
    for registro in lecturas:
        registro.description = ""      # encabezado sin espacios: solo el identificador
    SeqIO.write(lecturas, str(ruta_fasta), "fasta")
    return len(lecturas)

COLUMNAS_BLAST = ["lectura", "referencia", "identidad", "longitud",
                  "evalue", "bitscore", "cobertura"]


def clasificar_con_blast(ruta_fasta, ruta_salida, base, hilos=4):
    """Compara cada lectura contra la base de referencia y devuelve la tabla de BLAST."""
    subprocess.run(["blastn", "-query", str(ruta_fasta), "-db", base,
                    "-outfmt", "6 qseqid sseqid pident length evalue bitscore qcovs",
                    "-max_target_seqs", "5", "-num_threads", str(hilos),
                    "-out", str(ruta_salida)], check=True)
    return pd.read_csv(ruta_salida, sep="\t", names=COLUMNAS_BLAST)


def asignar_generos(tabla_blast, marcador, identidad_minima, cobertura_minima, evalue_maximo):
    """Se queda con la mejor coincidencia de cada lectura y aplica los umbrales."""
    partes = tabla_blast["referencia"].str.split("|", expand=True)
    tabla_blast["marcador"] = partes[1]
    tabla_blast["genero"] = partes[2]
    tabla_blast = tabla_blast[tabla_blast["marcador"] == marcador]

    mejores = (tabla_blast.sort_values("bitscore", ascending=False)
                          .drop_duplicates(subset="lectura"))
    aceptadas = mejores[(mejores["identidad"] >= identidad_minima)
                        & (mejores["cobertura"] >= cobertura_minima)
                        & (mejores["evalue"] <= evalue_maximo)]
    return aceptadas


def contar_generos(aceptadas, total_lecturas, muestra, marcador):
    """Cuenta las lecturas por género y calcula la abundancia relativa."""
    conteo = aceptadas["genero"].value_counts().reset_index()
    conteo.columns = ["genero", "n_lecturas"]
    sin_clasificar = total_lecturas - conteo["n_lecturas"].sum()
    conteo.loc[len(conteo)] = ["Otros (fuera del catálogo)", sin_clasificar]
    conteo["abundancia_relativa"] = 100 * conteo["n_lecturas"] / total_lecturas
    conteo.insert(0, "muestra", muestra)
    conteo.insert(1, "marcador", marcador)
    return conteo


def agregar_informacion_catalogo(conteo, ruta_db="resultados/maracuya.db"):
    """Agrega a cada género su origen y si incluye especies en cuarentena."""
    with sqlite3.connect(ruta_db) as conexion:
        catalogo = pd.read_sql("SELECT genero, origen, incluye_cuarentenarios FROM catalogo",
                               conexion)
    resultado = conteo.merge(catalogo, on="genero", how="left")
    resultado["incluye_cuarentenarios"] = resultado["incluye_cuarentenarios"].fillna(0).astype(bool)
    return resultado


def analizar_muestra(ruta_fastq, marcador, nombre=None):
    """Función principal: de un FASTQ (o FASTA) a la tabla de resultados."""
    nombre = nombre or Path(ruta_fastq).name.split("_")[0].split(".")[0]
    config.CARPETA_TRABAJO.mkdir(parents=True, exist_ok=True)

    lecturas, resumen = limpiar_lecturas(ruta_fastq, config.CALIDAD_MINIMA,
                                         config.LONGITUD_MINIMA)
    ruta_fasta = config.CARPETA_TRABAJO / f"{nombre}.fasta"
    n = submuestrear(lecturas, config.LECTURAS_A_CLASIFICAR, config.SEMILLA, ruta_fasta)

    tabla_blast = clasificar_con_blast(ruta_fasta, config.CARPETA_TRABAJO / f"{nombre}_blast.tsv",
                                       config.BASE_BLAST)
    aceptadas = asignar_generos(tabla_blast, marcador, config.IDENTIDAD_MINIMA,
                                config.COBERTURA_MINIMA, config.EVALUE_MAXIMO)
    conteo = contar_generos(aceptadas, n, nombre, marcador)
    return agregar_informacion_catalogo(conteo), resumen

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Analiza muestras de maracuyá.")
    parser.add_argument("archivos", nargs="+", help="Archivos FASTQ (R1) o FASTA, con o sin .gz")
    parser.add_argument("--marcador", default="ITS", choices=["ITS", "16S"])
    argumentos = parser.parse_args()

    for archivo in argumentos.archivos:
        resultados, resumen = analizar_muestra(archivo, marcador=argumentos.marcador)
        print(resumen)
        print(resultados.to_string(index=False), "\n")
        nombre = resultados["muestra"].iloc[0]
        resultados.to_csv(f"resultados/{nombre}_resultados.csv", index=False, encoding="utf-8")