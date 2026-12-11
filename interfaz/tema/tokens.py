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
# Los de la dirección en uso (ver DIRECCIONES más abajo): aplicar_direccion() los cambia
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

# ---------- Medidas de componentes ----------
RADIO_VISOR = 12                         # esquinas de los visores de la cámara
ALTO_BOTON = {"medio": 40, "grande": 48}
ALTO_FILA_ACTIVO = 44                    # filas de «Gestos activos» (Inicio)
ANILLO_RETENCION = {"lado": 36, "grosor": 2.5}   # anillo del icono en la cápsula de Inicio
PILDORA_MUESTRA = {"ancho": 28, "alto": 6, "radio": 3, "espacio": 6}   # progreso de grabar
MINIATURA_ESTILO = 72                    # tarjetas de estilo de mano (Apariencia)
DIAGRAMA_MONITOR = (120, 68)             # selector de esquina del aviso flotante
ICONO_ESTADO_VACIO = 48
# Escritorio de mentira de las vistas previas de la mano (degradado) y tono de la mano «real»
ESCRITORIO_SIMULADO = ("#3a6186", "#89a7c2")
PIEL_MINIATURA = "#d8a27f"
TINTE_INSIGNIA = 0.14
VAIVEN = {"distancia": 6, "duracion": 1400}   # icono del gesto objetivo en Práctica
TINTE_ACTIVO = {"fondo": 0.10, "borde": 0.45}  # tarjeta activa (acento sobre la superficie)
FOCO = {"grosor": 2}
# Diagnóstico: lo que se considera óptimo (se pinta en verde)
DIAGNOSTICO_OPTIMO = {"latencia_ms": 60, "fps": 25, "confianza": 0.8}

# ---------- Tutorial de primera vez ----------
TUTORIAL = {"ancho": 900, "alto": 640, "columna": 300, "columna_minima": 260, "columna_ancha": 400, "mano_demo": 132,
            "mano_bienvenida": 176, "tarjeta_perfil": 132, "icono_tarjeta": 22, "icono_gesto": 16,
            "escenario": 176, "marca_luz": 9, "carril": 8, "alto_escala": 44}
# Esperas (ms) que no son movimiento: se mantienen aunque se reduzcan las animaciones
ESPERA = {"avance": 1600, "siguiente_gesto": 1300, "apagar_celebracion": 900}
# Contorno donde colocar la mano sobre la cámara: grosor y trazo discontinuo
GUIA_MANO = {"grosor": 2.5, "trazo": (5, 4), "alto": 0.5, "insignia": 26, "espera": "#ffffff",
             "sombra": (0, 0, 0, 90)}
TECLA = {"alto": 26, "radio": 6, "relleno": 9, "relieve": 2}
# Barra de tareas de Windows de mentira (dónde vive la app): fondo y texto en claro y oscuro
BARRA_TAREAS_SIMULADA = {"claro": ("#eef0f4", "#1b1b1f", "#d9dce3"),
                         "oscuro": ("#1d1e22", "#f2f2f4", "#34363c"), "alto": 44}

# Barras de desplazamiento finas (todas las pantallas)
SCROLL = {"ancho": 6, "margen": 4, "radio": 3, "minimo": 28,
          "asa": "rgba(130, 135, 150, 0.35)", "asa_encima": "rgba(130, 135, 150, 0.6)"}

# ---------- Cristal ----------
# Sombras: capas pintadas a mano (no QGraphicsDropShadowEffect: se recalcula en cada repintado)
SOMBRA = {"margen": (8, 4, 8, 14), "capas": 8, "crece": 1.5}
# Sombra sutil de las tarjetas sólidas cuando el modo la pide (color "sombra_solida"): 2 px
# hacia abajo y difuminada con el mismo sistema de capas. Solo ocupa sitio por debajo, para
# que las tarjetas midan lo mismo que sin sombra y las columnas no se desborden
SOMBRA_SUTIL = {"margen": (0, 0, 0, 4), "capas": 5, "crece": 0.8, "bajada": 2}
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
PALETA_POR_DEFECTO = "Grafito"

# ---------- Icono de la aplicación y de la bandeja ----------
# Fondo con degradado (de arriba a la izquierda a abajo a la derecha) según el estado
LOGO = {"radio": 0.22, "esquinas_desde": 32,
        "inactivo": ("#5e6ad2", "#4338ca"), "detectando": ("#16a34a", "#15803d"),
        "pausado": ("#52525b", "#3f3f46")}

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
        "en_vivo": "#16a34a", "en_vivo_fondo": "rgba(34, 197, 94, 0.12)",
        "peligro": "#dc2626", "peligro_borde": "rgba(220, 38, 38, 0.35)", "peligro_fondo": "rgba(220, 38, 38, 0.06)",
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
        "en_vivo": "#22c55e", "en_vivo_fondo": "rgba(34, 197, 94, 0.12)",
        "peligro": "#f87171", "peligro_borde": "rgba(248, 113, 113, 0.4)", "peligro_fondo": "rgba(248, 113, 113, 0.08)",
    },
}
# ---------- Direcciones visuales ----------
# El aspecto general de la aplicación. Cambian las superficies (cristal o sólidas), los
# radios, la tipografía de los títulos y los colores neutros; el color principal (acento)
# sigue saliendo de la paleta. «Grafito» es la de por defecto: oscura y sobria (o clara, si
# Windows está en claro), superficies sólidas con un borde fino, un solo color de acento.
DIRECCIONES = {
    "grafito": {
        "nombre": "Grafito", "solida": True, "lateral": "columna", "modo": None,
        "radio": {"panel": 10, "tarjeta": 8, "control": 8, "pequeno": 6},
        "titulo": (20, 650), "mayusculas": False,
        "colores": {
            "oscuro": {
                "texto": "#ededef", "secundario": "#a3a3ab", "tenue": "#8b8b94",
                "opaco_fondo": "#0e0f11", "lateral": "#121316", "opaco_panel": "#16171a",
                "opaco_borde": "#25272c", "solido": "#16171a", "solido2": "#1e1f23", "borde_solido": "#2c2e34",
                "relleno": "rgba(255, 255, 255, 0.05)", "relleno_foco": "rgba(255, 255, 255, 0.08)",
                "separador": "rgba(255, 255, 255, 0.07)", "hover": "rgba(255, 255, 255, 0.045)",
                "seleccion": "rgba(255, 255, 255, 0.075)", "control_apagado": "#3a3b41",
                "carril": "rgba(255, 255, 255, 0.11)", "camara": "#08090a",
            },
            "claro": {
                "texto": "#17181b", "secundario": "#55565d", "tenue": "#696a71",
                "opaco_fondo": "#f1f3f6", "lateral": "#eceef2", "opaco_panel": "#ffffff",
                "opaco_borde": "#dfe3ea", "sombra_solida": (15, 23, 42, 13), "solido": "#ffffff", "solido2": "#f1f1f3", "borde_solido": "#d9d9de",
                "relleno": "rgba(0, 0, 0, 0.04)", "relleno_foco": "rgba(0, 0, 0, 0.06)",
                "separador": "rgba(0, 0, 0, 0.07)", "hover": "rgba(0, 0, 0, 0.04)",
                "seleccion": "rgba(0, 0, 0, 0.06)", "control_apagado": "#d2d2d7",
                "carril": "rgba(0, 0, 0, 0.10)", "camara": "#111214",
            },
        },
    },
    "editorial": {
        "nombre": "Claro editorial", "solida": True, "lateral": "columna", "modo": "claro",
        "radio": {"panel": 12, "tarjeta": 10, "control": 8, "pequeno": 6},
        "titulo": (22, 600), "mayusculas": False,
        "colores": {
            "claro": {
                "texto": "#1f1e1c", "secundario": "#5c5a55", "tenue": "#6b6862",
                "opaco_fondo": "#f8f7f4", "lateral": "#f8f7f4", "opaco_panel": "#ffffff",
                "opaco_borde": "#e8e5df", "solido": "#ffffff", "solido2": "#f3f1ec", "borde_solido": "#dedad2",
                "relleno": "rgba(40, 30, 10, 0.045)", "relleno_foco": "rgba(40, 30, 10, 0.07)",
                "separador": "rgba(40, 30, 10, 0.08)", "hover": "rgba(40, 30, 10, 0.04)",
                "seleccion": "rgba(40, 30, 10, 0.06)", "control_apagado": "#d6d3cc",
                "carril": "rgba(40, 30, 10, 0.10)", "camara": "#1b1a18",
            },
        },
    },
    "cristal": {
        "nombre": "Cristal", "solida": False, "lateral": "flotante", "modo": None,
        "radio": {"panel": 26, "tarjeta": 22, "control": 14, "pequeno": 10},
        "titulo": (26, 700), "mayusculas": True,
        "colores": {},
    },
}
DIRECCION_POR_DEFECTO = "grafito"


def direccion(nombre):
    return DIRECCIONES.get(nombre, DIRECCIONES[DIRECCION_POR_DEFECTO])


def radio_interior(clase="panel"):
    """Radio de lo que va dentro de un panel o tarjeta. Con radios grandes (Cristal) es
    concéntrico (radio - margen); con los pequeños de las direcciones sobrias, un radio
    pequeño fijo (restar el margen daría un número negativo)."""
    return max(RADIO["pequeno"], RADIO[clase] - MARGEN_PANEL)


def aplicar_direccion(nombre):
    """Pone los radios de la dirección (se cambian en el sitio: todos leen tokens.RADIO)."""
    RADIO.update(direccion(nombre)["radio"])


# Lo peor que puede haber detrás del cristal, para comprobar que el texto se lee siempre.
# En oscuro lo peor es un fondo CLARO (un escritorio claro y las manchas de color aclaran)
PEOR_FONDO = {"claro": "#9aa3b5", "oscuro": "#7d8ca6"}


def colores(modo, nombre_direccion="cristal"):
    """Colores del modo "claro" u "oscuro" en esa dirección visual (los de Cristal, con lo
    que cambie la dirección encima)."""
    base = MODOS.get(modo, MODOS["claro"])
    cambios = direccion(nombre_direccion)["colores"].get(modo)
    if not cambios:
        return base
    return {**base, **cambios}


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


def legible_sobre(color, fondos, modo, minimo=4.5):
    """Como legible(), pero sobre unos fondos concretos (superficies sólidas)."""
    ajustar = oscurecer if modo == "claro" else aclarar
    resultado = color
    for paso in range(1, 21):
        if min(contraste(resultado, f) for f in fondos) >= minimo:
            break
        resultado = ajustar(color, paso * 0.05)
    return resultado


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
