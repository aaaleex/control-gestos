"""Paso 5: aprende tus gestos con la cámara en directo. Una mini-lección con los gestos del perfil
elegido (siempre uno quieto y uno de movimiento), reconocidos con el mismo detector que el
programa (servicios/tutorial.Curso). Para cada uno: una mano que enseña cómo se hace, el anillo
de progreso sobre la cámara al mantener la pose, una pista concreta si no sale y, al
conseguirlo, una celebración breve (y el sonido, si lo tienes activado). Sin relojes propios:
todo avanza con los fotogramas que ya llegan."""
import time

from PySide6.QtCore import Qt, QTimer

from interfaz.componentes.controles import Boton
from interfaz.componentes.fila_estado import FilaEstado
from interfaz.componentes.mano_demo import ManoDemo
from interfaz.idioma import tr
from interfaz.tema import tokens
from interfaz.tema.iconos import icono_de_gesto
from servicios import tutorial as logica

from interfaz.superposiciones.tutorial.base import Paso, texto


class PasoGestos(Paso):
    clave = "gestos"
    usa_camara = True

    def __init__(self, tutorial):
        super().__init__(tutorial)
        columna = self.con_camara()
        self.cuenta = texto("", "tenue")
        columna.addWidget(self.cuenta)
        self.titulo = texto("", "titulo_seccion")
        columna.addWidget(self.titulo)
        self.tipo = texto("", "secundario")
        columna.addWidget(self.tipo)
        self.mano = ManoDemo(self.config.get("modo_pantalla"))
        columna.addWidget(self.mano)
        self.como = texto("")
        columna.addWidget(self.como)
        self.estado = FilaEstado("", "espera")
        columna.addWidget(self.estado)
        columna.addStretch(1)
        self.saltar = Boton(tr("Saltar este gesto"), "chevron-right", "boton_plano")
        self.saltar.poner_icono_a_la_derecha()
        self.saltar.clicked.connect(lambda: self._siguiente(saltar=True))
        columna.addWidget(self.saltar, alignment=Qt.AlignLeft)
        columna.addWidget(texto(tr("Sirven con cualquier mano. En «Gestos» puedes elegir una para cada gesto."),
                                "tenue"))
        self.curso = None
        self.perfil = None
        self.celebrando = False
        self.saltar_destacado = None

    # ---------- Entrar ----------

    def al_entrar(self):
        ahora = time.monotonic()
        if self.curso is None or self.perfil != self.tutorial.perfil:
            self.perfil = self.tutorial.perfil
            gestos = logica.lecciones_de(self.perfil, self.config)
            self.curso = logica.Curso(gestos, self.config["deteccion"], ahora, self.tutorial.aprendidos)
            if self.curso.terminado:   # ya se habían aprendido todos: se repasan desde el principio
                self.curso.ir_a(0, ahora)
        elif self.curso.leccion is not None:
            self.curso.leccion.reiniciar(ahora)
        self.celebrando = False
        self._mostrar()

    def al_salir(self):
        self.tutorial.camara.poner_gesto(None)

    def reiniciar(self):
        """Otro perfil o «Practicar gestos»: la lección vuelve a empezar."""
        self.curso = None

    def foco(self):
        return None

    # ---------- Mostrar ----------

    def _mostrar(self):
        self.tutorial.camara.poner_gesto(None)
        if self.curso.terminado:
            self.cuenta.setText(tr("{n} de {total}", n=len(self.curso.gestos), total=len(self.curso.gestos)))
            self.titulo.setText(tr("¡Ya sabes hacerlos!"))
            self.tipo.setText("")
            self.como.setText(tr("Ahora vas a ver qué pasaría en tu PC con cada uno."))
            self.estado.poner(tr("Lección terminada"), "bien")
            self.saltar.hide()
            return
        gesto = self.curso.actual
        total = len(self.curso.gestos)
        self.cuenta.setText(tr("Gesto {n} de {total}", n=self.curso.indice + 1, total=total))
        self.titulo.setText(tr(logica.NOMBRES_CORTOS.get(gesto["id"], gesto["nombre"])))
        if logica.es_estatico(gesto):
            self.tipo.setText(tr("Gesto quieto: haz la pose y mantenla hasta que el anillo se llene."))
        else:
            self.tipo.setText(tr("Gesto de movimiento: un golpe de mano, ni lento ni corto."))
        self.mano.poner_gesto(gesto)
        self.mano.setAccessibleName(self.titulo.text())
        self.como.setText(tr(logica.como_se_hace(gesto)))
        self.estado.poner(tr("Tu turno: hazlo delante de la cámara"), "espera")
        self.saltar.show()
        self._destacar_saltar(False)

    def _destacar_saltar(self, destacar):
        if destacar != self.saltar_destacado:
            self.saltar_destacado = destacar
            self.saltar.setObjectName("" if destacar else "boton_plano")
            self.saltar.style().unpolish(self.saltar)
            self.saltar.style().polish(self.saltar)

    # ---------- Lo que llega de la cámara ----------

    def al_mano(self, datos, ahora):
        if self.curso is None or self.curso.terminado or self.celebrando:
            return
        lectura = datos["lectura"] if datos else None
        poses = datos["poses"] if datos else {}
        if self.curso.actualizar(lectura, poses, ahora):
            self._conseguido()
            return
        leccion = self.curso.leccion
        gesto = self.curso.actual
        nombre = tr(logica.NOMBRES_CORTOS.get(gesto["id"], gesto["nombre"]))
        if leccion.progreso > 0.02:
            self.tutorial.camara.poner_gesto(nombre, icono_de_gesto(gesto), leccion.progreso)
        else:
            self.tutorial.camara.poner_gesto(None)
        if leccion.pista:
            self.estado.poner(tr(logica.PISTAS[leccion.pista]), "aviso")
        elif leccion.progreso > 0.02:
            self.estado.poner(tr("¡Eso es! Sigue así…"), "info")
        self._destacar_saltar(leccion.ofrecer_saltar(ahora))

    def _conseguido(self):
        self.celebrando = True
        gesto = self.curso.actual
        self.tutorial.camara.poner_gesto(tr("¡Conseguido!"), "circle-check", 1.0)
        self.estado.poner(tr("¡Conseguido!"), "bien")
        self.mano.celebrar()
        self.tutorial.sonar()
        self.tutorial.aprendido(gesto["id"])
        indice = self.curso.indice
        QTimer.singleShot(tokens.ESPERA["siguiente_gesto"], lambda: self._tras_celebrar(indice))

    def _tras_celebrar(self, indice):
        if self.curso is None or self.curso.indice != indice or not self.isVisible():
            self.celebrando = False
            return
        self._siguiente()

    def _siguiente(self, saltar=False):
        self.celebrando = False
        self.curso.siguiente(time.monotonic(), saltar=saltar)
        self._mostrar()
        if self.curso.terminado:
            self.tutorial.avanzar_solo(self.clave)
