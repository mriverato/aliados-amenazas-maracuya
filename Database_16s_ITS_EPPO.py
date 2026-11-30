import pandas as pd
import gzip
from Bio import SeqIO

catalogo = pd.read_excel("referencias/generos_unificados.xlsx")
catalogo.columns = ["genero", "marcador", "origen"]      # nombres sin tildes ni espacios
catalogo["genero"] = catalogo["genero"].str.strip()       # quita espacios sobrantes
generos_16S = set(catalogo.loc[catalogo["marcador"] == "16S", "genero"])
generos_ITS = set(catalogo.loc[catalogo["marcador"] == "ITS", "genero"])
print(len(generos_16S), "géneros 16S y", len(generos_ITS), "géneros ITS")

SINONIMOS = {
    "Gibberella": "Fusarium",          # nombre antiguo de la fase sexual de Fusarium
    "Globisporangium": "Pythium",      # parte de Pythium fue reclasificada
    "Paraburkholderia": "Burkholderia",
    "Allorhizobium": "Agrobacterium",
}
def genero_catalogo(genero):
    """Devuelve el nombre del género como aparece en el catálogo."""
    genero = SINONIMOS.get(genero, genero)
    # SILVA agrupa algunos géneros con guion, por ejemplo 'Escherichia-Shigella'
    if "-" in genero:
        genero = genero.split("-")[0]
    return genero

def buscar_genero(niveles, generos):
    """Recorre la taxonomía de abajo hacia arriba y devuelve el primer
    nivel que sea un género del catálogo. Si no hay ninguno, devuelve ''."""
    for nivel in reversed(niveles):
        nombre = genero_catalogo(nivel)
        if nombre in generos:
            return nombre
    return ""


def leer_silva(registro):
    """Convierte un registro de SILVA en un diccionario estándar."""
    identificador, taxonomia = registro.description.split(" ", 1)
    niveles = taxonomia.split(";")
    if "Mitochondria" in niveles or "Chloroplast" in niveles:
        reino = "Organelo"            # ADN de mitocondrias o cloroplastos: se descarta
    else:
        reino = niveles[0]
    return {
        "id": "SILVA_" + identificador,
        "reino": reino,
        "genero": buscar_genero(niveles, generos_16S),
        "secuencia": str(registro.seq).upper().replace("U", "T"),
    }

def leer_unite(registro):
    """Convierte un registro de UNITE en un diccionario estándar."""
    campos = registro.id.split("|")
    taxonomia = campos[-1].split(";")                # k__Fungi;p__...;g__Fusarium;s__...
    niveles = {t[:3]: t[3:] for t in taxonomia}      # {'k__': 'Fungi', 'g__': ...}
    return {
        "id": "UNITE_" + campos[1],
        "reino": niveles.get("k__", ""),
        "genero": genero_catalogo(niveles.get("g__", "")),
        "secuencia": str(registro.seq).upper(),
    }

RUTA_SILVA = "referencias/crudas/SILVA_144_SSURef_NR99_tax_silva_trunc.fasta.gz"
RUTA_UNITE = "referencias/crudas/sh_general_release_dynamic_s_all_20.11.2026.fasta"

seleccion = []

with open(RUTA_UNITE, encoding="utf-8") as archivo:
    for registro in SeqIO.parse(archivo, "fasta"):
        datos = leer_unite(registro)
        if datos["genero"] in generos_ITS and len(datos["secuencia"]) >= 300:
            datos["marcador"] = "ITS"
            datos["fuente"] = "UNITE 10.2"
            seleccion.append(datos)
print("UNITE listo:", len(seleccion), "secuencias")

with gzip.open(RUTA_SILVA, "rt", encoding="utf-8") as archivo:
    for i, registro in enumerate(SeqIO.parse(archivo, "fasta"), start=1):
        if i % 100000 == 0:
            print("  SILVA: revisadas", i, "secuencias...")
        datos = leer_silva(registro)
        if (datos["reino"] == "Bacteria" and datos["genero"] in generos_16S
                and len(datos["secuencia"]) >= 1200):
            datos["marcador"] = "16S"
            datos["fuente"] = "SILVA 144"
            seleccion.append(datos)
print("Total:", len(seleccion), "secuencias seleccionadas")

encontrados = {d["genero"] for d in seleccion}
faltantes = (generos_16S | generos_ITS) - encontrados
print("ITS sin secuencias:", sorted(generos_ITS - encontrados))
print("16S sin secuencias:", sorted(generos_16S - encontrados))

tabla = pd.DataFrame(seleccion)
tabla = tabla.merge(catalogo, on=["genero", "marcador"], how="left")
print(tabla.groupby(["marcador", "genero"]).size())        # secuencias por género

RUTA_FASTA = "referencias/procesadas/base_conjunta.fasta"
with open(RUTA_FASTA, "w", encoding="utf-8") as archivo:
    for _, s in tabla.iterrows():
        archivo.write(f">{s['id']}|{s['marcador']}|{s['genero']}\n")
        archivo.write(f"{s['secuencia']}\n")

tabla.to_csv("referencias/procesadas/tabla_referencia.csv", index=False, encoding="utf-8")
print("Base conjunta guardada")