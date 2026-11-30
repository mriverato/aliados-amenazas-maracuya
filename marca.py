"""
marca.py
Identidad de la plataforma en un solo lugar.
Para cambiar el nombre, el lema o los colores, se edita solo este archivo.
"""

NOMBRE = "BioPassiflora"
MARCA = "BioPa"
LEMA = "Microbioma del cultivo de maracuyá"
DESCRIPCION = ("Plataforma de análisis bioinformático para identificar posibles aliados y amenazas "
               "microbianas del cultivo de maracuyá a partir de secuencias ITS y 16S.")
CREDITOS = ("Universidad Nacional de Colombia · Fundamentos de Programación para Ciencias Biológicas")

# Sistema de color
COLOR = {
    "bosque": "#16352B",      # institucional y navegación
    "bosque_2": "#23493B",
    "botanico": "#3F8F5A",    # naturaleza y posibles aliados
    "salvia": "#E6EEE2",      # fondos secundarios
    "salvia_2": "#F1F5EE",
    "blanco": "#FAF8F3",      # fondo principal (blanco cálido)
    "maracuya": "#F2B91F",    # acento
    "carbon": "#22272B",      # texto y datos
    "gris": "#5F6B66",        # texto secundario
    "borde": "#E2E0D8",
}

# Colores semánticos para los resultados
TIPOS = {
    "aliado": "#3F8F5A",
    "amenaza": "#B5382B",
    "mixto": "#C99A1E",
    "inocuidad": "#6E4A9E",
    "neutro": "#9AA39C",
    "otros": "#D9D6CC",
}


def logo(tamano=44):
    """Isotipo de BioPa: corte de maracuyá con semillas en espiral (como una hélice) y una hoja."""
    return f"""<svg width="{tamano}" height="{tamano}" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-label="BioPa">
  <path d="M41 9 C44 2 53 1 58 4 C55 11 48 14 41 9 Z" fill="{TIPOS['aliado']}"/>
  <circle cx="30" cy="35" r="25" fill="#FFFFFF"/>
  <circle cx="30" cy="35" r="22" fill="{COLOR['maracuya']}"/>
  <circle cx="30" cy="35" r="15.5" fill="#E39A17"/>
  <g fill="#2A1E0E">
    <circle cx="30" cy="22.5" r="2.1"/><circle cx="38.5" cy="26" r="2.1"/><circle cx="42" cy="34.5" r="2.1"/>
    <circle cx="38.5" cy="43" r="2.1"/><circle cx="30" cy="46.5" r="2.1"/><circle cx="21.5" cy="43" r="2.1"/>
    <circle cx="18" cy="34.5" r="2.1"/><circle cx="21.5" cy="26" r="2.1"/>
    <circle cx="30" cy="35" r="2.6"/>
  </g>
  <path d="M30 28.5 C34 31 34 39 30 41.5 C26 39 26 31 30 28.5 Z" fill="none" stroke="#2A1E0E" stroke-width="1.3" opacity=".55"/>
</svg>"""
