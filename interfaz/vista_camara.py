"""Recuadro que muestra la imagen de la cámara, con un texto grande encima si hace falta."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout


class VistaCamara(QLabel):
    def __init__(self, texto_apagada="Cámara apagada", minimo=(420, 300)):
        super().__init__(texto_apagada, objectName="camara", alignment=Qt.AlignCenter)
        self.texto_apagada = texto_apagada
        self.ultima_imagen = None
        self.setMinimumSize(*minimo)
        # "Ignored": el tamaño de la imagen no empuja al de la ventana (evita que crezca sola)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)

        # Texto grande superpuesto (cuenta atrás, "¡Ahora!"...)
        capa = QVBoxLayout(self)
        self.superpuesto = QLabel(objectName="superpuesto", alignment=Qt.AlignCenter)
        self.superpuesto.hide()
        capa.addWidget(self.superpuesto, alignment=Qt.AlignCenter)

    def mostrar(self, imagen):
        self.ultima_imagen = QPixmap.fromImage(imagen)
        self._ajustar()

    def apagar(self):
        self.ultima_imagen = None
        self.setPixmap(QPixmap())
        self.setText(self.texto_apagada)

    def superponer(self, texto):
        self.superpuesto.setText(texto)
        self.superpuesto.setVisible(bool(texto))

    def _ajustar(self):
        if self.ultima_imagen is not None:
            self.setPixmap(self.ultima_imagen.scaled(self.size(), Qt.KeepAspectRatio,
                                                     Qt.SmoothTransformation))

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar()
