"""Paso 6: pruébalo de verdad, sin riesgo. Se reconocen todos los gestos del perfil a la vez,
con sus pausas y repeticiones reales, pero NO se ejecuta nada: un escenario dibujado enseña lo
que pasaría en el PC (volumen, canciones, diapositivas o ventanas). Termina con «Activarlo de
verdad», que aplica el perfil elegido."""
from PySide6.QtWidgets import QGridLayout, QLabel

from interfaz.componentes.escenario_simulado import EscenarioSimulado
from interfaz.componentes.fila_estado import FilaEstado
from interfaz.idioma import nombre_accion, tr
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono_de_gesto, pixmap
from nucleo.config import buscar_gesto
from servicios import tutorial as logica
from servicios.presets import PRESETS

from interfaz.superposiciones.tutorial.base import Paso, texto

GESTOS_EN_LISTA = 4


def gestos_del_perfil(perfil, config):
    """Copias de los gestos del perfil con la acción que tendrán al activarlo."""
    if perfil not in PRESETS:
        return logica.lecciones_de(perfil, config)
    gestos = []
    for gesto_id, accion in PRESETS[perfil]["gestos"].items():
        gesto = buscar_gesto(config, gesto_id)
        if gesto is None:
            continue
        copia = logica.copia_para_practicar(gesto)
        if accion is not None:
            copia["accion"] = dict(accion)
        gestos.append(copia)
    return gestos


class PasoPrueba(Paso):
    clave = "prueba"
    usa_camara = True

    def __init__(self, tutorial):
        super().__init__(tutorial)
        columna = self.con_camara(tokens.TUTORIAL["columna_ancha"])
        columna.addWidget(texto(tr("Pruébalo sin riesgo"), "titulo_seccion"))
        columna.addWidget(texto(tr("Haz tus gestos: aquí ves lo que pasaría en tu PC. De momento no se toca nada.")))
        self.escenario = EscenarioSimulado()
        columna.addWidget(self.escenario, stretch=1)
        self.ultimo = FilaEstado(tr("Esperando un gesto…"), "espera")
        columna.addWidget(self.ultimo)
        self.escenario.cambiado.connect(lambda t: self.ultimo.poner(t, "bien"))
        self.lista = QGridLayout()
        self.lista.setHorizontalSpacing(tokens.ESPACIO["s"])
        self.lista.setVerticalSpacing(tokens.ESPACIO["xs"])
        columna.addLayout(self.lista)
        self.iconos = []
        self.reconocedor = None
        self.perfil = None
        TEMA.registrar(self)

    def aplicar_tema(self):
        for etiqueta, icono in self.iconos:
            etiqueta.setPixmap(pixmap(icono, TEMA.c["secundario"], tokens.TUTORIAL["icono_gesto"]))

    def al_entrar(self):
        if self.reconocedor is None or self.perfil != self.tutorial.perfil:
            self.perfil = self.tutorial.perfil
            gestos = gestos_del_perfil(self.perfil, self.config)
            self.reconocedor = logica.Escenario(gestos, self.config["deteccion"])
            self.escenario.poner_tipo(logica.ESCENARIOS.get(self.perfil, "musica"))
            self._rellenar_lista(gestos)
        self.ultimo.poner(tr("Esperando un gesto…"), "espera")

    def al_salir(self):
        self.tutorial.camara.poner_gesto(None)

    def _rellenar_lista(self, gestos):
        while self.lista.count():
            hijo = self.lista.takeAt(0).widget()
            if hijo is not None:
                hijo.deleteLater()
        self.iconos = []
        for fila, gesto in enumerate(gestos[:GESTOS_EN_LISTA]):
            icono = QLabel()
            self.iconos.append((icono, icono_de_gesto(gesto)))
            nombre = texto(tr(logica.NOMBRES_CORTOS.get(gesto["id"], gesto["nombre"])), "nombre_fila")
            accion = texto(nombre_accion(gesto["accion"]), "secundario")
            self.lista.addWidget(icono, fila, 0)
            self.lista.addWidget(nombre, fila, 1)
            self.lista.addWidget(accion, fila, 2)
        self.lista.setColumnStretch(2, 1)
        self.aplicar_tema()

    def texto_siguiente(self):
        if self.tutorial.perfil in PRESETS:
            return tr("Activarlo de verdad"), "zap"
        return None

    def al_siguiente(self):
        self.tutorial.activar_perfil()
        return True

    def al_mano(self, datos, ahora):
        if self.reconocedor is None:
            return
        lectura = datos["lectura"] if datos else None
        poses = datos["poses"] if datos else {}
        for gesto in self.reconocedor.actualizar(lectura, poses, ahora):
            if gesto is not None:
                self.escenario.hacer(gesto["accion"])
                self.tutorial.camara.poner_gesto(tr(logica.NOMBRES_CORTOS.get(gesto["id"], gesto["nombre"])),
                                                 icono_de_gesto(gesto), 1.0)
