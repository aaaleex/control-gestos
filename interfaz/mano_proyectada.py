"""Dibujo de la mano proyectada del modo pantalla (la usan la superposición y la vista previa
de Apariencia). Todo con QPainter y a partir de los 21 puntos YA en píxeles de pantalla:
ningún píxel de la cámara, salvo en el estilo «real», que pinta el recorte que le llega.

Estilos
    cristal    silueta estilizada: dedos como cápsulas redondeadas y palma suave, unidos en
               una sola forma, con estética Liquid Glass: cuerpo translúcido, borde de luz,
               reflejo a lo largo de cada dedo, sombra suave y resplandor del color elegido.
    esqueleto  el esqueleto de siempre (interfaz/componentes/esqueleto.py).
    puntero    solo una bolita de luz en la punta del índice.
    real       el recorte de la mano (motor/segmentacion.py), con un borde de luz suave.

Transparencia reducida (Windows o Apariencia): el cristal se vuelve casi opaco y sin
resplandor. Sin animaciones: sin estela.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient

from interfaz.componentes.esqueleto import factor_profundidad, pintar_esqueleto
from motor.seguimiento import DEDOS

PALMA = (0, 1, 5, 9, 13, 17)
# Grosor de cada dedo respecto al ancho de la palma (el pulgar, más gordo; el meñique, más fino)
GROSOR_DEDO = {"pulgar": 0.30, "indice": 0.27, "corazon": 0.27, "anular": 0.25, "menique": 0.21}
MARGEN_EFECTOS = 30   # píxeles que ocupan sombra y resplandor alrededor de la mano


def ancho_palma(pts):
    return max(8.0, math.dist(pts[5][:2], pts[17][:2]) * 1.15)


def _piezas(q, pts, extra, pincel, desplazar=QPointF(0, 0)):
    """Palma y dedos de la mano, ensanchados `extra` píxeles por cada lado y rellenos con
    `pincel`. Con el modo de composición Source, donde dos piezas se solapan no se suman:
    el resultado es UNA sola forma (sin calcular uniones, que en Qt son lentas)."""
    palma = ancho_palma(pts)
    pluma = QPen(pincel, palma * 0.32 + 2 * extra, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    q.setPen(pluma)
    q.setBrush(pincel)
    q.drawPolygon(QPolygonF([QPointF(*pts[i][:2]) + desplazar for i in PALMA]))
    q.setBrush(Qt.NoBrush)
    for dedo, indices in DEDOS.items():
        profundidad = sum(pts[i][2] for i in indices) / len(indices)
        pluma.setWidthF(palma * GROSOR_DEDO[dedo] * factor_profundidad(profundidad) + 2 * extra)
        q.setPen(pluma)
        q.drawPolyline(QPolygonF([QPointF(*pts[i][:2]) + desplazar for i in indices]))


def _con_alfa(color, alfa):
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(alfa))))
    return c


def caja_mano(pts, margen=MARGEN_EFECTOS):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    palma = ancho_palma(pts)
    m = margen + palma * 0.3
    return QRectF(min(xs) - m, min(ys) - m, max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m + 16)


def capa_cristal(pts, color, brillo=0.6, reducida=False, dpr=1.0):
    """Mano de cristal en una imagen aparte. `pts`: 21 (x, y, z) en píxeles; `color`: el
    tinte. Devuelve (QImage, QRectF donde va).

    Se pinta de fuera hacia dentro y cada pasada sustituye a la anterior (modo Source):
    sombra, resplandor, borde de luz y cuerpo translúcido. Encima, la luz de la palma y el
    reflejo de cada dedo. (La superposición la reutiliza entre dos fotogramas de la cámara,
    solo desplazándola: pintarla cuesta unos ms y no hace falta 60 veces por segundo.)"""
    caja = caja_mano(pts)
    capa = QImage(max(1, math.ceil(caja.width() * dpr)), max(1, math.ceil(caja.height() * dpr)),
                  QImage.Format_ARGB32_Premultiplied)
    capa.setDevicePixelRatio(dpr)
    capa.fill(Qt.transparent)
    local = [(x - caja.left(), y - caja.top(), z) for x, y, z in pts]
    palma = ancho_palma(pts)
    arriba, abajo = QPointF(0, min(y for _, y, _ in local)), QPointF(0, max(y for _, y, _ in local))

    q = QPainter(capa)
    q.setRenderHint(QPainter.Antialiasing)
    q.setCompositionMode(QPainter.CompositionMode_Source)
    # Sombra suave (desplazada hacia abajo) y resplandor del color elegido
    _piezas(q, local, 12, QColor(0, 0, 0, 16), QPointF(0, 10))
    _piezas(q, local, 4, QColor(0, 0, 0, 30), QPointF(0, 5))
    if brillo > 0 and not reducida:
        _piezas(q, local, 16, _con_alfa(color, 34 * brillo * 1.4))
        _piezas(q, local, 7, _con_alfa(color, 70 * brillo * 1.4))
    # Contorno oscuro fino por fuera del borde de luz: la mano se lee también sobre blanco
    _piezas(q, local, 3.2, QColor(10, 20, 40, 100))
    # Borde de luz: la forma un poco más ancha, en blanco; el cuerpo lo tapa por dentro
    borde = QLinearGradient(arriba, abajo)
    borde.setColorAt(0, QColor(255, 255, 255, 240))
    borde.setColorAt(1, QColor(255, 255, 255, 110))
    _piezas(q, local, 1.6, QBrush(borde))
    # Cuerpo translúcido: más claro arriba, teñido abajo
    cuerpo = QLinearGradient(arriba, abajo)
    if reducida:
        cuerpo.setColorAt(0, QColor(250, 250, 252, 245))
        cuerpo.setColorAt(1, _con_alfa(QColor(color).lighter(150), 240))
    else:
        cuerpo.setColorAt(0, QColor(255, 255, 255, 125))
        cuerpo.setColorAt(0.55, _con_alfa(QColor(color).lighter(160), 80))
        cuerpo.setColorAt(1, _con_alfa(color, 110))
    _piezas(q, local, 0, QBrush(cuerpo))
    # Luz difusa en la palma (como la que entra por un cristal grueso) y reflejo en cada dedo
    q.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    centro = QPointF(*local[9][:2])
    luz = QRadialGradient(centro, palma * 0.9)
    luz.setColorAt(0, QColor(255, 255, 255, 30 if reducida else 75))
    luz.setColorAt(1, QColor(255, 255, 255, 0))
    q.setPen(Qt.NoPen)
    q.setBrush(luz)
    q.drawEllipse(centro, palma * 0.9, palma * 0.9)
    for dedo, indices in DEDOS.items():
        ancho = palma * GROSOR_DEDO[dedo]
        desplazar = QPointF(-ancho * 0.16, -ancho * 0.16)
        q.setPen(QPen(QColor(255, 255, 255, 60 if reducida else 125), max(1.2, ancho * 0.16),
                      Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        q.drawPolyline(QPolygonF([QPointF(*local[i][:2]) + desplazar for i in indices[1:]]))
    q.end()
    return capa, caja


def pintar_cristal(p, pts, color, brillo=0.6, reducida=False):
    dpr = p.device().devicePixelRatioF() if p.device() else 1.0
    capa, caja = capa_cristal(pts, color, brillo, reducida, dpr)
    p.drawImage(caja.topLeft(), capa)


def pintar_puntero(p, pts, color, brillo=0.6, tamano=1.0):
    """Solo una bolita de luz en la punta del índice."""
    centro = QPointF(*pts[8][:2])
    radio = 9 * tamano
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    if brillo > 0:
        halo = QRadialGradient(centro, radio * 3.2)
        halo.setColorAt(0, _con_alfa(color, 120 * brillo))
        halo.setColorAt(1, _con_alfa(color, 0))
        p.setBrush(halo)
        p.drawEllipse(centro, radio * 3.2, radio * 3.2)
    bola = QRadialGradient(centro - QPointF(radio * 0.35, radio * 0.4), radio * 1.3)
    bola.setColorAt(0, QColor(255, 255, 255, 250))
    bola.setColorAt(0.5, _con_alfa(QColor(color).lighter(130), 235))
    bola.setColorAt(1, _con_alfa(color, 225))
    p.setBrush(bola)
    p.setPen(QPen(QColor(255, 255, 255, 220), 1.4))
    p.drawEllipse(centro, radio, radio)
    p.restore()


def pintar_esqueleto_proyectado(p, pts, color, tamano=1.0):
    from interfaz import esqueleto_estilos
    esqueleto_estilos.pintar(p, pts, esqueleto_estilos.opciones_actuales(color), escala_minima=1.2 * tamano)


def pintar_estela(p, recorrido, color, brillo=0.6, grosor=10.0):
    """Estela de la punta del índice: se afina y se desvanece hacia lo más viejo.
    recorrido: [(x, y, vida 0-1)] del más viejo al más nuevo."""
    if len(recorrido) < 2:
        return
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    for (xa, ya, va), (xb, yb, vb) in zip(recorrido, recorrido[1:]):
        vida = (va + vb) / 2
        pluma = QPen(_con_alfa(color, 170 * vida * (0.5 + 0.5 * brillo)), max(1.0, grosor * vida),
                     Qt.SolidLine, Qt.RoundCap)
        p.setPen(pluma)
        p.drawLine(QPointF(xa, ya), QPointF(xb, yb))
    p.restore()


def pintar_recorte(p, imagen, destino):
    """La mano real recortada (QImage con transparencia) en el rectángulo `destino`."""
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(QRectF(destino), imagen)
    p.restore()


def material(opciones, color, reducida=False, fondo_claro=False):
    """Material de interfaz/mano_estilos.py a partir de las opciones del modo pantalla."""
    return {"tinte": QColor(color).name(), "brillo": 0.0 if reducida else opciones.get("brillo", 0.6),
            "reducida": reducida, "fondo": "claro" if fondo_claro else "oscuro"}


def pintar_mano(p, pts, estilo, opciones, color, reducida=False, cache=None, clave="mano", ahora=0.0,
                fondo_claro=False):
    """Una mano en el estilo elegido (sin la estela ni el recorte, que van aparte).
    `pts` con z en píxeles (Proyector.proyectar). Estilos de la mano: cristal, contorno y
    silueta (interfaz/mano_estilos.py); esqueleto (interfaz/esqueleto_estilos.py); puntero."""
    from interfaz import esqueleto_estilos, mano_estilos
    brillo = 0.0 if reducida else opciones.get("brillo", 0.6)
    if estilo == "puntero":
        pintar_puntero(p, pts, color, brillo, 1.0)
    elif estilo == "esqueleto":
        esqueleto_estilos.pintar(p, pts, esqueleto_estilos.opciones_actuales(color))
    else:
        estilo = estilo if estilo in dict(mano_estilos.ESTILOS) else mano_estilos.POR_DEFECTO
        datos = material(opciones, color, reducida, fondo_claro)
        if cache is not None:
            cache.pintar(p, clave, pts, estilo, datos, ahora)
        else:
            mano_estilos.pintar(p, pts, estilo, datos)
