"""Tarjeta elegible (tutorial, «¿Para qué lo vas a usar?»): icono, nombre, una frase y los
gestos que incluye (icono y nombre de cada uno).

Es un botón marcable y exclusivo: con el teclado se llega con Tab, se cambia con las flechas y
se elige con Espacio. Marcada lleva el color principal y un ✓ (no solo el color)."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout

from interfaz.componentes.controles import _ConFocoDeTeclado, _foco_de_teclado, pintar_foco
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap


class TarjetaPerfil(_ConFocoDeTeclado, QAbstractButton):
    def __init__(self, icono, nombre, frase, gestos=()):
        """`gestos`: [(icono, nombre)] de lo que incluye."""
        super().__init__()
        self.icono_nombre = icono
        self.gestos = list(gestos)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumHeight(tokens.TUTORIAL["tarjeta_perfil"])
        m = tokens.ESPACIO["m"]
        capa = QVBoxLayout(self)
        capa.setContentsMargins(m + 2, m, m + 2, m)
        capa.setSpacing(tokens.ESPACIO["xs"])
        cabecera = QHBoxLayout()
        cabecera.setSpacing(tokens.ESPACIO["s"])
        self.icono = QLabel()
        cabecera.addWidget(self.icono)
        self.nombre = QLabel(nombre, objectName="nombre_fila")
        cabecera.addWidget(self.nombre, stretch=1)
        self.marca = QLabel()
        cabecera.addWidget(self.marca)
        capa.addLayout(cabecera)
        self.frase = QLabel(frase, objectName="secundario")
        self.frase.setWordWrap(True)
        capa.addWidget(self.frase)
        capa.addStretch(1)
        self.fila_gestos = QHBoxLayout()
        self.fila_gestos.setSpacing(tokens.ESPACIO["s"])
        self.etiquetas_gestos = []
        for icono_gesto, nombre_gesto in self.gestos:
            imagen, texto = QLabel(), QLabel(nombre_gesto, objectName="tenue")
            imagen.icono = icono_gesto
            self.fila_gestos.addWidget(imagen)
            self.fila_gestos.addWidget(texto)
            self.etiquetas_gestos.append(imagen)
        self.fila_gestos.addStretch(1)
        if self.gestos:
            capa.addLayout(self.fila_gestos)
        for hijo in self.findChildren(QLabel):
            hijo.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAccessibleName(nombre)
        self.setAccessibleDescription(frase + (" " + ", ".join(n for _, n in self.gestos) if self.gestos else ""))
        self.toggled.connect(lambda _: self.aplicar_tema())
        TEMA.registrar(self)
        self.aplicar_tema()

    def aplicar_tema(self):
        lado = tokens.TUTORIAL["icono_tarjeta"]
        self.icono.setPixmap(pixmap(self.icono_nombre, TEMA.acento_texto, lado))
        self.marca.setPixmap(pixmap("circle-check", TEMA.acento_texto, lado - 2) if self.isChecked() else pixmap(
            "chevron-right", TEMA.c["tenue"], lado - 6))
        for imagen in self.etiquetas_gestos:
            imagen.setPixmap(pixmap(imagen.icono, TEMA.c["secundario"], tokens.TUTORIAL["icono_gesto"]))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        radio = tokens.RADIO["tarjeta"]
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.isChecked():
            fondo = QColor(TEMA.acento)
            fondo.setAlphaF(tokens.TINTE_ACTIVO["fondo"])
            borde = QColor(TEMA.acento)
            borde.setAlphaF(max(tokens.TINTE_ACTIVO["borde"], 0.8))
            p.setBrush(QColor(c["opaco_panel"]))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(r, radio, radio)
            p.setBrush(fondo)
            p.setPen(QPen(borde, 1.6))
        else:
            p.setBrush(QColor(c["opaco_panel"] if TEMA.solida else c["solido"]))
            p.setPen(QPen(QColor(c["borde_solido"]), 1))
        if self.underMouse() and not self.isChecked():
            p.setPen(QPen(QColor(TEMA.acento), 1))
        p.drawRoundedRect(r, radio, radio)
        if self.hasFocus() and _foco_de_teclado(self):
            pintar_foco(p, r, radio)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)
