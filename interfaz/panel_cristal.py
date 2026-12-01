"""Panel de cristal pintado a mano, al estilo del Liquid Glass de iOS.

Las hojas de estilo de Qt no pueden hacer lo que define al cristal de Apple, así que
el panel se pinta capa a capa:
  1. Relleno esmerilado (degradado de arriba abajo).
  2. Reflejo especular: una banda de luz en la parte de arriba.
  3. Borde de luz que varía: brilla en la esquina de arriba a la izquierda y en la de
     abajo a la derecha, como la luz al doblarse en el canto de un cristal.
  4. Línea interior fina, que le da grosor.
  5. Sombra suave debajo, para que "flote" sobre lo de detrás.
Con los temas que no son de cristal, se dibuja como un QFrame normal (con su estilo).
"""
import weakref

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QFrame

_PANELES = weakref.WeakSet()  # todos los paneles creados, para cambiar de tema al momento
MARGEN_SOMBRA = (8, 4, 8, 14)  # espacio (izq, arriba, der, abajo) reservado para la sombra

ESTILOS = {
    # relleno arriba/abajo, reflejo, borde (4 puntos), línea interior, sombra
    "cristal": {"arriba": (255, 255, 255, 205), "abajo": (255, 255, 255, 140), "reflejo": 150,
                "borde": (255, 235, 210, 255), "interior": (255, 255, 255, 110), "sombra": QColor(25, 35, 70, 60)},
    "cristal_oscuro": {"arriba": (255, 255, 255, 40), "abajo": (255, 255, 255, 14), "reflejo": 46,
                       "borde": (120, 60, 40, 170), "interior": (255, 255, 255, 26), "sombra": QColor(0, 0, 0, 160)},
}


def tema_actual():
    return QApplication.instance().property("tema") or "cristal"


class PanelCristal(QFrame):
    def __init__(self, *args, radio=26, sombra=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.radio = radio
        self.con_sombra = sombra
        _PANELES.add(self)
        self.aplicar_tema()

    def aplicar_tema(self):
        # La sombra se pinta dentro del propio panel, en un margen reservado (ver paintEvent):
        # mucho más barato que QGraphicsDropShadowEffect, que se recalcula en cada repintado
        estilo = ESTILOS.get(tema_actual())
        if estilo and self.con_sombra:
            self.setContentsMargins(*MARGEN_SOMBRA)
        else:
            self.setContentsMargins(0, 0, 0, 0)
        self.update()

    def _pintar_sombra(self, p, rect, forma, color):
        """Sombra suave: varias capas redondeadas cada vez más grandes y más transparentes.
        Solo por fuera del cristal: debajo se vería a través y lo ensuciaría de gris."""
        fuera = QPainterPath()
        fuera.addRect(QRectF(self.rect()))
        p.save()
        p.setClipPath(fuera.subtracted(forma))
        p.setPen(Qt.NoPen)
        pasos = 8
        for i in range(pasos, 0, -1):
            crece = i * 1.5
            alfa = color.alpha() / pasos * (1 - i / (pasos + 1))
            p.setBrush(QColor(color.red(), color.green(), color.blue(), int(alfa)))
            p.drawRoundedRect(rect.adjusted(-crece, -crece * 0.4, crece, crece * 1.3).translated(0, 2),
                              self.radio + crece, self.radio + crece)
        p.restore()

    def paintEvent(self, evento):
        estilo = ESTILOS.get(tema_actual())
        if estilo is None:
            return super().paintEvent(evento)  # tema sólido: lo pinta la hoja de estilos
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        izquierda, arriba, derecha, abajo = MARGEN_SOMBRA if self.con_sombra else (1, 1, 1, 1)
        rect = QRectF(self.rect()).adjusted(izquierda, arriba, -derecha, -abajo)
        forma = QPainterPath()
        forma.addRoundedRect(rect, self.radio, self.radio)
        if self.con_sombra:
            self._pintar_sombra(p, rect, forma, estilo["sombra"])

        # 1. Relleno esmerilado
        relleno = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        relleno.setColorAt(0, QColor(*estilo["arriba"]))
        relleno.setColorAt(1, QColor(*estilo["abajo"]))
        p.fillPath(forma, relleno)

        # 2. Reflejo especular en la parte de arriba
        p.save()
        p.setClipPath(forma)
        alto_reflejo = min(rect.height() * 0.45, 140)
        reflejo = QLinearGradient(rect.topLeft(), rect.topLeft() + QRectF(0, 0, 0, alto_reflejo).bottomLeft())
        reflejo.setColorAt(0, QColor(255, 255, 255, estilo["reflejo"]))
        reflejo.setColorAt(0.35, QColor(255, 255, 255, estilo["reflejo"] // 3))
        reflejo.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(rect.left(), rect.top(), rect.width(), alto_reflejo), reflejo)
        p.restore()

        # 3. Borde de luz: brillante en dos esquinas opuestas, tenue en el resto
        r, g, b, a = estilo["borde"]
        borde = QLinearGradient(rect.topLeft(), rect.bottomRight())
        borde.setColorAt(0.0, QColor(255, 255, 255, a))
        borde.setColorAt(0.28, QColor(255, 255, 255, a // 4))
        borde.setColorAt(0.72, QColor(255, 255, 255, a // 6))
        borde.setColorAt(1.0, QColor(r, g, b, int(a * 0.8)))
        p.setPen(QPen(borde, 1.3))
        p.setBrush(Qt.NoBrush)
        p.drawPath(forma)

        # 4. Línea interior (grosor del cristal)
        interior = QPainterPath()
        interior.addRoundedRect(rect.adjusted(1.6, 1.6, -1.6, -1.6), self.radio - 1.6, self.radio - 1.6)
        p.setPen(QPen(QColor(*estilo["interior"]), 1))
        p.drawPath(interior)
        p.end()


def actualizar_paneles():
    """El tema ha cambiado: repintar todos los paneles (y poner o quitar sus sombras)."""
    for panel in list(_PANELES):
        panel.aplicar_tema()
