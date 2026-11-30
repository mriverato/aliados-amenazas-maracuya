import sqlite3
import subprocess

import pandas as pd

RUTA_FASTA = "referencias/procesadas/base_conjunta.fasta"
tabla = pd.read_csv("referencias/procesadas/tabla_referencia.csv")
print("Tabla cargada:", len(tabla), "secuencias")

# Paso 8: crear la base de BLAST
subprocess.run(["makeblastdb", "-in", RUTA_FASTA, "-dbtype", "nucl",
                "-out", "referencias/blastdb/maracuya_ref",
                "-title", "Base conjunta maracuya"], check=True)
print("Base de BLAST creada")

# Paso 8: guardar la tabla en SQLite (sin las secuencias, que ya están en el FASTA)
with sqlite3.connect("resultados/maracuya.db") as conexion:
    tabla.drop(columns="secuencia").to_sql("referencias", conexion,
                                           if_exists="replace", index=False)
print("Tabla guardada en resultados/maracuya.db")

# Paso 9: control positivo con un hongo y una bacteria
for genero in ["Fusarium", "Bacillus"]:
    prueba = tabla[tabla["genero"] == genero].iloc[0]
    with open("resultados/prueba.fasta", "w", encoding="utf-8") as archivo:
        archivo.write(f">prueba_{genero}\n{prueba['secuencia']}\n")
    resultado = subprocess.run(
        ["blastn", "-query", "resultados/prueba.fasta",
         "-db", "referencias/blastdb/maracuya_ref",
         "-outfmt", "6 qseqid sseqid pident length evalue", "-max_target_seqs", "3"],
        capture_output=True, text=True, check=True)
    print(resultado.stdout)