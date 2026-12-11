"""Paso 3: luz y distancia, con dos medidores y el contorno de una mano sobre la cámara. Cuando
las dos cosas llevan un momento bien (servicios/tutorial.Estabilidad), avanza solo. Usa la
medida de luz que ya hace el hilo de la cámara (una vez por segundo) y la de distancia del
modo pantalla: no añade trabajo."""
from interfaz.componentes.fila_estado import FilaEstado
from interfaz.componentes.medidores import Medidor
from interfaz.idioma import tr
from servicios import tutorial as logica

from interfaz.superposiciones.tutorial.base import Paso, texto

TEXTOS_LUZ = {
    None: "Midiendo la luz…",
    "bien": "Hay luz suficiente",
    "oscura": "Poca luz: enciende una lámpara o acércate a una ventana",
    "quemada": "Demasiada luz: aparta la cámara del sol o de la lámpara",
    "contraluz": "Tienes la luz detrás: ponte de cara a ella",
}
TEXTOS_DISTANCIA = {
    "sin_mano": "Pon la mano abierta dentro del contorno",
    "lejos": "Acércate un poco más a la cámara",
    "cerca": "Aléjate un poco: la mano casi no cabe",
    "cortada": "Centra la mano: se sale de la imagen",
    "bien": "Buena distancia",
}


class PasoLuz(Paso):
    clave = "luz"
    usa_camara = True

    def __init__(self, tutorial):
        super().__init__(tutorial)
        columna = self.con_camara()
        columna.addWidget(texto(tr("Luz y distancia"), "titulo_seccion"))
        columna.addWidget(texto(tr("Pon la mano abierta dentro del contorno, a la altura del pecho.")))
        luz_desde, luz_hasta = logica.zonas_luz()
        self.luz = Medidor("sun", tr("Luz"), (luz_desde, luz_hasta), (tr("Oscura"), tr("Bien"), tr("Demasiada")))
        columna.addWidget(self.luz)
        cerca_desde, cerca_hasta = logica.zonas_distancia()
        self.distancia = Medidor("hand", tr("Distancia"), (cerca_desde, cerca_hasta),
                                 (tr("Lejos"), tr("Bien"), tr("Cerca")))
        columna.addWidget(self.distancia)
        self.listo = FilaEstado("", "espera")
        self.listo.hide()
        columna.addWidget(self.listo)
        columna.addStretch(1)
        columna.addWidget(texto(tr("Seguirás solo cuando todo esté bien. Si tienes prisa, pulsa «Siguiente»."),
                                "tenue"))
        self.estable = logica.Estabilidad()
        self.estado_luz = None
        self.estado_distancia = "sin_mano"
        self.hecho = False

    def al_entrar(self):
        self.estable.reiniciar()
        self.hecho = False
        self.listo.hide()
        self.luz.poner(None, None, tr(TEXTOS_LUZ[None]))
        self.distancia.poner(None, None, tr(TEXTOS_DISTANCIA["sin_mano"]))
        self.tutorial.camara.poner_guia("espera")

    def al_salir(self):
        self.tutorial.camara.poner_guia(None)

    def al_calidad(self, calidad):
        estado, nivel = logica.estado_luz(calidad)
        self.estado_luz = estado
        self.luz.poner(nivel, estado == "bien" if estado else None, tr(TEXTOS_LUZ[estado]))

    def al_mano(self, datos, ahora):
        lectura = datos["lectura"] if datos else None
        estado, posicion = logica.estado_distancia(lectura)
        self.estado_distancia = estado
        self.distancia.poner(posicion if lectura else None, estado == "bien" if lectura else None,
                             tr(TEXTOS_DISTANCIA[estado]))
        # Sin medida de luz aún (llega una vez por segundo) no se bloquea: cuenta como bien
        luz_bien = self.estado_luz in (None, "bien")
        todo_bien = estado == "bien" and luz_bien
        self.tutorial.camara.poner_guia("bien" if todo_bien else ("espera" if estado == "sin_mano" else "mal"))
        if self.hecho:
            return
        if self.estable.actualizar(todo_bien, ahora):
            self.hecho = True
            self.listo.poner(tr("¡Perfecto! Seguimos…"), "bien")
            self.listo.show()
            self.tutorial.avanzar_solo(self.clave)
