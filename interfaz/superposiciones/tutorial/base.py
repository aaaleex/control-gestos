"""Lo común a los pasos del tutorial: la clase Paso y textos con estilo."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from interfaz.tema import tokens


def texto(contenido, nombre="secundario", centrado=False):
    etiqueta = QLabel(contenido, objectName=nombre)
    etiqueta.setWordWrap(True)
    if centrado:
        etiqueta.setAlignment(Qt.AlignHCenter)
    return etiqueta


class Paso(QWidget):
    """Un paso del tutorial. El tutorial le avisa al entrar y salir, y le pasa lo que llega de
    la cámara solo mientras está a la vista."""

    clave = ""
    usa_camara = False
    pie = None   # un botón propio que el armazón pone en el pie, entre «Atrás» y el principal

    def __init__(self, tutorial):
        super().__init__()
        self.tutorial = tutorial
        self.config = tutorial.config

    # ---------- Para las subclases ----------

    def al_entrar(self):
        """Al ponerse a la vista."""

    def al_salir(self):
        """Al dejar de verse (otro paso o tutorial cerrado)."""

    def pie_visible(self):
        return self.pie is not None

    def texto_siguiente(self):
        """(texto, icono) del botón principal, o None para el de siempre."""
        return None

    def al_siguiente(self):
        """Al pulsar el botón principal. Devuelve False para quedarse en el paso."""
        return True

    def foco(self):
        """Lo que recibe el foco del teclado al entrar (None: el botón principal)."""
        return None

    def al_mano(self, datos, ahora):
        """Lectura de la mano de cada fotograma ({"lectura", "poses", ...} o None)."""

    def al_calidad(self, calidad):
        """Luz, contraluz y nitidez (una vez por segundo)."""

    def al_fotograma(self):
        """Ha llegado imagen de la cámara."""

    def al_error(self, mensaje):
        """La cámara ha fallado."""

    def al_cambiar_camara(self, encendida):
        """La cámara se ha encendido o apagado de verdad."""

    # ---------- Disposición ----------

    def con_camara(self, columna_ancho=None):
        """Disposición de dos columnas: la cámara (compartida, se mueve aquí al entrar) a la
        izquierda y una columna de textos a la derecha. Devuelve la capa de la columna."""
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, tokens.ESPACIO["s"], 0, tokens.ESPACIO["s"])
        capa.setSpacing(tokens.ESPACIO["xl"])
        self.ranura = QVBoxLayout()
        capa.addLayout(self.ranura, stretch=3)
        columna = QVBoxLayout()
        columna.setSpacing(tokens.ESPACIO["s"])
        contenedor = QWidget()
        contenedor.setLayout(columna)
        contenedor.setMinimumWidth(tokens.TUTORIAL["columna_minima"])
        contenedor.setMaximumWidth(columna_ancho or tokens.TUTORIAL["columna"])
        capa.addWidget(contenedor, stretch=2)
        return columna

    def columna(self):
        capa = QVBoxLayout(self)
        capa.setContentsMargins(tokens.ESPACIO["xs"], tokens.ESPACIO["s"], tokens.ESPACIO["xs"], tokens.ESPACIO["s"])
        capa.setSpacing(tokens.ESPACIO["s"])
        return capa
