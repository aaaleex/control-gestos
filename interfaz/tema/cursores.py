"""Cursor de mano en todo lo que se puede pulsar (botones, casillas, desplegables, pestañas
y deslizadores), también en lo que se crea más tarde. Qt llama a polish() una sola vez por
widget: no cuesta nada mientras la aplicación está en reposo (no es un filtro de eventos)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton, QComboBox, QProxyStyle, QSlider, QTabBar

PULSABLES = (QAbstractButton, QComboBox, QTabBar, QSlider)


class EstiloCursores(QProxyStyle):
    def polish(self, objeto):
        resultado = super().polish(objeto)
        if isinstance(objeto, PULSABLES) and not objeto.testAttribute(Qt.WA_SetCursor):
            objeto.setCursor(Qt.PointingHandCursor)
        return resultado


def instalar(app):
    """Envuelve el estilo de la aplicación (una vez)."""
    if not isinstance(app.style(), EstiloCursores):
        app.setStyle(EstiloCursores(app.style().name()))
