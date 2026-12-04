"""Gráfico en directo de la fuerza del pellizco (página Modo pantalla → Probar el pellizco).

Los últimos segundos de la fuerza (0-1), las dos líneas de los umbrales (entrar y salir)
y una marca en cada evento: inicio (color principal) y fin (gris). Debajo de la línea, la
zona en la que el pellizco está confirmado se rellena.
"""
from collections import deque

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.idioma import tr
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA

SEGUNDOS = 6.0


class GraficoPellizco(QWidget):
    def __init__(self, padre=None):
        super().__init__(padre)
        self.muestras = deque()     # (t, fuerza, pellizcando)
        self.eventos = deque()      # (t, tipo)
        self.entrar, self.salir = 0.72, 0.45
        self.setFixedHeight(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Fuerza del pellizco en directo"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(420, 150)

    def poner_umbrales(self, entrar, salir):
        self.entrar, self.salir = entrar, salir
        self.update()

    def anadir(self, t, fuerza, pellizcando, eventos=()):
        self.muestras.append((t, fuerza, pellizcando))
        for e in eventos:
            if e[0] in ("pellizco_inicio", "pellizco_fin"):
                self.eventos.append((t, e[0]))
        while self.muestras and t - self.muestras[0][0] > SEGUNDOS:
            self.muestras.popleft()
        while self.eventos and t - self.eventos[0][0] > SEGUNDOS:
            self.eventos.popleft()
        self.setAccessibleDescription(tr("Fuerza {valor} %", valor=round(fuerza * 100)))
        self.update()

    def vaciar(self):
        self.muestras.clear()
        self.eventos.clear()
        self.update()

    def paintEvent(self, _evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        p.setFont(fuente)
        izquierda = 44
        area = QRectF(izquierda, 8, self.width() - izquierda - 4, self.height() - 16)
        secundario = QColor(TEMA.c["secundario"])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEMA.c["solido2"]))
        p.drawRoundedRect(area, 8, 8)

        def y_de(valor):
            return area.bottom() - valor * area.height()

        # Umbrales
        for valor, texto, estilo in ((self.entrar, tr("clic"), Qt.SolidLine), (self.salir, tr("soltar"), Qt.DashLine)):
            p.setPen(QPen(secundario, 1, estilo))
            p.drawLine(QPointF(area.left(), y_de(valor)), QPointF(area.right(), y_de(valor)))
            p.drawText(QRectF(0, y_de(valor) - 9, izquierda - 6, 18), Qt.AlignRight | Qt.AlignVCenter, texto)
        if not self.muestras:
            p.setPen(secundario)
            p.drawText(area, Qt.AlignCenter, tr("Enseña la mano a la cámara y junta el pulgar y el índice"))
            p.end()
            return
        ahora = self.muestras[-1][0]

        def x_de(t):
            return area.right() - (ahora - t) / SEGUNDOS * area.width()
        acento = QColor(TEMA.acento)
        # Relleno donde el pellizco está confirmado
        relleno = QColor(acento)
        relleno.setAlphaF(0.18)
        tramo = None
        for t, f, pellizcando in self.muestras:
            if pellizcando and tramo is None:
                tramo = t
            elif not pellizcando and tramo is not None:
                p.fillRect(QRectF(x_de(tramo), area.top(), x_de(t) - x_de(tramo), area.height()), relleno)
                tramo = None
        if tramo is not None:
            p.fillRect(QRectF(x_de(tramo), area.top(), area.right() - x_de(tramo), area.height()), relleno)
        # Línea de la fuerza
        camino = QPainterPath()
        for i, (t, f, _) in enumerate(self.muestras):
            punto = QPointF(x_de(t), y_de(f))
            camino.moveTo(punto) if i == 0 else camino.lineTo(punto)
        p.setPen(QPen(acento, 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(camino)
        # Eventos
        for t, tipo in self.eventos:
            color = acento if tipo == "pellizco_inicio" else secundario
            p.setPen(QPen(color, 1.5))
            x = x_de(t)
            p.drawLine(QPointF(x, area.top() + 2), QPointF(x, area.bottom() - 2))
            p.setBrush(color)
            p.drawEllipse(QPointF(x, area.top() + 6), 3.5, 3.5)
        p.end()
