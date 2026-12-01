"""Página Inicio: activar/desactivar, cámara, gesto detectado e historial de acciones."""
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QProgressBar,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from atajos import legible
from config import nombre_gesto

MAX_HISTORIAL = 200


def tarjeta(titulo=None):
    """Marco con bordes redondeados y, opcionalmente, un título pequeño."""
    marco = QFrame(objectName="tarjeta")
    capa = QVBoxLayout(marco)
    capa.setContentsMargins(18, 16, 18, 16)
    capa.setSpacing(8)
    if titulo:
        capa.addWidget(QLabel(titulo, objectName="titulo_tarjeta"))
    return marco, capa


class PaginaInicio(QWidget):
    pedir_alternar = Signal()  # el usuario pulsa Activar/Desactivar

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.ultima_imagen = None

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 24, 28, 24)
        capa.setSpacing(16)
        capa.addWidget(QLabel("Inicio", objectName="titulo_pagina"))

        fila = QHBoxLayout()
        fila.setSpacing(16)
        capa.addLayout(fila, stretch=3)

        # --- Cámara ---
        self.camara = QLabel("Cámara apagada", objectName="camara", alignment=Qt.AlignCenter)
        self.camara.setMinimumSize(420, 300)
        # "Ignored": el tamaño de la imagen no empuja al de la ventana (evita que crezca sola)
        self.camara.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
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
        c.addLayout(fila_estado)
        self.boton = QPushButton("Activar", objectName="boton_principal", cursor=Qt.PointingHandCursor)
        self.boton.clicked.connect(self.pedir_alternar)
        c.addWidget(self.boton)
        atajo = legible(config["atajos"]["activar_desactivar"])
        self.ayuda_atajo = QLabel(f"Atajo global: {atajo}", objectName="secundario")
        c.addWidget(self.ayuda_atajo)
        derecha.addWidget(marco)

        marco, c = tarjeta("Gesto detectado")
        self.gesto = QLabel("—", objectName="gesto_grande")
        self.mano = QLabel("Sin mano", objectName="secundario")
        self.confianza = QProgressBar(maximum=100, textVisible=False)
        self.texto_confianza = QLabel("Confianza: —", objectName="secundario")
        self.pose = QLabel("Pose confirmada: —", objectName="secundario")
        self.fps = QLabel("", objectName="secundario")
        for w in (self.gesto, self.mano, self.confianza, self.texto_confianza, self.pose, self.fps):
            c.addWidget(w)
        c.addStretch()
        derecha.addWidget(marco, stretch=1)

        # --- Historial ---
        marco, c = tarjeta("Historial de acciones")
        self.historial = QListWidget(objectName="historial")
        c.addWidget(self.historial)
        capa.addWidget(marco, stretch=2)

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
            self.ultima_imagen = None
            self.camara.setPixmap(QPixmap())
            self.camara.setText("Cámara apagada")
            self.mostrar_deteccion({"gesto": None, "confianza": 0, "mano": None,
                                    "pose_confirmada": None, "fps": 0})
            self.fps.setText("")

    def mostrar_fotograma(self, imagen):
        self.ultima_imagen = QPixmap.fromImage(imagen)
        self._ajustar_imagen()

    def _ajustar_imagen(self):
        if self.ultima_imagen is not None:
            self.camara.setPixmap(self.ultima_imagen.scaled(
                self.camara.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar_imagen()

    def mostrar_deteccion(self, datos):
        gesto = datos["gesto"]
        if gesto is None:
            self.gesto.setText("—")
            self.mano.setText("Sin mano")
        else:
            self.gesto.setText(nombre_gesto(gesto))
            self.mano.setText(f"Mano {datos['mano']}" if datos["mano"] else "Mano")
        porcentaje = int(datos["confianza"] * 100) if gesto not in (None, "None") else 0
        self.confianza.setValue(porcentaje)
        self.texto_confianza.setText(f"Confianza: {porcentaje} %" if porcentaje else "Confianza: —")
        pose = datos["pose_confirmada"]
        self.pose.setText(f"Pose confirmada: {nombre_gesto(pose) if pose else '—'}")
        if datos["fps"]:
            self.fps.setText(f"{datos['fps']:.0f} fps")

    def anadir_historial(self, gesto, resultado):
        hora = time.strftime("%H:%M:%S")
        self.historial.insertItem(0, f"{hora}    {gesto}    →    {resultado}")
        while self.historial.count() > MAX_HISTORIAL:
            self.historial.takeItem(self.historial.count() - 1)
