"""Logo de control-gestos: mano abierta blanca (cuatro dedos gruesos y el pulgar, sin trazos
interiores) sobre un cuadrado redondeado con degradado. Se dibuja sobre una rejilla de 16
unidades con los dedos en unidades enteras: a 16 px cada dedo cae justo en sus píxeles y se
ve nítido. A partir de 32 px la mano se reduce y aparecen las esquinas de enfoque de cámara.

Variantes (tokens.LOGO): "inactivo" (color de la marca), "detectando" (verde) y "pausado"
(gris). La ventana usa la de la marca; la bandeja, la del estado del motor.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap

from interfaz.tema import tokens

REJILLA = 16
TAMANOS_ICONO = (16, 20, 24, 32, 40, 48, 64, 128, 256)
# Dedos: (x, arriba, ancho) en unidades de la rejilla; todos bajan hasta la palma
DEDOS = ((4, 4, 2), (7, 3, 2), (10, 4, 2), (13, 6, 2))
PALMA = QRectF(4, 9, 11, 5)
PULGAR = (QPointF(4.6, 12.2), QPointF(2.2, 8.2))   # de la base a la punta
GROSOR_PULGAR = 2.0


def silueta_mano():
    """La mano en coordenadas de la rejilla (un solo trazado, sin huecos interiores)."""
    mano = QPainterPath()
    mano.setFillRule(Qt.WindingFill)
    for x, arriba, ancho in DEDOS:
        dedo = QPainterPath()
        dedo.addRoundedRect(QRectF(x, arriba, ancho, PALMA.top() + 1 - arriba), ancho / 2, ancho / 2)
        mano = mano.united(dedo)
    palma = QPainterPath()
    palma.addRoundedRect(PALMA, 2, 2)
    mano = mano.united(palma)
    linea = QPainterPath(PULGAR[0])
    linea.lineTo(PULGAR[1])
    trazo = QPainterPathStroker()
    trazo.setWidth(GROSOR_PULGAR)
    trazo.setCapStyle(Qt.RoundCap)
    return mano.united(trazo.createStroke(linea)).simplified()


def _esquinas(p, lado):
    """Esquinas de enfoque de cámara (solo en los tamaños grandes)."""
    margen, largo = lado * 0.2, lado * 0.13
    p.setPen(QPen(QColor(255, 255, 255, 210), max(1.5, lado * 0.035), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        x = margen if sx == 0 else lado - margen
        y = margen if sy == 0 else lado - margen
        dx = largo if sx == 0 else -largo
        dy = largo if sy == 0 else -largo
        camino = QPainterPath(QPointF(x, y + dy))
        camino.lineTo(x, y)
        camino.lineTo(x + dx, y)
        p.drawPath(camino)


def pintar_logo(p, lado, variante="inactivo"):
    """Dibuja el logo en (0, 0, lado, lado)."""
    inicio, fin = tokens.LOGO[variante]
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    degradado = QLinearGradient(0, 0, lado, lado)
    degradado.setColorAt(0, QColor(inicio))
    degradado.setColorAt(1, QColor(fin))
    p.setPen(Qt.NoPen)
    p.setBrush(degradado)
    radio = lado * tokens.LOGO["radio"]
    p.drawRoundedRect(QRectF(0, 0, lado, lado), radio, radio)
    grande = lado >= tokens.LOGO["esquinas_desde"]
    if grande:
        _esquinas(p, lado)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffffff"))
    escala = lado / REJILLA
    if grande:
        # Más pequeña y centrada, para dejar sitio a las esquinas
        reduccion = 0.62
        p.translate(lado / 2, lado / 2)
        p.scale(escala * reduccion, escala * reduccion)
        p.translate(-REJILLA / 2 - 0.4, -REJILLA / 2 - 0.5)
    else:
        p.scale(escala, escala)
    p.drawPath(silueta_mano())
    p.restore()


def imagen_logo(lado, variante="inactivo"):
    imagen = QImage(lado, lado, QImage.Format_ARGB32_Premultiplied)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    pintar_logo(p, lado, variante)
    p.end()
    return imagen


def icono_logo(variante="inactivo"):
    """QIcon con todos los tamaños (nítido con cualquier escalado de pantalla)."""
    icono = QIcon()
    for lado in TAMANOS_ICONO:
        icono.addPixmap(QPixmap.fromImage(imagen_logo(lado, variante)))
    return icono
