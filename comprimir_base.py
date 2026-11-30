"""
comprimir_base.py
Comprime la base conjunta para poder subirla a GitHub (los archivos
de más de 100 MB no se pueden subir). Se ejecuta una sola vez.
"""
import gzip
import shutil
from pathlib import Path

origen = Path("referencias/procesadas/base_conjunta.fasta")
destino = Path("referencias/procesadas/base_conjunta.fasta.gz")

with open(origen, "rb") as entrada, gzip.open(destino, "wb") as salida:
    shutil.copyfileobj(entrada, salida)

print(f"Original:    {origen.stat().st_size / 1e6:.1f} MB")
print(f"Comprimido:  {destino.stat().st_size / 1e6:.1f} MB")
print("Listo: ya se puede subir a GitHub.")
