"""Lo común a las ventanitas flotantes: ventana base y colocarlas en una esquina."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

POSICIONES = {"arriba_izquierda": "Arriba a la izquierda", "arriba_derecha": "Arriba a la derecha",
              "abajo_izquierda": "Abajo a la izquierda", "abajo_derecha": "Abajo a la derecha"}
MARGEN = 20


def posicion_en_esquina(ancho, alto, posicion, zona):
    """Esquina superior izquierda de una ventana de ancho x alto en esa esquina de la zona."""
    x = zona.left() + MARGEN if "izquierda" in posicion else zona.right() - ancho - MARGEN
    y = zona.top() + MARGEN if "arriba" in posicion else zona.bottom() - alto - MARGEN
    return QPoint(x, y)


def colocar(ventana, posicion):
    """Pone la ventana en una esquina de la pantalla principal (sin tapar la barra de tareas)."""
    zona = QGuiApplication.primaryScreen().availableGeometry()
    ventana.move(posicion_en_esquina(ventana.width(), ventana.height(), posicion, zona))


class Flotante(QWidget):
    """Ventana siempre encima, sin marco, que no roba el foco ni recibe el ratón."""

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
