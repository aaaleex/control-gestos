"""Un atajo de teclado dibujado como teclas (Ctrl + Alt + G), con su nombre accesible."""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA


class Teclas(QWidget):
    def __init__(self, atajo=""):
        super().__init__()
        self.partes = []
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        TEMA.registrar(self)
        self.poner(atajo)

    def poner(self, atajo):
        """'Ctrl+Alt+G' (como lo da sistema.atajos.legible)."""
        self.partes = [p for p in atajo.split("+") if p]
        self.setAccessibleName(" + ".join(self.partes))
        self.updateGeometry()
        self.update()

    def _fuente(self):
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        fuente.setWeight(QFont.DemiBold)
        return fuente

    def _anchos(self):
        medidas = QFontMetricsF(self._fuente())
        minimo = tokens.TECLA["alto"]
        return [max(minimo, medidas.horizontalAdvance(p) + 2 * tokens.TECLA["relleno"]) for p in self.partes]

    def _signo(self):
        return QFontMetricsF(self._fuente()).horizontalAdvance(" + ")

    def sizeHint(self):
        anchos = self._anchos()
        return QSize(round(sum(anchos) + self._signo() * max(0, len(anchos) - 1)) + 2,
                     tokens.TECLA["alto"] + tokens.TECLA["relieve"] + 2)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self._fuente())
        c = TEMA.c
        alto, radio, relieve = tokens.TECLA["alto"], tokens.TECLA["radio"], tokens.TECLA["relieve"]
        x = 1.0
        for i, (parte, ancho) in enumerate(zip(self.partes, self._anchos())):
            if i:
                p.setPen(QColor(c["secundario"]))
                p.drawText(QRectF(x, 1, self._signo(), alto), Qt.AlignCenter, "+")
                x += self._signo()
            caja = QRectF(x, 1, ancho, alto)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["borde_solido"]))
            p.drawRoundedRect(caja.translated(0, relieve), radio, radio)
            p.setBrush(QColor(c["solido"]))
            p.setPen(QPen(QColor(c["borde_solido"]), 1))
            p.drawRoundedRect(caja, radio, radio)
            p.setPen(QColor(c["texto"]))
            p.drawText(caja, Qt.AlignCenter, parte)
            x += ancho
