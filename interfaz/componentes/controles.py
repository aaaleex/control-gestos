"""Controles a juego con el cristal: botón con resorte, interruptor animado, selector
segmentado con cápsula deslizante y deslizador con valor."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
                               QStyle, QStyleOptionButton, QStylePainter, QWidget)

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.panel import pintar_cristal
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono


class Boton(QPushButton):
    """Botón con "resorte": se encoge un poco al pulsarlo y rebota al soltarlo."""

    def __init__(self, texto="", icono_nombre=None, nombre_objeto=None, padre=None):
        super().__init__(texto, padre)
        if nombre_objeto:
            self.setObjectName(nombre_objeto)
        self.icono_nombre = icono_nombre
        self.presion = 0.0
        self.setCursor(Qt.PointingHandCursor)
        TEMA.registrar(self)
        self.aplicar_tema()

    def aplicar_tema(self):
        if self.icono_nombre:
            color = tokens.texto_sobre(TEMA.acento) if self.objectName() == "boton_principal" else (
                TEMA.acento if self.objectName() == "boton_plano" else TEMA.c["texto"])
            self.setIcon(icono(self.icono_nombre, color, 18))
            self.setIconSize(QSize(18, 18))

    def _presion(self, valor):
        self.presion = valor
        self.update()

    def mousePressEvent(self, e):
        animar_valor(self, self.presion, 1.0, "instante", self._presion)
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        animar_valor(self, self.presion, 0.0, "lenta", self._presion, "resorte")
        super().mouseReleaseEvent(e)

    def paintEvent(self, e):
        p = QStylePainter(self)
        if self.presion:
            escala = 1 - 0.045 * self.presion
            centro = QPointF(self.width() / 2, self.height() / 2)
            p.translate(centro)
            p.scale(escala, escala)
            p.translate(-centro)
        opcion = QStyleOptionButton()
        self.initStyleOption(opcion)
        p.drawControl(QStyle.CE_PushButton, opcion)


class Interruptor(QAbstractButton):
    """Interruptor tipo iOS con la bolita animada. grande=True para el de Inicio."""

    def __init__(self, padre=None, grande=False):
        super().__init__(padre)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.grande = grande
        self.posicion = 0.0  # 0 = apagado, 1 = encendido (animado)
        self.toggled.connect(lambda si: animar_valor(self, self.posicion, 1.0 if si else 0.0,
                                                     "normal", self._mover, "resorte"))
        TEMA.registrar(self)

    def setChecked(self, si):
        bloqueado = self.signalsBlocked()
        super().setChecked(si)
        if bloqueado:  # cargado sin animación
            self.posicion = 1.0 if si else 0.0
            self.update()

    def _mover(self, valor):
        self.posicion = valor
        self.update()

    def sizeHint(self):
        return QSize(78, 44) if self.grande else QSize(50, 30)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        apagado = QColor(TEMA.c["control_apagado"])
        encendido = QColor(TEMA.acento)
        t = max(0.0, min(1.0, self.posicion))
        fondo = QColor(int(apagado.red() + (encendido.red() - apagado.red()) * t),
                       int(apagado.green() + (encendido.green() - apagado.green()) * t),
                       int(apagado.blue() + (encendido.blue() - apagado.blue()) * t))
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        lado = r.height() - 4
        x = r.left() + 2 + (r.width() - lado - 4) * self.posicion
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QRectF(x, r.top() + 3, lado, lado))
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(x, r.top() + 2, lado, lado))


class Segmentado(QWidget):
    """Selector segmentado de cristal: la cápsula activa se desliza (y se estira) al cambiar."""
    cambiado = Signal(int)

    def __init__(self, opciones, padre=None):
        super().__init__(padre)
        self.opciones = list(opciones)
        self.indice = 0
        self.pos_capsula = 0.0  # índice animado (puede valer 1.4 durante la animación)
        self.estirar = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setFixedHeight(38)
        TEMA.registrar(self)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(sum(fm.horizontalAdvance(o) + 34 for o in self.opciones) + 8, 38)

    def poner(self, indice, animar=True):
        if indice == self.indice:
            return
        desde = self.pos_capsula
        self.indice = indice
        if animar:
            animar_valor(self, desde, indice, "normal", self._mover, "salida")
            # "Morfología": la cápsula se estira mientras se desliza y vuelve a su tamaño
            animar_valor(self, 0, 1, "normal", lambda v: setattr(self, "estirar", 4 * v * (1 - v)), "suave")
        else:
            self._mover(indice)

    def _mover(self, valor):
        self.pos_capsula = valor
        self.update()

    def _rect_opcion(self, i):
        ancho = (self.width() - 8) / max(1, len(self.opciones))
        return QRectF(4 + i * ancho, 4, ancho, self.height() - 8)

    def mousePressEvent(self, e):
        for i in range(len(self.opciones)):
            if self._rect_opcion(i).contains(e.position()):
                if i != self.indice:
                    self.poner(i)
                    self.cambiado.emit(i)
                return

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(118, 118, 128, 30 if TEMA.modo == "claro" else 60))  # carril
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        # Cápsula activa (cristal) en la posición animada
        base = self._rect_opcion(0)
        ancho = base.width()
        capsula = QRectF(4 + self.pos_capsula * ancho - self.estirar * 6, 4,
                         ancho + self.estirar * 12, self.height() - 8)
        pintar_cristal(p, capsula, capsula.height() / 2, sombra=False, intensidad=1.4)
        fuente = QFont(self.font())
        for i, texto in enumerate(self.opciones):
            fuente.setWeight(QFont.DemiBold if i == self.indice else QFont.Normal)
            p.setFont(fuente)
            p.setPen(QColor(TEMA.c["texto"] if i == self.indice else TEMA.c["secundario"]))
            p.drawText(self._rect_opcion(i), Qt.AlignCenter, texto)


class Deslizador(QWidget):
    """Deslizador horizontal que muestra su valor. Trabaja con números decimales."""
    cambiado = Signal(float)

    def __init__(self, minimo, maximo, paso, formato="{:.2f}"):
        super().__init__()
        self.paso, self.formato = paso, formato
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        self.barra = QSlider(Qt.Horizontal)
        self.barra.setRange(round(minimo / paso), round(maximo / paso))
        self.texto = QLabel(objectName="secundario")
        self.texto.setMinimumWidth(52)
        self.texto.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        capa.addWidget(self.barra, stretch=1)
        capa.addWidget(self.texto)
        self.barra.valueChanged.connect(self._al_mover)

    def _al_mover(self, valor):
        numero = round(valor * self.paso, 4)
        self.texto.setText(self.formato.format(numero))
        self.cambiado.emit(numero)

    def valor(self):
        return round(self.barra.value() * self.paso, 4)

    def poner(self, numero):
        """Cambia el valor sin avisar (para cargar datos)."""
        self.barra.blockSignals(True)
        self.barra.setValue(round(numero / self.paso))
        self.barra.blockSignals(False)
        self.texto.setText(self.formato.format(self.valor()))
