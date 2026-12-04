"""Todos los valores de diseño en un único sitio (los "tokens" del sistema Liquid Glass).

Cambia aquí un color, un radio o una duración y se aplica en toda la interfaz.
El resto del código no debe escribir colores ni números "a mano": los pide aquí.
Este módulo no importa Qt, así que se puede probar sin pantalla (tests/test_tokens.py).
"""

# ---------- Tipografía ----------
FUENTE_TITULOS = "Segoe UI Variable Display"   # Windows 11
FUENTE_TEXTO = "Segoe UI Variable Text"
FUENTE_RESPALDO = "Segoe UI"                   # Windows 10 (y si falta la Variable)
TAMANO = {"pie": 8.5, "pequeno": 9, "texto": 10, "medio": 11, "subtitulo": 13,
          "titulo": 15, "grande": 21, "pagina": 26, "enorme": 54}

# ---------- Formas (radios concéntricos: lo de dentro sigue la curva de lo de fuera) ----------
RADIO = {"panel": 26, "tarjeta": 22, "control": 14, "pequeno": 10}
MARGEN_PANEL = 14        # relleno interno de un panel: radio de dentro = radio del panel - margen

ESPACIO = {"xs": 4, "s": 8, "m": 12, "l": 16, "xl": 24, "xxl": 32}

# ---------- Ventana ----------
ALTO_BARRA = 48          # barra de título (arrastrar, botones de Windows)
ANCHO_LATERAL = 232      # barra lateral de navegación
ALTO_ENTRADA_MENU = 40
TAMANO_VENTANA = (1180, 780)
TAMANO_MINIMO = (960, 640)

# ---------- Animación (milisegundos) ----------
DURACION = {"instante": 90, "rapida": 150, "normal": 240, "lenta": 420, "pagina": 300,
            "capsula": 420, "escalonado": 34, "aviso": 360, "fondo": 90000}
# Curvas (nombres de QEasingCurve). "resorte" rebota un poco al final (botones, interruptores)
CURVA = {"salida": "OutCubic", "entrada": "InCubic", "suave": "InOutCubic",
         "resorte": "OutBack", "capsula": "OutBack"}
REBOTE = {"resorte": 1.6, "capsula": 0.9}   # cuánto se pasa de largo la curva OutBack
DESPLAZAMIENTO_PAGINA = 16  # px que sube la página nueva al aparecer
# El fondo se mueve tan despacio (un ciclo cada 90 s, ~12 px por segundo sobre manchas muy
# difuminadas) que un fotograma cada 2 s no se nota. Cada fotograma obliga a repintar toda
# la ventana (~30-80 ms), así que más fotogramas disparan la CPU. Medido con la ventana a la
# vista: 6 fps = 70 % de un núcleo, 1 fps = 11 %, 0.5 fps = ~6 %. En segundo plano: 0.
FPS_FONDO = 0.5
# La vista de la cámara se repinta como mucho a este ritmo (aunque la cámara vaya a 60 fps)
# y los textos que cambian con cada fotograma (confianza...), a este otro
FPS_CAMARA = 24   # como el cine: se ve fluido y gasta un 20 % menos que 30
FPS_TEXTOS = 8

# ---------- Cristal ----------
# Sombras: capas pintadas a mano (no QGraphicsDropShadowEffect: se recalcula en cada repintado)
SOMBRA = {"margen": (8, 4, 8, 14), "capas": 8, "crece": 1.5}
BRILLO_ARRIBA = 0.45     # alto (fracción) del reflejo especular de un panel
# Fondo de Windows detrás de la ventana: "acrilico" (desenfoca lo que hay detrás) o "mica"
# (tiñe con el fondo de escritorio, más sobrio y aún más barato)
FONDO_SISTEMA = "acrilico"

# ---------- Paletas de color (color principal + colores del fondo animado) ----------
PALETAS = {
    "Océano":    {"acento": "#0a84ff", "fondo": ("#7cc4ff", "#a6a8ff", "#8de0ff")},
    "Atardecer": {"acento": "#f2542d", "fondo": ("#ffb38a", "#ff8fb1", "#ffd27a")},
    "Bosque":    {"acento": "#248a3d", "fondo": ("#9be0a8", "#8fd3c9", "#d2ee9c")},
    "Lavanda":   {"acento": "#8e5cf7", "fondo": ("#c3a6ff", "#ffb5e8", "#a9c6ff")},
    "Grafito":   {"acento": "#5e6ad2", "fondo": ("#b8bcc8", "#cfd2da", "#a4aabd")},
    "Coral":     {"acento": "#e8345a", "fondo": ("#ffa3b5", "#ffc58f", "#d9a8ff")},
}
PALETA_POR_DEFECTO = "Océano"

# ---------- Colores según el modo ----------
# Tuplas (r, g, b, alfa 0-255) para lo que se pinta a mano; textos "rgba()" para la hoja de estilos.
MODOS = {
    "claro": {
        "texto": "#1d1d1f", "secundario": "#55555e", "tenue": "#696972",
        # Velo sobre el cristal de Windows (más opaco = se ve menos lo de detrás)
        "velo": (246, 248, 252, 150),
        "panel_arriba": (255, 255, 255, 205), "panel_abajo": (255, 255, 255, 160),
        "borde_luz": (255, 255, 255, 255), "borde_tenue": (255, 255, 255, 70),
        "borde_calido": (255, 236, 214, 210), "linea_interior": (255, 255, 255, 120),
        "sombra": (25, 35, 70, 60), "reflejo": 150, "manchas": 120,
        "relleno": "rgba(118, 118, 128, 0.12)", "relleno_foco": "rgba(118, 118, 128, 0.20)",
        "separador": "rgba(60, 60, 67, 0.12)", "hover": "rgba(0, 0, 0, 0.045)",
        "control_apagado": "#d1d1d6", "carril": "rgba(120, 120, 128, 0.22)",
        "camara": "#16181f", "solido": "#f5f5f7", "solido2": "#ebebf0", "borde_solido": "#d2d2d7",
        # Superficies opacas para "Transparencia reducida" y para Windows sin cristal
        "opaco_fondo": "#eceef3", "opaco_panel": "#ffffff", "opaco_borde": "#d9dbe2",
        "aviso": "#8a5200", "aviso_fondo": "rgba(255, 149, 0, 0.14)", "error": "#c4001a",
        "exito": "#1a7f34",
    },
    "oscuro": {
        "texto": "#f5f5f7", "secundario": "#d4d4dc", "tenue": "#cbcbd4",
        "velo": (16, 18, 26, 222),
        "panel_arriba": (255, 255, 255, 26), "panel_abajo": (255, 255, 255, 12),
        "borde_luz": (255, 255, 255, 120), "borde_tenue": (255, 255, 255, 22),
        "borde_calido": (255, 200, 170, 80), "linea_interior": (255, 255, 255, 26),
        "sombra": (0, 0, 0, 150), "reflejo": 34, "manchas": 42,
        "relleno": "rgba(118, 118, 128, 0.24)", "relleno_foco": "rgba(118, 118, 128, 0.34)",
        "separador": "rgba(255, 255, 255, 0.09)", "hover": "rgba(255, 255, 255, 0.06)",
        "control_apagado": "#4a4a50", "carril": "rgba(120, 120, 128, 0.36)",
        "camara": "#0b0c10", "solido": "#1c1c1e", "solido2": "#2c2c2e", "borde_solido": "#3a3a3c",
        "opaco_fondo": "#111216", "opaco_panel": "#1f2026", "opaco_borde": "#30323a",
        "aviso": "#ffd08a", "aviso_fondo": "rgba(255, 159, 10, 0.16)", "error": "#ff6961",
        "exito": "#5bd27a",
    },
}
# Lo peor que puede haber detrás del cristal, para comprobar que el texto se lee siempre.
# En oscuro lo peor es un fondo CLARO (un escritorio claro y las manchas de color aclaran)
PEOR_FONDO = {"claro": "#9aa3b5", "oscuro": "#7d8ca6"}


def colores(modo):
    """Colores del modo "claro" u "oscuro"."""
    return MODOS.get(modo, MODOS["claro"])


def paleta(nombre):
    return PALETAS.get(nombre, PALETAS[PALETA_POR_DEFECTO])


# ---------- Utilidades de color (sin Qt) ----------

def _rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _hex(r, g, b):
    return f"#{round(r):02x}{round(g):02x}{round(b):02x}"


def rgba(color, alfa):
    """'#0a84ff', 0.2 -> 'rgba(10, 132, 255, 0.2)' (para las hojas de estilo)."""
    r, g, b = _rgb(color)
    return f"rgba({r}, {g}, {b}, {alfa})"


def aclarar(color, factor):
    """Mezcla el color con blanco (factor 0-1)."""
    return _hex(*(c + (255 - c) * factor for c in _rgb(color)))


def oscurecer(color, factor):
    return _hex(*(c * (1 - factor) for c in _rgb(color)))


def componer(arriba, abajo):
    """Color que se ve al poner `arriba` (r, g, b, alfa) sobre el color opaco `abajo` ('#rrggbb')."""
    r, g, b, a = arriba
    a /= 255
    br, bg, bb = _rgb(abajo)
    return _hex(r * a + br * (1 - a), g * a + bg * (1 - a), b * a + bb * (1 - a))


def luminancia(color):
    """Luminancia relativa (fórmula WCAG)."""
    def canal(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(c) for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(color1, color2):
    """Relación de contraste WCAG entre dos colores (1 a 21; texto normal pide 4.5 o más)."""
    l1, l2 = sorted((luminancia(color1), luminancia(color2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def texto_sobre(color):
    """Blanco o casi negro, el que mejor se lea sobre ese color."""
    return "#0b0d12" if contraste(color, "#0b0d12") > contraste(color, "#ffffff") else "#ffffff"


# Superficies de panel más claras medidas en capturas reales (con las manchas de color y un
# escritorio claro detrás): el texto debe leerse también sobre ellas
SUPERFICIES_MEDIDAS = {"claro": ("#ffffff", "#e9f6fd"), "oscuro": ("#4a576c",)}


def legible(color, modo, minimo=4.5):
    """`color` ajustado (oscurecido en claro, aclarado en oscuro) hasta que se lea como texto
    sobre cualquier panel de ese modo. Lo usan enlaces, etiquetas y lo activo, en el color
    principal: el de la paleta (o el elegido) suele quedarse corto sobre el cristal."""
    fondos = (superficie_panel(modo),) + SUPERFICIES_MEDIDAS.get(modo, ())
    ajustar = oscurecer if modo == "claro" else aclarar
    resultado = color
    for paso in range(1, 21):
        if min(contraste(resultado, f) for f in fondos) >= minimo:
            break
        resultado = ajustar(color, paso * 0.05)
    return resultado


def superficie_panel(modo):
    """Color real (aproximado, lo peor) de un panel de cristal: panel sobre velo sobre lo de detrás."""
    c = colores(modo)
    return componer(c["panel_abajo"], componer(c["velo"], PEOR_FONDO[modo]))
