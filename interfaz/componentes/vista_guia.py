"""Vista de la cámara con una guía encima: el contorno de una mano abierta donde colocar la
tuya (tutorial, paso de luz y distancia). El contorno se pone verde con ✓ cuando todo está
bien y ámbar cuando falta algo. El contorno se calcula una vez por tamaño (no en cada fotograma).
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPainterPathStroker, QPen

from interfaz.componentes.vista_camara import VistaCamara
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap

DEDOS = [(1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)]


def contorno_mano(cx, cy, alto):
    """Silueta de una mano abierta (de frente) como un camino, centrada en (cx, cy)."""
    from motor.poses_sinteticas import en_pixeles
    pts = [QPointF(x, y) for x, y, _ in en_pixeles("abierta", cx, cy, alto, espejo=True)]
    palma = QPainterPath()
    palma.moveTo(pts[0])
    for i in (1, 2, 5, 9, 13, 17):
        palma.lineTo(pts[i])
    palma.closeSubpath()
    trazo = QPainterPathStroker()
    trazo.setCapStyle(Qt.RoundCap)
    trazo.setJoinStyle(Qt.RoundJoin)
    trazo.setWidth(alto * 0.11)
    forma = trazo.createStroke(palma).united(palma)
    for dedo in DEDOS:
        camino = QPainterPath(pts[dedo[0]])
        for i in dedo[1:]:
            camino.lineTo(pts[i])
        forma = forma.united(trazo.createStroke(camino))
    return forma.simplified()


class VistaGuia(VistaCamara):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.guia = None          # None (sin guía), "espera", "bien" o "mal"
        self._contorno = (None, None)

    def poner_guia(self, estado):
        if estado != self.guia:
            self.guia = estado
            self.update()

    def _forma(self, r):
        clave = (round(r.width()), round(r.height()))
        if self._contorno[0] != clave:
            self._contorno = (clave, contorno_mano(r.center().x(), r.center().y(), r.height() * tokens.GUIA_MANO["alto"]))
        return self._contorno[1]

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.guia or self.ultima_imagen is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self._rect_visible()
        forma = self._forma(QRectF(r).translated(-r.left(), -r.top()))
        p.translate(r.topLeft())
        color = {"bien": TEMA.c["exito"], "mal": TEMA.c["aviso"]}.get(self.guia, tokens.GUIA_MANO["espera"])
        sombra = QColor(*tokens.GUIA_MANO["sombra"])
        p.setPen(QPen(sombra, tokens.GUIA_MANO["grosor"] + 2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(forma)
        pluma = QPen(QColor(color), tokens.GUIA_MANO["grosor"])
        if self.guia != "bien":
            pluma.setDashPattern(tokens.GUIA_MANO["trazo"])
        p.setPen(pluma)
        relleno = QColor(color)
        relleno.setAlpha(36 if self.guia == "bien" else 14)
        p.setBrush(relleno)
        p.drawPath(forma)
        if self.guia in ("bien", "mal"):
            caja = forma.boundingRect()
            lado = tokens.GUIA_MANO["insignia"]
            centro = QPointF(caja.right(), caja.top() + lado / 2)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(centro, lado / 2 + 3, lado / 2 + 3)
            icono = pixmap("check" if self.guia == "bien" else "triangle-alert", tokens.texto_sobre(color), lado - 8,
                           grosor=2.6)
            p.drawPixmap(QPointF(centro.x() - (lado - 8) / 2, centro.y() - (lado - 8) / 2), icono)
