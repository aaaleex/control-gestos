"""Pantalla Acerca de: versión, sistema, licencias de las librerías y enlaces al registro de
errores y a la carpeta de datos."""
import os
import platform
from importlib import metadata

from PySide6 import __version__ as version_pyside
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from interfaz.componentes.controles import Boton
from interfaz.componentes.formulario import pagina_con_scroll
from interfaz.componentes.panel import panel_con_capa
from interfaz.idioma import tr
from interfaz.tema import sistema
from interfaz.tema.estado import TEMA
from interfaz.tema.logo import pixmap_logo

# (librería, paquete para saber la versión, licencia, para qué se usa)
LIBRERIAS = [
    ("PySide6 (Qt)", "PySide6", "LGPL-3.0", "Ventanas y controles"),
    ("PySideSix-Frameless-Window", "PySideSix-Frameless-Window", "LGPL-3.0", "Ventana sin marco con cristal"),
    ("MediaPipe", "mediapipe", "Apache-2.0", "Reconocer la mano"),
    ("OpenCV", "opencv-contrib-python", "Apache-2.0", "Leer la cámara"),
    ("NumPy", "numpy", "BSD-3-Clause", "Cálculos"),
    ("pynput", "pynput", "LGPL-3.0", "Teclas, ratón y atajos"),
    ("pywin32", "pywin32", "PSF-2.0", "Windows"),
    ("Pillow", "pillow", "MIT-CMU", "Imágenes"),
    ("Lucide (iconos)", None, "ISC", "Iconos de línea"),
]


def version_de(paquete):
    if paquete is None:
        return "—"
    try:
        return metadata.version(paquete)
    except metadata.PackageNotFoundError:
        return "—"


class PantallaAcerca(QWidget):
    pedir_tutorial = Signal()

    def __init__(self, version, carpeta_datos, ruta_log, info_fondo=lambda: ""):
        super().__init__()
        self.carpeta_datos, self.ruta_log, self.info_fondo = carpeta_datos, ruta_log, info_fondo
        pagina, capa = pagina_con_scroll(tr("Acerca de"), tr("Controla tu PC con gestos de la mano"))
        capa.ANCHO_DOS_COLUMNAS = 10 ** 6   # una sola columna: la tabla de licencias es ancha
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)
        TEMA.registrar(self)

        panel, c = panel_con_capa(titulo="control-gestos")
        fila = QHBoxLayout()
        self.logo = QLabel()
        fila.addWidget(self.logo)
        textos = QVBoxLayout()
        textos.addWidget(QLabel(tr("Versión {v}", v=version), objectName="titulo_seccion"))
        self.sistema = QLabel(objectName="secundario")
        self.sistema.setWordWrap(True)
        textos.addWidget(self.sistema)
        fila.addLayout(textos, stretch=1)
        c.addLayout(fila)
        privacidad = QLabel(tr("🔒  Todo se procesa en tu PC. Nunca se guarda ni se envía ninguna imagen de la cámara."),
                            objectName="secundario")
        privacidad.setWordWrap(True)
        c.addWidget(privacidad)
        botones = QHBoxLayout()
        registro = Boton(tr("Abrir el registro de errores"), "file-text")
        registro.clicked.connect(lambda: self._abrir(self.ruta_log))
        datos = Boton(tr("Abrir la carpeta de datos"), "folder")
        datos.clicked.connect(lambda: self._abrir(self.carpeta_datos))
        tutorial = Boton(tr("Ver el tutorial"), "circle-help")
        tutorial.clicked.connect(self.pedir_tutorial)
        for b in (registro, datos, tutorial):
            botones.addWidget(b)
        botones.addStretch(1)
        c.addLayout(botones)
        self.texto_abrir = QLabel(objectName="tenue")
        c.addWidget(self.texto_abrir)
        capa.addWidget(panel)

        panel, c = panel_con_capa(titulo=tr("Licencias"))
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(18)
        rejilla.setVerticalSpacing(6)
        for i, (nombre, paquete, licencia, uso) in enumerate(LIBRERIAS):
            rejilla.addWidget(QLabel(nombre, objectName="nombre_fila"), i, 0)
            rejilla.addWidget(QLabel(version_de(paquete), objectName="secundario"), i, 1)
            rejilla.addWidget(QLabel(licencia, objectName="secundario"), i, 2)
            rejilla.addWidget(QLabel(tr(uso), objectName="tenue"), i, 3)
        rejilla.setColumnStretch(3, 1)
        c.addLayout(rejilla)
        nota = QLabel(tr("Cada librería conserva su licencia. El código de control-gestos es tuyo para usarlo y "
                         "modificarlo; los iconos son de Lucide (licencia ISC, ver interfaz/tema/iconos)."),
                      objectName="tenue")
        nota.setWordWrap(True)
        c.addWidget(nota)
        capa.addWidget(panel)
        self.aplicar_tema()

    def aplicar_tema(self):
        self.logo.setPixmap(pixmap_logo(56, self.devicePixelRatioF()))
        self.sistema.setText(
            f"{sistema.nombre_windows()} · Python {platform.python_version()} · Qt {version_pyside}<br>"
            + tr("Fondo en uso: {fondo}", fondo=tr(self.info_fondo() or "—")))
        self.sistema.setTextFormat(Qt.RichText)

    def showEvent(self, e):
        super().showEvent(e)
        self.aplicar_tema()

    def _abrir(self, ruta):
        try:
            os.startfile(str(ruta))   # se abre con el programa de Windows (Bloc de notas, Explorador...)
            self.texto_abrir.setText("")
        except OSError as error:
            self.texto_abrir.setText(tr("No se ha podido abrir: {error}", error=error))
