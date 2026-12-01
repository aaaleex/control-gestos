"""Controles pequeños reutilizables: interruptor y deslizador con valor."""
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QAbstractButton, QApplication, QHBoxLayout, QLabel, QPushButton,
                               QSlider, QWidget)


class Interruptor(QAbstractButton):
    """Interruptor encendido/apagado con forma de píldora."""

    def __init__(self, color="#0a84ff", parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.color = color

    def sizeHint(self):
        return QSize(46, 28)  # proporciones del interruptor de iOS

    def paintEvent(self, evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        p.setPen(Qt.NoPen)
        apagado = QApplication.instance().property("color_apagado") or "#5b616b"
        p.setBrush(QColor(self.color if self.isChecked() else apagado))
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        lado = rect.height() - 4
        x = rect.right() - lado - 2 if self.isChecked() else rect.left() + 2
        p.setBrush(QColor(0, 0, 0, 35))  # sombra suave de la bolita
        p.drawEllipse(QRectF(x, rect.top() + 3, lado, lado))
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(x, rect.top() + 2, lado, lado))


class CapturaAtajo(QPushButton):
    """Botón que, al pulsarlo, espera a que pulses una combinación de teclas.

    Emite `capturado("<ctrl>+<alt>+g")`. Esc cancela. Mientras captura emite
    `capturando(True)`, para que la aplicación pause los atajos globales.
    """
    capturado = Signal(str)
    capturando = Signal(bool)

    MODIFICADORES = [(Qt.ControlModifier, "<ctrl>"), (Qt.AltModifier, "<alt>"),
                     (Qt.ShiftModifier, "<shift>"), (Qt.MetaModifier, "<cmd>")]

    def __init__(self, atajo):
        super().__init__()
        self.atajo = atajo
        self.esperando = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(200)
        self.clicked.connect(self._empezar)
        self._mostrar()

    def _mostrar(self):
        from atajos import legible
        self.setText("Pulsa la combinación…  (Esc cancela)" if self.esperando else legible(self.atajo))

    def poner(self, atajo):
        self.atajo = atajo
        self._mostrar()

    def _empezar(self):
        self.esperando = True
        self.capturando.emit(True)
        self._mostrar()
        self.grabKeyboard()

    def _terminar(self):
        self.esperando = False
        self.releaseKeyboard()
        self.capturando.emit(False)
        self._mostrar()

    def focusOutEvent(self, evento):
        if self.esperando:
            self._terminar()
        super().focusOutEvent(evento)

    def keyPressEvent(self, evento):
        if not self.esperando:
            return super().keyPressEvent(evento)
        tecla = evento.key()
        if tecla == Qt.Key_Escape:
            self._terminar()
            return
        if tecla in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta, Qt.Key_AltGr):
            return  # todavía solo hay modificadores: esperar a la tecla final
        partes = [texto for mod, texto in self.MODIFICADORES if evento.modifiers() & mod]
        if not partes:
            return  # un atajo global necesita al menos un modificador
        if Qt.Key_A <= tecla <= Qt.Key_Z or Qt.Key_0 <= tecla <= Qt.Key_9:
            final = chr(tecla).lower()
        elif Qt.Key_F1 <= tecla <= Qt.Key_F12:
            final = f"<f{tecla - Qt.Key_F1 + 1}>"
        else:
            return  # tecla no admitida
        self.atajo = "+".join(partes + [final])
        self._terminar()
        self.capturado.emit(self.atajo)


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
        """Cambia el valor sin avisar (para cargar los datos de un gesto)."""
        self.barra.blockSignals(True)
        self.barra.setValue(round(numero / self.paso))
        self.barra.blockSignals(False)
        self.texto.setText(self.formato.format(self.valor()))
