
import marca

C = marca.COLOR
T = marca.TIPOS

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap');

/* ---------- Base ---------- */
html, body, .stApp, [class*="css"], .stMarkdown, button, input, textarea, select, label {{
  font-family: 'IBM Plex Sans', 'Segoe UI', Arial, sans-serif;
}}
.stApp {{ background: {C['blanco']}; color: {C['carbon']}; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1240px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stToolbar"] {{ visibility: hidden; }}
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapsedControl"] {{ visibility: visible !important; }}
[data-testid="stExpandSidebarButton"] {{ background: {C['bosque']}; border-radius: 8px; }}
[data-testid="stExpandSidebarButton"] svg {{ color: #FFFFFF; fill: #FFFFFF; }}
code, .mono {{ font-family: 'IBM Plex Mono', monospace; }}

/* ---------- Barra lateral ---------- */
section[data-testid="stSidebar"] {{ background: {C['bosque']}; border-right: none; }}
section[data-testid="stSidebar"] * {{ color: #E3ECE0; }}
section[data-testid="stSidebar"] [role="radiogroup"] {{ gap: 2px; }}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] {{
  padding: 9px 14px; border-radius: 10px; width: 100%; transition: background .15s;
}}
section[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover {{ background: rgba(255,255,255,.06); }}
section[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"],
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{
  background: rgba(242,185,31,.14); box-shadow: inset 3px 0 0 {C['maracuya']};
}}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
section[data-testid="stSidebar"] [role="radiogroup"] p {{ font-size: 15px; font-weight: 500; }}
.lateral-marca {{ display: flex; align-items: center; gap: 12px; margin: 4px 0 6px; }}
.lateral-marca b {{ font-size: 26px; font-weight: 700; color: #fff; letter-spacing: .3px; }}
.lateral-marca b span {{ color: {C['maracuya']}; }}
.lateral-sub {{ font-size: 12.5px; color: #A9BFAE !important; margin: 0 0 22px; }}
.lateral-titulo {{ font-family: 'IBM Plex Mono', monospace; font-size: 11px; letter-spacing: 2px;
  text-transform: uppercase; color: #8FA898 !important; margin: 4px 0 6px 4px; }}
.lateral-pie {{ margin-top: 28px; padding-top: 14px; border-top: 1px solid rgba(255,255,255,.12);
  font-size: 12px; color: #A9BFAE !important; line-height: 1.5; }}

/* ---------- Títulos ---------- */
.etiqueta {{ font-family: 'IBM Plex Mono', monospace; font-size: 12px; letter-spacing: 2.2px;
  text-transform: uppercase; color: {C['botanico']}; font-weight: 600; margin-bottom: 6px; }}
.titulo-seccion {{ font-size: 32px; font-weight: 700; color: {C['carbon']}; line-height: 1.15; margin: 0 0 6px; }}
.texto-seccion {{ font-size: 16px; color: {C['gris']}; max-width: 760px; margin: 0 0 22px; }}
.titulo-tarjeta {{ font-size: 18px; font-weight: 700; color: {C['carbon']}; margin: 0 0 2px; }}
.texto-tarjeta {{ font-size: 14px; color: {C['gris']}; margin: 0 0 12px; }}

/* ---------- Tarjetas ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] {{
  border-radius: 14px !important; border: 1px solid {C['borde']} !important; background: #FFFFFF;
  box-shadow: 0 1px 2px rgba(22,53,43,.04);
}}

/* ---------- Portada ---------- */
.portada {{ display: grid; grid-template-columns: 1.15fr 1fr; border-radius: 18px; overflow: hidden;
  border: 1px solid {C['borde']}; background: #FFFFFF; margin-bottom: 26px; }}
.portada .texto {{ padding: 44px 44px 40px; }}
.portada .titulo {{ font-size: 44px; font-weight: 700; line-height: 1.08; color: {C['carbon']}; margin: 6px 0 16px; }}
.portada .titulo span {{ color: {C['botanico']}; }}
.portada p {{ font-size: 17px; color: {C['gris']}; margin: 0 0 22px; max-width: 520px; }}
.portada .arte {{ background: {C['bosque']}; position: relative; min-height: 340px; }}
.portada .arte svg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
.insignias {{ display: flex; gap: 8px; flex-wrap: wrap; }}
.insignia {{ font-family: 'IBM Plex Mono', monospace; font-size: 12.5px; padding: 6px 12px; border-radius: 6px;
  background: {C['salvia_2']}; border: 1px solid {C['salvia']}; color: {C['bosque']}; }}

/* ---------- Métricas ---------- */
.metricas {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 6px 0 18px; }}
.metrica {{ background: #fff; border: 1px solid {C['borde']}; border-radius: 12px; padding: 14px 16px; }}
.metrica .valor {{ font-family: 'IBM Plex Mono', monospace; font-size: 26px; font-weight: 600; color: {C['carbon']}; }}
.metrica .nombre {{ font-size: 13px; color: {C['gris']}; }}
.metrica.acento {{ border-top: 3px solid {C['maracuya']}; }}

/* ---------- Bloques de la portada ---------- */
.rejilla {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 26px; }}
.bloque {{ background: #fff; border: 1px solid {C['borde']}; border-radius: 14px; padding: 18px; }}
.bloque .icono {{ width: 40px; height: 40px; border-radius: 10px; background: {C['salvia_2']};
  display: flex; align-items: center; justify-content: center; margin-bottom: 10px; }}
.bloque b {{ display: block; font-size: 15.5px; margin-bottom: 4px; color: {C['carbon']}; }}
.bloque span {{ font-size: 13.5px; color: {C['gris']}; }}

.flujo {{ display: grid; grid-template-columns: repeat(5, 1fr); border: 1px solid {C['borde']};
  border-radius: 14px; overflow: hidden; background: #fff; margin-bottom: 26px; }}
.flujo .etapa {{ padding: 18px 16px; border-right: 1px solid {C['borde']}; }}
.flujo .etapa:last-child {{ border-right: none; }}
.flujo .num {{ font-family: 'IBM Plex Mono', monospace; font-size: 12px; color: {C['botanico']}; font-weight: 600; }}
.flujo b {{ display: block; font-size: 15.5px; margin: 6px 0 4px; }}
.flujo span {{ font-size: 13px; color: {C['gris']}; }}

/* ---------- Leyenda de tipos ---------- */
.leyenda {{ display: flex; gap: 16px; flex-wrap: wrap; font-size: 13px; color: {C['gris']}; margin: 4px 0 8px; }}
.leyenda i {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; }}

/* ---------- Zona de carga y controles ---------- */
[data-testid="stFileUploaderDropzone"] {{
  border: 1.5px dashed #A9C3A2 !important; border-radius: 12px !important; background: {C['salvia_2']} !important;
}}
.stButton > button, .stDownloadButton > button {{ border-radius: 8px; font-weight: 600; }}
.stButton > button[kind="primary"] {{ background: {C['bosque']}; border-color: {C['bosque']}; }}
.stButton > button[kind="primary"]:hover {{ background: {C['bosque_2']}; border-color: {C['bosque_2']}; }}
.aviso {{ font-size: 13px; color: {C['gris']}; background: {C['salvia_2']}; border-left: 3px solid {C['botanico']};
  border-radius: 6px; padding: 10px 14px; margin: 8px 0; }}

@media (max-width: 900px) {{
  .portada, .rejilla, .flujo, .metricas {{ grid-template-columns: 1fr; }}
  .flujo .etapa {{ border-right: none; border-bottom: 1px solid {C['borde']}; }}
  .portada .titulo {{ font-size: 34px; }}
}}
</style>
"""


# ---------------------------------------------------------------------------
# Ilustración de la portada (línea fina, sobre verde bosque)
# ---------------------------------------------------------------------------
ARTE_PORTADA = f"""
<svg viewBox="0 0 480 360" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <pattern id="rejilla" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M24 0 H0 V24" fill="none" stroke="#ffffff" stroke-opacity=".05"/>
    </pattern>
  </defs>
  <rect width="480" height="360" fill="url(#rejilla)"/>
  <g fill="none" stroke="#9CC5A3" stroke-width="2" opacity=".55">
    <path d="M40 360 C95 300 15 240 70 180 C120 125 30 70 85 0"/>
    <path d="M100 360 C45 300 125 240 70 180 C20 125 110 70 55 0"/>
  </g>
  <g stroke="#9CC5A3" stroke-width="1.5" opacity=".4">
    <line x1="58" y1="330" x2="84" y2="330"/><line x1="52" y1="290" x2="94" y2="290"/>
    <line x1="60" y1="250" x2="84" y2="250"/><line x1="52" y1="210" x2="92" y2="210"/>
    <line x1="58" y1="150" x2="82" y2="150"/><line x1="50" y1="110" x2="90" y2="110"/>
    <line x1="58" y1="70" x2="80" y2="70"/>
  </g>
  <g font-family="IBM Plex Mono, monospace" font-size="11" fill="#CFE3CF" opacity=".35">
    <text x="150" y="40">ACTCCTACGGGAGGCAGCA</text>
    <text x="270" y="345">GGAAGTAAAAGTCGTAACAAGG</text>
  </g>
  <path d="M380 70 C350 40 360 5 400 0 C415 35 405 60 380 70 Z" fill="{T['aliado']}" opacity=".9"/>
  <path d="M175 300 C150 280 150 245 175 225 C200 245 200 280 175 300 Z" fill="{T['aliado']}" opacity=".7"/>
  <circle cx="320" cy="190" r="104" fill="#FFF7DE"/>
  <circle cx="320" cy="190" r="92" fill="{C['maracuya']}"/>
  <circle cx="320" cy="190" r="70" fill="#E39A17"/>
  <g fill="#2A1E0E">
    <circle cx="320" cy="135" r="6"/><circle cx="355" cy="148" r="6"/><circle cx="372" cy="182" r="6"/>
    <circle cx="362" cy="220" r="6"/><circle cx="330" cy="243" r="6"/><circle cx="292" cy="236" r="6"/>
    <circle cx="270" cy="204" r="6"/><circle cx="274" cy="166" r="6"/><circle cx="298" cy="142" r="6"/>
    <circle cx="320" cy="190" r="7"/><circle cx="343" cy="196" r="5"/><circle cx="302" cy="200" r="5"/>
  </g>
  <g fill="none" stroke="#E8F2E3" stroke-width="2" opacity=".75">
    <rect x="160" y="100" width="54" height="22" rx="11" transform="rotate(-25 187 111)"/>
    <line x1="168" y1="128" x2="158" y2="138"/><line x1="210" y1="95" x2="222" y2="86"/>
    <circle cx="430" cy="290" r="22"/><circle cx="423" cy="284" r="3.5"/><circle cx="437" cy="296" r="3.5"/>
    <circle cx="200" cy="200" r="9"/><circle cx="214" cy="212" r="6"/>
  </g>
</svg>"""


def _icono(trazo, color=None):
    color = color or C["bosque"]
    return (f'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{trazo}</svg>')


ICONOS = {
    "adn": _icono('<path d="M7 3c0 6 10 6 10 12s-10 6-10 6"/><path d="M17 3c0 6-10 6-10 12s10 6 10 6"/>'
                  '<path d="M8 7h8M8 17h8"/>'),
    "microbio": _icono('<circle cx="12" cy="12" r="6"/><circle cx="10" cy="11" r="1"/><circle cx="14" cy="13" r="1"/>'
                       '<path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>'),
    "escudo": _icono('<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5L15.5 10"/>'),
    "informe": _icono('<path d="M6 3h9l3 3v15H6z"/><path d="M9 13v4M12 10v7M15 14v3"/>'),
}


# ---------------------------------------------------------------------------
# Componentes
# ---------------------------------------------------------------------------
def lateral():
    return (f'<div class="lateral-marca">{marca.logo(46)}<b>Bio<span>Pa</span></b></div>'
            f'<div class="lateral-sub">{marca.NOMBRE} · {marca.LEMA}</div>'
            f'<div class="lateral-titulo">Plataforma</div>')


def pie_lateral():
    return f'<div class="lateral-pie">{marca.CREDITOS}</div>'


def encabezado(etiqueta, titulo, texto=""):
    return (f'<div class="etiqueta">{etiqueta}</div><div class="titulo-seccion">{titulo}</div>'
            + (f'<div class="texto-seccion">{texto}</div>' if texto else ""))


def tarjeta(titulo, texto=""):
    return (f'<div class="titulo-tarjeta">{titulo}</div>'
            + (f'<div class="texto-tarjeta">{texto}</div>' if texto else ""))


def portada():
    return f"""
<div class="portada">
  <div class="texto">
    <div class="etiqueta">{marca.NOMBRE} · Plataforma bioinformática</div>
    <div class="titulo">Microbioma del maracuyá, de la secuencia a la <span>decisión</span>.</div>
    <p>{marca.DESCRIPCION}</p>
    <div class="insignias"><span class="insignia">ITS · hongos</span><span class="insignia">16S · bacterias</span>
      <span class="insignia">UNITE 10.2</span><span class="insignia">SILVA 144</span><span class="insignia">EPPO</span></div>
  </div>
  <div class="arte">{ARTE_PORTADA}</div>
</div>"""


def bloques():
    datos = [("adn", "Identificación por secuencia",
              "Lecturas ITS y 16S comparadas con BLAST contra una base de referencia curada."),
             ("microbio", "Posibles aliados y amenazas",
              "Cada género se interpreta según su función conocida en el cultivo."),
             ("escudo", "Contexto fitosanitario",
              "Listas de cuarentena de las organizaciones regionales (EPPO)."),
             ("informe", "Informe para el agricultor",
              "Semáforo de riesgo, gráficos y plan de manejo, en PDF.")]
    celdas = "".join(f'<div class="bloque"><div class="icono">{ICONOS[i]}</div><b>{t}</b><span>{d}</span></div>'
                     for i, t, d in datos)
    return f'<div class="rejilla">{celdas}</div>'


def flujo():
    datos = [("Recibir", "FASTQ de ITS o 16S"), ("Depurar", "Calidad y longitud"),
             ("Identificar", "BLAST · base propia"), ("Interpretar", "Aliados, amenazas, EPPO"),
             ("Reportar", "Semáforo y plan de manejo")]
    celdas = "".join(f'<div class="etapa"><span class="num">0{i}</span><b>{t}</b><span>{d}</span></div>'
                     for i, (t, d) in enumerate(datos, start=1))
    return f'<div class="flujo">{celdas}</div>'


def metricas(items):
    """items: lista de (valor, nombre, acento)."""
    celdas = "".join(f'<div class="metrica{" acento" if a else ""}"><div class="valor">{v}</div>'
                     f'<div class="nombre">{n}</div></div>' for v, n, a in items)
    return f'<div class="metricas">{celdas}</div>'


def leyenda():
    nombres = {"aliado": "Posible aliado", "amenaza": "Posible amenaza", "mixto": "Mixto",
               "inocuidad": "Inocuidad", "neutro": "Neutro"}
    return '<div class="leyenda">' + "".join(
        f'<span><i style="background:{T[t]}"></i>{n}</span>' for t, n in nombres.items()) + "</div>"


def aviso(texto):
    return f'<div class="aviso">{texto}</div>'
