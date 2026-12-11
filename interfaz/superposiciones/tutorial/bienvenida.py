"""Paso 1: la promesa, una mano que la enseña y la privacidad. Si se dejó a medias, ofrece
seguir donde se quedó."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel

from interfaz.componentes.controles import Boton
from interfaz.componentes.mano_demo import ManoDemo, guion_bienvenida
from interfaz.componentes.panel import panel_con_capa
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.idioma import tr
from servicios import tutorial as logica

from interfaz.superposiciones.tutorial.base import Paso, texto


class PasoBienvenida(Paso):
    clave = "bienvenida"
    continuar = Signal(str)   # el paso donde se dejó

    def __init__(self, tutorial):
        super().__init__(tutorial)
        capa = self.columna()
        capa.addStretch(1)
        self.mano = ManoDemo(self.config.get("modo_pantalla"), tokens.TUTORIAL["mano_bienvenida"],
                             tr("Una mano hace un pulgar arriba y luego se desliza"))
        self.mano.poner(guion_bienvenida())
        capa.addWidget(self.mano)
        capa.addWidget(texto(tr("Controla tu PC con gestos de la mano"), "titulo_seccion", centrado=True))
        capa.addWidget(texto(tr("Haces un gesto delante de la cámara y tu PC responde: el volumen, la música, "
                                "las diapositivas…"), centrado=True))
        privacidad = QHBoxLayout()
        privacidad.addStretch(1)
        self.candado = QLabel()
        privacidad.addWidget(self.candado)
        aviso = QLabel(tr("Todo pasa en tu PC. Nunca se guarda ni se envía ninguna imagen."), objectName="tenue")
        privacidad.addWidget(aviso)
        privacidad.addStretch(1)
        capa.addLayout(privacidad)
        self.reanudar, fila = panel_con_capa(espacio=tokens.ESPACIO["s"], sombra=False)
        dentro = QHBoxLayout()
        self.texto_reanudar = texto("", "nombre_fila")
        dentro.addWidget(self.texto_reanudar, stretch=1)
        self.boton_reanudar = Boton(tr("Seguir donde lo dejé"), "chevron-right", "boton_principal")
        self.boton_reanudar.poner_icono_a_la_derecha()
        self.boton_reanudar.clicked.connect(lambda: self.continuar.emit(self.paso_guardado))
        dentro.addWidget(self.boton_reanudar)
        fila.addLayout(dentro)
        self.reanudar.hide()
        capa.addSpacing(tokens.ESPACIO["s"])
        capa.addWidget(self.reanudar, alignment=Qt.AlignHCenter)
        capa.addStretch(1)
        self.paso_guardado = ""
        TEMA.registrar(self)
        self.aplicar_tema()

    def aplicar_tema(self):
        self.candado.setPixmap(pixmap("lock", TEMA.c["tenue"], tokens.TUTORIAL["icono_gesto"]))

    def al_entrar(self):
        interfaz = self.config["interfaz"]
        self.paso_guardado = logica.progreso(interfaz)["paso"] if logica.se_puede_reanudar(interfaz) else ""
        if self.paso_guardado:
            nombre = dict(logica.PASOS)[self.paso_guardado]
            self.texto_reanudar.setText(tr("Lo dejaste en «{paso}».", paso=tr(nombre)))
        self.reanudar.setVisible(bool(self.paso_guardado))

    def texto_siguiente(self):
        return (tr("Empezar de nuevo") if self.paso_guardado else tr("Empezar"), "chevron-right")

    def foco(self):
        return self.boton_reanudar if self.paso_guardado else None
