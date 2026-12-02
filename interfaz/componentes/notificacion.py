"""Aviso discreto de un problema dentro de la ventana (cámara ocupada, modelo que falta...),
con botones para arreglarlo. Es una cápsula de cristal arriba, que baja deslizándose y se
queda hasta que se cierra o se arregla el problema."""
from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.controles import Boton
from interfaz.idioma import tr
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap


class Notificacion(QWidget):
    def __init__(self, ventana):
        super().__init__(ventana.fondo)
        self.ventana = ventana
        self.hide()
        self.clave = None
        capa = QHBoxLayout(self)
        capa.setContentsMargins(18, 10, 10, 10)
        capa.setSpacing(10)
        self.icono = QLabel()
        capa.addWidget(self.icono)
        self.texto = QLabel(objectName="nombre_fila")
        self.texto.setWordWrap(True)
        capa.addWidget(self.texto, stretch=1)
        self.zona_botones = QHBoxLayout()
        self.zona_botones.setSpacing(6)
        capa.addLayout(self.zona_botones)
        cerrar = Boton("", "x", "boton_icono", ayuda=tr("Cerrar"))
        cerrar.clicked.connect(self.ocultar)
        capa.addWidget(cerrar)
        self.setAccessibleName(tr("Aviso"))
        TEMA.registrar(self)

    def aplicar_tema(self):
        self.icono.setPixmap(pixmap("triangle-alert", TEMA.c["aviso"], 22))

    def mostrar(self, texto, botones=(), clave=None):
        """botones: [(texto, icono, función)]. `clave` identifica el problema (para ocultarlo)."""
        self.clave = clave
        self.texto.setText(texto)
        self.setAccessibleDescription(texto)
        while self.zona_botones.count():
            w = self.zona_botones.takeAt(0).widget()
            if w:
                w.deleteLater()
        for texto_boton, icono, funcion in botones:
            boton = Boton(texto_boton, icono, "boton_plano")
            boton.clicked.connect(lambda _=False, f=funcion: (self.ocultar(), f()))
            self.zona_botones.addWidget(boton)
        self.aplicar_tema()
        ancho = min(760, self.parentWidget().width() - 80)
        self.setFixedWidth(ancho)
        self.adjustSize()
        x = (self.parentWidget().width() - ancho) // 2
        destino = QPoint(x, tokens.ALTO_BARRA + 4)
        self.show()
        self.raise_()
        animar_valor(self, destino.y() - 24, destino.y(), "aviso", lambda y: self.move(x, round(y)), "resorte",
                     clave="bajar")

    def ocultar(self, clave=None):
        """Oculta el aviso (si se da `clave`, solo si es ese problema)."""
        if not self.isVisible() or (clave is not None and clave != self.clave):
            return
        y = self.y()
        animar_valor(self, y, y - 24, "rapida", lambda v: self.move(self.x(), round(v)), "entrada",
                     al_terminar=self.hide, clave="bajar")

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radio = min(28.0, r.height() / 2)
        base = QColor(TEMA.c["solido"])
        base.setAlpha(245)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 30))
        p.drawRoundedRect(r.translated(0, 2), radio, radio)
        p.setBrush(base)
        p.setPen(QPen(QColor(TEMA.c["aviso"]), 1.2))
        p.drawRoundedRect(r, radio, radio)
        tinte = QColor(TEMA.c["aviso"])
        tinte.setAlpha(22)
        p.setPen(Qt.NoPen)
        p.setBrush(tinte)
        p.drawRoundedRect(r, radio, radio)
