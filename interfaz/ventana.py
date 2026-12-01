"""Ventana principal: menú lateral y páginas. Al cerrarla se queda en la bandeja."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from interfaz import cristal
from interfaz.asistente_gesto import AsistenteGesto
from interfaz.estilos import TEMAS_CLAROS, colores
from interfaz.modo_pantalla import PaginaModoPantalla
from interfaz.pagina_acciones import PaginaAcciones
from interfaz.pagina_ajustes import PaginaAjustes
from interfaz.pagina_apariencia import PaginaApariencia
from interfaz.pagina_gestos import PaginaGestos
from interfaz.pagina_inicio import PaginaInicio
from interfaz.panel_cristal import PanelCristal

# Entradas del menú: (glifo de la fuente de iconos de Windows, texto)
MENU = [
    ("", "Inicio"),       # casa
    ("", "Gestos"),       # lista
    ("", "Crear gesto"),  # más
    ("", "Acciones"),     # rayo
    ("", "Modo pantalla"),  # pantalla completa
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


class VentanaPrincipal(QMainWindow):
    cerrada_a_bandeja = Signal()
    pedir_salir = Signal()
    ajuste_cambiado = Signal()  # p. ej. "no volver a preguntar" al cerrar

    def __init__(self, config, camara_activa):
        super().__init__()
        self.config = config
        self.saliendo = False  # True al salir del programa (la ✕ ya no pregunta)
        self.setWindowTitle("control-gestos")
        self.resize(1160, 760)
        self.setMinimumSize(940, 620)
        # Necesario para el tema Liquid Glass (deja ver el cristal de Windows detrás);
        # con los temas sólidos, el fondo de #raiz tapa todo y no se nota
        self.setAttribute(Qt.WA_TranslucentBackground)

        central = QWidget(objectName="raiz")
        self.raiz = central
        self.setCentralWidget(central)
        capa = QHBoxLayout(central)
        capa.setContentsMargins(12, 12, 0, 12)
        capa.setSpacing(0)

        # --- Menú lateral: una barra de cristal que flota sobre el fondo (como en iPadOS) ---
        barra = PanelCristal(objectName="barra_lateral", radio=28)
        lateral = QVBoxLayout(barra)
        lateral.setContentsMargins(6, 6, 6, 10)
        lateral.setSpacing(0)
        lateral.addWidget(QLabel("✋  control-gestos", objectName="logo"))
        self.menu = QListWidget(objectName="menu")
        self.menu.setFixedWidth(210)
        self.menu.setIconSize(QSize(18, 18))
        for _, texto in MENU:
            self.menu.addItem(QListWidgetItem("  " + texto))
        self.aplicar_tema()
        lateral.addWidget(self.menu, stretch=1)
        self.boton_salir = QPushButton("⏻   Salir del programa", objectName="boton_salir_menu",
                                       cursor=Qt.PointingHandCursor)
        self.boton_salir.setToolTip("Cierra control-gestos del todo (también la cámara y los atajos)")
        self.boton_salir.clicked.connect(self.pedir_salir)
        lateral.addWidget(self.boton_salir)
        lateral.addWidget(QLabel("Versión 2.0", objectName="pie_menu"))
        capa.addWidget(barra)

        # --- Páginas ---
        self.paginas = QStackedWidget()
        self.inicio = PaginaInicio(config)
        self.paginas.addWidget(self.inicio)
        self.gestos = PaginaGestos(config)
        self.paginas.addWidget(self.gestos)
        self.asistente = AsistenteGesto(config)
        self.paginas.addWidget(self.asistente)
        self.acciones = PaginaAcciones(config)
        self.paginas.addWidget(self.acciones)
        self.modo_pantalla = PaginaModoPantalla(config)
        self.paginas.addWidget(self.modo_pantalla)
        self.apariencia = PaginaApariencia(config)
        self.paginas.addWidget(self.apariencia)
        self.ajustes = PaginaAjustes(config, camara_activa)
        self.paginas.addWidget(self.ajustes)
        capa.addWidget(self.paginas, stretch=1)

        self.menu.currentRowChanged.connect(self._cambiar_pagina)
        self.menu.setCurrentRow(0)

    def aplicar_tema(self):
        """Cristal de Windows (si el tema es Liquid Glass) e iconos del menú con el color del tema."""
        tema = self.config["interfaz"]["tema"]
        es_cristal = tema in ("cristal", "cristal_oscuro")
        con_cristal = cristal.aplicar(self, es_cristal, oscuro=tema not in TEMAS_CLAROS)
        # Sin cristal (Windows 10...) el tema Liquid Glass usa un fondo degradado
        self.raiz.setProperty("sin_cristal", es_cristal and not con_cristal)
        self.raiz.style().unpolish(self.raiz)
        self.raiz.style().polish(self.raiz)
        color_iconos = colores(tema)["secundario"]
        for i, (glifo, _) in enumerate(MENU):
            self.menu.item(i).setIcon(icono_glifo(glifo, color_iconos))

    def _cambiar_pagina(self, indice):
        if self.paginas.currentWidget() is self.asistente and indice != 2:
            self.asistente.al_salir()
        self.paginas.setCurrentIndex(indice)
        if indice == 2:
            self.asistente.al_entrar()

    def ir_a(self, pagina):
        """Cambia de página: 0 Inicio, 1 Gestos, 2 Crear gesto, 3 Acciones, 4 Modo pantalla,
        5 Apariencia, 6 Ajustes."""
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
        """La ✕: según el ajuste, pregunta, deja el programa en la bandeja o lo cierra."""
        if self.saliendo:
            evento.accept()  # el programa se está cerrando de verdad: no preguntar nada
            return
        evento.ignore()
        modo = self.config["interfaz"]["al_cerrar"]
        if modo == "preguntar":
            modo = self._preguntar_al_cerrar()
            if modo is None:
                return  # cancelado
        if modo == "salir":
            self.pedir_salir.emit()
            return
        if self.paginas.currentWidget() is self.asistente:
            self.asistente.al_salir()
        self.hide()
        self.cerrada_a_bandeja.emit()

    def _preguntar_al_cerrar(self):
        caja = QMessageBox(self)
        caja.setWindowTitle("Cerrar control-gestos")
        caja.setText("¿Quieres salir del programa o dejarlo funcionando en la bandeja?")
        caja.setInformativeText("En la bandeja (junto al reloj) sigue funcionando: los atajos y los "
                                "gestos van igual. Para volver a la ventana, haz clic en su icono.")
        en_bandeja = caja.addButton("Dejar en la bandeja", QMessageBox.AcceptRole)
        salir = caja.addButton("Salir del programa", QMessageBox.DestructiveRole)
        caja.addButton("Cancelar", QMessageBox.RejectRole)
        recordar = QCheckBox("No volver a preguntar (se puede cambiar en Ajustes)")
        caja.setCheckBox(recordar)
        caja.exec()
        pulsado = caja.clickedButton()
        if pulsado is en_bandeja:
            modo = "bandeja"
        elif pulsado is salir:
            modo = "salir"
        else:
            return None
        if recordar.isChecked():
            self.config["interfaz"]["al_cerrar"] = modo
            self.ajuste_cambiado.emit()
        return modo
