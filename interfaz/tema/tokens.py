"""Todos los valores de diseño en un único sitio (los "tokens" del sistema Liquid Glass).

Cambia aquí un color, un radio o una duración y se aplica en toda la interfaz.
El resto del código no debe escribir colores ni números "a mano": los pide aquí.
"""

# ---------- Tipografía ----------
FUENTE_TITULOS = "Segoe UI Variable Display"   # Windows 11
FUENTE_TEXTO = "Segoe UI Variable Text"
FUENTE_RESPALDO = "Segoe UI"                   # Windows 10 y anteriores
TAMANO = {"pie": 8.5, "pequeno": 9, "texto": 10, "medio": 11, "subtitulo": 13,
          "titulo": 15, "grande": 21, "pagina": 26, "enorme": 54}

# ---------- Formas (radios concéntricos: lo de dentro sigue la curva de lo de fuera) ----------
RADIO = {"ventana": 12, "panel": 26, "tarjeta": 22, "control": 14, "pequeno": 10, "capsula": 999}
MARGEN_PANEL = 14        # relleno interno de un panel: los radios de dentro = radio - margen

ESPACIO = {"xs": 4, "s": 8, "m": 12, "l": 16, "xl": 24, "xxl": 32}

# ---------- Animación (milisegundos) ----------
DURACION = {"instante": 90, "rapida": 150, "normal": 240, "lenta": 420, "pagina": 280,
            "escalonado": 32, "aviso": 360, "fondo": 45000}
# Curvas (nombres de QEasingCurve): "salida" para lo que aparece, "resorte" para botones
CURVA = {"salida": "OutCubic", "entrada": "InCubic", "suave": "InOutCubic",
         "resorte": "OutBack", "elastica": "OutElastic"}
FPS_FONDO = 8            # el fondo animado es muy lento: no hace falta más (y gasta poco)

# ---------- Cristal ----------
# Sombras: capas pintadas a mano (no QGraphicsDropShadowEffect: se recalcula en cada repintado)
SOMBRA = {"margen": (8, 4, 8, 14), "capas": 8, "crece": 1.5}
BRILLO_ARRIBA = 0.45     # alto (fracción) del reflejo especular de un panel

# ---------- Paletas de color (color principal + colores del fondo animado) ----------
PALETAS = {
    "Océano":    {"acento": "#0a84ff", "fondo": ("#7cc4ff", "#a6a8ff", "#8de0ff")},
    "Atardecer": {"acento": "#ff6a3d", "fondo": ("#ffb38a", "#ff8fb1", "#ffd27a")},
    "Bosque":    {"acento": "#30b35a", "fondo": ("#9be0a8", "#8fd3c9", "#d2ee9c")},
    "Lavanda":   {"acento": "#8e5cf7", "fondo": ("#c3a6ff", "#ffb5e8", "#a9c6ff")},
    "Grafito":   {"acento": "#5e6ad2", "fondo": ("#b8bcc8", "#cfd2da", "#a4aabd")},
    "Coral":     {"acento": "#ff375f", "fondo": ("#ffa3b5", "#ffc58f", "#d9a8ff")},
}
PALETA_POR_DEFECTO = "Océano"

# ---------- Colores según el modo ----------
MODOS = {
    "claro": {
        "texto": "#1d1d1f", "secundario": "#5d5d66", "tenue": "#8e8e96",
        # Velo sobre el fondo (más transparente = se ven más los colores de detrás)
        "velo": (255, 255, 255, 120),
        "panel_arriba": (255, 255, 255, 200), "panel_abajo": (255, 255, 255, 150),
        "borde_luz": (255, 255, 255, 255), "borde_tenue": (255, 255, 255, 70),
        "borde_calido": (255, 236, 214, 210), "linea_interior": (255, 255, 255, 120),
        "sombra": (25, 35, 70, 60),
        "relleno": "rgba(118, 118, 128, 0.12)", "relleno_foco": "rgba(118, 118, 128, 0.20)",
        "separador": "rgba(60, 60, 67, 0.12)", "hover": "rgba(0, 0, 0, 0.045)",
        "control_apagado": "#d1d1d6", "carril": "rgba(120, 120, 128, 0.22)",
        "camara": "#16181f", "solido": "#f5f5f7", "solido2": "#ebebf0", "borde_solido": "#d2d2d7",
        # Superficies opacas para "Transparencia reducida"
        "opaco_fondo": "#eef0f5", "opaco_panel": "#ffffff", "opaco_borde": "#dcdee5",
        "aviso": "#9a5b00", "aviso_fondo": "rgba(255, 149, 0, 0.13)", "error": "#d70015",
        "exito": "#1f8f3a",
    },
    "oscuro": {
        "texto": "#f5f5f7", "secundario": "#b1b1bb", "tenue": "#7c7c86",
        "velo": (14, 16, 24, 150),
        "panel_arriba": (255, 255, 255, 38), "panel_abajo": (255, 255, 255, 16),
        "borde_luz": (255, 255, 255, 120), "borde_tenue": (255, 255, 255, 22),
        "borde_calido": (255, 200, 170, 80), "linea_interior": (255, 255, 255, 26),
        "sombra": (0, 0, 0, 150),
        "relleno": "rgba(118, 118, 128, 0.24)", "relleno_foco": "rgba(118, 118, 128, 0.34)",
        "separador": "rgba(255, 255, 255, 0.09)", "hover": "rgba(255, 255, 255, 0.06)",
        "control_apagado": "#48484e", "carril": "rgba(120, 120, 128, 0.36)",
        "camara": "#0b0c10", "solido": "#1c1c1e", "solido2": "#2c2c2e", "borde_solido": "#3a3a3c",
        "opaco_fondo": "#111216", "opaco_panel": "#1f2026", "opaco_borde": "#30323a",
        "aviso": "#ffd08a", "aviso_fondo": "rgba(255, 159, 10, 0.16)", "error": "#ff6961",
        "exito": "#5bd27a",
    },
}


def colores(modo):
    """Colores del modo "claro" u "oscuro"."""
    return MODOS.get(modo, MODOS["claro"])


def paleta(nombre):
    return PALETAS.get(nombre, PALETAS[PALETA_POR_DEFECTO])


def rgba(color, alfa):
    """'#0a84ff', 0.2 -> 'rgba(10, 132, 255, 0.2)' (para las hojas de estilo)."""
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alfa})"


def aclarar(color, factor):
    """Mezcla el color con blanco (factor 0-1)."""
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (round(c + (255 - c) * factor) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def oscurecer(color, factor):
    color = color.lstrip("#")
    r, g, b = (round(int(color[i:i + 2], 16) * (1 - factor)) for i in (0, 2, 4))
    return f"#{r:02x}{g:02x}{b:02x}"


def texto_sobre(color):
    """Blanco o casi negro, el que mejor se lea sobre ese color (contraste)."""
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (0, 2, 4))
    luminancia = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#0b0d12" if luminancia > 0.62 else "#ffffff"
