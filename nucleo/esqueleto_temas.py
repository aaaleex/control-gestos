"""Opciones del esqueleto de la mano (Apariencia → Esqueleto): estilo, colores, grosor,
articulaciones... con presets listos, los tuyos, y exportar/importar en un archivo.

Sin Qt: lo usan interfaz/esqueleto_estilos.py (dibujo) y la página de Apariencia.
"""
import json

ESTILOS = ("huesos", "lineas", "neon", "red", "malla", "minimo")
MODOS_COLOR = ("unico", "degradado", "dedo", "profundidad", "velocidad")
FORMAS = ("circulo", "anillo", "rombo")

POR_DEFECTO = {
    "estilo": "huesos",
    "color_modo": "dedo",      # único, degradado, por dedo, según la profundidad o la velocidad
    "color": "",               # "" = el color principal (o el de cada mano)
    "color2": "#ffffff",       # segundo color (degradado, profundidad y velocidad)
    "grosor": 1.0,             # multiplicador
    "articulacion": 1.0,       # tamaño de las articulaciones (multiplicador; 0 = sin)
    "forma": "circulo",        # de las articulaciones
    "yemas": True,             # yemas destacadas
    "opacidad": 1.0,
    "brillo": 0.4,             # resplandor alrededor (0-1)
    "estela": False,           # estela de las yemas
}
NUMEROS = {"grosor": (0.4, 3.0), "articulacion": (0.0, 2.5), "opacidad": (0.1, 1.0), "brillo": (0.0, 1.0)}

PRESETS = {
    "Huesos":            {"estilo": "huesos", "color_modo": "dedo", "brillo": 0.3},
    "Líneas finas":      {"estilo": "lineas", "color_modo": "unico", "grosor": 0.8, "articulacion": 0.7,
                          "brillo": 0.0},
    "Neón":              {"estilo": "neon", "color_modo": "degradado", "color": "#3ee8ff", "color2": "#c26bff",
                          "brillo": 0.9, "forma": "anillo"},
    "Red":               {"estilo": "red", "color_modo": "unico", "articulacion": 1.2, "forma": "anillo",
                          "brillo": 0.2},
    "Malla":             {"estilo": "malla", "color_modo": "profundidad", "color2": "#9fb4ff", "brillo": 0.2},
    "Mínimo":            {"estilo": "minimo", "color_modo": "unico", "articulacion": 1.3, "brillo": 0.3},
    "Calor":             {"estilo": "huesos", "color_modo": "velocidad", "color": "#ffb020", "color2": "#ff3b30",
                          "brillo": 0.5},
}
PRESET_POR_DEFECTO = "Huesos"
TIPO_ARCHIVO = "control-gestos/esqueleto"


def es_color(texto):
    if not isinstance(texto, str):
        return False
    if texto == "":
        return True
    t = texto.lstrip("#")
    return texto.startswith("#") and len(t) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in t)


def normalizar(opciones):
    """Opciones completas y dentro de rango (lo que falte o no valga, por defecto)."""
    resultado = dict(POR_DEFECTO)
    for clave, valor in (opciones or {}).items():
        if clave not in POR_DEFECTO:
            continue
        if clave == "estilo" and valor in ESTILOS or clave == "color_modo" and valor in MODOS_COLOR \
                or clave == "forma" and valor in FORMAS:
            resultado[clave] = valor
        elif clave in ("color", "color2") and es_color(valor):
            resultado[clave] = valor
        elif clave in NUMEROS and isinstance(valor, (int, float)) and not isinstance(valor, bool):
            minimo, maximo = NUMEROS[clave]
            resultado[clave] = float(min(maximo, max(minimo, valor)))
        elif clave in ("yemas", "estela") and isinstance(valor, bool):
            resultado[clave] = valor
    return resultado


def con_preset(nombre, propios=None):
    """Opciones de un preset (de los de serie o de los tuyos)."""
    propios = propios or {}
    if nombre in propios:
        return normalizar(propios[nombre])
    return normalizar(PRESETS.get(nombre, PRESETS[PRESET_POR_DEFECTO]))


def opciones_de_config(config_esqueleto):
    """Las opciones en uso según la configuración: las tocadas a mano, o las del preset."""
    config_esqueleto = config_esqueleto or {}
    if config_esqueleto.get("opciones"):
        return normalizar(config_esqueleto["opciones"])
    return con_preset(config_esqueleto.get("preset", PRESET_POR_DEFECTO), config_esqueleto.get("propios"))


def nombre_libre(nombre, ocupados):
    """«Mi esqueleto», «Mi esqueleto 2»... sin repetir uno que ya exista."""
    nombre = (nombre or "").strip() or "Mi esqueleto"
    if nombre not in ocupados:
        return nombre
    n = 2
    while f"{nombre} {n}" in ocupados:
        n += 1
    return f"{nombre} {n}"


def guardar_propio(config_esqueleto, nombre, opciones):
    """Guarda las opciones como preset tuyo. Devuelve el nombre con el que se ha guardado."""
    propios = config_esqueleto.setdefault("propios", {})
    nombre = nombre if nombre in propios else nombre_libre(nombre, set(propios) | set(PRESETS))
    propios[nombre] = normalizar(opciones)
    return nombre


def duplicar(config_esqueleto, nombre):
    opciones = con_preset(nombre, config_esqueleto.get("propios"))
    return guardar_propio(config_esqueleto, nombre_libre(f"{nombre} (copia)", set(config_esqueleto.get(
        "propios", {})) | set(PRESETS)), opciones)


def exportar(nombre, opciones):
    """Texto JSON para guardar en un archivo y compartir."""
    return json.dumps({"tipo": TIPO_ARCHIVO, "version": 1, "nombre": nombre, "opciones": normalizar(opciones)},
                      ensure_ascii=False, indent=2)


TAMANO_MAXIMO = 256 * 1024


def importar(texto):
    """(nombre, opciones) de un archivo exportado. ValueError si no es un esqueleto."""
    if texto is not None and len(texto) > TAMANO_MAXIMO:   # un tema real ocupa unos pocos KB
        raise ValueError("el archivo es demasiado grande")
    try:
        datos = json.loads(texto)
    except (TypeError, ValueError) as error:
        raise ValueError("El archivo no es JSON") from error
    if not isinstance(datos, dict) or datos.get("tipo") != TIPO_ARCHIVO or not isinstance(datos.get("opciones"), dict):
        raise ValueError("El archivo no es un esqueleto de control-gestos")
    nombre = str(datos.get("nombre") or "Importado")[:60]
    return nombre, normalizar(datos["opciones"])
