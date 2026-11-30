import gzip
from itertools import islice
from Bio import SeqIO

RUTA_SILVA = "referencias/crudas/SILVA_144_SSURef_NR99_tax_silva_trunc.fasta.gz"
RUTA_UNITE = "referencias/crudas/sh_general_release_dynamic_s_all_20.11.2026.fasta"

print("=== SILVA ===")
with gzip.open(RUTA_SILVA, "rt", encoding="utf-8") as archivo:
    for registro in islice(SeqIO.parse(archivo, "fasta"), 3):   # solo las 3 primeras
        print(registro.description)
        print(str(registro.seq)[:60], "...")

print("=== UNITE ===")
with open(RUTA_UNITE, encoding="utf-8") as archivo:
    for registro in islice(SeqIO.parse(archivo, "fasta"), 3):
        print(registro.description)

print("=== SILVA: primeras 3 bacterias ===")
with gzip.open(RUTA_SILVA, "rt", encoding="utf-8") as archivo:
    bacterias = (r for r in SeqIO.parse(archivo, "fasta") if " Bacteria;" in r.description)
    for registro in islice(bacterias, 3):
        niveles = registro.description.split(" ", 1)[1].split(";")
        print(registro.description)
        print("   -> género (penúltimo nivel):", niveles[-2])

print("=== UNITE: primeros 3 de Fusarium ===")
with open(RUTA_UNITE, encoding="utf-8") as archivo:
    fusarium = (r for r in SeqIO.parse(archivo, "fasta") if "g__Fusarium" in r.id)
    for registro in islice(fusarium, 3):
        print(registro.id)