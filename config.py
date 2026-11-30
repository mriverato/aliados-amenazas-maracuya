from pathlib import Path

# Base de referencia (construida antes)
BASE_BLAST = "referencias/blastdb/maracuya_ref"
TABLA_REFERENCIA = "referencias/procesadas/tabla_referencia.csv"

# Carpeta para archivos intermedios del análisis
CARPETA_TRABAJO = Path("resultados/temporales")

# Limpieza de lecturas
CALIDAD_MINIMA = 20          # calidad Phred promedio de la lectura
LONGITUD_MINIMA = 150        # bases

# Submuestreo
LECTURAS_A_CLASIFICAR = 2000
SEMILLA = 42                 # para que el azar sea reproducible

# Umbrales de BLAST
IDENTIDAD_MINIMA = 97.0      # %
COBERTURA_MINIMA = 80.0      # % de la lectura alineada
EVALUE_MAXIMO = 1e-10