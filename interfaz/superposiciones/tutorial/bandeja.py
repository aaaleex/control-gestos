"""Paso 7: dónde vive la app. El icono junto al reloj (y qué hacer si Windows lo esconde en los
iconos ocultos), los atajos principales como teclas y que cerrar la ventana no la cierra."""
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel

from interfaz.componentes.bandeja_simulada import BandejaSimulada
from interfaz.componentes.controles import Boton
from interfaz.componentes.teclas import Teclas
from interfaz.idioma import tr
from interfaz.tema import tokens
from sistema import camara_windows
from sistema.atajos import legible

from interfaz.superposiciones.tutorial.base import Paso, texto

ATAJOS = [("activar_desactivar", "Activar o pausar el reconocimiento"), ("salir", "Cerrar control-gestos del todo")]


class PasoBandeja(Paso):
    clave = "bandeja"

    def __init__(self, tutorial):
        super().__init__(tutorial)
        capa = self.columna()
        capa.addWidget(texto(tr("Dónde vive control-gestos"), "titulo_seccion"))
        capa.addWidget(texto(tr("Funciona en segundo plano, con su icono junto al reloj. Cerrar la ventana no la "
                                "cierra: sigue ahí.")))
        capa.addWidget(BandejaSimulada())
        ayuda = QHBoxLayout()
        ayuda.setSpacing(tokens.ESPACIO["m"])
        ayuda.addWidget(texto(tr("¿No ves el icono? Windows lo guarda en la flecha ^ de los iconos ocultos. "
                                 "Arrástralo a la barra o actívalo aquí:"), "secundario"), stretch=1)
        boton = Boton(tr("Mostrar el icono en la barra de tareas"), "external-link")
        boton.clicked.connect(lambda: camara_windows.abrir(camara_windows.AJUSTES_BARRA_TAREAS))
        ayuda.addWidget(boton)
        capa.addLayout(ayuda)
        self.boton_barra = boton
        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(tokens.ESPACIO["l"])
        rejilla.setVerticalSpacing(tokens.ESPACIO["xs"])
        self.teclas = {}
        filas = [(clave, tr(nombre)) for clave, nombre in ATAJOS] + [("buscar", tr("Buscar cualquier cosa en la app"))]
        for fila, (clave, nombre) in enumerate(filas):
            teclas = Teclas()
            self.teclas[clave] = teclas
            rejilla.addWidget(teclas, fila, 0)
            etiqueta = QLabel(nombre, objectName="secundario")
            etiqueta.setWordWrap(True)
            rejilla.addWidget(etiqueta, fila, 1)
        rejilla.setColumnStretch(1, 1)
        capa.addLayout(rejilla)
        capa.addStretch(1)

    def al_entrar(self):
        atajos = self.config["atajos"]
        for clave, teclas in self.teclas.items():
            teclas.poner("Ctrl+K" if clave == "buscar" else legible(atajos.get(clave, "")))

    def foco(self):
        return None
