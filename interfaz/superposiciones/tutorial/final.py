"""Paso 8: listo. Resumen de lo conseguido y qué hacer después. El botón principal es «Empezar a
usarlo» (deja el reconocimiento encendido) o «Terminar» si no hay cámara."""
from PySide6.QtWidgets import QHBoxLayout

from interfaz.componentes.controles import Boton
from interfaz.componentes.fila_estado import FilaEstado
from interfaz.componentes.mano_demo import ManoDemo, guion_pose
from interfaz.idioma import tr, trn
from interfaz.tema import tokens
from servicios.presets import PRESETS

from interfaz.superposiciones.tutorial.base import Paso, texto

SUGERENCIAS = [("crear", "Crear tu propio gesto", "plus"), ("practica", "Jugar a practicar", "gamepad-2"),
               ("apariencia", "Cambiar el aspecto", "palette")]


class PasoFinal(Paso):
    clave = "final"

    def __init__(self, tutorial):
        super().__init__(tutorial)
        capa = self.columna()
        capa.addStretch(1)
        self.mano = ManoDemo(self.config.get("modo_pantalla"), tokens.TUTORIAL["mano_demo"],
                             tr("Una mano hace un pulgar arriba"))
        self.mano.poner(guion_pose("pulgar_arriba"))
        capa.addWidget(self.mano)
        self.titulo = texto(tr("¡Listo! Ya sabes lo básico"), "titulo_seccion", centrado=True)
        capa.addWidget(self.titulo)
        resumen = QHBoxLayout()
        resumen.setSpacing(tokens.ESPACIO["xl"])
        resumen.addStretch(1)
        self.fila_camara = FilaEstado()
        self.fila_gestos = FilaEstado()
        self.fila_perfil = FilaEstado()
        for fila in (self.fila_camara, self.fila_gestos, self.fila_perfil):
            fila.texto.setWordWrap(False)
            resumen.addWidget(fila)
        resumen.addStretch(1)
        capa.addLayout(resumen)
        capa.addSpacing(tokens.ESPACIO["m"])
        capa.addWidget(texto(tr("Y ahora, si quieres:"), "secundario", centrado=True))
        botones = QHBoxLayout()
        botones.setSpacing(tokens.ESPACIO["s"])
        botones.addStretch(1)
        self.sugerencias = []
        for destino, nombre, icono in SUGERENCIAS:
            boton = Boton(tr(nombre), icono)
            boton.clicked.connect(lambda _=False, d=destino: self.tutorial.terminar(destino=d))
            botones.addWidget(boton)
            self.sugerencias.append(boton)
        botones.addStretch(1)
        capa.addLayout(botones)
        capa.addWidget(texto(tr("En Inicio tienes una lista de primeros pasos que se marca sola."), "tenue",
                             centrado=True))
        capa.addWidget(texto(tr("Los gestos sirven con cualquier mano; en «Gestos» puedes elegir una para cada uno."),
                             "tenue", centrado=True))
        capa.addStretch(1)

    def al_entrar(self):
        t = self.tutorial
        if not self._con_camara():
            self.fila_camara.poner(tr("Sin cámara por ahora"), "aviso")
        else:
            self.fila_camara.poner(tr("Cámara lista"), "bien")
        n = len(t.aprendidos)
        self.fila_gestos.poner(trn("1 gesto aprendido", "{n} gestos aprendidos", n) if n else
                               tr("Gestos por practicar"), "bien" if n else "info")
        if t.perfil in PRESETS:
            self.fila_perfil.poner(tr("Perfil «{perfil}»", perfil=tr(PRESETS[t.perfil]["nombre"])), "bien")
        else:
            self.fila_perfil.poner(tr("Tus gestos, como estaban"), "info")

    def _con_camara(self):
        return self.tutorial.camara_probada and not self.tutorial.sin_camara

    def texto_siguiente(self):
        if not self._con_camara():
            return tr("Terminar"), "check"
        return tr("Empezar a usarlo"), "power"

    def al_siguiente(self):
        self.tutorial.terminar(empezar=self._con_camara())
        return False
