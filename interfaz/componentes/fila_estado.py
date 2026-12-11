"""Una línea de estado con icono y texto: «bien» (✓ verde), «aviso» (⚠ ámbar), «error»
(✕ rojo), «espera» (reloj de arena) o «info». El icono cambia con el estado: no depende solo
del color. El texto también es su descripción accesible."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap

ICONOS = {"bien": ("circle-check", "exito"), "aviso": ("triangle-alert", "aviso"), "error": ("x", "error"),
          "espera": ("hourglass", "tenue"), "info": ("info", "secundario")}


class FilaEstado(QWidget):
    def __init__(self, texto="", tipo="espera"):
        super().__init__()
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(tokens.ESPACIO["s"])
        self.icono = QLabel()
        self.icono.setAlignment(Qt.AlignTop)
        capa.addWidget(self.icono, alignment=Qt.AlignTop)
        self.texto = QLabel(objectName="nombre_fila")
        self.texto.setWordWrap(True)
        capa.addWidget(self.texto, stretch=1)
        self.tipo = None
        TEMA.registrar(self)
        self.poner(texto, tipo)

    def poner(self, texto, tipo="info"):
        if (texto, tipo) == (self.texto.text(), self.tipo):
            return
        self.tipo = tipo
        self.texto.setText(texto)
        self.setAccessibleName(texto)
        self.aplicar_tema()

    def aplicar_tema(self):
        icono, color = ICONOS.get(self.tipo, ICONOS["info"])
        self.icono.setPixmap(pixmap(icono, TEMA.c[color], tokens.TUTORIAL["icono_gesto"] + 2))
        self.texto.setStyleSheet(f"color: {TEMA.c[color] if self.tipo in ('bien', 'aviso', 'error') else TEMA.c['texto']};")
