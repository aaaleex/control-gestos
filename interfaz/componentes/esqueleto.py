"""Dibujo del esqueleto de la mano y del anillo de progreso.

El esqueleto lo dibuja la interfaz con QPainter en su propia capa (nunca se pinta sobre la
imagen de la cámara), con los puntos ya suavizados de la señal `esqueletos`
(motor/seguimiento.py):
- cada dedo es una línea continua con extremos y uniones redondeados, en su color (tonos
  vecinos al de la mano, para que con dos manos cada una siga siendo de su color);
- más gruesa cuanto más cerca de la cámara está el dedo (profundidad z) y cuanto más
  grande se ve la mano;
- más transparente cuanto menos segura está MediaPipe, y desvaneciéndose si la mano se pierde;
- articulaciones como bolitas de cristal (pintadas una vez y reutilizadas).
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF, QRadialGradient

from interfaz.tema.estado import TEMA
from motor.seguimiento import DEDOS

YEMAS = {4, 8, 12, 16, 20}
PALMA = (0, 5, 9, 13, 17, 0)
# Giro de tono de cada dedo respecto al color de la mano (grados)
TONO_DEDO = {"pulgar": -24, "indice": -12, "corazon": 0, "anular": 12, "menique": 24}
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


_colores = {}   # (color, dedo) -> QColor


def color_dedo(color, dedo):
    """Tono del dedo: el de la mano girado un poco (pulgar e índice hacia un lado, anular y
    meñique hacia el otro). Grises: se aclaran/oscurecen en lugar de girar."""
    color = QColor(color).name()   # admite texto o QColor
    clave = (color, dedo)
    if clave not in _colores:
        base = QColor(color)
        h, s, l, _ = base.getHslF()
        giro = TONO_DEDO[dedo]
        if h < 0 or s < 0.15:
            nuevo = QColor.fromHslF(0, 0, max(0.0, min(1.0, l + giro / 200)))
        else:
            nuevo = QColor.fromHslF((h + giro / 360) % 1.0, s, l)
        _colores[clave] = nuevo
    return _colores[clave]


_bolitas = {}   # imágenes de las articulaciones ya pintadas: (radio, color, escala) -> QPixmap


def _bolita(radio, color, escala):
    """Articulación de cristal (se pinta una vez y se reutiliza: con 21 por fotograma, pintar
    los degradados cada vez costaba varios milisegundos)."""
    clave = (round(radio * 2) / 2, color, escala)
    if clave not in _bolitas:
        radio = clave[0]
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
        brillo.setColorAt(0.55, QColor(base.red(), base.green(), base.blue(), 240))
        brillo.setColorAt(1, QColor(base.red(), base.green(), base.blue(), 215))
        p.setPen(QPen(QColor(0, 0, 0, 90), 1))
        p.setBrush(brillo)
        p.drawEllipse(centro, radio, radio)
        p.end()
        _bolitas[clave] = imagen
    return _bolitas[clave]


def opacidad_final(opacidad=1.0, confianza=1.0):
    """Opacidad con la que se dibuja: la del fundido por la de la confianza (una mano dudosa,
    con confianza 0,5 o menos, se ve al 40 %)."""
    segura = max(0.0, min(1.0, (confianza - 0.5) / 0.4))
    return max(0.0, min(1.0, opacidad)) * (0.4 + 0.6 * segura)


def factor_profundidad(z):
    """Grosor según la profundidad (z de MediaPipe: negativa = más cerca de la cámara)."""
    return max(0.7, min(1.5, 1.0 - 3.0 * z))


def pintar_esqueleto(p, puntos, a_pantalla, escala=1.0, color=None, opacidad=1.0, confianza=1.0):
    """Dibuja una mano con el estilo elegido en Apariencia (interfaz/esqueleto_estilos.py).
    `puntos` normalizados 0-1 en la imagen; `a_pantalla(x, y)` -> QPointF del widget."""
    if not puntos or len(puntos) < 21:
        return
    from interfaz import esqueleto_estilos
    alfa = opacidad_final(opacidad, confianza)
    if alfa <= 0.01:
        return
    origen = a_pantalla(0.0, 0.0)
    ancho = a_pantalla(1.0, 0.0).x() - origen.x()   # z de MediaPipe va en la escala de x
    pts = []
    for pt in puntos:
        q = a_pantalla(pt[0], pt[1])
        pts.append((q.x(), q.y(), (pt[2] if len(pt) > 2 else 0.0) * ancho))
    esqueleto_estilos.pintar(p, pts, esqueleto_estilos.opciones_actuales(color or TEMA.acento), alfa,
                             escala_minima=max(0.6, escala))


def pintar_esqueleto_clasico(p, puntos, a_pantalla, escala=1.0, color=None, opacidad=1.0, confianza=1.0):
    """El dibujo anterior (antes de los estilos), solo como referencia para comparar.
    Dibuja una mano. `puntos`: [(x, y[, z]), ...] normalizados 0-1 en la imagen;
    `a_pantalla(x, y)` convierte a coordenadas del widget. `escala`: grosor mínimo según el
    tamaño de la vista. `color`: el de la mano (por defecto, el principal); cada dedo va en
    un tono vecino. `opacidad` (fundido) y `confianza` (0-1) la hacen más transparente."""
    if not puntos or len(puntos) < 21:
        return
    alfa = opacidad_final(opacidad, confianza)
    if alfa <= 0.01:
        return
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setOpacity(p.opacity() * alfa)
    xy = [a_pantalla(pt[0], pt[1]) for pt in puntos]
    z = [pt[2] if len(pt) > 2 else 0.0 for pt in puntos]
    # Grosor base: proporcional a lo grande que se ve la mano (muñeca -> nudillo del corazón)
    tamano = math.hypot(xy[9].x() - xy[0].x(), xy[9].y() - xy[0].y())
    grosor = max(2.0 * max(escala, 0.6), min(14.0, tamano * 0.075))
    acento = color or TEMA.acento

    # Palma: contorno suave del color de la mano
    palma = QPolygonF([xy[i] for i in PALMA])
    for pluma in (QPen(QColor(0, 0, 0, 70), grosor + 2.5), QPen(QColor(255, 255, 255, 200), grosor)):
        pluma.setCapStyle(Qt.RoundCap)
        pluma.setJoinStyle(Qt.RoundJoin)
        p.setPen(pluma)
        p.drawPolyline(palma)
    # Dedos: una línea continua por dedo (desde la muñeca el pulgar, desde el nudillo el resto)
    for dedo, indices in DEDOS.items():
        cadena = ((0,) + indices) if dedo == "pulgar" else indices
        ancho = grosor * factor_profundidad(sum(z[i] for i in indices) / len(indices))
        linea = QPolygonF([xy[i] for i in cadena])
        for pluma in (QPen(QColor(0, 0, 0, 70), ancho + 2.5), QPen(color_dedo(acento, dedo), ancho)):
            pluma.setCapStyle(Qt.RoundCap)
            pluma.setJoinStyle(Qt.RoundJoin)
            p.setPen(pluma)
            p.drawPolyline(linea)
    # Articulaciones: bolitas de cristal (las yemas, más grandes)
    dpr = p.device().devicePixelRatioF() if p.device() else 1.0
    dedo_de = {i: d for d, indices in DEDOS.items() for i in indices}
    for i, punto in enumerate(xy):
        radio = grosor * factor_profundidad(z[i]) * (0.95 if i in YEMAS else 0.62)
        tono = color_dedo(acento, dedo_de[i]).name() if i in YEMAS else "#ffffff"
        imagen = _bolita(radio, tono, dpr)
        lado = imagen.width() / dpr
        p.drawPixmap(QPointF(punto.x() - lado / 2, punto.y() - lado / 2), imagen)
    p.restore()


def pintar_esqueletos(p, esqueletos, a_pantalla, escala=1.0):
    """Todas las manos de la señal `esqueletos` (ya interpoladas), cada una con su color."""
    varias = len(esqueletos) > 1
    for e in esqueletos:
        pintar_esqueleto(p, e["puntos"], a_pantalla, escala, color_mano(e["mano"], varias),
                         e.get("opacidad", 1.0), e.get("confianza", 1.0))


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

