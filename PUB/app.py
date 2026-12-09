"""
Quiniela Predictor — App visual completa
Ejecutar con: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import json
import re
import traceback
import asyncio
import unicodedata
from difflib import get_close_matches
from pathlib import Path
from datetime import datetime
import requests

# --- Dependencias opcionales ---
try:
    from penaltyblog.models import DixonColesGoalModel
    PENALTYBLOG_OK = True
except ImportError:
    PENALTYBLOG_OK = False

try:
    from streamlit_ace import st_ace
    ACE_OK = True
except ImportError:
    ACE_OK = False

try:
    from bs4 import BeautifulSoup
    BS4_OK = True
except ImportError:
    BS4_OK = False

try:
    from curl_cffi import requests as curl_requests
    CURL_CFFI_OK = True
except ImportError:
    CURL_CFFI_OK = False

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    PLAYWRIGHT_OK = True
except ImportError:
    PLAYWRIGHT_OK = False

MCP_OK = False
MCP_HTTP_OK = False
try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    MCP_OK = True
    try:
        from mcp.client.streamable_http import streamablehttp_client
        MCP_HTTP_OK = True
    except ImportError:
        pass
except ImportError:
    pass

# ============ CONFIGURACIÓN DE PÁGINA ============
st.set_page_config(
    page_title="Quiniela Predictor",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .stTabs [data-baseweb="tab-list"] {gap: 4px;}
    .stTabs [data-baseweb="tab"] {padding: 8px 14px; border-radius: 8px 8px 0 0;}
    div[data-testid="stMetricValue"] {font-size: 1.6rem;}
    .stButton > button {border-radius: 8px;}
</style>
""", unsafe_allow_html=True)

# ============ RUTAS ============
BASE = Path(__file__).parent
DATA_HIST = BASE / "datos_historicos"
DATA_LIGAF = BASE / "datos_ligaf"
DATA_LOTERIAS = BASE / "datos_loterias"
DATA_LAE = BASE / "datos_lae"
SCRIPTS = BASE / "scripts"
PREDICTIONS = BASE / "predicciones"
CONFIG_FILE = BASE / "config.json"

for d in [DATA_HIST, DATA_LIGAF, DATA_LOTERIAS, DATA_LAE, SCRIPTS, PREDICTIONS]:
    d.mkdir(exist_ok=True)

# ============ MAPEO DE ABREVIATURAS DEL LAE / KINIELAGPT ============
MAPEO_ABREV_LAE = {
    "LEVANTE": "Levante",
    "ALAVÉS": "Alavés", "ALAVES": "Alavés",
    "VILLARREAL": "Villarreal",
    "RAYO": "Rayo Vallecano", "RAYO VALLECANO": "Rayo Vallecano",
    "MÁLAGA": "Málaga", "MALAGA": "Málaga",
    "BARCELONA": "Barcelona", "BARÇA": "Barcelona",
    "BETIS": "Betis", "REAL BETIS": "Betis",
    "RACING S.": "Racing Santander", "RACING": "Racing Santander",
    "RACING SANTANDER": "Racing Santander",
    "AT.MADRID": "Atlético de Madrid", "AT. MADRID": "Atlético de Madrid",
    "ATMADRID": "Atlético de Madrid", "ATLÉTICO": "Atlético de Madrid",
    "ATLÉTICO DE MADRID": "Atlético de Madrid",
    "VALENCIA": "Valencia",
    "DEPORTIVO": "Deportivo de La Coruña",
    "DEPORTIVO LA CORUÑA": "Deportivo de La Coruña",
    "ATH.CLUB": "Athletic Club", "ATH. CLUB": "Athletic Club",
    "ATHCLUB": "Athletic Club", "ATHLETIC": "Athletic Club",
    "ATHLETIC CLUB": "Athletic Club",
    "R.SOCIEDAD": "Real Sociedad", "R. SOCIEDAD": "Real Sociedad",
    "RSOCIEDAD": "Real Sociedad", "SOCIEDAD": "Real Sociedad",
    "REAL SOCIEDAD": "Real Sociedad",
    "GETAFE": "Getafe", "GRANADA": "Granada", "GIRONA": "Girona",
    "CÓRDOBA": "Córdoba", "CORDOBA": "Córdoba",
    "CASTELLÓN": "Castellón", "CASTELLON": "Castellón",
    "MALLORCA": "Mallorca", "BURGOS": "Burgos", "OSASUNA": "Osasuna",
    "R.MADRID": "Real Madrid", "R. MADRID": "Real Madrid",
    "RMADRID": "Real Madrid", "MADRID": "Real Madrid",
    "REAL MADRID": "Real Madrid",
    "ESPANYOL": "Espanyol", "SEVILLA": "Sevilla",
    "CELTA": "Celta de Vigo", "CELTA DE VIGO": "Celta de Vigo",
    "ELCHE": "Elche",
    "ALMERÍA": "Almería", "ALMERIA": "Almería",
    "ALBACETE": "Albacete", "EIBAR": "Eibar", "ELDENSE": "Eldense",
    "CÁDIZ": "Cádiz", "CADIZ": "Cádiz",
    "ZARAGOZA": "Real Zaragoza", "REAL ZARAGOZA": "Real Zaragoza",
    "OVIEDO": "Real Oviedo", "REAL OVIEDO": "Real Oviedo",
    "HUESCA": "Huesca",
    "MIRANDÉS": "Mirandés", "MIRANDES": "Mirandés",
    "CARTAGENA": "Cartagena", "TENERIFE": "Tenerife",
    "FERROL": "Racing de Ferrol", "ANDORRA": "Andorra",
    "SPORTING": "Sporting de Gijón",
    "SPORTING GIJÓN": "Sporting de Gijón",
    "SPORTING DE GIJÓN": "Sporting de Gijón",
}

# ============ CONFIG POR DEFECTO ============
DEFAULT_MAPEO = {
    "Athletic Club": "Ath Bilbao", "Real Sociedad": "Sociedad",
    "Atlético de Madrid": "Ath Madrid", "Atlético": "Ath Madrid",
    "Real Madrid": "Real Madrid", "Barcelona": "Barcelona",
    "Villarreal": "Villarreal", "Real Betis": "Betis", "Betis": "Betis",
    "Sevilla": "Sevilla", "Valencia": "Valencia",
    "Celta de Vigo": "Celta", "Celta": "Celta",
    "Getafe": "Getafe", "Osasuna": "Osasuna", "Mallorca": "Mallorca",
    "Alavés": "Alaves", "Deportivo Alavés": "Alaves",
    "Rayo Vallecano": "Vallecano", "Las Palmas": "Las Palmas",
    "Girona": "Girona", "Espanyol": "Espanol", "RCD Espanyol": "Espanol",
    "Leganés": "Leganes", "Real Valladolid": "Valladolid",
    "Valladolid": "Valladolid", "Elche": "Elche", "Levante": "Levante",
    "Málaga": "Malaga",
    "Racing Santander": "Santander", "Real Racing Club": "Santander",
    "Deportivo de La Coruña": "La Coruna",
    "Sporting de Gijón": "Sp Gijon",
    "Andorra": "Andorra", "Almería": "Almeria", "Albacete": "Albacete",
    "Eibar": "Eibar", "Eldense": "Eldense", "Cádiz": "Cadiz",
    "Real Zaragoza": "Zaragoza", "Real Oviedo": "Oviedo",
    "Huesca": "Huesca", "Mirandés": "Mirandes", "Burgos": "Burgos",
    "Cartagena": "Cartagena", "Granada": "Granada", "Tenerife": "Tenerife",
    "Córdoba": "Cordoba", "Racing de Ferrol": "Ferrol", "Castellón": "Castellon",
    # --- Liga F (el modelo femenino usa nombres completos o abreviados) ---
    "Atlético de Madrid (F)": "Atl. Madrid",
    "Real Madrid (F)": "Real Madrid",
    "Real Sociedad (F)": "Real Sociedad",
    "Barcelona (F)": "Barcelona",
    "Valencia (F)": "Valencia",
    "Espanyol (F)": "Espanyol",
    "Sevilla (F)": "Sevilla",
    "Alavés (F)": "Alavés",
    "Athletic Club (F)": "Athletic Club",
}

DEFAULT_CONFIG = {
    "api_key_podium": "",
    "url_podium": "https://podiumbots.com/api/v1/jornadas/current",
    "competiciones_validas": ["Primera", "Segunda", "Liga F"],
    "temporadas_masculinas": ["2425", "2324", "2223"],
    "mapeo_equipos": DEFAULT_MAPEO,
    "url_football_charts": "https://zenodo.org/records/23348754/files/football_charts_matches.csv?download=1",
    "liga_f_nombre": "",
}

SELECTORES_LAE = {
    "tabla": "table.quiniela-partidos",
    "fila": "tr",
    "col_local": 0,
    "col_visitante": 1,
}

def load_config():
    if CONFIG_FILE.exists():
        try:
            return {**DEFAULT_CONFIG, **json.loads(CONFIG_FILE.read_text())}
        except Exception:
            return DEFAULT_CONFIG.copy()
    return DEFAULT_CONFIG.copy()

def save_config(cfg):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))

# ============ SESSION STATE ============
for k, v in {
    "config": load_config(),
    "df_jornada": None,
    "df_predicciones": None,
    "meta_jornada": {},
    "log": [],
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

for widget_key, config_key in [
    ("cfg_podium_key", "api_key_podium"),
]:
    if widget_key not in st.session_state:
        st.session_state[widget_key] = st.session_state.config.get(config_key, "")

# ============ CALLBACKS ============
def _sync_from_cfg_podium():
    val = st.session_state.get("cfg_podium_key", "").strip()
    st.session_state.config["api_key_podium"] = val
    save_config(st.session_state.config)

def _reset_config_callback():
    save_config(DEFAULT_CONFIG)
    st.session_state.config = DEFAULT_CONFIG.copy()
    st.session_state["cfg_podium_key"] = ""

def log(msg):
    st.session_state.log.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def _establecer_jornada(df, meta=None):
    """Valida la estructura mínima y descarta pronósticos de otra jornada."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("La jornada recibida está vacía o no es una tabla válida.")
    requeridas = {"local", "visitante", "competicion"}
    faltan = requeridas - set(df.columns)
    if faltan:
        raise ValueError(f"La jornada no contiene las columnas requeridas: {sorted(faltan)}")
    limpia = df.copy()
    for col in ("local", "visitante", "competicion"):
        limpia[col] = limpia[col].astype("string").str.strip()
    limpia = limpia.dropna(subset=["local", "visitante", "competicion"])
    limpia = limpia[(limpia["local"] != "") & (limpia["visitante"] != "") &
                    (limpia["competicion"] != "")]
    if limpia.empty:
        raise ValueError("La jornada no contiene partidos con local, visitante y competición.")
    duplicados = limpia.duplicated(subset=["local", "visitante", "competicion"], keep=False)
    if duplicados.any():
        repetidos = limpia.loc[duplicados, ["local", "visitante", "competicion"]]
        raise ValueError(f"La jornada contiene partidos duplicados: {repetidos.to_dict('records')[:5]}")
    st.session_state.df_jornada = limpia.reset_index(drop=True)
    st.session_state.meta_jornada = meta or {}
    st.session_state.df_predicciones = None
    log(f"Jornada actualizada: {len(limpia)} partidos; pronósticos anteriores invalidados")

# ============ NORMALIZACIÓN Y BÚSQUEDA DE EQUIPOS ============
def _normalizar(s):
    """Minúsculas, sin tildes, sin puntuación, espacios normalizados."""
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r'[^\w\s]', ' ', s)  # quita puntos, comas...
    return " ".join(s.lower().split())

# Expansión de abreviaturas comunes del fútbol español
_ABREV_REEMPLAZOS = [
    (r'\batl\b', 'atletico'),
    (r'\bath\b', 'athletic'),
    (r'\br\b', 'real'),
    (r'\bat\b', 'atletico'),
    (r'\bfc\b', ''),
    (r'\bcf\b', ''),
    (r'\bud\b', ''),
    (r'\bsad\b', ''),
    (r'\bde\b', ''),
    (r'\bdel\b', ''),
    (r'\bla\b', ''),
    (r'\bel\b', ''),
    (r'\blos\b', ''),
    (r'\blas\b', ''),
]

def _normalizar_equipo(s):
    """Normalización específica para nombres de equipos: expande abreviaturas
    y quita preposiciones para que 'Atl. Madrid' == 'Atlético de Madrid'."""
    s = _normalizar(s)
    for patron, reemplazo in _ABREV_REEMPLAZOS:
        s = re.sub(patron, reemplazo, s)
    return " ".join(s.split())

def _limpiar_nombre_equipo(nombre):
    if not isinstance(nombre, str):
        return nombre
    s = nombre.strip()
    for sufijo in (" (m)", " (f)", " (F)", " (M)"):
        if s.endswith(sufijo):
            s = s[: -len(sufijo)].strip()
    return s

def _buscar_equipo_en_modelo(nombre, equipos_modelo):
    """Resuelve solo coincidencias inequívocas; fuzzy queda para sugerencias."""
    if not equipos_modelo or not nombre:
        return None
    equipos_set = sorted({str(eq) for eq in equipos_modelo})
    nombre = str(nombre).strip()
    if nombre in equipos_set:
        return nombre

    sin_sufijo = _limpiar_nombre_equipo(nombre)
    if sin_sufijo in equipos_set:
        return sin_sufijo

    nombre_norm = _normalizar_equipo(sin_sufijo)
    if not nombre_norm:
        return None
    normalizados = {eq: _normalizar_equipo(eq) for eq in equipos_set}
    exactos = [eq for eq, norm in normalizados.items() if norm == nombre_norm]
    if len(exactos) == 1:
        return exactos[0]

    # Solo se acepta un substring si la relación es claramente única.
    candidatos = [eq for eq, norm in normalizados.items()
                  if norm and (nombre_norm in norm or norm in nombre_norm)]
    return candidatos[0] if len(candidatos) == 1 else None

def _sugerir_equipos(nombre, equipos_modelo, n=3):
    """Devuelve hasta n equipos del modelo más parecidos al nombre dado."""
    if not equipos_modelo or not nombre:
        return []
    nombre_norm = _normalizar_equipo(str(nombre))
    mapa_norm = {str(eq): _normalizar_equipo(str(eq)) for eq in equipos_modelo}
    matches = get_close_matches(nombre_norm, list(mapa_norm.values()),
                                n=n, cutoff=0.4)
    resultado = []
    for m in matches:
        for eq, norm in mapa_norm.items():
            if norm == m and eq not in resultado:
                resultado.append(eq)
                break
    return resultado

# Variantes conocidas entre proveedores de jornadas y football-data.co.uk.
# Se usan solo como candidatos exactos normalizados; nunca como fuzzy auto-match.
_ALIAS_EQUIPOS_PREDICCION = {
    "alaves": ("Alaves", "Deportivo Alaves", "Deportivo Alavés", "Alavés"),
    "deportivo alaves": ("Alaves", "Deportivo Alaves", "Deportivo Alavés", "Alavés"),
    "espanyol": ("Espanol", "Espanyol", "RCD Espanyol", "Espanyol Barcelona"),
    "espanol": ("Espanol", "Espanyol", "RCD Espanyol", "Espanyol Barcelona"),
    "espanyol barcelona": ("Espanol", "Espanyol", "RCD Espanyol", "Espanyol Barcelona"),
    "real madrid": ("Real Madrid", "Real Madrid CF"),
}

def _resolver_equipo_para_modelo(nombre, equipos_modelo, mapeo=None):
    """Resuelve el nombre mediante equivalencias configuradas y alias seguros.

    Solo devuelve una coincidencia exacta o normalizada inequívoca. Las
    sugerencias fuzzy se reservan para mostrar al usuario, nunca para predecir.
    """
    if not nombre or not equipos_modelo:
        return None
    mapeo = mapeo or {}
    original = str(nombre).strip()
    limpio = _limpiar_nombre_equipo(original)
    candidatos = [original, limpio]

    # Aplicar las equivalencias configuradas en la app en ambos formatos.
    for clave in (original, limpio, original.upper(), limpio.upper()):
        valor = mapeo.get(clave)
        if valor:
            candidatos.append(str(valor).strip())

    # Añadir variantes lingüísticas/abreviadas conocidas.
    for base in (original, limpio):
        norm = _normalizar_equipo(base)
        for alias in _ALIAS_EQUIPOS_PREDICCION.get(norm, ()):
            candidatos.append(alias)

    # También buscar el alias inverso: el histórico puede guardar la variante
    # larga mientras la jornada trae la corta.
    normalizados_alias = set()
    for base in (original, limpio, *candidatos):
        normalizados_alias.add(_normalizar_equipo(str(base)))
    for clave, variantes in _ALIAS_EQUIPOS_PREDICCION.items():
        if any(_normalizar_equipo(v) in normalizados_alias for v in variantes):
            candidatos.extend(variantes)

    vistos = set()
    for candidato in candidatos:
        if not candidato:
            continue
        clave = _normalizar_equipo(candidato)
        if clave in vistos:
            continue
        vistos.add(clave)
        encontrado = _buscar_equipo_en_modelo(str(candidato), equipos_modelo)
        if encontrado is not None:
            return encontrado
    return None

# ============ HELPERS MCP ============
def ejecutar_mcp(coro):
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()
    except Exception as e:
        return e

def _desempaquetar_error(e):
    if hasattr(e, "exceptions") and e.exceptions:
        return e.exceptions[0]
    return e

def _parse_mcp_result(result):
    if not hasattr(result, "content") or not result.content:
        return result
    contenidos = []
    for c in result.content:
        tipo = getattr(c, "type", None)
        texto = getattr(c, "text", None)
        if tipo == "text" and texto is not None:
            try:
                contenidos.append(json.loads(texto))
            except Exception:
                contenidos.append(texto)
        else:
            contenidos.append(str(c))
    if len(contenidos) == 1:
        return contenidos[0]
    return contenidos

async def _mcp_list_tools_stdio(command, args):
    params = StdioServerParameters(command=command, args=args)
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                return [
                    {"name": t.name, "description": getattr(t, "description", ""),
                     "inputSchema": getattr(t, "inputSchema", {})}
                    for t in tools.tools
                ]
    except Exception as e:
        raise RuntimeError(f"Error real MCP: {_desempaquetar_error(e)}") from e

async def _mcp_call_tool_stdio(command, args, tool_name, tool_args):
    params = StdioServerParameters(command=command, args=args)
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, tool_args or {})
                return _parse_mcp_result(result)
    except Exception as e:
        raise RuntimeError(f"Error real MCP: {_desempaquetar_error(e)}") from e

async def _mcp_list_tools_http(url):
    try:
        async with streamablehttp_client(url) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                return [
                    {"name": t.name, "description": getattr(t, "description", ""),
                     "inputSchema": getattr(t, "inputSchema", {})}
                    for t in tools.tools
                ]
    except Exception as e:
        raise RuntimeError(f"Error real MCP HTTP: {_desempaquetar_error(e)}") from e

async def _mcp_call_tool_http(url, tool_name, tool_args):
    try:
        async with streamablehttp_client(url) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, tool_args or {})
                return _parse_mcp_result(result)
    except Exception as e:
        raise RuntimeError(f"Error real MCP HTTP: {_desempaquetar_error(e)}") from e

# ============ HELPERS DE DATOS ============
def descargar_football_data(season, division):
    url = f"https://www.football-data.co.uk/mmz4281/{season}/{division}.csv"
    try:
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        path = DATA_HIST / f"{division}_{season}.csv"
        path.write_bytes(r.content)
        return path, len(r.content), None
    except Exception as e:
        return None, 0, str(e)

def descargar_openfootball(temporadas, divisiones):
    """Importa resultados de España desde OpenFootball (CC0 / dominio público).

    Solo incorpora partidos con marcador final válido; no confunde fixtures futuros
    con resultados. Los CSV se guardan separados por división y temporada.
    """
    import io
    if not temporadas or not divisiones:
        raise ValueError("Selecciona al menos una temporada y una división.")
    codigos = {"Primera": "es.1", "Segunda": "es.2", "SP1": "es.1", "SP2": "es.2"}
    resumen = []
    for temporada in temporadas:
        temporada = str(temporada).strip()
        if not re.fullmatch(r"20\d{2}-\d{2}", temporada):
            raise ValueError(f"Formato de temporada no válido: {temporada}. Usa YYYY-YY.")
        for division in divisiones:
            if division not in codigos:
                raise ValueError(f"División no reconocida: {division}")
            codigo = codigos[division]
            url = f"https://raw.githubusercontent.com/openfootball/football.json/master/{temporada}/{codigo}.json"
            resp = requests.get(url, timeout=40, headers={"User-Agent": "QuinielaPredictor/2.0"})
            if resp.status_code == 404:
                resumen.append({"temporada": temporada, "division": division, "partidos": 0, "estado": "No publicada"})
                continue
            resp.raise_for_status()
            payload = resp.json()
            matches = payload.get("matches", []) if isinstance(payload, dict) else []
            filas = []
            for m in matches:
                score_raw = m.get("score") or {}
                score = score_raw.get("ft") if isinstance(score_raw, dict) else score_raw
                if not isinstance(score, list) or len(score) != 2:
                    continue
                try:
                    hg, ag = int(score[0]), int(score[1])
                    fecha = pd.to_datetime(m.get("date"), errors="raise")
                except (TypeError, ValueError, OverflowError):
                    continue
                home, away = str(m.get("team1") or "").strip(), str(m.get("team2") or "").strip()
                if not home or not away or home.casefold() == away.casefold() or hg < 0 or ag < 0:
                    continue
                filas.append({"Date": fecha.strftime("%d/%m/%Y"), "HomeTeam": home,
                              "AwayTeam": away, "FTHG": hg, "FTAG": ag,
                              "Season": temporada, "Division": division,
                              "Source": "OpenFootball CC0"})
            if not filas:
                resumen.append({"temporada": temporada, "division": division, "partidos": 0, "estado": "Sin resultados válidos"})
                continue
            df = pd.DataFrame(filas).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"])
            destino = DATA_HIST / f"openfootball_{codigo}_{temporada}.csv"
            temporal = destino.with_suffix(".tmp")
            df.to_csv(temporal, index=False, encoding="utf-8-sig")
            temporal.replace(destino)
            resumen.append({"temporada": temporada, "division": division,
                            "partidos": len(df), "estado": "Importado"})
    return pd.DataFrame(resumen)


def obtener_jornada_openfootball(temporada, division):
    """Carga la próxima jornada disponible desde el calendario público OpenFootball."""
    codigos = {"Primera": "es.1", "Segunda": "es.2"}
    if division not in codigos:
        raise ValueError("Selecciona Primera o Segunda.")
    if not re.fullmatch(r"20\d{2}-\d{2}", str(temporada).strip()):
        raise ValueError("La temporada debe tener formato YYYY-YY.")
    url = f"https://raw.githubusercontent.com/openfootball/football.json/master/{temporada}/{codigos[division]}.json"
    resp = requests.get(url, timeout=40, headers={"User-Agent": "QuinielaPredictor/2.0"})
    resp.raise_for_status()
    payload = resp.json()
    matches = payload.get("matches", []) if isinstance(payload, dict) else []
    filas = []
    hoy = pd.Timestamp.now().normalize()
    for m in matches:
        fecha = pd.to_datetime(m.get("date"), errors="coerce")
        score_raw = m.get("score") or {}
        score = score_raw.get("ft") if isinstance(score_raw, dict) else score_raw
        tiene_final = isinstance(score, list) and len(score) == 2
        if pd.isna(fecha) or fecha.normalize() < hoy or tiene_final:
            continue
        local, visitante = str(m.get("team1") or "").strip(), str(m.get("team2") or "").strip()
        if not local or not visitante:
            continue
        filas.append({"fecha": fecha, "jornada": str(m.get("round") or "Próximos partidos"),
                      "local": local, "visitante": visitante, "competicion": division})
    if not filas:
        raise ValueError("OpenFootball no tiene próximos partidos pendientes para esa temporada/división.")
    futuros = pd.DataFrame(filas).sort_values("fecha")
    ronda = futuros.iloc[0]["jornada"]
    jornada = futuros[futuros["jornada"] == ronda].copy()
    jornada = jornada.sort_values("fecha").reset_index(drop=True)
    return jornada, {"temporada": temporada, "jornada": ronda,
                     "titulo": f"{division} · {ronda} · OpenFootball", "lock_at": None}


def _metricas_1x2(real, probs):
    """Métricas multiclase: acierto, Brier (suma de clases) y log-loss."""
    import numpy as np
    real = np.asarray(real, dtype=int)
    probs = np.asarray(probs, dtype=float)
    if len(real) == 0:
        return {"partidos": 0, "acierto_1x2": float("nan"),
                "brier": float("nan"), "log_loss": float("nan")}
    onehot = np.eye(3)[real]
    elegidos = probs[np.arange(len(real)), real]
    return {
        "partidos": int(len(real)),
        "acierto_1x2": float((np.argmax(probs, axis=1) == real).mean()),
        "brier": float(((probs - onehot) ** 2).sum(axis=1).mean()),
        "log_loss": float(-np.log(np.clip(elegidos, 1e-12, 1.0)).mean()),
    }


def _diagnostico_backtest(out, resumen_base, excluidos):
    """Tablas de diagnóstico calculadas solo sobre predicciones fuera de muestra."""
    import numpy as np
    signos = {0: "1", 1: "X", 2: "2"}
    probs = out[["p1", "px", "p2"]].to_numpy(dtype=float)
    real = out["real"].to_numpy(dtype=int)
    pred = out["pred"].to_numpy(dtype=int)
    confianza = probs.max(axis=1)
    correcto = (pred == real)

    por_signo = []
    for signo in (0, 1, 2):
        mask = pred == signo
        por_signo.append({
            "Signo pronosticado": signos[signo],
            "Pronósticos": int(mask.sum()),
            "Acierto": float(correcto[mask].mean()) if mask.any() else float("nan"),
            "Probabilidad media": float(probs[mask, signo].mean()) if mask.any() else float("nan"),
            "Frecuencia real": float((real[mask] == signo).mean()) if mask.any() else float("nan"),
        })

    bins = [0.33, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.000001]
    etiquetas = ["33–40 %", "40–50 %", "50–60 %", "60–70 %", "70–80 %", "80–90 %", "90–100 %"]
    grupos = pd.cut(confianza, bins=bins, labels=etiquetas, right=False, include_lowest=True)
    calibracion = []
    for etiqueta in etiquetas:
        mask = np.asarray(grupos == etiqueta)
        if mask.any():
            calibracion.append({"Confianza máxima": etiqueta, "Partidos": int(mask.sum()),
                                "Confianza media": float(confianza[mask].mean()),
                                "Acierto observado": float(correcto[mask].mean())})

    por_temporada = []
    out = out.copy()
    out["temporada"] = out["date"].dt.year.astype(str)
    for temporada, grupo in out.groupby("temporada", sort=True):
        m = _metricas_1x2(grupo["real"], grupo[["p1", "px", "p2"]])
        por_temporada.append({"Año": temporada, "Partidos": m["partidos"],
                              "Acierto": m["acierto_1x2"], "Brier": m["brier"],
                              "Log-loss": m["log_loss"]})

    return {
        "por_signo": pd.DataFrame(por_signo),
        "calibracion": pd.DataFrame(calibracion),
        "por_temporada": pd.DataFrame(por_temporada),
        "confianza_mayor_90": int((confianza >= 0.90).sum()),
        "fallos_mayor_90": int(((confianza >= 0.90) & (~correcto)).sum()),
        "excluidos": excluidos,
        "referencia_uniforme": resumen_base["uniforme"],
        "referencia_frecuencia_historica": resumen_base["frecuencia_historica"],
    }


def backtest_temporal(df, min_entrenamiento=250, bloque=80):
    """Backtest walk-forward sin fuga temporal con Dixon-Coles y referencias.

    Los partidos de cada fecha se predicen con datos estrictamente anteriores.
    Añade referencias uniformes y de frecuencias históricas calculadas solo con
    el bloque de entrenamiento, además de diagnósticos de cobertura/confianza.
    """
    import numpy as np
    if not PENALTYBLOG_OK:
        raise RuntimeError("Instala penaltyblog para ejecutar el backtesting Dixon-Coles.")
    datos = df.copy()
    requeridas = ["date", "home_team", "away_team", "home_goals", "away_goals"]
    faltan = [c for c in requeridas if c not in datos.columns]
    if faltan:
        raise ValueError(f"Faltan columnas necesarias para backtesting: {faltan}")
    datos["date"] = pd.to_datetime(datos["date"], errors="coerce")
    datos["home_goals"] = pd.to_numeric(datos["home_goals"], errors="coerce")
    datos["away_goals"] = pd.to_numeric(datos["away_goals"], errors="coerce")
    datos = datos.dropna(subset=requeridas)
    datos = datos[(datos.home_goals >= 0) & (datos.away_goals >= 0)]
    datos = datos.sort_values("date").reset_index(drop=True)
    if len(datos) < min_entrenamiento + 30:
        raise ValueError(f"Se necesitan al menos {min_entrenamiento + 30} partidos válidos; hay {len(datos)}.")

    predicciones = []
    excluidos = {"partidos_test": 0, "sin_equipo_en_entrenamiento": 0,
                 "probabilidades_invalidas": 0, "bloques": 0}
    fechas = pd.Series(datos["date"].drop_duplicates().sort_values().tolist())
    primer_bloque = next((i for i, fecha in enumerate(fechas)
                          if int((datos["date"] < fecha).sum()) >= min_entrenamiento), None)
    if primer_bloque is None:
        raise ValueError("No hay suficientes partidos anteriores a un corte temporal válido.")

    for inicio in range(primer_bloque, len(fechas), bloque):
        fecha_inicio = fechas.iloc[inicio]
        fecha_fin = fechas.iloc[min(inicio + bloque - 1, len(fechas) - 1)]
        train = datos[datos["date"] < fecha_inicio]
        test = datos[(datos["date"] >= fecha_inicio) & (datos["date"] <= fecha_fin)]
        if len(train) < min_entrenamiento or test.empty:
            continue
        excluidos["bloques"] += 1
        modelo = DixonColesGoalModel(train.home_goals.values, train.away_goals.values,
                                     train.home_team.values, train.away_team.values)
        modelo.fit()
        roster = set(modelo.teams)
        train_real = np.where(train.home_goals > train.away_goals, 0,
                              np.where(train.home_goals == train.away_goals, 1, 2))
        conteos = np.bincount(train_real.astype(int), minlength=3).astype(float)
        prior = (conteos + 1.0) / (conteos.sum() + 3.0)  # suavizado de Laplace

        for _, row in test.iterrows():
            excluidos["partidos_test"] += 1
            if row.home_team not in roster or row.away_team not in roster:
                excluidos["sin_equipo_en_entrenamiento"] += 1
                continue
            try:
                pr = modelo.predict(row.home_team, row.away_team)
                probs = np.asarray([float(pr.home_win), float(pr.draw), float(pr.away_win)], dtype=float)
            except Exception:
                excluidos["probabilidades_invalidas"] += 1
                continue
            if (not np.isfinite(probs).all()) or (probs < 0).any() or probs.sum() <= 0:
                excluidos["probabilidades_invalidas"] += 1
                continue
            probs = np.clip(probs / probs.sum(), 1e-8, 1.0)
            probs = probs / probs.sum()
            real = 0 if row.home_goals > row.away_goals else 1 if row.home_goals == row.away_goals else 2
            pred = int(np.argmax(probs))
            predicciones.append({
                "date": row.date, "home": row.home_team, "away": row.away_team,
                "real": real, "pred": pred, "p1": probs[0], "px": probs[1], "p2": probs[2],
                "base_p1": prior[0], "base_px": prior[1], "base_p2": prior[2],
            })

    if not predicciones:
        raise ValueError("No se pudieron evaluar partidos: revisa continuidad de temporadas y nombres de equipos.")
    out = pd.DataFrame(predicciones).sort_values("date").reset_index(drop=True)
    probs = out[["p1", "px", "p2"]].to_numpy(dtype=float)
    base_probs = out[["base_p1", "base_px", "base_p2"]].to_numpy(dtype=float)
    uniformes = np.full((len(out), 3), 1.0 / 3.0)
    met = _metricas_1x2(out["real"], probs)
    met.update({"desde": out.date.min().strftime("%d/%m/%Y"),
                "hasta": out.date.max().strftime("%d/%m/%Y"),
                "partidos_test": excluidos["partidos_test"],
                "cobertura": len(out) / max(excluidos["partidos_test"], 1)})
    resumen_base = {"uniforme": _metricas_1x2(out["real"], uniformes),
                    "frecuencia_historica": _metricas_1x2(out["real"], base_probs)}
    met["referencia_uniforme"] = resumen_base["uniforme"]
    met["referencia_frecuencia_historica"] = resumen_base["frecuencia_historica"]
    out.attrs["metrics"] = met
    out.attrs["diagnostics"] = _diagnostico_backtest(out, resumen_base, excluidos)
    return out


def cargar_historicos_masc():
    """Carga resultados masculinos y etiqueta su división desde el archivo de origen.

    Conserva procedencia; los ficheros sin división reconocible quedan excluidos del
    entrenamiento para impedir que Primera y Segunda se mezclen.
    """
    files = sorted(DATA_HIST.glob("*.csv"))
    if not files:
        return None
    dfs = []
    for f in files:
        try:
            try:
                raw = pd.read_csv(f, encoding='utf-8-sig',
                                  usecols=['Date', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'])
            except UnicodeDecodeError:
                raw = pd.read_csv(f, encoding='latin-1',
                                  usecols=['Date', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG'])
            raw.columns = ['date', 'home_team', 'away_team', 'home_goals', 'away_goals']
            raw["_source_file"] = f.name
            nombre_archivo = f.name.lower()
            if nombre_archivo.startswith("sp1_") or "es.1_" in nombre_archivo:
                raw["_division"] = "Primera"
            elif nombre_archivo.startswith("sp2_") or "es.2_" in nombre_archivo:
                raw["_division"] = "Segunda"
            else:
                raw["_division"] = "SIN_CLASIFICAR"
            dfs.append(raw)
        except Exception as e:
            log(f"Archivo histórico masculino omitido {f.name}: {e}")
    if not dfs:
        return None
    df = pd.concat(dfs, ignore_index=True)
    df['date'] = pd.to_datetime(df['date'], dayfirst=True, errors='coerce')
    for col in ('home_goals', 'away_goals'):
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df['home_team'] = df['home_team'].astype('string').str.strip()
    df['away_team'] = df['away_team'].astype('string').str.strip()
    df = df.dropna(subset=['date', 'home_goals', 'away_goals', 'home_team', 'away_team'])
    # Los marcadores de fútbol deben ser enteros no negativos.
    valid_scores = (
        (df['home_goals'] >= 0) & (df['away_goals'] >= 0) &
        (df['home_goals'] % 1 == 0) & (df['away_goals'] % 1 == 0)
    )
    df = df[valid_scores]
    df = df[(df['home_team'] != '') & (df['away_team'] != '') &
            (df['home_team'] != df['away_team'])]
    # Deduplicación tolerante a variantes de nombre entre proveedores.
    def _clave_dedupe(nombre):
        n = _normalizar_equipo(str(nombre))
        equivalencias = {
            "deportivo alaves": "alaves", "deportivo alaves": "alaves",
            "rcd espanyol barcelona": "espanyol", "espanyol barcelona": "espanyol",
            "real betis balompie": "betis", "betis": "betis",
            "real sociedad futbol": "real sociedad", "sociedad": "real sociedad",
            "club atletico madrid": "atletico madrid", "atletico madrid": "atletico madrid",
            "rc celta vigo": "celta vigo", "celta": "celta vigo",
            "real racing club santander": "racing santander", "racing santander": "racing santander",
            "rc deportivo coruna": "deportivo coruna", "deportivo coruna": "deportivo coruna",
            "fc barcelona": "barcelona", "barcelona": "barcelona",
        }
        return equivalencias.get(n, n)
    df["_home_key"] = df["home_team"].map(_clave_dedupe)
    df["_away_key"] = df["away_team"].map(_clave_dedupe)
    df = df.drop_duplicates(subset=["date", "_division", "_home_key", "_away_key"], keep="last")
    df = df.drop(columns=["_home_key", "_away_key"])
    if df.empty:
        return None
    return df.sort_values('date').reset_index(drop=True)

def _leer_csv_flexible(path):
    """Lee CSV de proveedores distintos probando codificaciones y separadores."""
    ultimo_error = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            df = pd.read_csv(path, sep=None, engine="python", encoding=encoding,
                             low_memory=False)
            if len(df.columns) > 1:
                return df
        except Exception as exc:
            ultimo_error = exc
        for sep in (",", ";", "\t"):
            try:
                df = pd.read_csv(path, sep=sep, encoding=encoding, low_memory=False)
                if len(df.columns) > 1:
                    return df
            except Exception as exc:
                ultimo_error = exc
    raise ValueError(f"No se pudo interpretar el CSV: {ultimo_error}")


def _normalizar_csv_ligaf(raw, source_name=""):
    """Normaliza CSV de Liga F (Bet-Done, Football Charts y CSV propios).

    No presupone que los CSV tengan el mismo esquema. Solo marca como Liga F
    los archivos descargados desde el endpoint explícito de Bet-Done.
    """
    df = raw.copy()
    cols = _detectar_columnas(df)

    # Variantes habituales de cabeceras que no cubre el detector general.
    lower = {str(c).strip().casefold(): c for c in df.columns}
    def pick(names):
        for name in names:
            if name in lower:
                return lower[name]
        return None

    home_col = cols.get("local") or pick(["home", "home name", "home team name", "home_team_name", "team 1", "home_name_short"])
    away_col = cols.get("visitante") or pick(["away", "away name", "away team name", "away_team_name", "team 2", "away_name_short"])
    date_col = cols.get("fecha") or pick(["date", "match date", "match_date", "datetime", "date_gmt", "fixture_date"])
    hg_col = cols.get("goles_local") or pick(["home score", "score home", "goals home", "home goals", "home_team_goal_count", "home_goals_ft"])
    ag_col = cols.get("goles_visitante") or pick(["away score", "score away", "goals away", "away goals", "away_team_goal_count", "away_goals_ft"])

    # Bet-Done presenta el enfrentamiento como "Local — Visitante" y el
    # resultado final como "1:0" en sus tablas; soportamos ese esquema también.
    match_col = pick(["match", "fixture", "game", "partido"])
    if (home_col is None or away_col is None) and match_col is not None:
        parsed = df[match_col].astype("string").str.split(
            r"\s+[—–−]\s+|\s+-\s+", n=1, expand=True, regex=True
        )
        if parsed.shape[1] >= 2:
            df["_home_from_match"] = parsed[0].str.strip()
            df["_away_from_match"] = parsed[1].str.strip()
            home_col, away_col = "_home_from_match", "_away_from_match"

    score_col = pick(["score", "ft score", "full time score", "result score", "final score"])
    if (hg_col is None or ag_col is None) and score_col is not None:
        score = df[score_col].astype("string").str.extract(
            r"^\s*(\d{1,2})\s*[:：-]\s*(\d{1,2})(?:\s|$|\()"
        )
        df["_home_goals_from_score"] = pd.to_numeric(score[0], errors="coerce")
        df["_away_goals_from_score"] = pd.to_numeric(score[1], errors="coerce")
        hg_col = hg_col or "_home_goals_from_score"
        ag_col = ag_col or "_away_goals_from_score"

    if home_col is not None:
        df["home_team"] = df[home_col]
    if away_col is not None:
        df["away_team"] = df[away_col]
    if date_col is not None:
        try:
            # format="mixed" evita interpretar mal fechas ISO y dd.mm.yyyy mezcladas.
            df["date"] = pd.to_datetime(
                df[date_col], format="mixed", dayfirst=True, errors="coerce"
            )
        except TypeError:  # Compatibilidad con versiones antiguas de pandas.
            df["date"] = pd.to_datetime(df[date_col], dayfirst=True, errors="coerce")
    if hg_col is not None:
        df["home_goals"] = pd.to_numeric(df[hg_col], errors="coerce")
    if ag_col is not None:
        df["away_goals"] = pd.to_numeric(df[ag_col], errors="coerce")

    # Estos ficheros proceden de una URL exclusiva de Liga F, por lo que su
    # competición queda identificada aunque el proveedor no incluya esa columna.
    if Path(str(source_name)).name.startswith("betdone_liga_f_"):
        df["league_name"] = "Liga F"
        df["country"] = "Spain"
    df["_source_file"] = Path(str(source_name)).name if source_name else "upload"
    return df


# StatsBomb Open Data: fuente gratuita y sin clave API.
# Cobertura de Liga F verificada en el repositorio: temporada 2023/2024.
STATSBOMB_LIGAF_URL = (
    "https://raw.githubusercontent.com/statsbomb/open-data/master/"
    "data/matches/182/281.json"
)


def descargar_statsbomb_ligaf():
    """Descarga y normaliza la temporada 2023/24 de Liga F desde StatsBomb.

    La función falla de forma cerrada: solo acepta registros identificados como
    Liga F, España y fútbol femenino. No mezcla otras competiciones.
    """
    respuesta = requests.get(
        STATSBOMB_LIGAF_URL,
        timeout=60,
        headers={"User-Agent": "QuinielaPredictor/1.0 (Liga F open-data importer)"},
    )
    respuesta.raise_for_status()
    try:
        partidos = respuesta.json()
    except ValueError as exc:
        raise ValueError("StatsBomb no ha devuelto un JSON válido.") from exc
    if not isinstance(partidos, list):
        raise ValueError("El formato de StatsBomb ha cambiado: se esperaba una lista de partidos.")

    filas = []
    descartados = 0
    for partido in partidos:
        if not isinstance(partido, dict):
            descartados += 1
            continue
        comp = partido.get("competition") or {}
        season = partido.get("season") or {}
        home = partido.get("home_team") or {}
        away = partido.get("away_team") or {}
        es_liga_f = (
            str(comp.get("competition_id", "")) == "182"
            and str(comp.get("competition_name", "")).strip().casefold() == "liga f"
            and str(comp.get("country_name", "")).strip().casefold() == "spain"
            and str(season.get("season_id", "")) == "281"
            and str(season.get("season_name", "")).strip() == "2023/2024"
            and str(home.get("home_team_gender", "")).casefold() == "female"
            and str(away.get("away_team_gender", "")).casefold() == "female"
        )
        if not es_liga_f:
            descartados += 1
            continue

        fecha = partido.get("match_date")
        local = home.get("home_team_name")
        visitante = away.get("away_team_name")
        goles_local = partido.get("home_score")
        goles_visitante = partido.get("away_score")
        if not all([fecha, local, visitante]) or goles_local is None or goles_visitante is None:
            descartados += 1
            continue
        try:
            gl, gv = int(goles_local), int(goles_visitante)
            fecha_dt = pd.to_datetime(fecha, errors="raise")
            if gl < 0 or gv < 0 or not str(local).strip() or not str(visitante).strip():
                raise ValueError("Marcador o equipo inválido")
        except (TypeError, ValueError, OverflowError):
            descartados += 1
            continue

        filas.append({
            "date": fecha_dt,
            "home_team": str(local).strip(),
            "away_team": str(visitante).strip(),
            "home_goals": gl,
            "away_goals": gv,
            "league_name": "Liga F",
            "country": "Spain",
            "competition_gender": "female",
            "season_name": "2023/2024",
            "match_id": partido.get("match_id"),
            "source": "StatsBomb Open Data",
        })

    df = pd.DataFrame(filas)
    if len(df) < 10:
        raise ValueError(
            "StatsBomb ha devuelto menos de 10 partidos válidos de Liga F 2023/24. "
            "No se ha sustituido ningún archivo. Puede haber cambiado el origen o su esquema."
        )
    df = df.drop_duplicates(subset=["date", "home_team", "away_team"], keep="last")
    df = df.sort_values("date").reset_index(drop=True)

    destino = DATA_LIGAF / "statsbomb_liga_f_2023_2024.csv"
    temporal = destino.with_suffix(".tmp")
    try:
        df.to_csv(temporal, index=False, encoding="utf-8-sig")
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)
    return destino, len(df), descartados



# FootyStats publica "Primera Division Women" dentro de Spain - Current Season.
# El enlace corresponde al botón "League CSV" de esa competición.
FOOTYSTATS_LIGAF_CSV_URL = "https://footystats.org/c-dl.php?comp=17368&type=league"


def _temporada_futbol_actual(fecha=None):
    fecha = fecha or datetime.now()
    inicio = fecha.year if fecha.month >= 7 else fecha.year - 1
    return f"{inicio}/{inicio + 1}"


def descargar_footystats_ligaf():
    """Descarga el CSV público de temporada actual de FootyStats y lo valida.

    No usa credenciales ni intenta saltarse controles de acceso. Si FootyStats
    devuelve HTML, login o una respuesta no CSV, se informa y se mantiene intacto
    el histórico local.
    """
    from io import BytesIO

    respuesta = requests.get(
        FOOTYSTATS_LIGAF_CSV_URL,
        timeout=60,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; QuinielaPredictor/1.0)",
            "Accept": "text/csv,text/plain,application/octet-stream,*/*",
        },
        allow_redirects=True,
    )
    respuesta.raise_for_status()
    contenido = respuesta.content
    inicio_bytes = contenido[:500].lstrip().lower()
    content_type = str(respuesta.headers.get("Content-Type", "")).casefold()
    if ("text/html" in content_type or inicio_bytes.startswith(b"<!doctype html")
            or inicio_bytes.startswith(b"<html") or b"sign in" in inicio_bytes
            or b"login" in inicio_bytes):
        raise ValueError(
            "FootyStats no ha entregado un CSV descargable: ha devuelto una página HTML "
            "o de acceso. Puede requerir iniciar sesión, tener permisos de descarga o "
            "haber cambiado el enlace. No se ha modificado el histórico. Puedes descargar "
            "el CSV desde la web y subirlo en la opción de importación manual."
        )
    if not contenido or len(contenido) < 100:
        raise ValueError("FootyStats ha devuelto un archivo vacío o demasiado pequeño.")

    raw = None
    ultimo_error = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            candidato = pd.read_csv(
                BytesIO(contenido), sep=None, engine="python", encoding=encoding
            )
            if len(candidato.columns) > 1:
                raw = candidato
                break
        except Exception as exc:
            ultimo_error = exc
    if raw is None:
        raise ValueError(f"No se pudo interpretar el CSV de FootyStats: {ultimo_error}")

    columnas = _detectar_columnas(raw)
    liga_col, pais_col = columnas.get("liga"), columnas.get("pais")
    if not liga_col or not pais_col:
        raise ValueError(
            "El CSV descargado no incluye columnas reconocibles de competición y país. "
            f"Columnas recibidas: {list(raw.columns)[:25]}"
        )

    filtrado = _filtrar_ligaf(raw, liga_col, pais_col)
    if filtrado.empty:
        ligas = raw[liga_col].dropna().astype(str).value_counts().head(12).to_dict()
        paises = raw[pais_col].dropna().astype(str).value_counts().head(12).to_dict()
        raise ValueError(
            "El CSV de FootyStats no contiene filas reconocibles como Primera Division "
            f"Women de España. Ligas detectadas: {ligas}. Países detectados: {paises}."
        )

    temporada = _temporada_futbol_actual()
    normalizado = _preparar_importacion_manual_ligaf(
        filtrado, "FootyStats", temporada, True
    )
    destino = guardar_importacion_manual_ligaf(
        normalizado, "FootyStats", temporada
    )
    return destino, len(normalizado), temporada, len(raw) - len(filtrado)


def _leer_archivo_subido_ligaf(uploaded_file):
    """Lee CSV o Excel subido desde un proveedor; no realiza scraping."""
    nombre = Path(uploaded_file.name).name
    contenido = uploaded_file.getvalue()
    ext = Path(nombre).suffix.lower()
    if ext in (".xlsx", ".xls"):
        try:
            from io import BytesIO
            return pd.read_excel(BytesIO(contenido), sheet_name=0)
        except ImportError as exc:
            raise ValueError(
                "Falta el lector de Excel. Instala openpyxl (pip install openpyxl) "
                "para archivos .xlsx; para .xls puede ser necesario xlrd. "
                "También puedes exportar el archivo como CSV."
            ) from exc
        except Exception as exc:
            detalle = str(exc)
            if "openpyxl" in detalle.casefold() or "xlrd" in detalle.casefold():
                detalle += " | Instala el motor correspondiente: pip install openpyxl xlrd"
            raise ValueError(f"No se pudo leer el Excel: {detalle}") from exc
    if ext == ".csv":
        from io import BytesIO
        ultimo_error = None
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                df = pd.read_csv(BytesIO(contenido), sep=None, engine="python", encoding=enc)
                if len(df.columns) > 1:
                    return df
            except Exception as exc:
                ultimo_error = exc
        raise ValueError(f"No se pudo leer el CSV: {ultimo_error}")
    raise ValueError("Formato no admitido. Sube un archivo CSV o Excel (.xlsx/.xls).")


def _preparar_importacion_manual_ligaf(raw, proveedor, temporada, confirmar_ligaf):
    """Normaliza un archivo manual. Nunca consulta FootyStats/FotMob ni extrae datos de sus apps."""
    if not confirmar_ligaf:
        raise ValueError("Confirma que el archivo corresponde exclusivamente a Liga F española.")
    if raw is None or raw.empty:
        raise ValueError("El archivo no contiene filas.")

    df = _normalizar_csv_ligaf(raw, f"manual_{proveedor}_{temporada}")
    requeridas = ["home_team", "away_team", "home_goals", "away_goals"]
    faltan = [c for c in requeridas if c not in df.columns]
    if faltan:
        raise ValueError(
            "No reconozco las columnas necesarias: " + ", ".join(faltan) +
            ". Se necesitan equipo local, equipo visitante y goles finales de ambos equipos."
        )

    # Si el archivo incluye competición/país/género, se utilizan como salvaguarda.
    cols = _detectar_columnas(raw)
    if cols.get("liga") and cols["liga"] in df.columns:
        filtrado = _filtrar_ligaf(df, cols["liga"], cols.get("pais"))
        if filtrado.empty:
            raise ValueError(
                "El archivo incluye una columna de competición, pero no he podido "
                "identificar registros de Liga F española. Revisa que no sea un archivo "
                "de otra liga o que la exportación incluya la competición correcta."
            )
        df = filtrado

    # Metadatos de país/género: rechazar explícitamente contradicciones.
    for key in ("pais",):
        col = cols.get(key)
        if col and col in df.columns:
            vals = df[col].dropna().astype(str).str.casefold().str.strip().unique().tolist()
            paises_ok = {"spain", "españa", "espana", "esp", "es", "sp"}
            if vals and not all(v in paises_ok for v in vals):
                raise ValueError(f"El archivo contiene países distintos de España: {vals[:8]}")
    columnas_genero = [c for c in raw.columns if str(c).strip().casefold() in
                       {"gender", "competition_gender", "home_team_gender", "away_team_gender"}]
    valores_genero = []
    for genero_col in columnas_genero:
        valores_genero.extend(raw[genero_col].dropna().astype(str).str.casefold().str.strip().unique().tolist())
    if valores_genero:
        generos_femeninos = {"female", "women", "woman", "f", "femenino", "femenina"}
        generos_masculinos = {"male", "men", "man", "m", "masculino"}
        if any(v in generos_masculinos for v in valores_genero):
            raise ValueError(f"El archivo contiene registros identificados como masculinos: {valores_genero[:8]}")
        if any(v not in generos_femeninos for v in valores_genero):
            raise ValueError(f"No reconozco algunos valores de género: {valores_genero[:8]}")

    df["date"] = pd.to_datetime(df.get("date"), errors="coerce", dayfirst=True)
    for c in ("home_goals", "away_goals"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["home_team"] = df["home_team"].astype("string").str.strip()
    df["away_team"] = df["away_team"].astype("string").str.strip()
    df = df.dropna(subset=["date", "home_team", "away_team", "home_goals", "away_goals"])
    df = df[(df.home_team != "") & (df.away_team != "") & (df.home_team != df.away_team)]
    df = df[(df.home_goals >= 0) & (df.away_goals >= 0) &
            (df.home_goals % 1 == 0) & (df.away_goals % 1 == 0)]
    df = df.drop_duplicates(subset=["date", "home_team", "away_team"], keep="last")
    if len(df) < 10:
        raise ValueError(
            f"Solo hay {len(df)} partidos completos y válidos; se necesitan al menos 10. "
            "Comprueba que el archivo incluya resultados finales y no solo próximos partidos."
        )

    df["league_name"] = "Liga F"
    df["country"] = "Spain"
    df["competition_gender"] = "female"
    df["season_name"] = str(temporada)
    df["source"] = f"Importación manual {proveedor}"
    return df.sort_values("date").reset_index(drop=True)


def guardar_importacion_manual_ligaf(df, proveedor, temporada):
    """Guarda CSV canónico sin tocar los históricos de otros proveedores."""
    slug = re.sub(r"[^a-z0-9]+", "_", str(proveedor).casefold()).strip("_")
    temporada_slug = re.sub(r"[^0-9_-]", "", str(temporada)) or "sin_temporada"
    destino = DATA_LIGAF / f"manual_{slug}_liga_f_{temporada_slug}.csv"
    temporal = destino.with_suffix(".tmp")
    try:
        df.to_csv(temporal, index=False, encoding="utf-8-sig")
        temporal.replace(destino)
    finally:
        temporal.unlink(missing_ok=True)
    return destino

def cargar_ligaf():
    files = sorted(DATA_LIGAF.glob("*.csv"))
    if not files:
        return None
    dfs = []
    for f in files:
        try:
            raw = _leer_csv_flexible(f)
            dfs.append(_normalizar_csv_ligaf(raw, f.name))
        except Exception as e:
            log(f"Error leyendo {f.name}: {e}")
    if not dfs:
        return None
    return pd.concat(dfs, ignore_index=True, sort=False)


def firma_archivos(folder):
    files = sorted(folder.glob("*.csv"))
    return tuple((f.name, f.stat().st_mtime) for f in files) if files else ()

# ============ DETECCIÓN DE COLUMNAS ============
def _detectar_columnas(df):
    cols_lower = {str(c).lower().strip(): c for c in df.columns}

    def _buscar(candidatos):
        for cand in candidatos:
            if cand in cols_lower:
                return cols_lower[cand]
        return None

    return {
        "liga": _buscar(["league_name", "league", "competition", "competicion", "liga", "tournament"]),
        "pais": _buscar(["country", "pais", "país", "nation", "country_name", "league_country"]),
        "fecha": _buscar(["date", "match_date", "fecha", "datetime", "matchdate", "fecha_partido", "match date", "date_gmt", "match_datetime", "fixture_date"]),
        "local": _buscar(["home_team", "hometeam", "home", "local", "equipo_local", "team_home", "home_name", "home team name", "home_team_name", "home_name_short", "team_home_name"]),
        "visitante": _buscar(["away_team", "awayteam", "away", "visitante", "equipo_visitante", "team_away", "away_name", "away team name", "away_team_name", "away_name_short", "team_away_name"]),
        "goles_local": _buscar(["home_goals", "home_score", "homescore", "fthg", "goles_local", "home_team_goal", "home_team_goals", "hg", "homegoals", "home_team_goal_count", "home_goals_ft", "score_home"]),
        "goles_visitante": _buscar(["away_goals", "away_score", "awayscore", "ftag", "goles_visitante", "away_team_goal", "away_team_goals", "ag", "awaygoals", "away_team_goal_count", "away_goals_ft", "score_away"]),
    }

def _filtrar_ligaf(df, liga_col, country_col=None, paises=None, patrones_extra=None):
    """Selecciona Liga F sin incorporar otras competiciones como fallback.

    La columna de país es una validación secundaria: algunos proveedores usan
    códigos (ESP/ES) o etiquetas distintas. Si no reconocemos sus valores,
    conservamos el filtro explícito de competición y dejamos constancia en log.
    """
    if paises is None:
        paises = ["spain", "españa", "espana", "esp", "es"]
    if patrones_extra is None:
        patrones_extra = []
    if liga_col is None or liga_col not in df.columns:
        return df.iloc[0:0].copy()

    df_f = df.copy()
    vals = df_f[liga_col].astype("string").fillna("").str.lower().str.strip()
    patrones = [
        r"\bliga\s*f\b",
        r"\bliga\s+iberdrola\b",
        r"\bprimera\s+divisi[oó]n\s+femenina\b",
        r"\bprimera\s+divisi[oó]n\s+(?:women|f)\b",
        r"\bprimera\s+division\s+women\b",
        r"\bspanish\s+women'?s\s+primera\b",
        r"\bfemenin[ao]?\b",
        r"\bwomen(?:'s)?\b",
        r"\bfeminas\b",
    ] + patrones_extra
    mask_liga = pd.Series(False, index=df_f.index)
    for pat in patrones:
        try:
            mask_liga |= vals.str.contains(pat, regex=True, na=False)
        except re.error:
            log(f"Patrón de Liga F inválido ignorado: {pat}")
    df_f = df_f[mask_liga].copy()
    if df_f.empty:
        return df_f

    # Si existe columna de país, exigir España. No conservar una liga femenina
    # extranjera por el mero hecho de que su nombre contenga "Women".
    if country_col is not None and country_col in df_f.columns:
        paises_norm = {str(p).casefold().strip() for p in paises}
        pais_vals = df_f[country_col].astype("string").fillna("").str.casefold().str.strip()
        paises_detectados = set(pais_vals.unique())
        mask_pais = pais_vals.isin(paises_norm)
        if not mask_pais.any():
            log(
                "Liga F: se encontraron competiciones femeninas, pero ninguna "
                f"identificada como española en {country_col}. Valores: "
                f"{sorted(paises_detectados)[:15]}"
            )
            return df_f.iloc[0:0].copy()
        df_f = df_f[mask_pais].copy()
    return df_f

def diagnostico_ligaf(df):
    cols = _detectar_columnas(df)
    info = {
        "columnas_detectadas": cols,
        "columnas_csv": list(df.columns),
        "num_filas": len(df),
        "ligas_top": {},
        "ligas_spain": {},
        "country_col": cols.get("pais"),
        "muestra": df.head(3).to_dict(orient="records"),
    }
    if cols["liga"]:
        info["ligas_top"] = df[cols["liga"]].astype(str).value_counts().head(30).to_dict()
    if cols.get("pais") and cols["liga"]:
        mask_es = df[cols["pais"]].astype(str).str.lower().str.strip().isin(
            ["spain", "españa", "espana"]
        )
        info["ligas_spain"] = df.loc[mask_es, cols["liga"]].astype(str).value_counts().to_dict()
    return info

# ============ SCRAPING LAE CON PLAYWRIGHT ============
def descargar_jornada_lae_playwright(fecha=None):
    """
    Scrapea la jornada de La Quiniela usando Playwright para renderizar JavaScript.
    Si `fecha` es None, usa la URL de la última jornada.
    """
    if not PLAYWRIGHT_OK:
        raise RuntimeError(
            "Playwright no está instalado. Ejecuta:\n"
            "`pip install playwright`\n"
            "`playwright install chromium`"
        )

    if fecha:
        url = f"https://www.loteriasyapuestas.es/es/resultados/quiniela/{fecha}"
    else:
        url = "https://www.loteriasyapuestas.es/es/resultados/quiniela"

    filas = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="es-ES",
        )
        page = context.new_page()
        page.goto(url, wait_until="networkidle", timeout=30000)
        # Esperar a que aparezca algún contenedor de partidos
        try:
            page.wait_for_selector("table, .quiniela-partidos, .partido", timeout=10000)
        except PlaywrightTimeout:
            pass  # continuamos y revisamos el HTML completo

        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "lxml")

    # Buscar tablas con varios selectores
    selectores = [
        "table.quiniela-partidos",
        "table.quiniela",
        "table.resultados",
        "table",
    ]
    tabla = None
    for sel in selectores:
        candidatas = soup.select(sel)
        for t in candidatas:
            if len(t.select("tr")) >= 5:
                tabla = t
                break
        if tabla:
            break

    if tabla is not None:
        for tr in tabla.select("tr"):
            celdas = tr.find_all(["td", "th"])
            if len(celdas) < 2:
                continue
            textos = [c.get_text(strip=True) for c in celdas]
            if any(t.lower() in ("local", "visitante", "equipo local", "equipo visitante")
                   for t in textos):
                continue
            equipos = [t for t in textos
                       if t and not t.isdigit() and t not in ("1", "X", "2", "-", "")]
            if len(equipos) >= 2:
                filas.append({
                    "local": _limpiar_nombre_equipo(equipos[0]),
                    "visitante": _limpiar_nombre_equipo(equipos[1]),
                    "competicion": "Primera",
                })

    if not filas:
        # Diagnóstico con el HTML renderizado
        texto = soup.get_text(" ", strip=True)
        titulo = soup.title.string if soup.title else "(sin título)"
        raise ValueError(
            f"Playwright renderizó la página pero no se encontró la tabla de partidos.\n"
            f"**Título:** {titulo}\n"
            f"**Longitud del HTML renderizado:** {len(html)} caracteres\n"
            f"**Texto (primeros 500 chars):** {texto[:500]}\n\n"
            f"Revisa el HTML renderizado o usa KinielaGPT como alternativa."
        )
    return pd.DataFrame(filas)

# ============ PARSEO ROBUSTO DE KINIELAGPT ============
def _mapear_equipo_lae(nombre):
    if not isinstance(nombre, str):
        return nombre
    s = nombre.strip()
    tiene_f = s.upper().endswith("(F)")
    if tiene_f:
        s = s[:-3].strip()
    s_upper = s.upper()
    completo = MAPEO_ABREV_LAE.get(s_upper, s.title())
    return f"{completo} (F)" if tiene_f else completo

def _parse_jornada_kinielagpt(res):
    if res is None:
        return None, "Respuesta vacía"
    if isinstance(res, str):
        try:
            res = json.loads(res)
        except Exception:
            return None, f"Respuesta no es JSON parseable: {res[:200]}"

    partidos = None
    meta = {}
    if isinstance(res, dict):
        for key in ("partidos", "matches", "games", "fixtures", "results", "jornada"):
            if key in res and isinstance(res[key], list):
                partidos = res[key]
                break
        meta = {
            "jornada": res.get("jornada") or res.get("matchday") or res.get("numero"),
            "temporada": res.get("temporada") or res.get("season") or res.get("year"),
            "info": res.get("info"),
        }
    elif isinstance(res, list):
        partidos = res

    if not partidos:
        claves = list(res.keys()) if isinstance(res, dict) else type(res).__name__
        return None, f"No se encontró lista de partidos. Claves: {claves}"

    mapeo = st.session_state.config.get("mapeo_equipos", {})
    filas = []
    for p in partidos:
        if not isinstance(p, dict):
            continue
        if "partido" in p and isinstance(p["partido"], str):
            partes = p["partido"].split("|")
            if len(partes) != 2:
                continue
            raw_local = partes[0].strip()
            raw_visit = partes[1].strip()
        else:
            clave_local = next(
                (k for k in p if isinstance(k, str) and
                 ("local" in k.lower() or "home" in k.lower())), None)
            clave_visit = next(
                (k for k in p if isinstance(k, str) and
                 ("visitante" in k.lower() or "away" in k.lower())), None)
            if not clave_local or not clave_visit:
                continue
            raw_local = str(p.get(clave_local) or "").strip()
            raw_visit = str(p.get(clave_visit) or "").strip()
        if not raw_local or not raw_visit:
            continue

        es_femenino = (raw_local.upper().endswith("(F)") or
                       raw_visit.upper().endswith("(F)"))
        local_completo = _mapear_equipo_lae(raw_local)
        visit_completo = _mapear_equipo_lae(raw_visit)

        if es_femenino:
            local_final = mapeo.get(local_completo) or _limpiar_nombre_equipo(local_completo)
            visit_final = mapeo.get(visit_completo) or _limpiar_nombre_equipo(visit_completo)
        else:
            local_final = mapeo.get(local_completo) or mapeo.get(
                _limpiar_nombre_equipo(local_completo), _limpiar_nombre_equipo(local_completo))
            visit_final = mapeo.get(visit_completo) or mapeo.get(
                _limpiar_nombre_equipo(visit_completo), _limpiar_nombre_equipo(visit_completo))

        competicion = "Liga F" if es_femenino else (p.get("competicion") or p.get("competition") or "Primera")
        filas.append({
            "local": local_final,
            "visitante": visit_final,
            "competicion": competicion,
            "local_original": raw_local,
            "visitante_original": raw_visit,
        })

    if not filas:
        muestra = partidos[0] if partidos else "{}"
        return None, f"No se pudo extraer ningún partido. Muestra: {muestra}"
    return pd.DataFrame(filas), meta

def cargar_jornada_desde_kinielagpt(tool_name, tool_args):
    if not MCP_OK:
        raise RuntimeError("Falta la librería `mcp`.")
    res = ejecutar_mcp(_mcp_call_tool_stdio(
        "python", ["-m", "kinielagpt"], tool_name, tool_args
    ))
    if isinstance(res, Exception):
        raise RuntimeError(f"Error al llamar a KinielaGPT: {res}")
    df, meta = _parse_jornada_kinielagpt(res)
    if df is None:
        raise RuntimeError(f"No se pudo parsear la respuesta: {meta}")
    return df, meta

def _marcadores_equipo_femenino(nombre):
    """Detecta indicadores explícitos de equipo femenino en un nombre."""
    n = _normalizar(str(nombre))
    return bool(re.search(r"\b(w|women|woman|femenina|femenino|f)\b", n)) or "(f)" in str(nombre).casefold()


def _diagnosticar_genero_roster(equipos):
    """Clasifica solo cuando hay evidencia explícita suficiente en el roster."""
    equipos = [str(x) for x in equipos]
    marcados = [x for x in equipos if _marcadores_equipo_femenino(x)]
    proporcion = len(marcados) / max(len(equipos), 1)
    if len(marcados) >= 2 and proporcion >= 0.15:
        return "femenino", marcados[:12]
    return "no_confirmado", marcados[:12]


def _validar_modelo_para_competicion(modelo, competicion):
    """Bloquea el uso de un roster claramente femenino en partidos masculinos."""
    try:
        equipos = list(modelo.teams)
    except Exception:
        equipos = []
    genero, marcados = _diagnosticar_genero_roster(equipos)
    comp = _normalizar(str(competicion))
    es_femenina = (comp == "liga f" or "women" in comp or "femen" in comp)
    if not es_femenina and genero == "femenino":
        raise ValueError(
            f"Modelo incompatible con '{competicion}': el roster parece femenino "
            f"({marcados}). Entrena el modelo masculino con históricos masculinos "
            "en datos_historicos/; no se aplicarán equivalencias de nombres."
        )
    return equipos


# ============ HELPERS DE MODELO ============
@st.cache_resource(show_spinner="Entrenando modelo masculino…", max_entries=2)
def entrenar_masc_cached(sig, division="Primera"):
    df = cargar_historicos_masc()
    if df is None or df.empty:
        raise ValueError("No hay datos históricos masculinos.")
    if "_division" not in df.columns:
        raise ValueError("Los históricos no identifican la división. Vuelve a importarlos desde OpenFootball o football-data.")
    df = df[df["_division"] == division].copy()
    if df.empty:
        raise ValueError(f"No hay históricos clasificados como {division}. No se mezclarán Primera y Segunda.")
    equipos_cargados = sorted(set(df["home_team"].astype(str)) | set(df["away_team"].astype(str)))
    genero_detectado, equipos_marcados = _diagnosticar_genero_roster(equipos_cargados)
    if genero_detectado == "femenino":
        archivos = sorted(df.get("_source_file", pd.Series(dtype=str)).dropna().astype(str).unique().tolist())
        raise ValueError(
            "Los históricos de datos_historicos/ contienen equipos identificados como "
            f"femeninos: {equipos_marcados}. Archivos implicados: {archivos}. "
            "No se entrenará el modelo masculino con estos datos. Mueve los CSV de Liga F "
            "a datos_ligaf/ y deja en datos_historicos/ únicamente históricos masculinos "
            "compatibles con OpenFootball o football-data.co.uk."
        )
    fecha_corte = df['date'].max() - pd.DateOffset(years=3)
    df_rec = df[df['date'] > fecha_corte].copy()
    if len(df_rec) < 10:
        raise ValueError(
            f"Hay solo {len(df_rec)} partidos válidos en los últimos tres años; "
            "se necesitan al menos 10 para entrenar."
        )
    modelo = DixonColesGoalModel(
        df_rec['home_goals'].values, df_rec['away_goals'].values,
        df_rec['home_team'].values, df_rec['away_team'].values
    )
    modelo.fit()
    return modelo, len(df_rec), df_rec['home_team'].nunique()

@st.cache_resource(show_spinner="Entrenando modelo femenino…", max_entries=2)
def entrenar_fem_cached(sig, liga_nombre_manual=""):
    df = cargar_ligaf()
    if df is None or df.empty:
        raise ValueError("No hay CSVs de Liga F en `datos_ligaf/`.")
    cols = _detectar_columnas(df)
    if not all([cols["local"], cols["visitante"], cols["goles_local"], cols["goles_visitante"]]):
        raise ValueError(f"Faltan columnas. Detectadas: {cols}")
    country_col = cols.get("pais")
    patrones_extra = []
    if liga_nombre_manual and liga_nombre_manual.strip():
        patrones_extra = [re.escape(liga_nombre_manual.strip().lower())]
    # Conservar muestras de origen para que el error sea diagnosticable.
    ligas_origen = []
    paises_origen = []
    if cols.get("liga") in df.columns:
        ligas_origen = df[cols["liga"]].astype(str).value_counts().head(20).index.tolist()
    if country_col and country_col in df.columns:
        paises_origen = df[country_col].astype(str).value_counts().head(15).index.tolist()
    df = _filtrar_ligaf(df, cols["liga"], country_col, patrones_extra=patrones_extra)
    if df.empty:
        raise ValueError(
            "No se han encontrado partidos de Liga F con los nombres de competición "
            "reconocidos. No se entrenará con otras ligas para evitar mezclar datos. "
            f"Columna competición detectada: {cols.get('liga')!r}. "
            f"Valores de competición (muestra): {ligas_origen}. "
            f"Columna país: {country_col!r}; valores (muestra): {paises_origen}. "
            "Abre Datos → Diagnóstico Liga F y revisa esos valores; después indica "
            "el nombre exacto en Configuración → Fuente Liga F si procede."
        )
    df = df.rename(columns={
        cols["local"]: "home_team",
        cols["visitante"]: "away_team",
        cols["goles_local"]: "home_goals",
        cols["goles_visitante"]: "away_goals",
    })
    if cols["fecha"]:
        df = df.rename(columns={cols["fecha"]: "date"})
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.sort_values("date")
    df["home_goals"] = pd.to_numeric(df["home_goals"], errors="coerce")
    df["away_goals"] = pd.to_numeric(df["away_goals"], errors="coerce")
    df["home_team"] = df["home_team"].astype("string").str.strip()
    df["away_team"] = df["away_team"].astype("string").str.strip()
    requeridas = ["home_team", "away_team", "home_goals", "away_goals"]
    df = df.dropna(subset=requeridas)
    valid_scores = (
        (df["home_goals"] >= 0) & (df["away_goals"] >= 0) &
        (df["home_goals"] % 1 == 0) & (df["away_goals"] % 1 == 0)
    )
    df = df[valid_scores & (df["home_team"] != "") & (df["away_team"] != "")]
    if cols["fecha"]:
        df = df.dropna(subset=["date"])
    if len(df) < 10:
        raise ValueError(f"Muy pocos partidos ({len(df)}).")
    modelo = DixonColesGoalModel(
        df["home_goals"].values, df["away_goals"].values,
        df["home_team"].values, df["away_team"].values
    )
    modelo.fit()
    return modelo, len(df), df["home_team"].nunique()

def obtener_jornada_podium(cfg):
    api_key = cfg.get("api_key_podium","").strip()
    if not api_key:
        raise ValueError("Configura tu API key de Podium Bots.")
    r = requests.get(cfg["url_podium"],
                     headers={"Authorization": f"Bearer {api_key}"}, timeout=15)
    if r.status_code == 404:
        raise ValueError("No hay jornada abierta en este momento.")
    r.raise_for_status()
    data = r.json()
    comps = set(cfg.get("competiciones_validas", []))
    mapeo = cfg.get("mapeo_equipos", {})
    filas, descartados = [], []
    for p in data.get("matches", []):
        local, visit = p.get("home"), p.get("away")
        comp = p.get("competition","")
        if not local or not visit:
            continue
        if comp not in comps:
            descartados.append((local, visit, comp))
            continue
        filas.append({
            "local": mapeo.get(local, local),
            "visitante": mapeo.get(visit, visit),
            "competicion": comp,
            "local_original": local, "visitante_original": visit,
        })
    meta = {
        "temporada": data.get("season"),
        "jornada": data.get("number"),
        "titulo": data.get("title"),
        "lock_at": data.get("lock_at"),
    }
    return pd.DataFrame(filas), descartados, meta

def predecir(modelo, df_partidos, genero_esperado=None):
    """Predice usando equivalencias configuradas y alias inequívocos.

    No acepta coincidencias fuzzy automáticamente: si un equipo no está en
    el histórico/modelo, devuelve un error explicativo en ese partido.
    """
    filas = []
    try:
        equipos_modelo = list(modelo.teams)
    except Exception:
        equipos_modelo = []
    genero_detectado, equipos_marcados = _diagnosticar_genero_roster(equipos_modelo)
    if genero_esperado == "masculino" and genero_detectado == "femenino":
        raise ValueError(
            "Se ha bloqueado la predicción: se ha seleccionado un modelo con equipos "
            f"femeninos ({equipos_marcados}) para una competición masculina. "
            "Vuelve a entrenar el modelo masculino con datos_historicos/ correctos."
        )
    mapeo = st.session_state.config.get("mapeo_equipos", {})

    for _, p in df_partidos.iterrows():
        local_orig = str(p["local"]).strip()
        visit_orig = str(p["visitante"]).strip()
        local_match = _resolver_equipo_para_modelo(local_orig, equipos_modelo, mapeo)
        visit_match = _resolver_equipo_para_modelo(visit_orig, equipos_modelo, mapeo)

        try:
            if local_match is None:
                sug = _sugerir_equipos(local_orig, equipos_modelo)
                muestra = equipos_modelo[:25]
                raise ValueError(
                    f"Equipo local '{local_orig}' no encontrado en el modelo. "
                    f"Equivalencia configurada: {mapeo.get(local_orig, 'ninguna')}. "
                    f"Sugerencias (no aplicadas automáticamente): {sug or 'ninguna'}. "
                    f"Equipos disponibles en el modelo (muestra): {muestra or 'ninguno'}"
                )
            if visit_match is None:
                sug = _sugerir_equipos(visit_orig, equipos_modelo)
                muestra = equipos_modelo[:25]
                raise ValueError(
                    f"Equipo visitante '{visit_orig}' no encontrado en el modelo. "
                    f"Equivalencia configurada: {mapeo.get(visit_orig, 'ninguna')}. "
                    f"Sugerencias (no aplicadas automáticamente): {sug or 'ninguna'}. "
                    f"Equipos disponibles en el modelo (muestra): {muestra or 'ninguno'}"
                )

            pred = modelo.predict(local_match, visit_match)
            valores = [float(pred.home_win), float(pred.draw), float(pred.away_win)]
            if any(not __import__("math").isfinite(x) or x < 0 for x in valores) or sum(valores) <= 0:
                raise ValueError("El modelo ha devuelto probabilidades no válidas.")
            total = sum(valores)
            valores = [x / total for x in valores]
            probs = dict(zip(("1", "X", "2"), valores))
            pron = max(probs, key=probs.get)
            filas.append({
                "Partido": f"{local_orig} vs {visit_orig}",
                "Comp.": p["competicion"],
                "1": pred.home_win, "X": pred.draw, "2": pred.away_win,
                "Pronóstico": pron, "Confianza": max(probs.values()),
                "Error": None,
            })
        except Exception as e:
            filas.append({
                "Partido": f"{local_orig} vs {visit_orig}",
                "Comp.": p["competicion"],
                "1": None, "X": None, "2": None,
                "Pronóstico": "ERR", "Confianza": 0, "Error": str(e),
            })
    return pd.DataFrame(filas)

# ============ SIDEBAR ============
with st.sidebar:
    st.title("⚽ Quiniela Predictor")
    st.caption("Dixon-Coles · Primera · Segunda · Liga F")
    st.divider()
    sig_m = firma_archivos(DATA_HIST)
    sig_f = firma_archivos(DATA_LIGAF)
    st.markdown("**Estado del sistema**")
    st.markdown(f"{'🟢' if sig_m else '🔴'} Históricos masculinos ({len(sig_m)} archivos)")
    st.markdown(f"{'🟢' if sig_f else '🔴'} Históricos Liga F ({len(sig_f)} archivos)")
    st.markdown(f"{'🟢' if st.session_state.df_jornada is not None else '🔴'} Jornada cargada")
    st.markdown(f"{'🟢' if st.session_state.df_predicciones is not None else '🔴'} Pronósticos generados")
    st.divider()
    st.caption(f"{'✅' if PENALTYBLOG_OK else '❌'} penaltyblog")
    st.caption(f"{'✅' if ACE_OK else '⚠️'} editor de código")
    st.caption(f"{'✅' if BS4_OK else '⚠️'} BeautifulSoup")
    st.caption(f"{'✅' if CURL_CFFI_OK else '⚠️'} curl_cffi")
    st.caption(f"{'✅' if PLAYWRIGHT_OK else '⚠️'} Playwright (scraping JS)")
    st.caption(f"{'✅' if MCP_OK else '⚠️'} MCP stdio (KinielaGPT)")
    st.caption(f"{'✅' if MCP_HTTP_OK else '⚠️'} MCP HTTP (LoteriasAPI)")

# ============ TABS ============
t_ini, t_datos, t_mcp, t_mod, t_pred, t_cod, t_cfg = st.tabs(
    ["🏠 Inicio","📥 Datos","🔌 MCP","🧠 Modelos","🎯 Pronósticos","💻 Código","⚙️ Configuración"]
)

# ---------- INICIO ----------
with t_ini:
    st.header("Bienvenido a tu Quiniela Predictor")
    st.markdown("""
    1. **📥 Datos** → descarga históricos y calendario de Primera/Segunda desde OpenFootball (CC0), sin clave.
    2. **🧠 Modelos** → entrena modelos independientes para Primera, Segunda y Liga F.
    3. **📊 Validación** → ejecuta backtesting temporal para medir aciertos y calidad probabilística.
    4. **🎯 Pronósticos** → carga la jornada gratuita desde OpenFootball o usa LAE/otras integraciones y genera predicciones.
    5. **⚙️ Configuración** → las claves externas son opcionales; no hacen falta para el flujo gratuito principal.
    """)
    st.divider()
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("API Podium", "✅" if st.session_state.config.get("api_key_podium") else "❌")
    with c2:
        st.metric("KinielaGPT", "✅" if MCP_OK else "❌")
    with c3:
        st.metric("Playwright", "✅" if PLAYWRIGHT_OK else "⚠️")
    with c4:
        st.metric("Históricos masc.", len(list(DATA_HIST.glob("*.csv"))))
    if st.session_state.log:
        with st.expander("Log de la sesión", expanded=False):
            for line in st.session_state.log[-50:]:
                st.text(line)

# ---------- DATOS ----------
with t_datos:
    st.header("📥 Fuentes de datos")
    d_m, d_f, d_lae, d_j = st.tabs([
        "Primera/Segunda", "Liga F", "LAE Scraping", "Jornada actual"
    ])

    with d_m:
        st.subheader("Fuente gratuita principal: OpenFootball (CC0)")
        st.markdown(
            "OpenFootball publica resultados de Primera y Segunda de España en JSON/CSV de dominio público, "
            "sin clave API. Se usa como fuente base reproducible; sus actualizaciones dependen de la comunidad. "
            "[Repositorio y licencia](https://github.com/openfootball/football.json)."
        )
        temporadas_open = st.text_input(
            "Temporadas OpenFootball (YYYY-YY, separadas por coma)",
            value="2022-23, 2023-24, 2024-25, 2025-26, 2026-27",
            key="openfootball_temps",
        )
        divisiones_open = st.multiselect(
            "Divisiones OpenFootball", ["Primera", "Segunda"], default=["Primera", "Segunda"],
            key="openfootball_divs",
        )
        if st.button("⬇️ Descargar históricos OpenFootball", type="primary", width="stretch", key="btn_openfootball"):
            try:
                temps_open = [x.strip() for x in temporadas_open.split(",") if x.strip()]
                with st.spinner("Descargando, normalizando y validando resultados…"):
                    resumen_open = descargar_openfootball(temps_open, divisiones_open)
                st.dataframe(resumen_open, width="stretch", hide_index=True)
                st.success(f"OpenFootball: {int(resumen_open['partidos'].sum())} partidos añadidos.")
                log(f"OpenFootball importado: {int(resumen_open['partidos'].sum())} partidos")
                st.cache_resource.clear()
            except Exception as exc:
                st.error(f"No se pudo importar OpenFootball: {exc}")
        with st.expander("Fuente secundaria heredada: football-data.co.uk"):
            st.warning("Se mantiene por compatibilidad con CSV antiguos, pero OpenFootball es la fuente recomendada por su licencia CC0 explícita. No mezcles sus archivos con otras competiciones.")
        with st.expander("Descarga legacy football-data.co.uk (opcional)"):
            col1, col2 = st.columns([3,1])
            with col1:
                temps = st.text_input(
                    "Temporadas (YYZZ separadas por coma)",
                    value=", ".join(st.session_state.config.get("temporadas_masculinas",["2425"])),
                    key="input_temps",
                )
            with col2:
                divs = st.multiselect("Divisiones", ["SP1","SP2"], default=["SP1","SP2"], key="mult_divs")
            if st.button("⬇️ Descargar", width='stretch', type="primary", key="btn_desc_masc"):
                lista = [t.strip() for t in temps.split(",") if t.strip()]
                prog = st.progress(0)
                total = len(lista) * len(divs)
                i = 0
                for t in lista:
                    for div in divs:
                        path, size, err = descargar_football_data(t, div)
                        if err:
                            st.error(f"{div} {t}: {err}")
                        else:
                            st.success(f"✅ {path.name} ({size//1024} KB)")
                            log(f"Descargado {path.name}")
                        i += 1
                        prog.progress(i/max(total,1))
                st.session_state.config["temporadas_masculinas"] = lista
                save_config(st.session_state.config)
                st.rerun()
        st.divider()
        files = sorted(DATA_HIST.glob("*.csv"))
        if files:
            st.dataframe(pd.DataFrame([{
                "Archivo": f.name,
                "Tamaño (KB)": f.stat().st_size//1024,
                "Modificado": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            } for f in files]), width='stretch', hide_index=True)
            if st.button("🗑️ Borrar todos", key="btn_borrar_masc"):
                for f in files: f.unlink()
                st.rerun()
        else:
            st.info("No hay archivos. Descarga alguna temporada arriba.")

    with d_f:
        st.subheader("Datos de Liga F")
        st.markdown(
            "**Fuente automática gratuita:** [StatsBomb Open Data](https://github.com/statsbomb/open-data). "
            "La copia pública verificada para Liga F cubre la temporada 2023/24. "
            "No requiere clave API ni suscripción. Se conserva la atribución a StatsBomb. "
            "La disponibilidad futura depende del repositorio y sus condiciones de uso."
        )
        if st.button(
            "⬇️ Actualizar Liga F gratis (StatsBomb 2023/24)",
            width="stretch", type="primary", key="btn_statsbomb_ligaf",
        ):
            try:
                with st.spinner("Descargando y validando partidos de Liga F desde StatsBomb…"):
                    ruta_stats, n_stats, n_descartados = descargar_statsbomb_ligaf()
                st.success(
                    f"Importados {n_stats} partidos válidos de Liga F 2023/24. "
                    f"Registros descartados: {n_descartados}. Archivo: {ruta_stats.name}"
                )
                st.caption("Fuente: StatsBomb Open Data · https://github.com/statsbomb/open-data")
                log(f"StatsBomb Liga F 2023/24: {n_stats} partidos importados")
            except Exception as e:
                st.error(f"No se pudo actualizar Liga F desde StatsBomb: {e}")
                log(f"Error StatsBomb Liga F: {e}")
        st.caption(
            "Importante: esta fuente gratuita no aporta por sí sola todas las temporadas "
            "ni los resultados actuales. Para ampliar el histórico se mantienen las "
            "opciones de importar CSV propios/proveedores con permiso de descarga."
        )
        st.markdown("### Descarga directa desde FootyStats")
        st.caption(
            "La página de FootyStats incluye España → Primera Division Women y ofrece "
            "un enlace League CSV para la temporada actual. La descarga directa depende "
            "de que FootyStats permita el acceso al CSV desde tu servidor/cuenta."
        )
        st.markdown(
            "[Abrir página de descarga de FootyStats](https://footystats.org/download-stats-csv) · "
            "[CSV de Primera Division Women](https://footystats.org/c-dl.php?comp=17368&type=league)"
        )
        if st.button(
            "🌐 Descargar Liga F desde FootyStats (temporada actual)",
            width="stretch", type="primary", key="btn_footystats_ligaf",
        ):
            try:
                with st.spinner("Descargando y validando el CSV de Primera Division Women…"):
                    ruta_fs, n_fs, temporada_fs, n_omitidos_fs = descargar_footystats_ligaf()
                st.success(
                    f"FootyStats: {n_fs} partidos importados para {temporada_fs}. "
                    f"Filas de otras competiciones/países omitidas: {n_omitidos_fs}. "
                    f"Archivo: {ruta_fs.name}"
                )
                st.caption("Fuente: FootyStats · descarga CSV de Primera Division Women")
                log(f"FootyStats Liga F {temporada_fs}: {n_fs} partidos importados")
                st.cache_resource.clear()
                if hasattr(st, "cache_data"):
                    st.cache_data.clear()
            except Exception as exc:
                st.error(f"No se pudo descargar/importar FootyStats: {exc}")
                log(f"Error descarga FootyStats Liga F: {exc}")

        st.markdown("### Importación manual desde FootyStats o FotMob")
        st.caption(
            "Sube aquí un archivo que hayas obtenido manualmente desde FootyStats o FotMob "
            "(CSV o Excel). Quiniela Predictor no inicia sesión, no extrae datos de sus apps "
            "ni automatiza descargas. La disponibilidad de exportación depende del proveedor "
            "y de tu cuenta."
        )
        with st.expander("Cómo preparar el archivo", expanded=True):
            st.markdown(
                "- Exporta o guarda los resultados de Liga F como **CSV** o **Excel (.xlsx)**, "
                "si el proveedor te ofrece esa opción.\n"
                "- Incluye fecha, equipo local, equipo visitante y goles finales.\n"
                "- Si el archivo contiene varias competiciones, incluye también las columnas "
                "de competición y país para que podamos filtrarlas.\n"
                "- No subas solo calendarios de próximos partidos: necesitamos resultados finalizados."
            )
        cprov, cseason = st.columns(2)
        with cprov:
            proveedor_manual = st.selectbox(
                "Origen del archivo", ["FootyStats", "FotMob", "Otro proveedor"],
                key="proveedor_manual_ligaf"
            )
        with cseason:
            temporada_manual = st.selectbox(
                "Temporada del archivo",
                ["2026/2027", "2025/2026", "2024/2025", "2023/2024", "2022/2023",
                 "2021/2022", "2020/2021", "2019/2020", "2018/2019", "2017/2018", "2016/2017", "2015/2016", "Otra / varias"],
                key="temporada_manual_ligaf"
            )
        archivo_manual = st.file_uploader(
            "Subir exportación CSV o Excel", type=["csv", "xlsx", "xls"],
            key="upload_manual_proveedor_ligaf"
        )
        confirmar_manual = st.checkbox(
            "Confirmo que el archivo contiene resultados de Liga F española femenina.",
            key="confirmar_manual_ligaf"
        )
        if st.button("📥 Validar e importar archivo", key="btn_importar_manual_ligaf",
                     type="primary", disabled=(archivo_manual is None or not confirmar_manual),
                     width="stretch"):
            try:
                with st.spinner("Leyendo y validando el archivo…"):
                    raw_manual = _leer_archivo_subido_ligaf(archivo_manual)
                    normalizado = _preparar_importacion_manual_ligaf(
                        raw_manual, proveedor_manual, temporada_manual, confirmar_manual
                    )
                    destino_manual = guardar_importacion_manual_ligaf(
                        normalizado, proveedor_manual, temporada_manual
                    )
                st.success(
                    f"Importación correcta: {len(normalizado)} partidos válidos. "
                    f"Fechas: {normalizado.date.min():%d/%m/%Y} – "
                    f"{normalizado.date.max():%d/%m/%Y}. Archivo guardado: {destino_manual.name}"
                )
                st.dataframe(normalizado[["date", "home_team", "away_team", "home_goals", "away_goals"]].head(12),
                             width="stretch", hide_index=True)
                log(f"Importación manual {proveedor_manual} Liga F: {len(normalizado)} partidos")
                st.cache_resource.clear()
            except Exception as exc:
                st.error(f"No se ha importado el archivo: {exc}")
                log(f"Error importación manual Liga F ({proveedor_manual}): {exc}")

        col1, col2 = st.columns(2)
        with col1:
            anio_betdone = st.selectbox(
                "Año del CSV de Bet-Done", list(range(2025, 2014, -1)),
                key="anio_betdone_ligaf"
            )
            up_betdone = st.file_uploader(
                "Importar CSV de Bet-Done", type=["csv"], key="up_betdone_ligaf"
            )
            if up_betdone is not None:
                nombre = f"betdone_liga_f_{anio_betdone}.csv"
                contenido = up_betdone.getvalue()
                firma_upload = (anio_betdone, up_betdone.name, hash(contenido))
                if st.session_state.get("_betdone_ligaf_upload_sig") != firma_upload:
                    destino = DATA_LIGAF / nombre
                    destino.write_bytes(contenido)
                    try:
                        comprobacion = _normalizar_csv_ligaf(
                            _leer_csv_flexible(destino), nombre
                        )
                        requeridas = ["home_team", "away_team", "home_goals", "away_goals"]
                        validos = comprobacion.dropna(subset=requeridas) if all(
                            c in comprobacion.columns for c in requeridas
                        ) else pd.DataFrame()
                        if len(validos) < 10:
                            destino.unlink(missing_ok=True)
                            st.error(
                                "El CSV no tiene al menos 10 partidos con equipos y marcador "
                                "reconocibles. No se ha incorporado al histórico."
                            )
                        else:
                            st.session_state["_betdone_ligaf_upload_sig"] = firma_upload
                            st.success(f"Importado {nombre}: {len(validos)} partidos interpretables.")
                            log(f"Importado Bet-Done Liga F {anio_betdone}: {len(validos)} partidos")
                    except Exception as e:
                        destino.unlink(missing_ok=True)
                        st.error(f"No se pudo interpretar el CSV: {e}")
                else:
                    st.caption(f"{nombre} ya está importado en esta sesión.")
            if st.button("⬇️ Descargar Football Charts (otras ligas)",
                         width='stretch', key="btn_desc_ligaf"):
                url = st.session_state.config.get("url_football_charts")
                try:
                    with st.spinner("Descargando (puede tardar)…"):
                        r = requests.get(url, timeout=300)
                        r.raise_for_status()
                        path = DATA_LIGAF / "football_charts_all.csv"
                        path.write_bytes(r.content)
                    st.success(f"Guardado {path.name} ({len(r.content)//1024} KB)")
                    log(f"Liga F: {path.name}")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
        with col2:
            up = st.file_uploader("Subir CSV propio / otro proveedor", type=["csv"], key="up_ligaf")
            if up is not None:
                safe_name = Path(up.name).name
                (DATA_LIGAF / safe_name).write_bytes(up.getbuffer())
                st.success(f"Subido: {safe_name}")
        st.divider()
        if st.button("🔍 Diagnóstico Liga F", width='stretch', type="secondary", key="btn_diag_ligaf"):
            df_diag = cargar_ligaf()
            if df_diag is None or df_diag.empty:
                st.error("No hay CSVs en `datos_ligaf/`.")
            else:
                info = diagnostico_ligaf(df_diag)
                st.json(info["columnas_detectadas"])
                st.write(info["columnas_csv"])
                if info.get("ligas_spain"):
                    st.markdown("### 🇪🇸 Ligas de España")
                    st.dataframe(pd.DataFrame([
                        {"Liga": k, "Partidos": v} for k, v in info["ligas_spain"].items()
                    ]), width='stretch', hide_index=True)
                st.markdown("### Muestra de datos importados")
                st.dataframe(df_diag.head(10), width='stretch', hide_index=True)
        st.divider()
        files = sorted(DATA_LIGAF.glob("*.csv"))
        if files:
            st.dataframe(pd.DataFrame([{
                "Archivo": f.name, "Tamaño (KB)": f.stat().st_size//1024,
            } for f in files]), width='stretch', hide_index=True)
            if st.button("🗑️ Borrar todos (Liga F)", key="btn_borrar_ligaf"):
                for f in files: f.unlink()
                st.rerun()

    with d_lae:
        st.subheader("🕷️ Scraping del LAE (con Playwright)")
        if not PLAYWRIGHT_OK:
            st.warning(
                "Para usar el scraping con JavaScript, instala Playwright:\n"
                "`pip install playwright`\n"
                "`playwright install chromium`"
            )
        st.caption("Playwright renderiza la página del LAE (incluido JavaScript) y extrae la tabla de partidos.")
        fecha_scrape = st.text_input(
            "Fecha (YYYY-MM-DD, opcional)",
            value="", key="lae_scrape_fecha",
        )
        if st.button("🕷️ Obtener jornada vía scraping", width='stretch', type="primary", key="btn_lae_scrape"):
            try:
                df_scrape = descargar_jornada_lae_playwright(
                    fecha_scrape.strip() if fecha_scrape.strip() else None
                )
                _establecer_jornada(df_scrape, {
                    "temporada": "?", "jornada": "Scraping LAE",
                    "titulo": f"Jornada {fecha_scrape or 'última'}", "lock_at": "Cerrada",
                })
                df_scrape.to_csv(BASE / "jornada_actual.csv", index=False)
                st.success(f"✅ {len(df_scrape)} partidos cargados")
                st.dataframe(df_scrape, width='stretch')
                log(f"Scraping LAE (Playwright): {len(df_scrape)} partidos")
            except Exception as e:
                st.error(f"Error: {e}")

    with d_j:
        st.subheader("Jornada gratuita — OpenFootball")
        st.caption("Calendario abierto CC0. Úsalo como alternativa gratuita si no tienes acceso a Podium Bots. Comprueba los horarios con el organizador antes del cierre de la quiniela: el calendario comunitario puede cambiar.")
        c_open1, c_open2, c_open3 = st.columns([1, 1, 1])
        with c_open1:
            temporada_jornada_open = st.text_input("Temporada", "2026-27", key="openfootball_jornada_season")
        with c_open2:
            division_jornada_open = st.selectbox("División", ["Primera", "Segunda"], key="openfootball_jornada_div")
        with c_open3:
            st.write("")
            if st.button("📅 Cargar próxima jornada gratis", key="btn_jornada_openfootball", type="primary", width="stretch"):
                try:
                    df_open, meta_open = obtener_jornada_openfootball(temporada_jornada_open.strip(), division_jornada_open)
                    _establecer_jornada(df_open, meta_open)
                    df_open.to_csv(BASE / "jornada_actual.csv", index=False)
                    st.success(f"Cargados {len(df_open)} partidos: {meta_open['jornada']}")
                    st.dataframe(df_open, width="stretch", hide_index=True)
                    log(f"Jornada OpenFootball {division_jornada_open}: {len(df_open)} partidos")
                except Exception as exc:
                    st.error(f"No se pudo cargar el calendario OpenFootball: {exc}")
        st.divider()
        st.subheader("Jornada actual — Podium Bots")
        if st.button("🔄 Obtener jornada actual (Podium Bots)", width='stretch', type="primary", key="btn_podium"):
            try:
                with st.spinner("Consultando API…"):
                    df, desc, meta = obtener_jornada_podium(st.session_state.config)
                _establecer_jornada(df, meta)
                df.to_csv(BASE/"jornada_actual.csv", index=False)
                st.success(f"✅ {len(df)} partidos cargados")
                log(f"Jornada {meta.get('jornada')} cargada: {len(df)} partidos")
                if desc:
                    with st.expander(f"⚠️ {len(desc)} partidos descartados"):
                        for l,v,c in desc:
                            st.text(f"[{c}] {l} vs {v}")
            except Exception as e:
                st.error(f"Error: {e}")

        st.divider()
        st.subheader("📅 Jornada actual — KinielaGPT")
        st.caption("Herramientas: get_last_quiniela, get_quiniela, get_probabilities, predict_quiniela, detect_surprises, analyze_match, analyze_team.")

        if not MCP_OK:
            st.error("Falta la librería `mcp`. Ejecuta `pip install mcp`.")
        else:
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                if st.button("📋 Listar herramientas", width='stretch', key="btn_kg_list_jornada"):
                    with st.spinner("Conectando a KinielaGPT…"):
                        res = ejecutar_mcp(_mcp_list_tools_stdio("python", ["-m", "kinielagpt"]))
                    if isinstance(res, Exception):
                        st.error(f"Error: {res}")
                    else:
                        st.success(f"{len(res)} herramientas disponibles")
                        st.dataframe(pd.DataFrame(res), width='stretch', hide_index=True)
            with col_b:
                if st.button("📥 Cargar última jornada", width='stretch', type="primary", key="btn_kg_last"):
                    try:
                        with st.spinner("Llamando a get_last_quiniela…"):
                            df, meta = cargar_jornada_desde_kinielagpt("get_last_quiniela", {})
                        _establecer_jornada(df, {
                            "temporada": meta.get("temporada", "?"),
                            "jornada": meta.get("jornada", "?"),
                            "titulo": meta.get("info") or f"Jornada {meta.get('jornada', '?')} (KinielaGPT)",
                            "lock_at": "—",
                        })
                        df.to_csv(BASE/"jornada_actual.csv", index=False)
                        st.success(f"✅ {len(df)} partidos cargados")
                        st.dataframe(df, width='stretch', hide_index=True)
                        log(f"KinielaGPT: get_last_quiniela → {len(df)} partidos")
                    except Exception as e:
                        st.error(f"Error: {e}")
            with col_c:
                if st.button("🔍 Diagnóstico KinielaGPT", width='stretch', type="secondary", key="btn_kg_diag"):
                    with st.spinner("Volcando respuesta cruda de get_last_quiniela…"):
                        res = ejecutar_mcp(_mcp_call_tool_stdio(
                            "python", ["-m", "kinielagpt"], "get_last_quiniela", {}
                        ))
                    if isinstance(res, Exception):
                        st.error(f"Error: {res}")
                    else:
                        st.markdown("**Respuesta cruda de `get_last_quiniela`:**")
                        if isinstance(res, (dict, list)):
                            st.json(res)
                        else:
                            st.text(str(res)[:5000])

            st.divider()
            st.markdown("**Cargar jornada concreta (get_quiniela)**")
            col_j, col_t = st.columns(2)
            with col_j:
                jornada_num = st.number_input("Jornada", min_value=1, max_value=60, value=29, key="kg_jornada_num")
            with col_t:
                temporada_num = st.number_input("Temporada (año)", min_value=2000, max_value=2100, value=2027, key="kg_temporada_num")
            if st.button("▶️ Cargar jornada concreta", type="primary", width='stretch', key="btn_kg_custom"):
                try:
                    with st.spinner(f"Cargando jornada {jornada_num} de {temporada_num}…"):
                        df, meta = cargar_jornada_desde_kinielagpt(
                            "get_quiniela",
                            {"jornada": int(jornada_num), "temporada": int(temporada_num)},
                        )
                    _establecer_jornada(df, {
                        "temporada": meta.get("temporada", temporada_num),
                        "jornada": meta.get("jornada", jornada_num),
                        "titulo": f"Jornada {jornada_num} ({temporada_num})",
                        "lock_at": "—",
                    })
                    df.to_csv(BASE/"jornada_actual.csv", index=False)
                    st.success(f"✅ {len(df)} partidos cargados")
                    st.dataframe(df, width='stretch', hide_index=True)
                    log(f"KinielaGPT: get_quiniela({jornada_num},{temporada_num}) → {len(df)} partidos")
                except Exception as e:
                    st.error(f"Error: {e}")

        st.divider()
        st.subheader("Editar partidos cargados")
        df_ed = st.session_state.get("df_jornada")
        if df_ed is not None and not df_ed.empty:
            ed = st.data_editor(df_ed, width='stretch', num_rows="dynamic", key="ed_j")
            if st.button("💾 Guardar cambios", key="btn_guardar_jornada"):
                _establecer_jornada(ed, st.session_state.get("meta_jornada", {}))
                ed = st.session_state.df_jornada
                ed.to_csv(BASE/"jornada_actual.csv", index=False)
                st.success("Guardado")
                st.rerun()
        else:
            st.info("Aún no hay jornada cargada.")

# ---------- MCP ----------
with t_mcp:
    st.header("🔌 Servidores MCP (gratuitos, sin clave)")
    if not MCP_OK:
        st.error("Falta la librería `mcp`. Ejecuta `pip install mcp` y reinicia la app.")
    else:
        mcp_tab1, mcp_tab2 = st.tabs(["🤖 KinielaGPT", "🎰 LoteriasAPI MCP"])

        with mcp_tab1:
            st.subheader("KinielaGPT — Probabilidades del LAE")
            col_btn1, col_btn2 = st.columns(2)
            with col_btn1:
                if st.button("📋 Listar herramientas", width='stretch', key="kg_btn_list_tools"):
                    with st.spinner("Conectando a KinielaGPT…"):
                        res = ejecutar_mcp(_mcp_list_tools_stdio("python", ["-m", "kinielagpt"]))
                    if isinstance(res, Exception):
                        st.error(f"Error: {res}")
                    else:
                        st.success(f"{len(res)} herramientas disponibles")
                        st.dataframe(pd.DataFrame(res), width='stretch', hide_index=True)
                        st.session_state["kg_tools"] = res
            with col_btn2:
                if st.button("🧪 Test conexión", width='stretch', type="secondary", key="kg_btn_test"):
                    with st.spinner("Probando…"):
                        res = ejecutar_mcp(_mcp_list_tools_stdio("python", ["-m", "kinielagpt"]))
                    if isinstance(res, Exception):
                        st.error(f"No se pudo conectar: {res}")
                    else:
                        st.success(f"Conexión OK. {len(res)} herramientas.")

            st.divider()
            st.markdown("**Llamar a una herramienta**")
            tools_kg = st.session_state.get("kg_tools", [])
            nombres_kg = [t["name"] for t in tools_kg] if tools_kg else [
                "get_last_quiniela", "get_quiniela", "get_probabilities",
                "predict_quiniela", "detect_surprises", "analyze_match", "analyze_team",
            ]
            tool_kg = st.selectbox("Herramienta", nombres_kg, key="kg_tool_sel")
            args_kg = st.text_area(
                "Argumentos (JSON)", value="{}", key="kg_args",
                help='Ej: {"jornada": 22, "temporada": 2026}',
            )
            if st.button("▶️ Ejecutar", type="primary", width='stretch', key="kg_btn_exec"):
                try:
                    parsed_args = json.loads(args_kg or "{}")
                except Exception as e:
                    st.error(f"JSON inválido: {e}")
                else:
                    with st.spinner("Ejecutando…"):
                        res = ejecutar_mcp(_mcp_call_tool_stdio(
                            "python", ["-m", "kinielagpt"], tool_kg, parsed_args
                        ))
                    if isinstance(res, Exception):
                        st.error(f"Error: {res}")
                    else:
                        st.success("✅ Resultado")
                        if isinstance(res, (dict, list)):
                            try:
                                st.dataframe(pd.DataFrame(res), width='stretch')
                            except Exception:
                                st.json(res)
                        else:
                            st.write(res)

        with mcp_tab2:
            st.subheader("LoteriasAPI MCP — Últimos sorteos")
            if not MCP_HTTP_OK:
                st.error("Falta soporte HTTP en `mcp`. Actualiza: `pip install --upgrade mcp`.")
            else:
                url_loterias = "https://api.loteriasapi.com/mcp"
                if st.button("📋 Listar herramientas", width='stretch', key="lt_btn_list_tools"):
                    with st.spinner("Conectando al servidor MCP remoto…"):
                        res = ejecutar_mcp(_mcp_list_tools_http(url_loterias))
                    if isinstance(res, Exception):
                        st.error(f"Error: {res}")
                    else:
                        st.success(f"{len(res)} herramientas disponibles")
                        st.dataframe(pd.DataFrame(res), width='stretch', hide_index=True)
                        st.session_state["loterias_tools"] = res
                st.divider()
                st.markdown("**Llamar a una herramienta**")
                tools_lt = st.session_state.get("loterias_tools", [])
                nombres_lt = [t["name"] for t in tools_lt] if tools_lt else []
                if not nombres_lt:
                    st.info("Pulsa **Listar herramientas** para descubrir los nombres exactos.")
                else:
                    tool_lt = st.selectbox("Herramienta", nombres_lt, key="lt_tool_sel")
                    args_lt = st.text_area(
                        "Argumentos (JSON)", value='{"game": "quiniela"}', key="lt_args",
                        help='Solo acepta "game". Ej: {"game": "quiniela"}',
                    )
                    if st.button("▶️ Ejecutar", type="primary", width='stretch', key="lt_btn_exec"):
                        try:
                            parsed_args = json.loads(args_lt or "{}")
                        except Exception as e:
                            st.error(f"JSON inválido: {e}")
                        else:
                            with st.spinner("Consultando…"):
                                res = ejecutar_mcp(_mcp_call_tool_http(
                                    url_loterias, tool_lt, parsed_args
                                ))
                            if isinstance(res, Exception):
                                st.error(f"Error: {res}")
                            else:
                                st.success("✅ Resultado")
                                if isinstance(res, (dict, list)):
                                    try:
                                        st.dataframe(pd.DataFrame(res), width='stretch')
                                    except Exception:
                                        st.json(res)
                                else:
                                    st.write(res)

# ---------- MODELOS ----------
with t_mod:
    st.header("🧠 Modelos Dixon-Coles")
    if not PENALTYBLOG_OK:
        st.error("Falta `penaltyblog`. Ejecuta `pip install penaltyblog`.")
    else:
        c_m, c_f = st.columns(2)
        with c_m:
            st.subheader("Modelos masculinos por división")
            division_modelo = st.selectbox("División a entrenar", ["Primera", "Segunda"], key="division_modelo")
            clave_modelo = "_masc_primera" if division_modelo == "Primera" else "_masc_segunda"
            if st.button("🎯 Entrenar división seleccionada", width='stretch', type="primary", key="btn_train_masc"):
                if not firma_archivos(DATA_HIST):
                    st.error("No hay datos. Descárgalos en la pestaña Datos.")
                else:
                    try:
                        modelo, n, eq = entrenar_masc_cached(firma_archivos(DATA_HIST), division_modelo)
                        st.session_state[clave_modelo] = (modelo, n, eq)
                        st.success(f"✅ {division_modelo}: {n} partidos · {eq} equipos")
                        log(f"Modelo {division_modelo}: {n} partidos, {eq} equipos")
                    except Exception as e:
                        st.error(f"Error: {e}")
                        st.code(traceback.format_exc())
            for clave, etiqueta in [("_masc_primera", "Primera"), ("_masc_segunda", "Segunda")]:
                if clave in st.session_state:
                    m = st.session_state[clave]
                    st.write(f"**{etiqueta}** · {m[1]} partidos · {m[2]} equipos")
                    with st.expander(f"Equipos conocidos — {etiqueta}"):
                        st.write(sorted(m[0].teams))
        with c_f:
            st.subheader("Modelo femenino (Liga F)")
            if st.button("🎯 Entrenar femenino", width='stretch', type="primary", key="btn_train_fem"):
                if not firma_archivos(DATA_LIGAF):
                    st.error("No hay datos. Descárgalos en Datos → Liga F.")
                else:
                    try:
                        modelo, n, eq = entrenar_fem_cached(
                            firma_archivos(DATA_LIGAF),
                            liga_nombre_manual=st.session_state.config.get("liga_f_nombre", ""),
                        )
                        st.session_state["_fem"] = (modelo, n, eq)
                        st.success(f"✅ Entrenado con {n} partidos · {eq} equipos")
                        log(f"Modelo fem: {n} partidos, {eq} equipos")
                    except Exception as e:
                        st.error(f"Error: {e}")
                        st.code(traceback.format_exc())
            if "_fem" in st.session_state:
                m = st.session_state["_fem"]
                st.metric("Partidos", m[1])
                st.metric("Equipos", m[2])
                with st.expander("🔍 Ver equipos conocidos (femenino)"):
                    try:
                        equipos_fem = sorted(m[0].teams)
                        st.write(equipos_fem)
                    except Exception:
                        st.caption("(No disponible)")

        st.divider()
        st.subheader("📊 Validación histórica (walk-forward)")
        st.caption("Simula pronósticos cronológicos: cada partido se predice con datos anteriores, nunca con el futuro. Las métricas se calculan sobre resultados no usados en ese entrenamiento.")
        division_bt = st.selectbox("División para backtest", ["Primera", "Segunda"], key="division_backtest")
        if st.button("Ejecutar backtest", key="btn_backtest_masc", width="stretch"):
            try:
                datos_bt = cargar_historicos_masc()
                if datos_bt is None or datos_bt.empty:
                    raise ValueError("No hay histórico masculino válido.")
                datos_bt = datos_bt[datos_bt["_division"] == division_bt].copy()
                if datos_bt.empty:
                    raise ValueError(f"No hay datos clasificados para {division_bt}.")
                with st.spinner("Ejecutando backtest temporal; puede tardar…"):
                    bt = backtest_temporal(datos_bt)
                met = bt.attrs["metrics"]
                a, b, c, d = st.columns(4)
                a.metric("Acierto 1X2", f"{met['acierto_1x2']:.1%}")
                b.metric("Brier", f"{met['brier']:.3f}", help="Menor es mejor; evalúa la calidad de las probabilidades.")
                c.metric("Log-loss", f"{met['log_loss']:.3f}", help="Menor es mejor; penaliza la confianza equivocada.")
                d.metric("Partidos evaluados", met["partidos"])
                st.caption(f"Periodo evaluado: {met['desde']} – {met['hasta']} · "
                           f"Cobertura: {met['partidos']}/{met['partidos_test']} partidos "
                           f"({met['cobertura']:.1%})")
                diag = bt.attrs.get("diagnostics", {})
                st.markdown("#### Comparación con referencias")
                refs = pd.DataFrame([
                    {"Modelo": "Dixon-Coles", **{k: met[k] for k in ("acierto_1x2", "brier", "log_loss")}},
                    {"Modelo": "Probabilidades uniformes", **diag.get("referencia_uniforme", {})},
                    {"Modelo": "Frecuencia histórica (solo train)", **diag.get("referencia_frecuencia_historica", {})},
                ])
                refs = refs.rename(columns={"acierto_1x2": "Acierto", "brier": "Brier", "log_loss": "Log-loss"})
                st.dataframe(refs, width="stretch", hide_index=True)
                st.caption("En Brier y Log-loss, menos es mejor; en acierto, más es mejor. La referencia histórica se calcula con los resultados anteriores a cada bloque, sin usar el futuro.")

                st.markdown("#### Diagnóstico de errores")
                c1, c2, c3 = st.columns(3)
                c1.metric("Partidos descartados", diag.get("excluidos", {}).get("partidos_test", 0) - met["partidos"])
                c2.metric("Confianza ≥ 90 %", diag.get("confianza_mayor_90", 0))
                c3.metric("Fallos con confianza ≥ 90 %", diag.get("fallos_mayor_90", 0))
                excl = diag.get("excluidos", {})
                st.caption(f"Excluidos por equipo no presente en entrenamiento: {excl.get('sin_equipo_en_entrenamiento', 0)} · "
                           f"Probabilidades inválidas: {excl.get('probabilidades_invalidas', 0)} · "
                           f"Bloques temporales: {excl.get('bloques', 0)}")
                tab_signo, tab_cal, tab_temp, tab_partidos = st.tabs(["Por signo", "Calibración", "Por año", "Partidos"])
                with tab_signo:
                    st.dataframe(diag.get("por_signo", pd.DataFrame()), width="stretch", hide_index=True)
                with tab_cal:
                    st.caption("Compara la confianza máxima anunciada con el porcentaje de acierto observado en ese grupo. Es una comprobación de calibración global, no una calibración aplicada al modelo.")
                    st.dataframe(diag.get("calibracion", pd.DataFrame()), width="stretch", hide_index=True)
                with tab_temp:
                    st.dataframe(diag.get("por_temporada", pd.DataFrame()), width="stretch", hide_index=True)
                with tab_partidos:
                    st.dataframe(bt.tail(100), width="stretch", hide_index=True)
                st.download_button("Descargar resultados del backtest", bt.to_csv(index=False).encode("utf-8-sig"),
                                   file_name=f"backtest_{division_bt.lower()}.csv", mime="text/csv", key="dl_backtest")
            except Exception as exc:
                st.error(f"No se pudo completar el backtest: {exc}")

# ---------- PRONÓSTICOS ----------
with t_pred:
    st.header("🎯 Pronósticos de la jornada")
    df_j = st.session_state.get("df_jornada")
    if df_j is None or df_j.empty:
        st.warning("Carga la jornada primero en 📥 Datos.")
    else:
        st.subheader("Partidos cargados")
        st.dataframe(df_j[["local","visitante","competicion"]],
                     width='stretch', hide_index=True)
        col1, col2 = st.columns([2,1])
        with col1:
            comps = sorted(df_j["competicion"].unique().tolist())
            comps_sel = st.multiselect("Competiciones a pronosticar", comps,
                                        default=comps, key="pred_comps")
        with col2:
            if st.button("🚀 Generar pronósticos", width='stretch', type="primary", key="btn_generar_pred"):
                st.session_state.df_predicciones = None
                res = []
                prog = st.progress(0)
                for i, comp in enumerate(comps_sel):
                    df_c = df_j[df_j["competicion"] == comp]
                    clave = ("_fem" if comp == "Liga F" else
                             "_masc_segunda" if comp == "Segunda" else "_masc_primera")
                    if clave not in st.session_state:
                        st.warning(f"No hay modelo para {comp}.")
                        continue
                    modelo = st.session_state[clave][0]
                    genero_esperado = "femenino" if comp == "Liga F" else "masculino"
                    try:
                        _validar_modelo_para_competicion(modelo, comp)
                        res.append(predecir(modelo, df_c, genero_esperado=genero_esperado))
                    except Exception as exc:
                        st.error(f"No se puede pronosticar {comp}: {exc}")
                    prog.progress((i+1)/max(len(comps_sel),1))
                if res:
                    df_pred = pd.concat(res, ignore_index=True)
                    st.session_state.df_predicciones = df_pred
                    st.success(f"✅ {len(df_pred)} pronósticos generados")
                    log(f"Pronósticos: {len(df_pred)}")
                else:
                    st.warning("No se generó ningún pronóstico. Comprueba los modelos y las competiciones seleccionadas.")

        st.divider()
        df_p = st.session_state.get("df_predicciones")
        if df_p is not None:
            st.subheader("Resultados")
            show = df_p.copy()
            for c in ["1","X","2","Confianza"]:
                if c in show.columns:
                    show[c] = show[c].apply(lambda x: f"{x:.1%}" if pd.notna(x) and isinstance(x,(int,float)) else x)
            st.dataframe(show, width='stretch', hide_index=True)
            fname = f"pronosticos_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
            col1, col2 = st.columns(2)
            with col1:
                st.download_button("💾 Descargar CSV",
                                   data=df_p.to_csv(index=False).encode("utf-8"),
                                   file_name=fname, mime="text/csv",
                                   width='stretch', key="btn_download_pred")
            with col2:
                if st.button("📦 Guardar en histórico", width='stretch', key="btn_guardar_pred"):
                    (PREDICTIONS/fname).write_text(df_p.to_csv(index=False))
                    st.success(f"Guardado: {fname}")
            if "Error" in df_p.columns and df_p["Error"].notna().any():
                with st.expander(f"⚠️ {df_p['Error'].notna().sum()} errores"):
                    for _, r in df_p[df_p["Error"].notna()].iterrows():
                        st.text(f"{r['Partido']}: {r['Error']}")

# ---------- CÓDIGO ----------
with t_cod:
    st.header("💻 Editor de código")
    scripts = {"app.py (esta app)": BASE/"app.py"}
    for f in SCRIPTS.glob("*.py"):
        scripts[f"scripts/{f.name}"] = f
    for f in BASE.glob("*.py"):
        if f.name != "app.py":
            scripts[f.name] = f
    sel = st.selectbox("Archivo", list(scripts.keys()), key="cod_file_sel")
    path = scripts[sel]
    contenido_ini = path.read_text() if path.exists() else ""
    if ACE_OK:
        contenido = st_ace(value=contenido_ini, language="python", theme="monokai",
                           height=500, key=f"ace_{path.name}")
    else:
        contenido = st.text_area("Contenido", value=contenido_ini, height=500, key="cod_textarea")
    col1, col2, _ = st.columns([1,1,3])
    with col1:
        if st.button("💾 Guardar", type="primary", key="btn_cod_save"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contenido or "")
            st.success(f"Guardado: {path.name}")
    with col2:
        if st.button("♻️ Recargar", key="btn_cod_reload"):
            st.rerun()

# ---------- CONFIGURACIÓN ----------
with t_cfg:
    st.header("⚙️ Configuración")
    cfg = st.session_state.config.copy()

    st.subheader("API Podium Bots")
    st.text_input("API Key Podium (pb_…)", type="password",
                  key="cfg_podium_key", on_change=_sync_from_cfg_podium)
    cfg["url_podium"] = st.text_input("URL del endpoint Podium",
                                       value=cfg.get("url_podium",""),
                                       key="cfg_url_podium")

    st.divider()
    st.subheader("Competiciones incluidas")
    cfg["competiciones_validas"] = st.multiselect(
        "Competiciones", ["Primera","Segunda","Liga F"],
        default=cfg.get("competiciones_validas", ["Primera","Segunda","Liga F"]),
        key="cfg_comps",
    )

    st.divider()
    st.subheader("Mapeo de equipos (API → histórico)")
    col_r1, col_r2 = st.columns([1, 3])
    with col_r1:
        if st.button("🔧 Reparar mapeo",
                     type="primary", width='stretch', key="btn_reparar_mapeo"):
            mapeo_actual = dict(cfg.get("mapeo_equipos", {}))
            mapeo_reparado = {**DEFAULT_MAPEO, **mapeo_actual}
            cfg["mapeo_equipos"] = mapeo_reparado
            save_config(cfg)
            st.session_state.config = cfg
            st.success(f"Mapeo reparado: {len(mapeo_reparado)} entradas.")
            st.rerun()
    with col_r2:
        st.caption("Fusiona `DEFAULT_MAPEO` con tu mapeo actual.")

    mapeo_json = st.text_area("JSON",
                              value=json.dumps(cfg.get("mapeo_equipos",{}), indent=2, ensure_ascii=False),
                              height=300, key="cfg_mapeo")
    try:
        cfg["mapeo_equipos"] = json.loads(mapeo_json)
    except Exception as e:
        st.error(f"JSON inválido: {e}")

    st.divider()
    st.subheader("Fuente Liga F")
    cfg["url_football_charts"] = st.text_input("URL del CSV",
                                               value=cfg.get("url_football_charts",""),
                                               key="cfg_url_fc")
    cfg["liga_f_nombre"] = st.text_input(
        "Nombre exacto de la liga femenina (opcional)",
        value=cfg.get("liga_f_nombre", ""),
        key="cfg_liga_f_nombre",
    )

    st.divider()
    col1, col2 = st.columns([1,3])
    with col1:
        if st.button("💾 Guardar configuración", type="primary", width='stretch', key="btn_cfg_save"):
            cfg["api_key_podium"] = st.session_state.config.get("api_key_podium", "")
            save_config(cfg)
            st.session_state.config = cfg
            st.success("Guardado")
            st.rerun()
    with col2:
        st.button("♻️ Restaurar por defecto", on_click=_reset_config_callback, key="btn_cfg_reset")

