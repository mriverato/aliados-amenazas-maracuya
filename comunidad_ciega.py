"""
comunidad_ciega.py
Prueba "a ciegas" de BioPa con secuencias colombianas.

Construye dos comunidades simuladas (una de hongos con ITS y una de bacterias
con 16S) a partir de secuencias REALES de GenBank de microorganismos aislados
de pasifloras en Colombia. Las proporciones se sortean al azar y se guardan en
una clave que NO se abre hasta después del análisis. Luego BioPa analiza las
muestras sin saber qué contienen, y se compara su resultado con la clave.

Uso (en un computador con internet):

  1. Generar las muestras (idealmente lo hace una persona y analiza OTRA):
       python comunidad_ciega.py generar --correo su_correo@unal.edu.co

  2. Analizarlas con BioPa, sin abrir la clave:
       python analisis.py muestras/COLITS_1.fastq.gz --marcador ITS
       python analisis.py muestras/COL16S_1.fastq.gz --marcador 16S
     (o subirlas en la página web)

  3. Destapar la clave y comparar:
       python comunidad_ciega.py evaluar

Es una comunidad SIMULADA: las secuencias son reales, pero la mezcla y las
lecturas se generan por computador. Debe presentarse así.
"""
import argparse
import gzip
import random
import re
import time
from pathlib import Path

import pandas as pd
from Bio import Entrez, SeqIO

CARPETA_MUESTRAS = Path("muestras")
CARPETA_CLAVE = Path("clave_secreta")          # está en .gitignore: no se sube a GitHub
LECTURAS_POR_MUESTRA = 20000
LONGITUD_LECTURA = 250
TASA_ERROR = 0.005                             # 0,5 % de bases con error, como Illumina

# Las mismas regiones que en el estudio de referencia
CONFIG = {
    "ITS": {
        "nombre": "COLITS",
        "grupo": "(Fungi[Organism] OR Oomycota[Organism])",
        "gen": '("internal transcribed spacer"[All Fields] OR ITS1[All Fields] OR ITS2[All Fields])',
        "longitud": "250:3000[SLEN]",                      # excluye genomas y contigs
        "palabras": ["internal transcribed spacer", "its1", "its2", "5.8s"],
        "cebador_f": "CTTGGTCATTTAGAGGAAGTAA",            # ITS1F
        "cebador_r": "GCATCGATGAAGAACGCAGC",              # complemento inverso de ITS2
    },
    "16S": {
        "nombre": "COL16S",
        "grupo": "Bacteria[Organism]",
        "gen": '("16S ribosomal RNA"[All Fields] OR "16S rRNA"[All Fields])',
        "longitud": "250:2000[SLEN]",                      # excluye genomas y contigs
        "palabras": ["16s ribosomal rna", "16s rrna", "16s rdna"],
        "cebador_f": "CCTACGGG[ACGT]GGC[AT]GCAG",         # 341F (V3-V4)
        "cebador_r": None,
    },
}
PASIFLORAS = "(Passiflora[All Fields] OR gulupa[All Fields] OR maracuya[All Fields] OR granadilla[All Fields])"


# ---------------------------------------------------------------------------
# 1. Buscar secuencias colombianas de microorganismos de pasifloras
# ---------------------------------------------------------------------------
def buscar_ids(consulta, maximo=400):
    with Entrez.esearch(db="nucleotide", term=consulta, retmax=maximo) as m:
        return Entrez.read(m)["IdList"]


def descargar_genbank(ids):
    """Descarga los registros completos (con sus metadatos) en lotes."""
    registros = []
    for inicio in range(0, len(ids), 100):
        with Entrez.efetch(db="nucleotide", id=",".join(ids[inicio:inicio + 100]),
                           rettype="gb", retmode="text") as m:
            registros += list(SeqIO.parse(m, "genbank"))
        time.sleep(0.4)
    return registros


def metadatos(registro):
    """Lee el organismo, el hospedero, el país y la fuente de aislamiento del registro."""
    fuente = next((f for f in registro.features if f.type == "source"), None)
    q = fuente.qualifiers if fuente else {}
    return {"accesion": registro.id,
            "organismo": q.get("organism", [registro.annotations.get("organism", "")])[0],
            "hospedero": q.get("host", [""])[0],
            "pais": q.get("country", q.get("geo_loc_name", [""]))[0],
            "aislamiento": q.get("isolation_source", [""])[0]}


def es_colombiana_de_pasiflora(datos):
    """Se verifica en los metadatos, no solo en la búsqueda."""
    texto_planta = f"{datos['hospedero']} {datos['aislamiento']}".lower()
    planta = any(p in texto_planta for p in ["passiflora", "gulupa", "maracuy", "granadilla",
                                              "passion fruit", "curuba"])
    return planta and "colombia" in datos["pais"].lower()


def es_del_marcador(registro, marcador):
    """
    Comprueba que el registro SEA del marcador y no solo lo mencione.
    Sin esto, la búsqueda trae genomas u otros genes cuya anotación dice "16S"
    en alguna parte, y las lecturas simuladas no serían de 16S.
    """
    texto = registro.description.lower()
    productos = " ".join(" ".join(f.qualifiers.get("product", []) + f.qualifiers.get("note", []))
                         for f in registro.features if f.type in ("rRNA", "misc_RNA", "gene")).lower()
    return any(p in texto or p in productos for p in CONFIG[marcador]["palabras"])


def region_16s(registro):
    """Si el registro anota el gen 16S, recorta solo ese gen."""
    for f in registro.features:
        if f.type == "rRNA" and "16s" in " ".join(f.qualifiers.get("product", [])).lower():
            return str(f.extract(registro.seq)).upper()
    return str(registro.seq).upper()


def buscar_secuencias(marcador):
    c = CONFIG[marcador]
    consulta = (f"{PASIFLORAS} AND Colombia[All Fields] AND {c['grupo']} AND {c['gen']} "
                f"AND {c['longitud']}")
    registros = descargar_genbank(buscar_ids(consulta))
    tabla, descartados = [], 0
    for r in registros:
        datos = metadatos(r)
        if len(r.seq) < 250 or not datos["organismo"]:
            continue
        if not es_del_marcador(r, marcador):
            descartados += 1
            continue
        # verificado = el hospedero y el país están escritos en los metadatos del registro;
        # si no, el registro solo coincidió con la búsqueda (Passiflora y Colombia en su texto)
        datos["verificado"] = es_colombiana_de_pasiflora(datos)
        datos["genero"] = datos["organismo"].split()[0]
        datos["secuencia"] = region_16s(r) if marcador == "16S" else str(r.seq).upper()
        tabla.append(datos)
    print(f"{marcador}: {len(tabla)} registros del marcador ({descartados} descartados por no serlo).")
    return pd.DataFrame(tabla)


def confirmar_con_blast(candidatas, marcador, base="referencias/blastdb/maracuya_ref"):
    """
    Segundo control: cada fragmento debe parecerse (≥ 80 %) a alguna secuencia del
    mismo marcador en la base de BioPa. Un umbral tan bajo no favorece a los géneros
    del catálogo: solo confirma que el fragmento es ITS o 16S y no otro ADN.
    """
    import subprocess
    import tempfile
    if not list(Path(base).parent.glob(Path(base).name + ".n*")):
        print(f"{marcador}: no está la base de BLAST; se omite la confirmación.")
        return candidatas
    with tempfile.TemporaryDirectory() as carpeta:
        consulta, salida = Path(carpeta) / "q.fasta", Path(carpeta) / "r.tsv"
        consulta.write_text("".join(f">{i}\n{f}\n" for i, f in candidatas["fragmento"].items()),
                            encoding="utf-8")
        subprocess.run(["blastn", "-query", str(consulta), "-db", base, "-max_target_seqs", "5",
                        "-outfmt", "6 qseqid sseqid pident qcovs", "-out", str(salida)], check=True)
        aciertos = pd.read_csv(salida, sep="\t", names=["i", "ref", "identidad", "cobertura"])
    aciertos = aciertos[(aciertos["ref"].str.split("|").str[1] == marcador)
                        & (aciertos["identidad"] >= 80) & (aciertos["cobertura"] >= 70)]
    validas = candidatas.loc[candidatas.index.isin(aciertos["i"].unique())]
    print(f"{marcador}: {len(validas)} de {len(candidatas)} fragmentos confirmados como {marcador}.")
    return validas


# ---------------------------------------------------------------------------
# 2. Recortar el fragmento que habría amplificado la PCR y simular lecturas
# ---------------------------------------------------------------------------
def amplicon(secuencia, marcador):
    """Recorta la región entre los cebadores; si no los encuentra, usa la secuencia disponible."""
    c = CONFIG[marcador]
    inicio = 0
    hallazgo = re.search(c["cebador_f"], secuencia)
    if hallazgo:
        inicio = hallazgo.end()
    elif marcador == "16S" and len(secuencia) > 900:
        inicio = 330                                     # posición aproximada de V3
    fin = len(secuencia)
    if c["cebador_r"]:
        hallazgo = re.search(c["cebador_r"], secuencia[inicio:])
        if hallazgo:
            fin = inicio + hallazgo.start()
    return secuencia[inicio:fin]


def leer_simulada(fragmento, azar):
    """Una lectura tipo Illumina: los primeros 250 pb, con 0,5 % de errores."""
    bases = list(fragmento[:LONGITUD_LECTURA])
    calidades = []
    for i, base in enumerate(bases):
        if azar.random() < TASA_ERROR:
            bases[i] = azar.choice([b for b in "ACGT" if b != base])
            calidades.append(chr(33 + azar.randint(12, 22)))   # baja calidad donde hay error
        else:
            calidades.append(chr(33 + azar.randint(32, 38)))
    return "".join(bases), "".join(calidades)


def generar(marcador, semilla, n_taxones):
    azar = random.Random(semilla)
    candidatas = buscar_secuencias(marcador)
    if candidatas.empty:
        print(f"{marcador}: no se encontraron secuencias colombianas de pasifloras en GenBank.")
        return None
    candidatas["fragmento"] = [amplicon(s, marcador) for s in candidatas["secuencia"]]
    candidatas = candidatas[candidatas["fragmento"].str.len() >= 150]
    candidatas = confirmar_con_blast(candidatas, marcador)
    if candidatas.empty:
        print(f"{marcador}: ninguna secuencia pasó los controles; no se generó la muestra.")
        return None

    # Primero, solo registros con hospedero y país verificados; si son muy pocos,
    # se usan también los que solo coincidieron con la búsqueda, y se avisa.
    verificadas = candidatas[candidatas["verificado"]]
    if verificadas["organismo"].nunique() >= 3:
        candidatas, criterio = verificadas, "hospedero Passiflora y país Colombia en los metadatos"
    else:
        criterio = "búsqueda en GenBank (Passiflora y Colombia en el registro)"
        print(f"{marcador}: solo {verificadas['organismo'].nunique()} especies tienen hospedero y país "
              "verificados; se incluyen registros que solo coinciden con la búsqueda.")

    # Una secuencia por especie y, como máximo, n_taxones especies al azar
    por_especie = candidatas.groupby("organismo").head(1)
    elegidas = por_especie.sample(n=min(n_taxones, len(por_especie)), random_state=semilla)

    # Proporciones al azar (desiguales, como en una comunidad real)
    pesos = [azar.expovariate(1) for _ in range(len(elegidas))]
    elegidas = elegidas.assign(proporcion=[p / sum(pesos) for p in pesos])

    CARPETA_MUESTRAS.mkdir(exist_ok=True)
    nombre = CONFIG[marcador]["nombre"]
    ruta = CARPETA_MUESTRAS / f"{nombre}_1.fastq.gz"
    filas = elegidas.to_dict("records")
    with gzip.open(ruta, "wt", encoding="utf-8") as archivo:
        for i in range(LECTURAS_POR_MUESTRA):
            taxon = azar.choices(filas, weights=[f["proporcion"] for f in filas])[0]
            seq, qual = leer_simulada(taxon["fragmento"], azar)
            archivo.write(f"@{nombre}.{i + 1}\n{seq}\n+\n{qual}\n")

    CARPETA_CLAVE.mkdir(exist_ok=True)
    clave = elegidas[["accesion", "organismo", "genero", "hospedero", "pais", "verificado", "proporcion"]]
    clave = clave.assign(criterio=criterio)
    clave.to_csv(CARPETA_CLAVE / f"clave_{nombre}.csv", index=False, encoding="utf-8-sig")
    print(f"{marcador}: {ruta} generada con {len(elegidas)} microorganismos "
          f"(de {len(por_especie)} especies disponibles; criterio: {criterio}). "
          f"La clave quedó en {CARPETA_CLAVE}/.")
    return ruta


# ---------------------------------------------------------------------------
# 3. Comparar el resultado de BioPa con la clave
# ---------------------------------------------------------------------------
def evaluar(marcador, carpeta_resultados=Path("resultados")):
    nombre = CONFIG[marcador]["nombre"]
    ruta_clave = CARPETA_CLAVE / f"clave_{nombre}.csv"
    ruta_resultado = carpeta_resultados / f"{nombre}_resultados.csv"
    if not ruta_clave.exists() or not ruta_resultado.exists():
        print(f"{marcador}: falta {ruta_clave if not ruta_clave.exists() else ruta_resultado}.")
        return None
    clave = pd.read_csv(ruta_clave, encoding="utf-8-sig")
    resultado = pd.read_csv(ruta_resultado)
    es_otros = resultado["genero"].str.startswith(("Otros", "Sin clasificar"))
    otros_biopa = resultado.loc[es_otros, "abundancia_relativa"].sum()
    resultado = resultado[~es_otros]

    esperado = clave.groupby("genero")["proporcion"].sum().mul(100).rename("esperado_%")
    observado = resultado.set_index("genero")["abundancia_relativa"].rename("BioPa_%")
    tabla = pd.concat([esperado, observado], axis=1).fillna(0).round(2)

    catalogo = set(pd.read_csv("referencias/fichas_generos.csv")["genero"])
    tabla["en_catalogo"] = tabla.index.isin(catalogo)

    def veredicto(fila):
        if fila["esperado_%"] > 0 and fila["BioPa_%"] > 0:
            return "Detectado"
        if fila["esperado_%"] > 0 and not fila["en_catalogo"]:
            return "Fuera del catálogo (esperado en «Otros»)"
        if fila["esperado_%"] > 0:
            return "No detectado"
        return "Falso positivo"

    tabla["resultado"] = tabla.apply(veredicto, axis=1)
    tabla = tabla.sort_values("esperado_%", ascending=False)
    tabla.to_csv(carpeta_resultados / f"evaluacion_{nombre}.csv", encoding="utf-8-sig")
    otros_esperado = tabla.loc[~tabla["en_catalogo"], "esperado_%"].sum()
    graficar_evaluacion(tabla, marcador, carpeta_resultados / f"evaluacion_{nombre}.png",
                        otros_esperado, otros_biopa)

    del_catalogo = tabla[tabla["en_catalogo"]]
    detectados = (del_catalogo["resultado"] == "Detectado").sum()
    falsos = (tabla["resultado"] == "Falso positivo").sum()
    print(f"\n=== {marcador} · {nombre} ===")
    print(tabla.to_string())
    print(f"Géneros del catálogo detectados: {detectados} de {len(del_catalogo) - falsos}")
    print(f"Falsos positivos: {falsos}")
    print(f"Fuera del catálogo: {otros_esperado:.1f} % esperado; BioPa lo dejó en «Otros»: {otros_biopa:.1f} %")
    return tabla


def graficar_evaluacion(tabla, marcador, ruta, otros_esperado=0.0, otros_biopa=0.0):
    """
    Barras lado a lado: proporción real (clave) frente a lo que encontró BioPa.
    Los géneros del catálogo van uno por uno; los que no están en el catálogo se
    agrupan en una barra, que se compara con lo que BioPa dejó en «Otros».
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    datos = tabla[tabla["en_catalogo"]].sort_values("esperado_%")[["esperado_%", "BioPa_%"]]
    if otros_esperado > 0 or otros_biopa > 0:
        fila = pd.DataFrame({"esperado_%": [otros_esperado], "BioPa_%": [otros_biopa]},
                            index=["Fuera del catálogo («Otros»)"])
        datos = pd.concat([fila, datos])
    posiciones = range(len(datos))
    figura, eje = plt.subplots(figsize=(8, 0.5 * len(datos) + 2.2))
    eje.barh([p + 0.2 for p in posiciones], datos["esperado_%"], height=0.4,
             color="#A9BDA4", label="Proporción real (clave)")
    eje.barh([p - 0.2 for p in posiciones], datos["BioPa_%"], height=0.4,
             color="#183D32", label="Detectado por BioPa")
    eje.set_yticks(list(posiciones))
    eje.set_yticklabels(datos.index)
    for etiqueta in eje.get_yticklabels():
        if not etiqueta.get_text().startswith("Fuera"):
            etiqueta.set_fontstyle("italic")
    eje.set_xlabel("% de las lecturas")
    eje.set_title(f"Comunidad simulada {marcador}: clave frente a BioPa", loc="left")
    eje.spines[["top", "right"]].set_visible(False)
    eje.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.35), ncol=2)
    figura.tight_layout()
    figura.savefig(ruta, dpi=200)
    plt.close(figura)


def main():
    parser = argparse.ArgumentParser(description="Comunidades simuladas a ciegas con secuencias colombianas.")
    parser.add_argument("accion", choices=["generar", "evaluar"])
    parser.add_argument("--correo", help="Correo para el NCBI (obligatorio para generar)")
    parser.add_argument("--semilla", type=int, default=None,
                        help="Opcional. Si no se da, se elige al azar y nadie la conoce.")
    parser.add_argument("--taxones", type=int, default=8, help="Microorganismos por comunidad")
    parser.add_argument("--marcador", choices=["ITS", "16S", "ambos"], default="ambos",
                        help="Generar o evaluar solo uno de los dos marcadores")
    args = parser.parse_args()
    marcadores = ["ITS", "16S"] if args.marcador == "ambos" else [args.marcador]

    if args.accion == "generar":
        if not args.correo:
            parser.error("Para generar se necesita --correo")
        Entrez.email = args.correo
        semilla = args.semilla if args.semilla is not None else random.SystemRandom().randint(1, 10**6)
        for marcador in marcadores:
            generar(marcador, semilla, args.taxones)
        print("\nNo abra la carpeta clave_secreta hasta terminar el análisis.")
    else:
        for marcador in marcadores:
            evaluar(marcador)


if __name__ == "__main__":
    main()
