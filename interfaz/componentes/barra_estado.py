"""Barra de estado de la barra de título: cómo va el reconocimiento, si el modo pantalla está
activo y si la captura del escritorio (refracción del cristal) está en marcha.

Son «chips» pequeños: cada uno dice el estado con texto e icono (no solo con color), tiene
tooltip y nombre accesible, y al pulsarlo lleva a la página donde se cambia.
La píldora del reconocimiento sigue el estado real del motor (la aplicación se lo pasa con
`poner_camara`), el mismo que usan Inicio y la bandeja.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QWidget

from interfaz.componentes.controles import Boton
from interfaz.idioma import tr

ESTADOS = ("apagada", "iniciando", "activa", "pausada", "error")


def estado_camara(camara, fps=None):
    """(icono, texto, tooltip, estilo) de la píldora del reconocimiento.
    camara: "apagada", "iniciando", "activa" (reconoce y ejecuta), "pausada" (la cámara está
    encendida pero los gestos no ejecutan acciones) o "error"."""
    if camara == "activa":
        texto = tr("En vivo · {n} fps", n=f"{fps:.0f}") if fps else tr("En vivo")
        return "punto", texto, tr("Reconocimiento activo. Pulsa para ver el diagnóstico."), "chip_vivo"
    if camara == "pausada":
        return "camera-off", tr("Pausado"), tr("La cámara está encendida, pero los gestos no ejecutan acciones "
                                              "(creando un gesto, practicando o en el modo pantalla)."), "chip_estado"
    if camara == "iniciando":
        return ("hourglass", tr("Iniciando cámara…"), tr("Encendiendo la cámara y cargando el modelo de la mano."),
                "chip_estado")
    if camara == "error":
        return "triangle-alert", tr("Problema con la cámara"), tr("Pulsa para ver qué pasa y cómo arreglarlo."), "chip_estado"
    return "camera-off", tr("Cámara apagada"), tr("El reconocimiento está apagado. Actívalo en Inicio."), "chip_estado"


class BarraEstado(QWidget):
    ir_a = Signal(str)   # página a la que llevar al pulsar un chip

    def __init__(self, padre=None):
        super().__init__(padre)
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 0, 8, 0)
        capa.setSpacing(4)
        self.camara = "apagada"
        self.fps = None
        self.chip_camara = Boton("", "camera-off", "chip_estado")
        self.chip_camara.clicked.connect(lambda: self.ir_a.emit("inicio" if self.camara == "apagada" else "ajustes"))
        self.chip_modo = Boton(tr("Modo pantalla"), "mouse-pointer-2", "chip_estado")
        self.chip_modo.setToolTip(tr("El modo pantalla está activo: la mano mueve el ratón."))
        self.chip_modo.clicked.connect(lambda: self.ir_a.emit("pantalla"))
        self.chip_captura = Boton(tr("Captura en memoria"), "eye", "chip_estado")
        self.chip_captura.setToolTip(tr("La mano de cristal está capturando el recuadro de detrás de la mano para "
                                        "la refracción. Solo en memoria: nunca se guarda ni se envía. Pulsa para "
                                        "desactivarla en Ajustes."))
        self.chip_captura.clicked.connect(lambda: self.ir_a.emit("ajustes"))
        for chip in (self.chip_captura, self.chip_modo, self.chip_camara):
            capa.addWidget(chip)
        self.chip_modo.hide()
        self.chip_captura.hide()
        self._pintar_camara()

    def _pintar_camara(self):
        icono, texto, ayuda, estilo = estado_camara(self.camara, self.fps)
        if self.chip_camara.objectName() != estilo:
            self.chip_camara.setObjectName(estilo)
            self.chip_camara.style().unpolish(self.chip_camara)
            self.chip_camara.style().polish(self.chip_camara)
        self.chip_camara.setText(texto)
        self.chip_camara.poner_icono(icono)
        self.chip_camara.setToolTip(ayuda)
        self.chip_camara.setAccessibleName(tr("Estado del reconocimiento: {t}", t=texto))

    def poner_camara(self, estado):
        """Estado real del motor (uno de ESTADOS). Sin cambios, no hace nada."""
        if estado == self.camara:
            return
        self.camara = estado
        if estado != "activa":
            self.fps = None
        self._pintar_camara()

    def poner_fps(self, fps):
        """Fotogramas por segundo (llegan al ritmo de los textos de Inicio, tokens.FPS_TEXTOS)."""
        if self.camara != "activa" or not fps:
            return
        if self.fps is None or round(fps) != round(self.fps):
            self.fps = fps
            self._pintar_camara()

    def poner_modo(self, activo):
        self.chip_modo.setVisible(activo)

    def poner_captura(self, activa):
        self.chip_captura.setVisible(activa)
