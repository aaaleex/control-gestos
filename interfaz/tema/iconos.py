"""Iconos de línea Lucide (licencia ISC, ver iconos/LICENSE-lucide.txt), recoloreados al vuelo.

icono("house") -> QIcon del color de texto actual; icono("zap", "#0a84ff", 22) -> en azul.
"""
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from interfaz.tema.estado import TEMA

CARPETA = Path(__file__).parent / "iconos"
_cache = {}


def existe(nombre):
    return (CARPETA / f"{nombre}.svg").exists()


def pixmap(nombre, color=None, tamano=20, grosor=None):
    color = color or TEMA.c["texto"]
    escala = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
    clave = (nombre, color, tamano, grosor, escala)
    if clave in _cache:
        return _cache[clave]
    ruta = CARPETA / f"{nombre}.svg"
    if not ruta.exists():
        ruta = CARPETA / "circle-help.svg"
    svg = ruta.read_text(encoding="utf-8").replace("currentColor", color)
    if grosor:
        svg = svg.replace('stroke-width="2"', f'stroke-width="{grosor}"')
    imagen = QPixmap(int(tamano * escala), int(tamano * escala))
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(p, QRectF(0, 0, imagen.width(), imagen.height()))
    p.end()
    imagen.setDevicePixelRatio(escala)
    _cache[clave] = imagen
    return imagen


def icono(nombre, color=None, tamano=20, grosor=None):
    return QIcon(pixmap(nombre, color, tamano, grosor))


# Icono de cada pose/gesto (para tarjetas, chuleta, práctica...)
ICONOS_GESTOS = {
    "Open_Palm": "hand", "Closed_Fist": "grab", "Pointing_Up": "pointer", "Thumb_Up": "thumbs-up",
    "Thumb_Down": "thumbs-down", "Victory": "scissors", "ILoveYou": "hand-metal", "Pellizco": "hand-helping",
    "OK": "circle-check", "izquierda": "move-left", "derecha": "move-right", "arriba": "move-up",
    "abajo": "move-down",
}


def icono_de_gesto(gesto):
    """Nombre del icono que representa un gesto de la configuración."""
    if gesto.get("personalizado"):
        return "sparkles" if gesto["tipo"] == "pose" else "wand-sparkles"
    if gesto["tipo"] == "movimiento":
        return ICONOS_GESTOS.get(gesto.get("movimiento"), "move-right")
    if gesto["tipo"] == "secuencia":
        return ICONOS_GESTOS.get(gesto.get("hasta"), "layers")
    pose = gesto.get("pose", "")
    if pose.startswith("Dedos_"):
        return "hand"
    return ICONOS_GESTOS.get(pose, "hand")
