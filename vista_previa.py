"""Ventana de vista previa: dibuja la mano, el gesto y los avisos.

El texto se pinta con Pillow y la fuente Segoe UI de Windows, porque las fuentes
de OpenCV no admiten tildes ni la "ñ".
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TITULO = "control-gestos"

# Nombres en castellano de los gestos del modelo
NOMBRES = {
    "None": "Sin gesto claro",
    "Open_Palm": "Palma abierta",
    "Closed_Fist": "Puño",
    "Pointing_Up": "Índice arriba",
    "Thumb_Up": "Pulgar arriba",
    "Thumb_Down": "Pulgar abajo",
    "Victory": "Victoria",
    "ILoveYou": "Te quiero",
}

# Pares de puntos de la mano que se unen con líneas (modelo de 21 puntos de MediaPipe)
CONEXIONES = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),          # índice
    (5, 9), (9, 10), (10, 11), (11, 12),     # corazón
    (9, 13), (13, 14), (14, 15), (15, 16),   # anular
    (13, 17), (17, 18), (18, 19), (19, 20),  # meñique
    (0, 17),                                 # base de la palma
]

# Colores en RGB (para Pillow)
BLANCO = (255, 255, 255)
GRIS = (170, 170, 170)
VERDE = (80, 220, 120)
AMARILLO = (255, 210, 80)


def _fuente(nombre, tamano):
    """Carga una fuente de Windows; si no existe, usa la de Pillow."""
    ruta = Path("C:/Windows/Fonts") / nombre
    try:
        return ImageFont.truetype(str(ruta), tamano)
    except OSError:
        return ImageFont.load_default(tamano)


FUENTE_GRANDE = _fuente("segoeuib.ttf", 30)
FUENTE_NORMAL = _fuente("segoeui.ttf", 18)
FUENTE_AVISO = _fuente("segoeuib.ttf", 24)


def nombre_gesto(gesto):
    return NOMBRES.get(gesto, gesto)


def _oscurecer(fotograma, x0, y0, x1, y1, opacidad=0.6):
    """Oscurece un rectángulo para que el texto encima se lea bien."""
    zona = fotograma[y0:y1, x0:x1]
    fotograma[y0:y1, x0:x1] = (zona * (1 - opacidad)).astype(np.uint8)


def dibujar(fotograma, gesto, confianza, puntos, pose_confirmada=None,
            aviso=None, pie=""):
    """Pinta la mano, el gesto actual, la pose confirmada, el aviso y un pie."""
    alto, ancho = fotograma.shape[:2]

    # --- Mano (con OpenCV, en BGR) ---
    if puntos:
        pixeles = [(int(x * ancho), int(y * alto)) for x, y in puntos]
        for a, b in CONEXIONES:
            cv2.line(fotograma, pixeles[a], pixeles[b], (255, 255, 255), 2, cv2.LINE_AA)
        for p in pixeles:
            cv2.circle(fotograma, p, 4, (120, 220, 80), -1, cv2.LINE_AA)

    # --- Fondos oscuros para el texto ---
    _oscurecer(fotograma, 0, 0, ancho, 80)
    _oscurecer(fotograma, 0, alto - 30, ancho, alto)
    if aviso:
        _oscurecer(fotograma, 0, alto - 80, ancho, alto - 30, 0.75)

    # --- Texto (con Pillow, en RGB) ---
    imagen = Image.fromarray(cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB))
    lapiz = ImageDraw.Draw(imagen)

    if gesto is None:
        color, texto = GRIS, "Sin mano"
    elif gesto == "None":
        color, texto = AMARILLO, nombre_gesto(gesto)
    else:
        color, texto = VERDE, f"{nombre_gesto(gesto)}  {confianza:.0%}"
    lapiz.ellipse((14, 18, 32, 36), fill=color)  # piloto de estado
    lapiz.text((44, 8), texto, font=FUENTE_GRANDE, fill=BLANCO)

    confirmada = nombre_gesto(pose_confirmada) if pose_confirmada else "—"
    lapiz.text((44, 48), f"Pose confirmada: {confirmada}", font=FUENTE_NORMAL, fill=GRIS)

    if aviso:
        ancho_texto = lapiz.textlength(aviso, font=FUENTE_AVISO)
        lapiz.text(((ancho - ancho_texto) / 2, alto - 75), aviso, font=FUENTE_AVISO, fill=VERDE)

    lapiz.text((10, alto - 27), pie, font=FUENTE_NORMAL, fill=GRIS)

    cv2.imshow(TITULO, cv2.cvtColor(np.asarray(imagen), cv2.COLOR_RGB2BGR))


def tecla_pulsada():
    """Procesa eventos de la ventana y devuelve la tecla pulsada (o -1)."""
    return cv2.waitKey(1) & 0xFF


def ventana_cerrada():
    """True si el usuario ha cerrado la ventana con la X."""
    try:
        return cv2.getWindowProperty(TITULO, cv2.WND_PROP_VISIBLE) < 1
    except cv2.error:
        return True


def cerrar():
    cv2.destroyAllWindows()
    cv2.waitKey(1)  # deja que OpenCV procese el cierre
