"""Página Inicio: activar/desactivar, cámara, gesto detectado e historial de acciones."""
import time
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

import acciones
from atajos import legible
from config import nombre_gesto
from interfaz.panel_cristal import PanelCristal
from interfaz.vista_camara import VistaCamara

MAX_HISTORIAL = 200
MAX_ACTIVOS = 8


def tarjeta(titulo=None, sombra=True):
    """Marco con bordes redondeados y, opcionalmente, un título pequeño.
    sombra=False para tarjetas que cambian muchas veces por segundo (la sombra se
    recalcula en cada cambio y gastaría CPU)."""
    marco = PanelCristal(objectName="tarjeta", sombra=sombra)
    capa = QVBoxLayout(marco)
    capa.setContentsMargins(18, 16, 18, 16)
    capa.setSpacing(8)
    if titulo:
        capa.addWidget(QLabel(titulo, objectName="titulo_tarjeta"))
    return marco, capa


class PaginaInicio(QWidget):
    pedir_alternar = Signal()  # el usuario pulsa Activar/Desactivar
    pedir_gestos = Signal()    # ir a la página Gestos

    def __init__(self, config):
        super().__init__()
        self.config = config

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 24, 28, 24)
        capa.setSpacing(16)
        capa.addWidget(QLabel("Inicio", objectName="titulo_pagina"))

        fila = QHBoxLayout()
        fila.setSpacing(16)
        capa.addLayout(fila, stretch=3)

        # --- Cámara ---
        self.camara = VistaCamara()
        fila.addWidget(self.camara, stretch=3)

        # --- Columna derecha ---
        derecha = QVBoxLayout()
        derecha.setSpacing(16)
        fila.addLayout(derecha, stretch=2)

        marco, c = tarjeta("Estado")
        fila_estado = QHBoxLayout()
        self.punto = QLabel("●")
        self.texto_estado = QLabel("Inactivo", objectName="estado_texto")
        fila_estado.addWidget(self.punto)
        fila_estado.addWidget(self.texto_estado)
        fila_estado.addStretch()
        # El botón en la misma línea que el estado (como un interruptor de iOS): ocupa menos alto
        self.boton = QPushButton("Activar", objectName="boton_principal", cursor=Qt.PointingHandCursor)
        self.boton.setMinimumWidth(150)
        self.boton.clicked.connect(self.pedir_alternar)
        fila_estado.addWidget(self.boton)
        c.addLayout(fila_estado)
        atajo = legible(config["atajos"]["activar_desactivar"])
        self.ayuda_atajo = QLabel(f"Atajo global: {atajo}", objectName="secundario")
        c.addWidget(self.ayuda_atajo)
        derecha.addWidget(marco)

        marco, c = tarjeta("Gesto detectado", sombra=False)  # se actualiza 30 veces por segundo
        self.gesto = QLabel("—", objectName="gesto_grande")
        self.mano = QLabel("Sin mano", objectName="secundario")
        self.confianza = QProgressBar(maximum=100, textVisible=False)
        self.texto_confianza = QLabel("Confianza: —", objectName="secundario")
        self.pose = QLabel("Dedos levantados: —", objectName="secundario")
        self.fps = QLabel("", objectName="secundario")
        for w in (self.gesto, self.mano, self.confianza, self.texto_confianza, self.pose, self.fps):
            c.addWidget(w)
        c.addStretch()
        derecha.addWidget(marco, stretch=1)

        # --- Historial y gestos activos ---
        abajo = QHBoxLayout()
        abajo.setSpacing(16)
        capa.addLayout(abajo, stretch=2)
        marco, c = tarjeta("Historial de acciones")
        self.historial = QListWidget(objectName="historial")
        c.addWidget(self.historial)
        abajo.addWidget(marco, stretch=3)

        marco, c = tarjeta("Gestos activos")
        self.activos = QLabel(objectName="tarjeta_activos", wordWrap=True)
        self.activos.setTextFormat(Qt.RichText)
        self.activos.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        c.addWidget(self.activos, stretch=1)
        boton = QPushButton("Gestionar gestos")
        boton.clicked.connect(self.pedir_gestos)
        c.addWidget(boton)
        abajo.addWidget(marco, stretch=2)
        self.actualizar_activos()

        self.mostrar_activo(False)

    # ---- Actualizaciones que llegan del hilo de cámara ----

    def mostrar_activo(self, activo):
        self.texto_estado.setText("Activo" if activo else "Inactivo")
        color = self.config["interfaz"]["color"] if activo else "#7a808a"
        self.punto.setStyleSheet(f"color: {color}; font-size: 16pt; background: transparent;")
        self.boton.setText("Desactivar" if activo else "Activar")
        self.boton.setProperty("activo", activo)
        self.boton.style().unpolish(self.boton)  # reaplica el estilo según la propiedad
        self.boton.style().polish(self.boton)
        if not activo:
            self.camara.apagar()
            self.mostrar_deteccion({"etiqueta": None, "confianza": 0, "mano": None,
                                    "dedos": None, "fps": 0})
            self.fps.setText("")

    def mostrar_fotograma(self, imagen):
        self.camara.mostrar(imagen)

    def mostrar_deteccion(self, datos):
        etiqueta = datos["etiqueta"]
        if etiqueta is None:
            self.gesto.setText("—")
            self.mano.setText("Sin mano")
        else:
            self.gesto.setText(nombre_gesto(etiqueta))
            self.mano.setText(f"Mano {datos['mano']}" if datos["mano"] else "Mano")
        porcentaje = int(datos["confianza"] * 100) if etiqueta not in (None, "None") else 0
        self.confianza.setValue(porcentaje)
        self.texto_confianza.setText(f"Confianza: {porcentaje} %" if porcentaje else "Confianza: —")
        dedos = datos["dedos"]
        self.pose.setText(f"Dedos levantados: {'—' if dedos is None else dedos}")
        if datos["fps"]:
            self.fps.setText(f"{datos['fps']:.0f} fps")

    def actualizar_activos(self):
        """Lista corta de los gestos activados y lo que hace cada uno."""
        activos = [g for g in self.config["gestos"] if g["activo"]]
        if not activos:
            self.activos.setText("Ningún gesto activado. Actívalos en «Gestos».")
            return
        filas = [f"<b>{escape(g['nombre'])}</b> → {escape(acciones.nombre_accion(g['accion']))}"
                 for g in activos[:MAX_ACTIVOS]]
        if len(activos) > MAX_ACTIVOS:
            filas.append(f"… y {len(activos) - MAX_ACTIVOS} más")
        self.activos.setText("<br>".join(filas))

    def anadir_historial(self, gesto, resultado):
        hora = time.strftime("%H:%M:%S")
        self.historial.insertItem(0, f"{hora}    {gesto}    →    {resultado}")
        while self.historial.count() > MAX_HISTORIAL:
            self.historial.takeItem(self.historial.count() - 1)
