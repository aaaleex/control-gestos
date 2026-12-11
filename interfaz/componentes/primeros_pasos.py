"""Tarjeta «Primeros pasos» de Inicio: tres cosas por hacer tras el tutorial, que se marcan
solas al hacerlas (servicios/tutorial.py). Se puede cerrar; al completarla, felicita un momento
y desaparece para siempre. No tiene relojes propios: solo cambia cuando se le avisa."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel

from interfaz.componentes.controles import Boton
from interfaz.componentes.panel import TituloTarjeta, panel_con_capa
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.idioma import tr
from servicios import tutorial

DESTINOS = {"probar_gesto": "inicio", "crear_gesto": "crear", "estadisticas": "estadisticas"}


class TarjetaPrimerosPasos:
    """Envuelve el panel (se coloca con .panel) y lo mantiene al día con la configuración."""

    def __init__(self, config, ir_a, cerrada, visible_cambiado=None):
        self.config = config
        self.visible_cambiado = visible_cambiado or (lambda visible: None)   # Inicio le hace sitio
        self.ir_a = ir_a           # función(clave de pantalla)
        self.cerrada = cerrada     # función(): el usuario la ha cerrado
        self.panel, capa = panel_con_capa(espacio=tokens.ESPACIO["xs"])
        cabecera = QHBoxLayout()
        cabecera.addWidget(TituloTarjeta(tr("Primeros pasos")), stretch=1)
        self.cuenta = QLabel(objectName="tenue")
        cabecera.addWidget(self.cuenta)
        cerrar = Boton("", "x", "boton_icono", ayuda=tr("Ocultar los primeros pasos"))
        cerrar.setAccessibleName(tr("Ocultar los primeros pasos"))
        cerrar.clicked.connect(self._cerrar)
        cabecera.addWidget(cerrar)
        capa.addLayout(cabecera)
        self.filas = {}
        for clave, texto, _icono in tutorial.PRIMEROS_PASOS:
            fila = Boton(tr(texto), "chevron-right", "boton_plano")
            fila.setStyleSheet("text-align: left;")
            fila.clicked.connect(lambda _=False, c=clave: self.ir_a(DESTINOS[c]))
            capa.addWidget(fila)
            self.filas[clave] = fila
        self.felicitar = QLabel(tr("¡Todo hecho! Ya sabes lo básico."), objectName="nombre_fila")
        self.felicitar.hide()
        capa.addWidget(self.felicitar)
        TEMA.registrar(self.panel)
        self.actualizar()

    def actualizar(self, recien_completada=False):
        datos = tutorial.primeros_pasos(self.config["interfaz"])
        hechos = set(datos["hechos"])
        for clave, fila in self.filas.items():
            hecho = clave in hechos
            fila.poner_icono("circle-check" if hecho else "chevron-right")
            fila.setEnabled(not hecho)
            texto = dict((c, t) for c, t, _ in tutorial.PRIMEROS_PASOS)[clave]
            fila.setAccessibleName(tr(texto) + (" · " + tr("hecho") if hecho else ""))
        self.cuenta.setText(tr("{hechos} de {total}", hechos=len(hechos), total=len(self.filas)))
        if recien_completada:
            self.felicitar.show()
            QTimer.singleShot(tokens.ESPERA["avance"] * 2, lambda: self._poner_visible(False))
            return
        self._poner_visible(datos["visible"])

    def _poner_visible(self, visible):
        self.panel.setVisible(visible)
        self.visible_cambiado(visible)

    def _cerrar(self):
        self._poner_visible(False)
        self.cerrada()

