import json
import os
from pathlib import Path

import requests

CLAVE = os.environ["EPPO_API_KEY"]
URL = "https://api.eppo.int/gd/v2"

def consultar_eppo(ruta):
    """Consulta la API de EPPO y guarda la respuesta para no repetir consultas."""
    archivo = Path("referencias/eppo") / (ruta.replace("/", "_") + ".json")
    if archivo.exists():                                   # ya se consultó antes
        return json.loads(archivo.read_text(encoding="utf-8"))
    respuesta = requests.get(f"{URL}/{ruta}", headers={"X-Api-Key": CLAVE}, timeout=30)
    respuesta.raise_for_status()                           # avisa si hay error
    datos = respuesta.json()
    archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return datos

plagas = consultar_eppo("taxons/taxon/PAQED/pests")
import pandas as pd

# 1. Unir las plagas de los dos hospederos en una tabla
filas = []
for hospedero in ["PAQED", "PAQEF"]:
    for plaga in consultar_eppo(f"taxons/taxon/{hospedero}/pests"):
        plaga["hospedero"] = hospedero
        filas.append(plaga)

plagas = pd.DataFrame(filas)
plagas["prefname"] = plagas["prefname"].str.replace(r"\s*\(as .*\)$", "", regex=True)
plagas = plagas.drop_duplicates(subset="eppocode")
print(len(plagas), "plagas distintas")
print(plagas[["eppocode", "prefname", "class_label"]].to_string(index=False))

# 2. Ver cómo responde EPPO para el reino y la categorización de una plaga
REINOS = ("Fungi", "Bacteria", "Viruses and viroids", "Chromista")

def reino_de(codigo):
    """Devuelve el nombre del reino de una plaga."""
    return consultar_eppo(f"taxons/taxon/{codigo}/kingdom")["eppocode"]["prefname"]

plagas["reino"] = plagas["eppocode"].apply(reino_de)
print(plagas["reino"].value_counts())

micro = plagas[plagas["reino"].isin(REINOS)].copy()

def resumen_cuarentena(codigo):
    """Resume en qué países está regulada una plaga actualmente."""
    listas = consultar_eppo(f"taxons/taxon/{codigo}/categorization")
    if not isinstance(listas, list):
        listas = []
    vigentes = [l for l in listas if l["year_delete"] is None]   # solo las listas vigentes
    paises = sorted({l["country_name"] for l in vigentes})
    return pd.Series({
        "n_paises_cuarentena": len(paises),
        "regulado_en_colombia": any(l["country_iso"] == "CO" for l in vigentes),
        "paises": ", ".join(paises),
    })

micro = micro.join(micro["eppocode"].apply(resumen_cuarentena))
micro["cuarentenario"] = micro["n_paises_cuarentena"] > 0
print(micro[["eppocode", "prefname", "reino", "n_paises_cuarentena",
             "regulado_en_colombia"]].to_string(index=False))

micro.to_csv("referencias/eppo/fitopatogenos_eppo.csv", index=False, encoding="utf-8")
print("Tabla de fitopatógenos EPPO guardada")

rppos = consultar_eppo("references/rppos")
lista_eppo = consultar_eppo("rppo/9A/categorization")
catalogo = pd.read_excel("referencias/generos_unificados.xlsx")
catalogo.columns = ["genero", "marcador", "origen"]
generos = set(catalogo["genero"].str.strip())

filas = []
for rppo in rppos:
    try:
        lista = consultar_eppo(f"rppo/{rppo['rppo_code']}/categorization")
    except Exception as error:
        print("  No se pudo consultar", rppo["rppo_acronym"], "->", error)
        continue
    for registro in lista:
        if registro.get("year_del") is not None:        # ya salió de la lista
            continue
        genero = registro["prefname"].split()[0]
        if genero in generos:                           # solo géneros del catálogo
            registro["rppo"] = rppo["rppo_acronym"]
            registro["genero"] = genero
            filas.append(registro)

regulados = pd.DataFrame(filas)
regulados["es_cuarentena"] = regulados["qlist_label"].str.contains(
    "A1|A2|quarantine", case=False)
print(regulados[["rppo", "genero", "prefname", "qlist_label"]].to_string(index=False))
regulados.to_csv("referencias/eppo/regulados_por_rppo.csv", index=False, encoding="utf-8")

resumen = (regulados[regulados["es_cuarentena"]]
           .groupby("genero")
           .agg(especies=("prefname", lambda x: ", ".join(sorted(set(x)))),
                organizaciones=("rppo", lambda x: ", ".join(sorted(set(x))))))
print(resumen.to_string())
resumen.to_csv("referencias/eppo/resumen_cuarentena_por_genero.csv", encoding="utf-8")

import sqlite3

catalogo["incluye_cuarentenarios"] = catalogo["genero"].isin(resumen.index)

with sqlite3.connect("resultados/maracuya.db") as conexion:
    micro.to_sql("eppo_patogenos_maracuya", conexion, if_exists="replace", index=False)
    regulados.to_sql("eppo_regulados_por_rppo", conexion, if_exists="replace", index=False)
    resumen.reset_index().to_sql("eppo_cuarentena_por_genero", conexion,
                                 if_exists="replace", index=False)
    catalogo.to_sql("catalogo", conexion, if_exists="replace", index=False)
print("Información de EPPO guardada en resultados/maracuya.db")