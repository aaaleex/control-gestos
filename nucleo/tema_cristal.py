"""Tema «Liquid Glass»: el único sitio del que salen el color y el material de la mano de
cristal, del puntero y del color principal de la interfaz.

Un tema es un diccionario plano de valores (tokens). Se guarda en config["cristal"]:

    {"material": {...valores actuales...}, "preset": "Cristal claro", "propios": {"Mío": {...}}}

`sincronizar(config)` copia los colores del tema a las claves que ya usaban el modo pantalla
(tinte de la mano, color del puntero) y el tema de la interfaz (color principal), así que al
cambiar un valor se ve al momento en la mano, el puntero y la interfaz.

Sin Qt: se puede probar sin pantalla.
"""
import colorsys
import json
import math

# ---------- Valores y sus límites ----------

# nombre: (por defecto, mínimo, máximo). Los números van de 0 a 1 salvo que se diga otra cosa.
NUMEROS = {
    "intensidad": (0.18, 0.0, 1.0),     # cuánto tiñe el color el cristal
    "saturacion": (1.0, 0.0, 2.0),      # del fondo visto a través del cristal
    "brillo": (1.0, 0.5, 1.5),
    "contraste": (1.0, 0.5, 1.5),
    "desenfoque": (0.45, 0.0, 1.0),
    "refraccion": (0.6, 0.0, 1.0),      # cuánto se dobla el fondo en los bordes
    "dispersion": (0.3, 0.0, 1.0),      # separación de colores en el borde
    "borde": (0.5, 0.0, 1.0),           # grosor del bisel del cristal
    "especular": (0.7, 0.0, 1.0),       # brillo de la luz que sigue a cada dedo
    "escarcha": (0.08, 0.0, 1.0),       # grano
    "sombra": (0.5, 0.0, 1.0),
    "luz_interior": (0.3, 0.0, 1.0),
    "retardo": (0.06, 0.0, 0.3),        # segundos: el cristal va un poco detrás (se estira)
    "estiramiento": (0.5, 0.0, 1.0),
}
COLORES = {
    "tinte": "#9cc8ff",         # color del cristal
    "color_mano": "",           # "" = el tinte
    "color_puntero": "",        # "" = el de la mano
    "color_interfaz": "",       # "" = el de la paleta de la interfaz
}
OPCIONES = {
    "origen": ("paleta", ("paleta", "libre", "adaptativo")),   # de dónde sale el tinte
    "calidad": ("auto", ("auto", "bajo", "medio", "alto")),
}
INTERRUPTORES = {
    "animar_color": False,      # degradado lento del color
    "auto_modo": True,          # más claro en modo claro y más oscuro en modo oscuro
    "captura": True,            # refracción con el escritorio de detrás (si no, sin refracción)
}

MATERIAL_POR_DEFECTO = {
    **{k: v[0] for k, v in NUMEROS.items()}, **COLORES,
    **{k: v[0] for k, v in OPCIONES.items()}, **INTERRUPTORES,
}

# Paleta de colores rápida del editor
PALETA = ["#9cc8ff", "#7fe3ff", "#8ef0c2", "#ffd27a", "#ff9f7a", "#ff8fb8", "#c7a6ff", "#e9eef5", "#4b5563"]

# ---------- Presets ----------

PRESETS = {
    "Cristal claro": {"tinte": "#e9f2ff", "intensidad": 0.08, "brillo": 1.04, "contraste": 1.0, "desenfoque": 0.35,
                      "especular": 0.8, "sombra": 0.4, "luz_interior": 0.2},
    "Cristal oscuro": {"tinte": "#1c2433", "intensidad": 0.35, "brillo": 0.82, "contraste": 1.1, "desenfoque": 0.6,
                       "especular": 0.6, "sombra": 0.7, "luz_interior": 0.15},
    "Ámbar": {"tinte": "#ffb347", "intensidad": 0.30, "saturacion": 1.15, "especular": 0.7, "luz_interior": 0.45},
    "Aurora": {"tinte": "#7cf5c5", "intensidad": 0.25, "dispersion": 0.6, "saturacion": 1.3, "animar_color": True},
    "Océano": {"tinte": "#3fa7ff", "intensidad": 0.28, "refraccion": 0.75, "desenfoque": 0.55},
    "Rosa": {"tinte": "#ff8fc0", "intensidad": 0.26, "saturacion": 1.1, "luz_interior": 0.4},
    "Monocromo": {"tinte": "#d0d0d0", "intensidad": 0.15, "saturacion": 0.0, "dispersion": 0.0, "especular": 0.6},
}
PRESET_POR_DEFECTO = "Cristal claro"

CONFIG_POR_DEFECTO = {"material": dict(MATERIAL_POR_DEFECTO, **PRESETS[PRESET_POR_DEFECTO]),
                      "preset": PRESET_POR_DEFECTO, "propios": {}}


# ---------- Normalizar ----------

def es_color(texto):
    if not isinstance(texto, str) or len(texto) != 7 or not texto.startswith("#"):
        return False
    try:
        int(texto[1:], 16)
        return True
    except ValueError:
        return False


def normalizar(material):
    """Material completo y válido: rellena lo que falte y recorta lo que se salga de los límites."""
    material = material if isinstance(material, dict) else {}
    limpio = {}
    for k, (defecto, minimo, maximo) in NUMEROS.items():
        try:
            limpio[k] = min(maximo, max(minimo, float(material.get(k, defecto))))
        except (TypeError, ValueError):
            limpio[k] = defecto
    for k, defecto in COLORES.items():
        valor = material.get(k, defecto)
        limpio[k] = valor.lower() if es_color(valor) else ("" if defecto == "" else defecto)
    for k, (defecto, validos) in OPCIONES.items():
        limpio[k] = material.get(k) if material.get(k) in validos else defecto
    for k, defecto in INTERRUPTORES.items():
        limpio[k] = bool(material.get(k, defecto))
    return limpio


def con_preset(nombre, propios=None):
    """Material de un preset (de los de serie o de los míos)."""
    if propios and nombre in propios:
        return normalizar(propios[nombre])
    return normalizar(dict(MATERIAL_POR_DEFECTO, **PRESETS.get(nombre, {})))


# ---------- Mis temas: guardar, duplicar, exportar e importar ----------

def nombre_libre(nombre, ocupados):
    """«Ámbar» -> «Ámbar (copia)», «Ámbar (copia 2)»... sin repetir ninguno."""
    if nombre not in ocupados:
        return nombre
    base = f"{nombre} (copia)"
    if base not in ocupados:
        return base
    n = 2
    while f"{nombre} (copia {n})" in ocupados:
        n += 1
    return f"{nombre} (copia {n})"


def guardar_propio(config_cristal, nombre, material):
    nombre = (nombre or "").strip()[:40] or "Mi tema"
    config_cristal["propios"][nombre] = normalizar(material)
    config_cristal["preset"] = nombre
    return nombre


def duplicar(config_cristal, nombre):
    ocupados = set(PRESETS) | set(config_cristal["propios"])
    nuevo = nombre_libre(nombre, ocupados)
    config_cristal["propios"][nuevo] = con_preset(nombre, config_cristal["propios"])
    return nuevo


TIPO_ARCHIVO = "control-gestos/tema-cristal"


def exportar(nombre, material):
    """Texto JSON del tema (para guardarlo en un archivo .json)."""
    return json.dumps({"tipo": TIPO_ARCHIVO, "version": 1, "nombre": nombre, "material": normalizar(material)},
                      ensure_ascii=False, indent=2)


TAMANO_MAXIMO = 256 * 1024


def importar(texto):
    """(nombre, material) de un archivo exportado. ValueError si no es un tema válido."""
    if texto is not None and len(texto) > TAMANO_MAXIMO:   # un tema real ocupa unos pocos KB
        raise ValueError("el archivo es demasiado grande")
    try:
        datos = json.loads(texto)
    except (json.JSONDecodeError, TypeError) as error:
        raise ValueError("no es un archivo de tema") from error
    if not isinstance(datos, dict) or datos.get("tipo") != TIPO_ARCHIVO or not isinstance(datos.get("material"), dict):
        raise ValueError("no es un archivo de tema")
    nombre = str(datos.get("nombre") or "Tema importado").strip()[:40] or "Tema importado"
    return nombre, normalizar(datos["material"])


# ---------- Colores efectivos ----------

def _hex_a_rgb(texto):
    return tuple(int(texto[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _rgb_a_hex(r, g, b):
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in (r, g, b))


def luminancia(color):
    """Luminancia relativa (0 negro, 1 blanco)."""
    def lineal(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lineal(c) for c in _hex_a_rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def girar_tono(color, grados):
    r, g, b = _hex_a_rgb(color)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return _rgb_a_hex(*colorsys.hls_to_rgb((h + grados / 360) % 1.0, l, s))


def ajustar_luz(color, cuanto):
    """Más claro (cuanto > 0) o más oscuro (< 0), de -1 a 1."""
    r, g, b = _hex_a_rgb(color)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = l + (1 - l) * cuanto if cuanto > 0 else l * (1 + cuanto)
    return _rgb_a_hex(*colorsys.hls_to_rgb(h, l, s))


def color_dominante(pixeles):
    """Color que representa una imagen pequeña (lista de (r, g, b) de 0 a 255): la media de los
    píxeles con más color, para que un fondo gris con algo de azul dé ese azul."""
    if not pixeles:
        return MATERIAL_POR_DEFECTO["tinte"]
    pesos, suma = 0.0, [0.0, 0.0, 0.0]
    for r, g, b in pixeles:
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        peso = 0.05 + s * (1 - abs(2 * l - 1))     # los colores vivos cuentan más
        pesos += peso
        for i, c in enumerate((r, g, b)):
            suma[i] += c * peso
    r, g, b = (c / pesos / 255 for c in suma)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    # Tinte de cristal: claro y con algo de color
    return _rgb_a_hex(*colorsys.hls_to_rgb(h, min(0.82, max(0.55, l)), min(1.0, max(0.35, s * 1.3))))


def tinte_efectivo(material, modo="claro", ahora=0.0, color_fondo=None):
    """El tinte que se usa de verdad: según el origen (adaptativo = del fondo de pantalla),
    el modo claro u oscuro y la animación lenta del color."""
    tinte = material["tinte"]
    if material["origen"] == "adaptativo" and color_fondo:
        tinte = color_fondo
    if material["auto_modo"]:
        tinte = ajustar_luz(tinte, 0.25 if modo == "claro" else -0.35)
    if material["animar_color"]:
        tinte = girar_tono(tinte, 25 * math.sin(ahora * 2 * math.pi / 30))   # vaivén de 30 s
    return tinte


def colores(material, modo="claro", ahora=0.0, color_fondo=None):
    """{"mano", "puntero", "interfaz"}: el color de cada cosa ("" en interfaz = el de su paleta)."""
    tinte = tinte_efectivo(material, modo, ahora, color_fondo)
    mano = material["color_mano"] or tinte
    return {"mano": mano, "puntero": material["color_puntero"] or mano, "interfaz": material["color_interfaz"]}


def tinte_segun_fondo(tinte, luz_fondo):
    """Tinte adaptado a lo que hay detrás (luz_fondo de 0 a 1): sobre un fondo claro, el
    cristal se oscurece un poco, y sobre uno oscuro se aclara, para que siempre se vea."""
    return ajustar_luz(tinte, -0.35 * (luz_fondo - 0.5) * 2 if luz_fondo > 0.5 else 0.3 * (0.5 - luz_fondo) * 2)


def sincronizar(config):
    """Copia los colores del tema a quien los usa: la mano y el puntero del modo pantalla y el
    color principal de la interfaz. Devuelve True si ha cambiado el color de la interfaz."""
    material = config["cristal"]["material"]
    op = config["modo_pantalla"]
    op["tinte"] = material["color_mano"]          # "" = el color principal (como antes)
    op["puntero"]["color"] = material["color_puntero"]
    interfaz = config.setdefault("interfaz", {})
    anterior = interfaz.get("color_propio", "")
    interfaz["color_propio"] = material["color_interfaz"]
    return anterior != material["color_interfaz"]


def uniformes(material, calidad, luz_fondo=0.5, tinte=None):
    """Valores para el shader de la mano de cristal (calidad "medio" o "alto")."""
    alto = calidad == "alto"
    r, g, b = _hex_a_rgb(tinte or material["tinte"])
    return {
        "tinte": (r, g, b, material["intensidad"]),
        "saturacion": material["saturacion"],
        "brillo": material["brillo"],
        "contraste": material["contraste"],
        "desenfoque": material["desenfoque"] * (6.0 if alto else 3.5),
        "muestras": 12 if alto else 6,
        "fuerza": material["refraccion"] * 34.0 if material["captura"] else 0.0,
        "dispersion": material["dispersion"] * (0.25 if alto else 0.0),
        "borde": 10.0 + material["borde"] * 26.0,
        "especular": material["especular"],
        "escarcha": material["escarcha"],
        "sombra": material["sombra"],
        "luz_interior": material["luz_interior"],
        "luz_fondo": luz_fondo,
    }
