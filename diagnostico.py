"""
diagnostico.py
Revisa por qué una muestra queda 100 % en "Otros", SIN mostrar géneros
(así no se rompe la prueba a ciegas).

    python diagnostico.py muestras/COL16S_1.fastq.gz 16S
"""
import gzip
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
from Bio import SeqIO

ruta, marcador = Path(sys.argv[1]), sys.argv[2]
base = "referencias/blastdb/maracuya_ref"

print("1) Archivo:", ruta, "· modificado:", time.ctime(ruta.stat().st_mtime))

with gzip.open(ruta, "rt") as f:
    lecturas = [r for _, r in zip(range(50), SeqIO.parse(f, "fastq"))]
print("2) Longitud de las primeras lecturas:", sorted({len(r.seq) for r in lecturas})[:5])

fasta_base = Path("referencias/procesadas/base_conjunta.fasta.gz")
if fasta_base.exists():
    with gzip.open(fasta_base, "rt") as f:
        marcas = [linea.split("|")[1] for linea in f if linea.startswith(">")]
    print("3) Secuencias en la base por marcador:", pd.Series(marcas).value_counts().to_dict())
else:
    print("3) No encontré", fasta_base)

consulta = Path("resultados/temporales/diagnostico.fasta")
consulta.parent.mkdir(parents=True, exist_ok=True)
consulta.write_text("".join(f">{i}\n{r.seq}\n" for i, r in enumerate(lecturas)))
salida = consulta.with_suffix(".tsv")
subprocess.run(["blastn", "-query", str(consulta), "-db", base, "-max_target_seqs", "1",
                "-outfmt", "6 qseqid sseqid pident qcovs", "-out", str(salida)], check=True)
tabla = pd.read_csv(salida, sep="\t", names=["lectura", "ref", "identidad", "cobertura"])
tabla = tabla.drop_duplicates("lectura")
tabla["marcador_ref"] = tabla["ref"].str.split("|").str[1]
print(f"4) Lecturas con algún acierto en BLAST: {len(tabla)} de {len(lecturas)}")
if len(tabla):
    print("   Marcador de la referencia más parecida:", tabla["marcador_ref"].value_counts().to_dict())
    print("   Identidad (%):", tabla["identidad"].describe()[["min", "50%", "max"]].round(1).to_dict())
    print("   Cobertura (%):", tabla["cobertura"].describe()[["min", "50%", "max"]].round(1).to_dict())
    ok = tabla[(tabla["marcador_ref"] == marcador) & (tabla["identidad"] >= 97) & (tabla["cobertura"] >= 80)]
    print(f"   Pasarían los umbrales de BioPa: {len(ok)} de {len(lecturas)}")
