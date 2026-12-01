"""Controles pequeños reutilizables: interruptor y deslizador con valor."""
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QSlider, QWidget


class Interruptor(QAbstractButton):
    """Interruptor encendido/apagado con forma de píldora."""

    def __init__(self, color="#3ddc84", parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.color = color

    def sizeHint(self):
        return QSize(40, 22)

    def paintEvent(self, evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.color if self.isChecked() else "#5b616b"))
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        lado = rect.height() - 6
        x = rect.right() - lado - 3 if self.isChecked() else rect.left() + 3
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(x, rect.top() + 3, lado, lado))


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
