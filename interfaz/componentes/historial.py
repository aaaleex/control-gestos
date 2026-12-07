"""Historial reciente de Inicio: una lista pintada a mano (icono, gesto, resultado y hora).

La entrada nueva entra desde arriba fundiéndose y empuja las demás hacia abajo. La misma
acción repetida seguida no añade filas: sube el contador (×2, ×3…) de la de arriba y su hora
pasa a ser la de la última vez (servicios/historial.py).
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
from servicios import historial

ALTO_FILA = 50


class ListaHistorial(QWidget):
    def __init__(self):
        super().__init__()
        self.entradas = []       # filas de servicios/historial.py, la más nueva primero
        self.entrada_nueva = 1.0  # 0 -> 1 mientras entra la nueva
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.setMinimumHeight(ALTO_FILA * 2)
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(300, ALTO_FILA * 6)

    def anadir(self, gesto, resultado, icono="zap", correcto=True):
        nueva = historial.anadir(self.entradas, time.strftime("%H:%M"), gesto, resultado, icono, correcto)
        if nueva:
            animar_valor(self, 0, 1, "normal", self._entrar, "salida", clave="entrada")
        else:
            self.update()
        self._describir()

    def _describir(self):
        """Lo mismo que se ve, para los lectores de pantalla."""
        self.setAccessibleDescription("; ".join(
            f"{e['gesto']} {historial.contador(e['veces'])}: {e['resultado']}, {e['hora']}"
            for e in self.entradas[:6]))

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
        radio = tokens.radio_interior("tarjeta")
        for i, entrada in enumerate(self.entradas):
            gesto, resultado, icono, correcto = entrada["gesto"], entrada["resultado"], entrada["icono"], entrada["correcto"]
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
            veces = historial.contador(entrada["veces"])
            ancho_insignia = 0
            if veces:
                p.setFont(pequena)
                ancho_insignia = p.fontMetrics().horizontalAdvance(veces) + 12
                p.setFont(negrita)
            nombre = p.fontMetrics().elidedText(gesto, Qt.ElideRight, int(texto.width() - ancho_insignia))
            p.drawText(texto, Qt.AlignLeft | Qt.AlignVCenter, nombre)
            if veces:
                self._pintar_insignia(p, texto.left() + p.fontMetrics().horizontalAdvance(nombre) + 6,
                                      texto.center().y(), veces, pequena)
            p.setFont(fuente)
            p.setPen(QColor(c["secundario"]))
            texto = fila.adjusted(46, ALTO_FILA / 2 - 2, -12, -4)
            p.drawText(texto, Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(resultado, Qt.ElideRight, int(texto.width())))
            p.setFont(pequena)
            p.setPen(QColor(c["tenue"]))
            p.drawText(fila.adjusted(0, 6, -6, -ALTO_FILA / 2), Qt.AlignRight | Qt.AlignVCenter, entrada["hora"])
            p.setOpacity(1.0)
            if i < len(self.entradas) - 1:
                p.setPen(QPen(QColor(128, 128, 140, 40), 1))
                p.drawLine(QPointF(46, y + ALTO_FILA - 0.5), QPointF(self.width(), y + ALTO_FILA - 0.5))

    def _pintar_insignia(self, p, x, centro_y, texto, fuente):
        """Contador de repeticiones (×2, ×3…) junto al nombre."""
        p.save()
        p.setFont(fuente)
        ancho = p.fontMetrics().horizontalAdvance(texto) + 10
        alto = p.fontMetrics().height() + 2
        caja = QRectF(x, centro_y - alto / 2, ancho, alto)
        fondo = QColor(TEMA.acento)
        fondo.setAlphaF(tokens.TINTE_INSIGNIA)
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(caja, alto / 2, alto / 2)
        p.setPen(QColor(TEMA.acento_texto))
        p.drawText(caja, Qt.AlignCenter, texto)
        p.restore()
