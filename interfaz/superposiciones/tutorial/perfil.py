"""Paso 4: para qué lo vas a usar (el perfil), ANTES de practicar: la lección y el escenario de
prueba se adaptan a lo elegido. Aquí solo se elige; el perfil se aplica de verdad al pulsar
«Activarlo de verdad» (o al terminar, si no hubo prueba)."""
from PySide6.QtWidgets import QGridLayout

from interfaz.componentes.tarjeta_perfil import TarjetaPerfil
from interfaz.idioma import tr
from interfaz.tema import tokens
from interfaz.tema.iconos import icono_de_gesto
from nucleo.config import buscar_gesto
from servicios import tutorial as logica
from servicios.presets import PRESETS

from interfaz.superposiciones.tutorial.base import Paso, texto

GESTOS_POR_TARJETA = 3
NINGUNO = {"nombre": "Dejarlo como está", "icono": "check", "descripcion": "No cambia tus gestos. Practicas "
           "con el pulgar arriba y deslizando."}


class PasoPerfil(Paso):
    clave = "perfil"

    def __init__(self, tutorial):
        super().__init__(tutorial)
        capa = self.columna()
        capa.addWidget(texto(tr("¿Para qué lo vas a usar?"), "titulo_seccion"))
        capa.addWidget(texto(tr("Elige uno y practicarás sus gestos. No cambia nada hasta que lo actives.")))
        rejilla = QGridLayout()
        rejilla.setSpacing(tokens.ESPACIO["m"])
        self.tarjetas = {}
        opciones = list(PRESETS.items()) + [("ninguno", NINGUNO)]
        for i, (clave, preset) in enumerate(opciones):
            tarjeta = TarjetaPerfil(preset["icono"], tr(preset["nombre"]), tr(preset["descripcion"]),
                                    self._gestos(clave))
            tarjeta.clicked.connect(lambda _=False, c=clave: self._elegir(c))
            rejilla.addWidget(tarjeta, i // 2, i % 2)
            self.tarjetas[clave] = tarjeta
        capa.addLayout(rejilla)
        capa.addStretch(1)
        capa.addWidget(texto(tr("Podrás cambiar cada gesto cuando quieras en «Gestos»."), "tenue"))

    def _gestos(self, clave):
        resultado = []
        for gesto_id in logica.LECCIONES.get(clave, [])[:GESTOS_POR_TARJETA]:
            gesto = buscar_gesto(self.config, gesto_id)
            if gesto is not None:
                resultado.append((icono_de_gesto(gesto), tr(logica.NOMBRES_CORTOS.get(gesto_id, gesto["nombre"]))))
        return resultado

    def al_entrar(self):
        self.tarjetas[self.tutorial.perfil].setChecked(True)

    def foco(self):
        return self.tarjetas[self.tutorial.perfil]

    def _elegir(self, clave):
        if clave != self.tutorial.perfil:
            self.tutorial.perfil = clave
            self.tutorial.perfil_cambiado()
