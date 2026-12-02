"""
revisar_accesion.py
Muestra qué le pasa a UNA secuencia de la clave dentro de BioPa:
qué fragmento se recortó y con qué se parece en la base de referencia.

    python revisar_accesion.py KF467437 ITS --correo su_correo@unal.edu.co
"""
import argparse
import subprocess
from pathlib import Path

import pandas as pd
from Bio import Entrez, SeqIO

import comunidad_ciega as cc

parser = argparse.ArgumentParser()
parser.add_argument("accesion")
parser.add_argument("marcador", choices=["ITS", "16S"])
parser.add_argument("--correo", required=True)
args = parser.parse_args()
Entrez.email = args.correo

with Entrez.efetch(db="nucleotide", id=args.accesion, rettype="gb", retmode="text") as m:
    registro = SeqIO.read(m, "genbank")
print("Registro:", registro.id, "·", registro.description)
print("Longitud del registro:", len(registro.seq), "pb")

secuencia = str(registro.seq).upper()
fragmento = cc.amplicon(secuencia, args.marcador)
c = cc.CONFIG[args.marcador]
print("¿Encontró el primer de ida?", bool(cc.re.search(c["cebador_f"], secuencia)))
if c["cebador_r"]:
    print("¿Encontró el primer de vuelta?", bool(cc.re.search(c["cebador_r"], secuencia)))
print("Fragmento simulado:", len(fragmento), "pb")

carpeta = Path("resultados/temporales")
carpeta.mkdir(parents=True, exist_ok=True)
consulta = carpeta / "revisar.fasta"
consulta.write_text(f">frag\n{fragmento[:cc.LONGITUD_LECTURA]}\n")
salida = carpeta / "revisar.tsv"
subprocess.run(["blastn", "-query", str(consulta), "-db", "referencias/blastdb/maracuya_ref",
                "-max_target_seqs", "20", "-outfmt", "6 qseqid sseqid pident length qcovs",
                "-out", str(salida)], check=True)
tabla = pd.read_csv(salida, sep="\t", names=["q", "referencia", "identidad", "longitud", "cobertura"])
if tabla.empty:
    print("Sin ningún parecido en la base.")
else:
    tabla["genero"] = tabla["referencia"].str.split("|").str[2]
    print("\nLo más parecido en la base de BioPa (BioPa exige ≥ 97 % y ≥ 80 % de cobertura):")
    print(tabla.drop_duplicates("genero")[["genero", "identidad", "longitud", "cobertura"]]
          .head(8).to_string(index=False))
