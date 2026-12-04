"""Dibujo del esqueleto de la mano "en cristal" y del anillo de progreso.

El esqueleto lo dibuja la interfaz (no el hilo de la cámara) con los puntos de la señal
`mano`: líneas de cristal blanco con un borde fino oscuro (se leen sobre fondos claros y
oscuros) y articulaciones como bolitas de cristal; las yemas, con el color principal.
"""
import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient

from interfaz.tema.estado import TEMA

# Mismas conexiones que motor/camara_hilo.CONEXIONES (21 puntos de MediaPipe)
CONEXIONES = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]
YEMAS = {4, 8, 12, 16, 20}
# Con dos manos a la vista, la izquierda se pinta de este color (la derecha, con el principal).
# Si el color principal se le parece, se usa el de reserva
COLOR_IZQUIERDA = "#ff9f0a"
COLOR_IZQUIERDA_RESERVA = "#30b0c7"


def color_mano(mano, varias=True):
    """Color de una mano: la derecha (o la única) con el color principal; la izquierda, con
    otro bien distinto cuando se ven las dos."""
    if mano != "izquierda" or not varias:
        return TEMA.acento
    acento, naranja = QColor(TEMA.acento), QColor(COLOR_IZQUIERDA)
    distinto = abs(acento.hslHue() - naranja.hslHue()) % 360
    return COLOR_IZQUIERDA if min(distinto, 360 - distinto) > 40 else COLOR_IZQUIERDA_RESERVA


_bolitas = {}   # imágenes de las articulaciones ya pintadas: (radio, color, escala) -> QPixmap


def _bolita(radio, color, escala):
    """Articulación de cristal (se pinta una vez y se reutiliza: con 21 por fotograma, pintar
    los degradados cada vez costaba varios milisegundos)."""
    clave = (round(radio * 4) / 4, color, escala)
    if clave not in _bolitas:
        lado = math.ceil((radio + 1.5) * 2 * escala)
        imagen = QPixmap(lado, lado)
        imagen.setDevicePixelRatio(escala)
        imagen.fill(Qt.transparent)
        p = QPainter(imagen)
        p.setRenderHint(QPainter.Antialiasing)
        centro = QPointF(lado / escala / 2, lado / escala / 2)
        base = QColor(color)
        brillo = QRadialGradient(centro - QPointF(radio * 0.3, radio * 0.35), radio * 1.4)
        brillo.setColorAt(0, QColor(255, 255, 255, 250))
        brillo.setColorAt(0.55, QColor(base.red(), base.green(), base.blue(), 235))
        brillo.setColorAt(1, QColor(base.red(), base.green(), base.blue(), 200))
        p.setPen(QPen(QColor(0, 0, 0, 80), 1))
        p.setBrush(brillo)
        p.drawEllipse(centro, radio, radio)
        p.end()
        _bolitas[clave] = imagen
    return _bolitas[clave]


def pintar_esqueleto(p, puntos, a_pantalla, escala=1.0, color=None):
    """Dibuja la mano. `puntos`: [(x, y), ...] normalizados 0-1 en la imagen; `a_pantalla(x, y)`
    convierte a coordenadas del widget. `escala`: grosor según el tamaño de la vista.
    `color`: el de las yemas (por defecto, el principal); con dos manos, uno por mano."""
    if not puntos or len(puntos) < 21:
        return
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    xy = [a_pantalla(x, y) for x, y, *_ in puntos]
    segmentos = [QLineF(xy[a], xy[b]) for a, b in CONEXIONES]
    grosor = max(2.0, 5.0 * escala)
    # Borde oscuro fino (contraste sobre fondos claros) y cristal blanco translúcido encima.
    # Extremos planos: las bolitas de las articulaciones los tapan, y los redondeados con
    # suavizado y transparencia son unas 20 veces más lentos de pintar (medido)
    for color, ancho in ((QColor(0, 0, 0, 70), grosor + 2.5), (QColor(255, 255, 255, 175), grosor)):
        pluma = QPen(color, ancho)
        pluma.setCapStyle(Qt.FlatCap)
        p.setPen(pluma)
        p.drawLines(segmentos)
    dpr = p.device().devicePixelRatioF() if p.device() else 1.0
    acento = color or TEMA.acento
    for i, punto in enumerate(xy):
        radio = grosor * (1.15 if i in YEMAS else 0.8)
        imagen = _bolita(radio, acento if i in YEMAS else "#ffffff", dpr)
        lado = imagen.width() / dpr
        p.drawPixmap(QPointF(punto.x() - lado / 2, punto.y() - lado / 2), imagen)
    p.restore()


def pintar_anillo(p, rect, progreso, color, grosor=3.5, fondo=None):
    """Anillo de progreso (0-1) que empieza arriba y gira en el sentido de las agujas del reloj."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(rect).adjusted(grosor / 2, grosor / 2, -grosor / 2, -grosor / 2)
    pluma = QPen(fondo or QColor(255, 255, 255, 60), grosor)
    pluma.setCapStyle(Qt.RoundCap)
    p.setPen(pluma)
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(r)
    progreso = max(0.0, min(1.0, progreso))
    if progreso > 0:
        pluma.setColor(QColor(color))
        p.setPen(pluma)
        p.drawArc(r, 90 * 16, -round(360 * 16 * progreso))
    p.restore()

