"""Ventanitas flotantes, siempre encima y sin robar el foco a la aplicación que uses:

- AvisoFlotante: aparece un momento al ejecutar una acción.
- VistaFlotante: mini imagen de la cámara mientras el reconocimiento está activo.
"""
from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from interfaz.componentes.vista_camara import VistaCamara
from interfaz.tema.estado import TEMA

POSICIONES = {"arriba_izquierda": "Arriba a la izquierda", "arriba_derecha": "Arriba a la derecha",
              "abajo_izquierda": "Abajo a la izquierda", "abajo_derecha": "Abajo a la derecha"}
MARGEN = 20


def _colocar(ventana, posicion):
    """Pone la ventana en una esquina de la pantalla principal (sin tapar la barra de tareas)."""
    zona = QGuiApplication.primaryScreen().availableGeometry()
    ancho, alto = ventana.width(), ventana.height()
    x = zona.left() + MARGEN if "izquierda" in posicion else zona.right() - ancho - MARGEN
    y = zona.top() + MARGEN if "arriba" in posicion else zona.bottom() - alto - MARGEN
    ventana.move(QPoint(x, y))


class _Flotante(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)


class _Superficie(QFrame):
    """Fondo del aviso: cristal casi opaco (encima del escritorio no hay nada que desenfocar,
    y tiene que leerse sobre cualquier ventana), con el borde de luz arriba."""

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        fondo = QColor(TEMA.c["solido"])
        fondo.setAlpha(240)
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        borde = QLinearGradient(r.topLeft(), r.bottomLeft())
        borde.setColorAt(0, QColor(255, 255, 255, 230 if TEMA.claro else 90))
        borde.setColorAt(1, QColor(0, 0, 0, 30) if TEMA.claro else QColor(255, 255, 255, 20))
        p.setPen(QPen(borde, 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)


class AvisoFlotante(_Flotante):
    def __init__(self, config):
        super().__init__()
        self.config = config
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        marco = _Superficie(objectName="aviso_flotante")
        capa.addWidget(marco)
        interior = QVBoxLayout(marco)
        interior.setContentsMargins(26, 12, 26, 12)
        interior.setSpacing(0)
        self.texto = QLabel(objectName="nombre_fila")
        self.detalle = QLabel(objectName="secundario")
        interior.addWidget(self.texto)
        interior.addWidget(self.detalle)
        self.temporizador = QTimer(singleShot=True)
        self.temporizador.timeout.connect(self.hide)

    def mostrar(self, texto, detalle=""):
        interfaz = self.config["interfaz"]
        if not interfaz["aviso"]:
            return
        self.texto.setText(f"✔  {texto}")
        self.detalle.setText(detalle)
        self.detalle.setVisible(bool(detalle))
        self.adjustSize()
        _colocar(self, interfaz["posicion_aviso"])
        self.show()
        self.raise_()
        self.temporizador.start(int(interfaz["duracion_aviso"] * 1000))


class VistaFlotante(_Flotante):
    def __init__(self, config):
        super().__init__()
        self.config = config
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        self.imagen = VistaCamara("", minimo=(160, 120), radio=18, capsula=False)
        capa.addWidget(self.imagen)
        self.activa = False

    def poner_mano(self, mano):
        if self.isVisible() and self.config["interfaz"]["esqueleto"]:
            self.imagen.poner_mano(mano)
        else:
            self.imagen.poner_mano(None)

    def al_cambiar_camara(self, encendida):
        self.activa = encendida
        self.actualizar()

    def actualizar(self):
        """Muestra u oculta la vista según el estado y la configuración."""
        interfaz = self.config["interfaz"]
        if self.activa and interfaz["vista_flotante"]:
            ancho = int(interfaz["tamano_vista"])
            self.setFixedSize(ancho, int(ancho * 3 / 4))
            _colocar(self, interfaz["posicion_vista"])
            self.show()
        else:
            self.hide()
            self.imagen.apagar()

    def mostrar(self, imagen):
        if self.isVisible():
            self.imagen.mostrar(imagen)
