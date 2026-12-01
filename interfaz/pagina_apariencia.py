"""Página Apariencia: tema, color, cámara y esqueleto, vista flotante y aviso flotante."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QFormLayout, QFrame,
                               QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from interfaz.panel_cristal import PanelCristal
from interfaz.controles import Deslizador
from interfaz.estilos import NOMBRES_TEMAS
from interfaz.flotantes import POSICIONES

# Colores de sistema de iOS
COLORES = {"Azul": "#0a84ff", "Verde": "#34c759", "Índigo": "#5e5ce6", "Morado": "#bf5af2",
           "Rosa": "#ff375f", "Naranja": "#ff9f0a", "Cian": "#32ade6"}


def seccion(titulo, descripcion=None):
    marco = PanelCristal(objectName="tarjeta")
    capa = QVBoxLayout(marco)
    capa.setContentsMargins(20, 16, 20, 16)
    capa.setSpacing(10)
    capa.addWidget(QLabel(titulo, objectName="titulo_tarjeta"))
    if descripcion:
        capa.addWidget(QLabel(descripcion, objectName="secundario", wordWrap=True))
    formulario = QFormLayout()
    formulario.setVerticalSpacing(12)
    formulario.setHorizontalSpacing(24)
    capa.addLayout(formulario)
    return marco, formulario


def pagina_con_scroll(titulo):
    """Página con título y contenido desplazable. Devuelve (página, capa del contenido)."""
    pagina = QWidget()
    exterior = QVBoxLayout(pagina)
    exterior.setContentsMargins(28, 24, 28, 0)
    exterior.addWidget(QLabel(titulo, objectName="titulo_pagina"))
    scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
    contenido = QWidget(objectName="contenido_scroll")
    capa = QVBoxLayout(contenido)
    capa.setContentsMargins(0, 8, 8, 24)
    capa.setSpacing(16)
    scroll.setWidget(contenido)
    exterior.addWidget(scroll)
    return pagina, capa


def combo_posiciones():
    combo = QComboBox()
    for clave, texto in POSICIONES.items():
        combo.addItem(texto, clave)
    return combo


class PaginaApariencia(QWidget):
    cambiado = Signal()        # guardar
    aplicar = Signal()         # volver a pintar la interfaz (tema, color...)
    probar_aviso = Signal()

    def __init__(self, config):
        super().__init__()
        self.interfaz = config["interfaz"]
        pagina, capa = pagina_con_scroll("Apariencia")
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)

        # --- Tema y color ---
        marco, f = seccion("Tema y color")
        self.tema = QComboBox()
        for clave, nombre in NOMBRES_TEMAS.items():
            self.tema.addItem(nombre, clave)
        f.addRow("Tema", self.tema)
        f.addRow(QLabel("Liquid Glass deja ver, desenfocado, lo que hay detrás de la ventana "
                        "(en Windows 11; en Windows 10 usa un degradado).",
                        objectName="secundario", wordWrap=True))

        fila_color = QHBoxLayout()
        fila_color.setSpacing(10)
        self.muestras_color = []
        for nombre, color in COLORES.items():
            boton = QPushButton(objectName="muestra_color", toolTip=nombre, cursor=Qt.PointingHandCursor)
            boton.setFixedSize(30, 30)
            boton.setStyleSheet(f"background: {color};")
            boton.clicked.connect(lambda _=False, c=color: self._poner_color(c))
            fila_color.addWidget(boton)
            self.muestras_color.append((boton, color))
        otro = QPushButton("Personalizado…")
        otro.clicked.connect(self._elegir_color)
        fila_color.addWidget(otro)
        fila_color.addStretch()
        f.addRow("Color principal", fila_color)
        capa.addWidget(marco)

        # --- Cámara ---
        marco, f = seccion("Imagen de la cámara")
        self.mostrar_camara = QCheckBox("Mostrar la imagen de la cámara en Inicio")
        self.esqueleto = QCheckBox("Dibujar el esqueleto de la mano (puntos y líneas)")
        f.addRow(self.mostrar_camara)
        f.addRow(self.esqueleto)
        capa.addWidget(marco)

        # --- Vista flotante ---
        marco, f = seccion("Vista flotante",
                           "Una mini imagen de la cámara, siempre encima del resto de ventanas, "
                           "mientras el reconocimiento está activo.")
        self.vista = QCheckBox("Mostrar la vista flotante")
        self.tamano = Deslizador(200, 520, 10, "{:.0f} px")
        self.posicion_vista = combo_posiciones()
        f.addRow(self.vista)
        f.addRow("Tamaño", self.tamano)
        f.addRow("Posición", self.posicion_vista)
        capa.addWidget(marco)

        # --- Aviso flotante ---
        marco, f = seccion("Aviso al ejecutar una acción",
                           "Un aviso pequeño que aparece un momento sin quitarte el foco.")
        self.aviso = QCheckBox("Mostrar el aviso")
        self.posicion_aviso = combo_posiciones()
        self.duracion = Deslizador(0.5, 5.0, 0.1, "{:.1f} s")
        boton_probar = QPushButton("Probar el aviso")
        boton_probar.clicked.connect(self.probar_aviso)
        f.addRow(self.aviso)
        f.addRow("Posición", self.posicion_aviso)
        f.addRow("Duración", self.duracion)
        f.addRow("", boton_probar)
        capa.addWidget(marco)
        capa.addStretch()

        self.cargar()
        self.tema.currentIndexChanged.connect(self._poner_tema)
        self.mostrar_camara.toggled.connect(lambda v: self._poner("mostrar_camara", v))
        self.esqueleto.toggled.connect(lambda v: self._poner("esqueleto", v))
        self.vista.toggled.connect(lambda v: self._poner("vista_flotante", v, True))
        self.tamano.cambiado.connect(lambda v: self._poner("tamano_vista", int(v), True))
        self.posicion_vista.currentIndexChanged.connect(
            lambda: self._poner("posicion_vista", self.posicion_vista.currentData(), True))
        self.aviso.toggled.connect(lambda v: self._poner("aviso", v))
        self.posicion_aviso.currentIndexChanged.connect(
            lambda: self._poner("posicion_aviso", self.posicion_aviso.currentData()))
        self.duracion.cambiado.connect(lambda v: self._poner("duracion_aviso", v))

    def cargar(self):
        """Pone los controles con los valores de la configuración."""
        i = self.interfaz
        for control in (self.mostrar_camara, self.esqueleto, self.vista, self.aviso,
                        self.posicion_vista, self.posicion_aviso, self.tema):
            control.blockSignals(True)
        self.tema.setCurrentIndex(max(0, self.tema.findData(i["tema"])))
        self.mostrar_camara.setChecked(i["mostrar_camara"])
        self.esqueleto.setChecked(i["esqueleto"])
        self.vista.setChecked(i["vista_flotante"])
        self.tamano.poner(i["tamano_vista"])
        self.posicion_vista.setCurrentIndex(self.posicion_vista.findData(i["posicion_vista"]))
        self.aviso.setChecked(i["aviso"])
        self.posicion_aviso.setCurrentIndex(self.posicion_aviso.findData(i["posicion_aviso"]))
        self.duracion.poner(i["duracion_aviso"])
        for control in (self.mostrar_camara, self.esqueleto, self.vista, self.aviso,
                        self.posicion_vista, self.posicion_aviso, self.tema):
            control.blockSignals(False)
        self._marcar_color()

    def _poner(self, clave, valor, repintar=False):
        self.interfaz[clave] = valor
        if repintar:
            self.aplicar.emit()
        self.cambiado.emit()

    def _poner_color(self, color):
        self._poner("color", color, True)
        self._marcar_color()

    def _poner_tema(self):
        self._poner("tema", self.tema.currentData(), True)
        self._marcar_color()  # el borde del color elegido depende de si el tema es claro

    def _elegir_color(self):
        color = QColorDialog.getColor(QColor(self.interfaz["color"]), self, "Color principal")
        if color.isValid():
            self._poner_color(color.name())

    def _marcar_color(self):
        for boton, color in self.muestras_color:
            elegido = color.lower() == self.interfaz["color"].lower()
            claro = self.interfaz["tema"] in ("cristal", "claro")
            borde = f"3px solid {'#1d1d1f' if claro else '#ffffff'}" if elegido else "none"
            boton.setStyleSheet(f"background: {color}; border: {borde}; border-radius: 15px; "
                                "padding: 0; min-width: 30px; max-width: 30px; "
                                "min-height: 30px; max-height: 30px;")
