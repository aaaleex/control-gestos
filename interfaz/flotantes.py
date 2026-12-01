"""Ventanitas flotantes, siempre encima y sin robar el foco a la aplicación que uses:

- AvisoFlotante: aparece un momento al ejecutar una acción.
- VistaFlotante: mini imagen de la cámara mientras el reconocimiento está activo.
"""
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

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


class AvisoFlotante(_Flotante):
    def __init__(self, config):
        super().__init__()
        self.config = config
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        marco = QFrame(objectName="aviso_flotante")
        capa.addWidget(marco)
        interior = QVBoxLayout(marco)
        interior.setContentsMargins(18, 12, 18, 12)
        self.texto = QLabel(objectName="aviso_flotante_texto")
        self.detalle = QLabel(objectName="aviso_flotante_detalle")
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
        self.imagen = QLabel(objectName="vista_flotante")
        capa.addWidget(self.imagen)
        self.activa = False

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
            self.imagen.setPixmap(QPixmap())

    def mostrar(self, imagen):
        if self.isVisible():
            self.imagen.setPixmap(QPixmap.fromImage(imagen).scaled(
                self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
