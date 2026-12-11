"""Logo de control-gestos (el mismo que la web, el .exe y el instalador).

No se dibuja aquí: se cargan los PNG de interfaz/tema/logo/, que genera
packaging/generar_icono.py desde el dibujo maestro packaging/icono/logo.svg. Así hay una sola
fuente de verdad y cada tamaño lleva sus ajustes para verse nítido (a 16 px la mano se amplía y
los dedos se engordan).

- icono_logo(): ventana y barra de tareas (todos los tamaños, Windows elige).
- icono_bandeja(estado): el logo con una insignia abajo a la derecha: verde mientras reconoce,
  gris en pausa y sin insignia con la cámara apagada.
- pixmap_logo(lado) / imagen_logo(lado): para la barra de título, «Acerca de» y el tutorial.
"""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImage, QPixmap

CARPETA = Path(__file__).resolve().parent / "logo"
TAMANOS_ICONO = (16, 20, 24, 32, 40, 48, 64, 128, 256)
TAMANOS_BANDEJA = (16, 20, 24, 32, 40, 48, 64)
ESTADOS_CON_INSIGNIA = ("activo", "pausado")


def _ruta(lado):
    return CARPETA / f"logo-{lado}.png"


@lru_cache(maxsize=None)
def icono_logo():
    """QIcon con todos los tamaños (nítido con cualquier escalado de pantalla)."""
    icono = QIcon()
    for lado in TAMANOS_ICONO:
        icono.addFile(str(_ruta(lado)))
    return icono


@lru_cache(maxsize=None)
def icono_bandeja(estado="apagado"):
    """"activo", "pausado" o "apagado" (sin insignia: el logo tal cual)."""
    if estado not in ESTADOS_CON_INSIGNIA:
        return icono_logo()
    icono = QIcon()
    for lado in TAMANOS_BANDEJA:
        icono.addFile(str(CARPETA / f"bandeja-{estado}-{lado}.png"))
    return icono


def imagen_logo(lado):
    """QImage de `lado` px: el PNG de ese tamaño, o el siguiente mayor reducido con suavizado."""
    exacto = next((t for t in TAMANOS_ICONO if t >= lado), TAMANOS_ICONO[-1])
    imagen = QImage(str(_ruta(exacto)))
    if exacto != lado:
        imagen = imagen.scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return imagen


def pixmap_logo(lado, proporcion=1.0):
    """QPixmap de `lado` px lógicos para una pantalla con esa proporción de píxeles (125 % = 1,25)."""
    pixmap = QPixmap.fromImage(imagen_logo(round(lado * proporcion)))
    pixmap.setDevicePixelRatio(proporcion)
    return pixmap
