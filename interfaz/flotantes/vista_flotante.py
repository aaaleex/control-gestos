"""Vista flotante: mini imagen de la cámara (con esqueleto de cristal) siempre encima,
mientras el reconocimiento está activo y está activada en Apariencia."""
from PySide6.QtWidgets import QVBoxLayout

from interfaz.componentes.vista_camara import VistaCamara
from interfaz.flotantes.comun import Flotante, colocar


class VistaFlotante(Flotante):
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
            colocar(self, interfaz["posicion_vista"])
            self.show()
        else:
            self.hide()
            self.imagen.apagar()

    def mostrar(self, imagen):
        if self.isVisible():
            self.imagen.mostrar(imagen)
