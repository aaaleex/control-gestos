"""Superposición modal dentro de la ventana (chuleta, paleta de comandos, tutorial...).

Lo de detrás se ve desenfocado y oscurecido (una "foto" de la ventana, reducida y ampliada:
barato) y encima va un panel de cristal que entra creciendo con un rebote suave.
Esc o un clic fuera del panel la cierran (si `cerrable`). El foco queda dentro.
"""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QVBoxLayout, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.panel import Panel
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA


class Superposicion(QWidget):
    cerrada = Signal()

    def __init__(self, ventana, ancho=760, alto=None, cerrable=True):
        super().__init__(ventana.fondo)
        self.ventana = ventana
        self.ancho, self.alto = ancho, alto
        self.cerrable = cerrable
        self.fondo_borroso = None
        self.opacidad = 0.0
        self.escala = 1.0
        self.hide()
        self.setFocusPolicy(Qt.StrongFocus)
        self.panel = Panel(self, radio=tokens.RADIO["panel"] + 4)
        self.capa = QVBoxLayout(self.panel)
        m = self.panel.margen + 10
        self.capa.setContentsMargins(m + 4, m, m + 4, m)
        self.capa.setSpacing(10)

    # ---------- Abrir y cerrar ----------

    def abierta(self):
        return self.isVisible() and self.opacidad > 0

    def abrir(self):
        if self.abierta():
            return
        self.setGeometry(self.parentWidget().rect())
        self._foto()
        self._colocar_panel()
        self.show()
        self.raise_()
        self.ventana.titleBar.raise_()
        self.setFocus()
        animar_valor(self, 0.0, 1.0, "normal", self._aparecer, "salida", clave="opacidad")
        animar_valor(self, 0.94, 1.0, "lenta", self._crecer, "resorte", clave="escala")
        self.al_abrir()

    def cerrar(self):
        if not self.isVisible():
            return
        self.al_cerrar()

        def fin():
            self.hide()
            self.fondo_borroso = None   # liberar memoria
            self.cerrada.emit()
        animar_valor(self, self.opacidad, 0.0, "rapida", self._aparecer, "entrada", al_terminar=fin, clave="opacidad")

    def al_abrir(self):
        """Para las subclases."""

    def al_cerrar(self):
        """Para las subclases."""

    # ---------- Animación ----------

    def _aparecer(self, valor):
        self.opacidad = valor
        self.panel.setVisible(valor > 0.02)
        self.update()

    def _crecer(self, valor):
        self.escala = valor
        self._colocar_panel()

    def _colocar_panel(self):
        r = self.rect()
        ancho = min(self.ancho, r.width() - 60)
        alto = min(self.alto or self.panel.sizeHint().height(), r.height() - tokens.ALTO_BARRA - 40)
        ancho, alto = int(ancho * self.escala), int(alto * self.escala)
        self.panel.setGeometry((r.width() - ancho) // 2, tokens.ALTO_BARRA + (r.height() - tokens.ALTO_BARRA - alto) // 2,
                               ancho, alto)

    def _foto(self):
        """Lo de detrás, desenfocado: la ventana reducida a 1/14 y ampliada suavizada."""
        foto = self.parentWidget().grab()
        pequena = foto.scaled(max(1, foto.width() // 14), max(1, foto.height() // 14),
                              Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.fondo_borroso = pequena.scaled(foto.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.fondo_borroso.setDevicePixelRatio(foto.devicePixelRatio())

    # ---------- Eventos ----------

    def resizeEvent(self, e):
        self._colocar_panel()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.cerrable:
            self.cerrar()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if self.cerrable and not self.panel.geometry().contains(e.position().toPoint()):
            self.cerrar()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setOpacity(self.opacidad)
        if self.fondo_borroso is not None and not TEMA.reducida:
            p.drawPixmap(0, 0, self.fondo_borroso)
        tinte = QColor(10, 12, 20, 90) if TEMA.claro else QColor(0, 0, 0, 130)
        if TEMA.reducida:
            tinte.setAlpha(150)
        p.fillRect(QRectF(self.rect()), tinte)
