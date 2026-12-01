"""Ventana principal: menú lateral y páginas. Al cerrarla se queda en la bandeja."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow,
                               QStackedWidget, QVBoxLayout, QWidget)

from interfaz.asistente_gesto import AsistenteGesto
from interfaz.estilos import colores
from interfaz.pagina_gestos import PaginaGestos
from interfaz.pagina_inicio import PaginaInicio

# Entradas del menú: (glifo de la fuente de iconos de Windows, texto)
MENU = [
    ("", "Inicio"),       # casa
    ("", "Gestos"),       # lista
    ("", "Crear gesto"),  # más
    ("", "Apariencia"),   # paleta
    ("", "Ajustes"),      # engranaje
]


def icono_glifo(glifo, color):
    """Dibuja un icono a partir de la fuente de iconos de Windows (no hacen falta imágenes)."""
    lado = 36
    imagen = QPixmap(lado, lado)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    fuente = QFont("Segoe Fluent Icons")  # Windows 11
    if not QFont(fuente).exactMatch():
        fuente = QFont("Segoe MDL2 Assets")  # Windows 10
    fuente.setPixelSize(26)
    p.setFont(fuente)
    p.setPen(QColor(color))
    p.drawText(imagen.rect(), Qt.AlignCenter, glifo)
    p.end()
    return QIcon(imagen)


def pagina_pendiente(titulo, fase):
    """Página provisional para lo que llega en fases posteriores."""
    pagina = QWidget()
    capa = QVBoxLayout(pagina)
    capa.setContentsMargins(28, 24, 28, 24)
    capa.addWidget(QLabel(titulo, objectName="titulo_pagina"))
    capa.addWidget(QLabel(f"Disponible en la fase {fase}.", objectName="secundario"))
    capa.addStretch()
    return pagina


class VentanaPrincipal(QMainWindow):
    cerrada_a_bandeja = Signal()

    def __init__(self, config):
        super().__init__()
        self.setWindowTitle("control-gestos")
        self.resize(1100, 720)
        self.setMinimumSize(900, 600)

        central = QWidget()
        self.setCentralWidget(central)
        capa = QHBoxLayout(central)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(0)

        # --- Menú lateral ---
        lateral = QVBoxLayout()
        lateral.setSpacing(0)
        lateral.addWidget(QLabel("✋  control-gestos", objectName="logo"))
        self.menu = QListWidget(objectName="menu")
        self.menu.setFixedWidth(210)
        self.menu.setIconSize(QSize(18, 18))
        color_iconos = colores(config["interfaz"]["tema"])["secundario"]
        for glifo, texto in MENU:
            self.menu.addItem(QListWidgetItem(icono_glifo(glifo, color_iconos), "  " + texto))
        lateral.addWidget(self.menu, stretch=1)
        lateral.addWidget(QLabel("Versión 2 · en desarrollo", objectName="pie_menu"))
        capa.addLayout(lateral)

        # --- Páginas ---
        self.paginas = QStackedWidget()
        self.inicio = PaginaInicio(config)
        self.paginas.addWidget(self.inicio)
        self.gestos = PaginaGestos(config)
        self.paginas.addWidget(self.gestos)
        self.asistente = AsistenteGesto(config)
        self.paginas.addWidget(self.asistente)
        self.paginas.addWidget(pagina_pendiente("Apariencia", 4))
        self.paginas.addWidget(pagina_pendiente("Ajustes", 4))
        capa.addWidget(self.paginas, stretch=1)

        self.menu.currentRowChanged.connect(self._cambiar_pagina)
        self.menu.setCurrentRow(0)

    def _cambiar_pagina(self, indice):
        if self.paginas.currentWidget() is self.asistente and indice != 2:
            self.asistente.al_salir()
        self.paginas.setCurrentIndex(indice)
        if indice == 2:
            self.asistente.al_entrar()

    def ir_a(self, pagina):
        """Cambia de página: 0 Inicio, 1 Gestos, 2 Crear gesto, 3 Apariencia, 4 Ajustes."""
        self.menu.setCurrentRow(pagina)

    def creando_gesto(self):
        """True si el asistente está a la vista (entonces no se ejecutan acciones)."""
        return self.isVisible() and self.paginas.currentWidget() is self.asistente

    def mostrar(self):
        """Muestra la ventana y la trae al frente (desde la bandeja o una segunda instancia)."""
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, evento):
        # La X no cierra el programa: lo deja en la bandeja del sistema
        evento.ignore()
        if self.paginas.currentWidget() is self.asistente:
            self.asistente.al_salir()
        self.hide()
        self.cerrada_a_bandeja.emit()
