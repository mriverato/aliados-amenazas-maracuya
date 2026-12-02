"""
construir_hospedante.py
Construye la base de referencia de plantas para identificar el hospedante
con rbcL y matK. Se ejecuta UNA vez, en un computador con internet:

    python construir_hospedante.py

Descarga del NCBI (GenBank) secuencias de:
  - Passifloraceae, con énfasis en las especies cultivadas en Colombia.
  - Familias de plantas comunes en un lote (pastos, leguminosas, arvenses,
    solanáceas, musáceas, cucurbitáceas), como CONTEXTO: si la base solo
    tuviera Passiflora, cualquier planta parecería Passiflora.

Resultado:
  referencias/procesadas/hospedante.fasta.gz   (se sube a GitHub)
  referencias/blastdb/hospedante_ref.*         (base de BLAST local)
"""
import gzip
import re
import subprocess
import time
from pathlib import Path

from Bio import Entrez, SeqIO

Entrez.email = "mriverato@unal.edu.co"      # el NCBI pide un correo de contacto

MARCADORES = {
    "rbcL": {"termino": "(rbcL[Gene] OR rbcL[Title])", "min": 400, "max": 1500},
    "matK": {"termino": "(matK[Gene] OR matK[Title])", "min": 600, "max": 1700},
}

# (grupo, máximo de secuencias por marcador)
GRUPOS = [
    ('"Passiflora edulis"[Organism]', 60),
    ('"Passiflora ligularis"[Organism]', 30),
    ('"Passiflora tripartita"[Organism]', 30),
    ('"Passiflora tarminiana"[Organism]', 30),
    ('"Passiflora quadrangularis"[Organism]', 30),
    ('"Passiflora maliformis"[Organism]', 30),
    ('"Passiflora foetida"[Organism]', 30),
    ("Passifloraceae[Organism]", 600),
    # Contexto: otras familias frecuentes en un lote agrícola
    ("Poaceae[Organism]", 60),
    ("Fabaceae[Organism]", 60),
    ("Asteraceae[Organism]", 60),
    ("Solanaceae[Organism]", 60),
    ("Musaceae[Organism]", 30),
    ("Cucurbitaceae[Organism]", 30),
    ("Amaranthaceae[Organism]", 30),
]

SALIDA = Path("referencias/procesadas/hospedante.fasta.gz")
BASE = Path("referencias/blastdb/hospedante_ref")


def descargar(consulta, maximo):
    """Busca en GenBank y descarga las secuencias en FASTA (en lotes)."""
    with Entrez.esearch(db="nucleotide", term=consulta, retmax=maximo, usehistory="y") as m:
        busqueda = Entrez.read(m)
    ids = busqueda["IdList"]
    registros = []
    for inicio in range(0, len(ids), 200):
        with Entrez.efetch(db="nucleotide", id=",".join(ids[inicio:inicio + 200]),
                           rettype="fasta", retmode="text") as m:
            registros += list(SeqIO.parse(m, "fasta"))
        time.sleep(0.4)                       # el NCBI permite ~3 consultas por segundo
    return registros


def especie_de(registro):
    """'MN123.1 Passiflora edulis voucher X maturase K...' -> 'Passiflora_edulis'."""
    palabras = registro.description.split()[1:3]
    nombre = "_".join(palabras)
    return re.sub(r"[^A-Za-z0-9_.]", "", nombre)


def main():
    vistos, lineas = set(), []
    for marcador, datos in MARCADORES.items():
        for grupo, maximo in GRUPOS:
            consulta = (f"{grupo} AND {datos['termino']} "
                        f"AND {datos['min']}:{datos['max']}[SLEN]")
            registros = descargar(consulta, maximo)
            nuevos = 0
            for r in registros:
                if r.id in vistos:
                    continue
                vistos.add(r.id)
                lineas.append(f">{r.id}|{marcador}|{especie_de(r)}\n{str(r.seq).upper()}\n")
                nuevos += 1
            print(f"{marcador} · {grupo}: {nuevos} secuencias")

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(SALIDA, "wt", encoding="utf-8") as archivo:
        archivo.writelines(lineas)
    print(f"\n{len(lineas)} secuencias guardadas en {SALIDA}")

    # Base de BLAST local
    BASE.parent.mkdir(parents=True, exist_ok=True)
    fasta = SALIDA.with_suffix("")
    with gzip.open(SALIDA, "rt", encoding="utf-8") as origen:
        fasta.write_text(origen.read(), encoding="utf-8")
    subprocess.run(["makeblastdb", "-in", str(fasta), "-dbtype", "nucl", "-out", str(BASE),
                    "-title", "Hospedante rbcL matK"], check=True)
    print("Base de BLAST creada:", BASE)


if __name__ == "__main__":
    main()
