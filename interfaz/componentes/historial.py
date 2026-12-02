"""Historial reciente de Inicio: una lista pintada a mano (icono, gesto, resultado y hora).

La entrada nueva entra desde arriba fundiéndose y empuja las demás hacia abajo.
Sin entradas, un mensaje explica qué aparecerá aquí.
"""
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.idioma import tr

ALTO_FILA = 50
MAXIMO = 200


class ListaHistorial(QWidget):
    def __init__(self):
        super().__init__()
        self.entradas = []       # [(hora, gesto, resultado, icono, correcto)], la más nueva primero
        self.entrada_nueva = 1.0  # 0 -> 1 mientras entra la nueva
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.setMinimumHeight(ALTO_FILA * 2)
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(300, ALTO_FILA * 6)

    def anadir(self, gesto, resultado, icono="zap", correcto=True):
        self.entradas.insert(0, (time.strftime("%H:%M"), gesto, resultado, icono, correcto))
        del self.entradas[MAXIMO:]
        animar_valor(self, 0, 1, "normal", self._entrar, "salida", clave="entrada")

    def vaciar(self):
        self.entradas.clear()
        self.update()

    def _entrar(self, valor):
        self.entrada_nueva = valor
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        if not self.entradas:
            p.drawPixmap(QPointF(self.width() / 2 - 18, self.height() / 2 - 44), pixmap("history", c["tenue"], 36, 1.6))
            p.setPen(QColor(c["secundario"]))
            p.drawText(QRectF(16, self.height() / 2, self.width() - 32, 60), Qt.AlignHCenter | Qt.TextWordWrap,
                       tr("Aquí verás las acciones que hagas con gestos."))
            return
        fuente = QFont(self.font())
        negrita = QFont(fuente)
        negrita.setWeight(QFont.DemiBold)
        pequena = QFont(fuente)
        pequena.setPointSizeF(tokens.TAMANO["pequeno"])
        desplazamiento = -ALTO_FILA * (1 - self.entrada_nueva)
        radio = tokens.RADIO["tarjeta"] - tokens.MARGEN_PANEL
        for i, (hora, gesto, resultado, icono, correcto) in enumerate(self.entradas):
            y = i * ALTO_FILA + desplazamiento
            if y > self.height():
                break
            fila = QRectF(0, y, self.width(), ALTO_FILA)
            p.setOpacity(self.entrada_nueva if i == 0 else 1.0)
            if i == 0 and self.entrada_nueva < 1:  # resalte breve de la nueva
                tinte = QColor(TEMA.acento)
                tinte.setAlphaF(0.14 * (1 - self.entrada_nueva))
                p.setPen(Qt.NoPen)
                p.setBrush(tinte)
                p.drawRoundedRect(fila.adjusted(0, 2, 0, -2), radio, radio)
            color_icono = TEMA.acento if correcto else c["tenue"]
            fondo = QColor(color_icono)
            fondo.setAlpha(34)
            p.setPen(Qt.NoPen)
            p.setBrush(fondo)
            p.drawEllipse(QRectF(4, y + 9, 32, 32))
            p.drawPixmap(QPointF(11, y + 16), pixmap(icono, color_icono, 18))
            p.setFont(negrita)
            p.setPen(QColor(c["texto"]))
            texto = fila.adjusted(46, 6, -54, -ALTO_FILA / 2)
            p.drawText(texto, Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(gesto, Qt.ElideRight, int(texto.width())))
            p.setFont(fuente)
            p.setPen(QColor(c["secundario"]))
            texto = fila.adjusted(46, ALTO_FILA / 2 - 2, -12, -4)
            p.drawText(texto, Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(resultado, Qt.ElideRight, int(texto.width())))
            p.setFont(pequena)
            p.setPen(QColor(c["tenue"]))
            p.drawText(fila.adjusted(0, 6, -6, -ALTO_FILA / 2), Qt.AlignRight | Qt.AlignVCenter, hora)
            p.setOpacity(1.0)
            if i < len(self.entradas) - 1:
                p.setPen(QPen(QColor(128, 128, 140, 40), 1))
                p.drawLine(QPointF(46, y + ALTO_FILA - 0.5), QPointF(self.width(), y + ALTO_FILA - 0.5))
