"""Pila de páginas con transición: la nueva aparece fundiéndose y subiendo un poco, y la
anterior se desvanece encima (con una "foto" suya, para no repintarla durante la animación).

Duración y curva en tokens ("pagina", "salida"). Sin animaciones, el cambio es instantáneo.
Los efectos se quitan al terminar: una página quieta no tiene ningún coste extra.
"""
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGraphicsOpacityEffect, QStackedWidget, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA


class _Foto(QWidget):
    """Imagen de la página anterior que se desvanece encima de la nueva."""

    def __init__(self, padre, imagen):
        super().__init__(padre)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.imagen = imagen
        self.opacidad = 1.0
        self.desplazamiento = 0.0
        self.setGeometry(padre.rect())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setOpacity(self.opacidad)
        p.drawPixmap(QPointF(0, self.desplazamiento), self.imagen)


class PilaAnimada(QStackedWidget):
    def __init__(self, padre=None):
        super().__init__(padre)
        self._foto = None

    def mostrar(self, widget):
        """Cambia a `widget` con transición."""
        indice = self.indexOf(widget)
        if indice < 0 or indice == self.currentIndex():
            return
        anterior = self.currentWidget()
        if not TEMA.animaciones or anterior is None or not self.isVisible():
            self.setCurrentIndex(indice)
            return
        self._terminar()
        self._foto = _Foto(self, anterior.grab())
        self.setCurrentIndex(indice)
        self._foto.raise_()
        self._foto.show()

        efecto = QGraphicsOpacityEffect(widget)
        efecto.setOpacity(0.0)
        widget.setGraphicsEffect(efecto)
        destino = widget.pos()
        salto = tokens.DESPLAZAMIENTO_PAGINA

        def paso(t):
            try:
                efecto.setOpacity(t)
                widget.move(destino + QPoint(0, round(salto * (1 - t))))
            except RuntimeError:
                return
            if self._foto is not None:
                self._foto.opacidad = max(0.0, 1 - t * 1.6)   # la anterior se va antes
                self._foto.desplazamiento = -salto * 0.5 * t
                self._foto.update()

        def fin():
            try:
                widget.setGraphicsEffect(None)
                widget.move(destino)
            except RuntimeError:
                pass
            self._terminar()

        animar_valor(self, 0, 1, "pagina", paso, "salida", al_terminar=fin, clave="transicion")

    def _terminar(self):
        if self._foto is not None:
            self._foto.deleteLater()
            self._foto = None

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._foto is not None:
            self._foto.setGeometry(self.rect())
