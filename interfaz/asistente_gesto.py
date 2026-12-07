"""Asistente para crear (o regrabar) un gesto personalizado, en cuatro pasos:

  1. Datos:  nombre, tipo (pose, movimiento o secuencia de dos poses) y mano: izquierda,
     derecha, cualquiera o las dos a la vez (en las poses y movimientos grabados).
  2. Grabar: varias muestras (mínimo 5) con cuenta atrás, viendo en directo los puntos de la
     mano. En los movimientos, la grabación empieza sola al mover la mano y termina al
     pararla. Se avisa de las muestras que no se parecen a las demás (las secuencias se
     saltan este paso).
  3. Probar: parecido en directo con lo grabado, y en los movimientos la puntuación de
     FORMA y la de RECORRIDO por separado, cada una con su umbral (para ver cuál falla).
     Avisos si se parece a otro gesto.
  4. Acción: qué hace el gesto, y guardar.

Mientras esta página está abierta la aplicación no ejecuta ninguna acción.
Solo se guardan coordenadas de la mano, nunca imágenes.

Aspecto (rediseño Liquid Glass): indicador de pasos animado, paso a paso con transición,
cuenta atrás grande sobre la cámara y medidor circular de parecido en tiempo real.
La lógica de grabar, probar y guardar es la de siempre.
"""
import copy
import time

from PySide6.QtCore import QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from nucleo import acciones
from nucleo import config as configuracion
from motor import dos_manos
from motor import personalizados as pers
from motor.seguimiento import CONEXIONES
from motor.caracteristicas import etiqueta_principal
from motor.detector import SUPERA_MOVIMIENTO, umbral_pose
from interfaz.componentes.controles import Boton, Deslizador
from interfaz.componentes.esqueleto import color_mano
from interfaz.componentes.formulario import CasillaInterruptor, SelectorOpciones
from interfaz.componentes.panel import Panel, TituloTarjeta
from interfaz.componentes.pasos import IndicadorPasos, MedidorParecido, PildorasMuestras
from interfaz.componentes.pila_animada import PilaAnimada
from interfaz.componentes.vista_camara import VistaCamara
from interfaz.editor_accion import EditorAccion
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.idioma import tr

PASOS = ["Datos", "Grabar", "Probar", "Acción"]
TIPOS = {"pose": "Pose", "movimiento": "Movimiento", "secuencia": "Secuencia"}
DESCRIPCION_TIPOS = {"pose": "Mantener la mano en una forma (como un puño o unos cuernos).",
                     "movimiento": "Dibujar una trayectoria con la mano (un círculo, una Z...).",
                     "secuencia": "Una pose y luego otra (por ejemplo, palma abierta y después puño)."}
MANOS = {"cualquiera": "Cualquiera", "izquierda": "Izquierda", "derecha": "Derecha", "ambas": "Las dos a la vez"}
MUESTRAS_RECOMENDADAS = 5
MUESTRAS_MINIMAS = 5
SEGUNDOS_POSE = 0.6        # cuánto se graba de cada muestra de pose
SEGUNDOS_MOVIMIENTO = 4.0  # tiempo máximo para hacer el movimiento
SEGUNDOS_PARADA = 0.35     # mano quieta este tiempo después de moverse = fin del movimiento
DEDOS = {"pulgar": "pulgar", "indice": "índice", "corazon": "corazón", "anular": "anular", "menique": "meñique"}


def dibujar_muestra(muestra, tipo, color, color_borde=None, lado=92):
    """Miniatura de una muestra a partir de sus coordenadas (no hay imágenes guardadas):
    el esqueleto de la mano en las poses y la trayectoria en los movimientos."""
    imagen = QPixmap(lado, lado)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    if color_borde:
        p.setPen(QPen(QColor(color_borde), 5))
        p.drawRoundedRect(3, 3, lado - 6, lado - 6, 16, 16)
    # Qué se dibuja: [(puntos, color)]. Una mano: el esqueleto o el recorrido; dos manos, las
    # dos (la izquierda con su color, deshaciendo el reflejo con que se guarda su forma)
    if dos_manos.es_doble(muestra) and tipo == "pose":
        trazos = [([(-x - 1.6, y) for x, y, _ in muestra["izquierda"]], color_mano("izquierda")),
                  ([(x + 1.6, y) for x, y, _ in muestra["derecha"]], color)]
    elif dos_manos.es_doble(muestra):
        trazos = [([(p[0], p[1]) for p in muestra["recorrido"]], color_mano("izquierda")),
                  ([(p[2], p[3]) for p in muestra["recorrido"]], color)]
    else:
        if isinstance(muestra, dict):   # movimiento con forma de la mano: se dibuja el recorrido
            muestra = muestra["recorrido"]
        trazos = [([(x, y) for x, y, *_ in muestra], color)]
    puntos = [punto for trazo, _ in trazos for punto in trazo]
    xs, ys = [x for x, _ in puntos], [y for _, y in puntos]
    escala = (lado * 0.72) / max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def a_pixel(x, y):
        return QPointF(lado / 2 + (x - cx) * escala, lado / 2 + (y - cy) * escala)

    for trazo, color_trazo in trazos:
        if tipo == "pose":
            p.setPen(QPen(QColor(color_trazo), 3, Qt.SolidLine, Qt.RoundCap))
            for a, b in CONEXIONES:
                p.drawLine(a_pixel(*trazo[a]), a_pixel(*trazo[b]))
        else:
            p.setPen(QPen(QColor(color_trazo), 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for a, b in zip(trazo, trazo[1:]):
                p.drawLine(a_pixel(*a), a_pixel(*b))
            p.setBrush(QColor(color_trazo))
            p.drawEllipse(a_pixel(*trazo[-1]), 5, 5)  # dónde termina el movimiento
    p.end()
    return QIcon(imagen)


def tarjeta():
    marco = Panel()
    capa = QVBoxLayout(marco)
    capa.setContentsMargins(26, 20, 26, 20)
    capa.setSpacing(10)
    return marco, capa


class AsistenteGesto(QWidget):
    pedir_camara = Signal(bool)   # encender/apagar la cámara para grabar y probar
    guardado = Signal(str)        # id del gesto guardado
    pausar_atajos = Signal(bool)  # mientras se capturan teclas para la acción

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.editando = None       # gesto que se está regrabando (o None si es nuevo)
        self.muestras = []
        self.etiquetas = []        # pose que veía el reconocedor en cada muestra (para avisos)
        self.duraciones = []
        self.grabando = None       # None, "pose" o "movimiento"
        self.inicio_grabacion = 0.0
        self.recogido = []
        self.cuenta = 0
        self.seguidor = pers.Seguidor()
        self.seguidor_dos = dos_manos.SeguidorDos()  # gestos de las dos manos a la vez
        self.reconocido_hasta = 0.0
        self.umbrales_auto = None     # umbrales de forma y recorrido calculados con las muestras
        self.ultima_evaluacion = None
        self.temporizador = QTimer(interval=1000)
        self.temporizador.timeout.connect(self._tic_cuenta_atras)

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 6, 24, 20)
        capa.setSpacing(6)
        cabecera = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(0)
        self.titulo = QLabel(tr("Crear gesto"), objectName="titulo_pagina")
        textos.addWidget(self.titulo)
        textos.addWidget(QLabel(tr("Mientras estás aquí no se ejecuta ninguna acción."), objectName="subtitulo_pagina"))
        cabecera.addLayout(textos, stretch=1)
        capa.addLayout(cabecera)
        self.indicador = IndicadorPasos([tr(p) for p in PASOS])
        capa.addWidget(self.indicador)
        capa.addSpacing(4)

        self.paginas = PilaAnimada()
        self.paginas.addWidget(self._paso_datos())
        self.paginas.addWidget(self._paso_grabar())
        self.paginas.addWidget(self._paso_probar())
        self.paginas.addWidget(self._paso_accion())
        capa.addWidget(self.paginas, stretch=1)

        pie = QHBoxLayout()
        pie.setContentsMargins(8, 0, 8, 0)
        self.boton_atras = Boton(tr("Atrás"), "arrow-left")
        self.boton_siguiente = Boton(tr("Siguiente"), "chevron-right", "boton_principal")
        self.boton_siguiente.poner_icono_a_la_derecha()
        self.boton_siguiente.setMinimumWidth(190)
        pie.addWidget(self.boton_atras)
        pie.addStretch()
        pie.addWidget(self.boton_siguiente)
        capa.addLayout(pie)
        self.boton_atras.clicked.connect(lambda: self._ir(self._anterior()))
        self.boton_siguiente.clicked.connect(self._al_siguiente)

        self.nuevo()

    # ---------- Construcción de cada paso ----------

    def _paso_datos(self):
        marco, capa = tarjeta()
        formulario = QFormLayout()
        formulario.setVerticalSpacing(14)
        self.nombre = QLineEdit(placeholderText=tr("Por ejemplo: Saludo, Círculo, Rock…"))
        self.nombre.setMaxLength(40)
        formulario.addRow(tr("Nombre"), self.nombre)
        self.tipo = SelectorOpciones(nombre_accesible=tr("Tipo de gesto"))
        for clave, texto in TIPOS.items():
            self.tipo.addItem(tr(texto), clave)
        formulario.addRow(tr("Tipo"), self.tipo)
        self.descripcion_tipo = QLabel(objectName="secundario")
        self.descripcion_tipo.setWordWrap(True)
        formulario.addRow("", self.descripcion_tipo)
        self.mano = SelectorOpciones(nombre_accesible=tr("Mano"))
        for clave, texto in MANOS.items():
            self.mano.addItem(tr(texto), clave)
        formulario.addRow(tr("Mano"), self.mano)
        self.desde = QComboBox()
        self.hasta = QComboBox()
        self.etiqueta_desde, self.etiqueta_hasta = QLabel(tr("Primera pose")), QLabel(tr("Segunda pose"))
        formulario.addRow(self.etiqueta_desde, self.desde)
        formulario.addRow(self.etiqueta_hasta, self.hasta)
        capa.addLayout(formulario)
        self.error_datos = QLabel(objectName="aviso")
        self.error_datos.hide()
        capa.addWidget(self.error_datos)
        capa.addStretch()
        self.tipo.currentIndexChanged.connect(self._mostrar_campos_secuencia)
        self.mano.currentIndexChanged.connect(self._al_cambiar_mano)
        return marco

    def _paso_grabar(self):
        contenedor = QWidget()
        capa = QHBoxLayout(contenedor)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(16)
        # La imagen entera (sin recortar: la mano nunca queda fuera) y el marco ajustado a ella
        self.camara_grabar = VistaCamara(tr("Encendiendo la cámara…"), radio=tokens.RADIO_VISOR, encuadre="ajustar")
        capa.addWidget(self.camara_grabar, stretch=3)
        marco, c = tarjeta()
        self.indicador_mano = QLabel(objectName="indicador_mano")
        self.instrucciones = QLabel(wordWrap=True)
        self.contador = QLabel(objectName="gesto_grande")
        self.puntos_muestras = PildorasMuestras(MUESTRAS_RECOMENDADAS)
        # Miniaturas de las muestras (clic = borrar esa muestra)
        self.caja_miniaturas = QWidget()
        self.fila_miniaturas = QHBoxLayout(self.caja_miniaturas)
        self.fila_miniaturas.setContentsMargins(0, 0, 0, 0)
        self.fila_miniaturas.setSpacing(6)
        self.calidad = QLabel(objectName="secundario", wordWrap=True)
        self.estado_grabacion = QLabel(objectName="secundario", wordWrap=True)
        self.boton_auto = Boton(tr("Grabar las {n} seguidas", n=MUESTRAS_RECOMENDADAS), "play", "boton_principal")
        self.boton_grabar = Boton(tr("Grabar una muestra"), "hourglass")
        # Secundario y en rojo suave: solo se puede pulsar si hay alguna muestra
        self.boton_borrar = Boton(tr("Borrar todas"), "trash-2", "boton_borde_peligro")
        # Si una muestra se parece poco a las demás: descartarla y grabar otra
        self.boton_descartar = Boton(tr("Descartar y regrabar"), "refresh-cw")
        self.boton_descartar.hide()
        self.boton_descartar.clicked.connect(self._descartar_rara)
        for w in (self.indicador_mano, self.instrucciones, self.contador, self.puntos_muestras,
                  self.caja_miniaturas, self.calidad, self.boton_descartar, self.estado_grabacion):
            c.addWidget(w)
        c.addStretch()
        for w in (self.boton_auto, self.boton_grabar, self.boton_borrar):
            c.addWidget(w)
        capa.addWidget(marco, stretch=2)
        self.automatico = False
        self.boton_auto.clicked.connect(self._grabar_seguidas)
        self.boton_grabar.clicked.connect(lambda: self._empezar_cuenta_atras(3))
        self.boton_borrar.clicked.connect(self._borrar_muestras)
        return contenedor

    def _paso_probar(self):
        contenedor = QWidget()
        capa = QHBoxLayout(contenedor)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(16)
        self.camara_probar = VistaCamara(tr("Encendiendo la cámara…"), radio=tokens.RADIO_VISOR, encuadre="ajustar")
        capa.addWidget(self.camara_probar, stretch=3)
        marco, c = tarjeta()
        c.addWidget(QLabel(tr("Haz el gesto para comprobar que se reconoce. La marca del anillo es "
                           "a partir de dónde cuenta."), objectName="secundario", wordWrap=True))
        self.medidor = MedidorParecido()
        c.addWidget(self.medidor, alignment=Qt.AlignHCenter)
        self.texto_parecido = QLabel("—", objectName="secundario")
        self.texto_parecido.hide()
        self.reconocido = QLabel(objectName="gesto_grande", alignment=Qt.AlignHCenter)
        c.addWidget(self.reconocido)
        # Forma y recorrido por separado, cada uno con su umbral: así se ve cuál falla
        self.linea_forma = QLabel(objectName="secundario", wordWrap=True)
        self.linea_recorrido = QLabel(objectName="secundario", wordWrap=True)
        self.linea_relacion = QLabel(objectName="secundario", wordWrap=True)   # dos manos
        self.linea_dedos = QLabel(objectName="aviso", wordWrap=True)
        for w in (self.linea_forma, self.linea_recorrido, self.linea_relacion, self.linea_dedos):
            c.addWidget(w)
        c.addWidget(TituloTarjeta(tr("SENSIBILIDAD")))
        self.sensibilidad = Deslizador(0.1, 0.9, 0.05, "{:.0%}")
        self.sensibilidad.cambiado.connect(self._actualizar_umbral)
        c.addWidget(self.sensibilidad)
        self.texto_umbral = QLabel(objectName="secundario", wordWrap=True)
        c.addWidget(self.texto_umbral)
        self.avisos = QLabel(objectName="aviso", wordWrap=True)
        c.addWidget(self.avisos)
        c.addStretch()
        capa.addWidget(marco, stretch=2)
        return contenedor

    def _paso_accion(self):
        marco, capa = tarjeta()
        formulario = QFormLayout()
        formulario.setVerticalSpacing(14)
        self.editor_accion = EditorAccion()
        self.editor_accion.cambiado.connect(lambda accion: setattr(self, "accion_elegida", accion))
        self.editor_accion.pausar_atajos.connect(self.pausar_atajos)
        formulario.addRow(tr("Acción"), self.editor_accion)
        self.activar = CasillaInterruptor(tr("Activar el gesto al guardarlo"))
        formulario.addRow(self.activar)
        capa.addLayout(formulario)
        self.resumen = QLabel(objectName="secundario", wordWrap=True)
        capa.addWidget(self.resumen)
        self.avisos_final = QLabel(objectName="aviso", wordWrap=True)
        capa.addWidget(self.avisos_final)
        capa.addStretch()
        return marco

    # ---------- Empezar ----------

    def nuevo(self):
        """Prepara el asistente para crear un gesto desde cero."""
        self.editando = None
        self.recomendada = None
        self.umbrales_auto = None
        self.accion_elegida = {"tipo": "ninguna"}
        self.activar.setChecked(False)
        self.titulo.setText(tr("Crear gesto"))
        self.nombre.setText("")
        self.nombre.setEnabled(True)
        self.tipo.setEnabled(True)
        self.tipo.setCurrentIndex(0)
        self.mano.setCurrentIndex(0)
        self.sensibilidad.poner(0.5)
        self._borrar_muestras()
        self._rellenar_poses()
        self._ir(0)

    def regrabar(self, gesto):
        """Vuelve a grabar las muestras de un gesto personalizado existente."""
        self.nuevo()
        self.editando = gesto
        self.titulo.setText(tr("Regrabar «{nombre}»", nombre=gesto["nombre"]))
        self.nombre.setText(gesto["nombre"])
        self.tipo.setCurrentIndex(self.tipo.findData(gesto["tipo"]))
        self.tipo.setEnabled(False)  # cambiar el tipo sería otro gesto
        self.mano.setCurrentIndex(self.mano.findData(gesto["mano"]))
        self.sensibilidad.poner(gesto["sensibilidad"])
        self._ir(1)

    def al_salir(self):
        """La página deja de verse: se para la grabación y se apaga la cámara."""
        self.temporizador.stop()
        self.grabando = None
        self.automatico = False
        self.pedir_camara.emit(False)

    def al_entrar(self):
        if self.paginas.currentIndex() in (1, 2):
            self.pedir_camara.emit(True)

    # ---------- Navegación ----------

    def _tipo(self):
        return self.tipo.currentData()

    def _dos_manos(self):
        return self.mano.currentData() == "ambas"

    @staticmethod
    def _manos(datos):
        """{mano: {"lectura", "poses"}} de las manos que se ven en este fotograma."""
        if not datos:
            return {}
        return {m["lectura"]["mano"]: m for m in datos.get("manos") or [datos]}

    def _mano_elegida(self, datos):
        """Datos de la mano con que se graba/prueba un gesto de una mano: la indicada, o la
        principal si vale cualquiera. None si no se ve."""
        mano = self.mano.currentData()
        if mano in ("izquierda", "derecha"):
            return self._manos(datos).get(mano)
        return datos

    def _anterior(self):
        actual = self.paginas.currentIndex()
        if self._tipo() == "secuencia" and actual == 3:
            return 0
        return max(0, actual - 1)

    def _ir(self, paso):
        self.temporizador.stop()
        self.grabando = None
        self.automatico = False
        self.paginas.mostrar(self.paginas.widget(paso))
        self.indicador.poner(paso, saltados={1, 2} if self._tipo() == "secuencia" else ())
        self.boton_atras.setVisible(paso > 0 and not (self.editando and paso == 1))
        self.boton_siguiente.poner_icono("check" if paso == 3 else "chevron-right")
        self.boton_siguiente.setText(tr("Guardar gesto") if paso == 3 else tr("Siguiente"))
        self.pedir_camara.emit(paso in (1, 2))
        if paso == 1:
            self._preparar_grabar()
        elif paso == 2:
            self._preparar_probar()
        elif paso == 3:
            self._preparar_accion()
        self._actualizar_botones()

    def _al_siguiente(self):
        paso = self.paginas.currentIndex()
        if paso == 0:
            error = self._validar_datos()
            self.error_datos.setText(error or "")
            self.error_datos.setVisible(bool(error))
            if not error:
                self._ir(3 if self._tipo() == "secuencia" else 1)
        elif paso < 3:
            self._ir(paso + 1)
        else:
            self._guardar()

    def _validar_datos(self):
        nombre = self.nombre.text().strip()
        if not nombre:
            return "Escribe un nombre para el gesto."
        repetido = any(g["nombre"].lower() == nombre.lower() and g is not self.editando
                       for g in self.config["gestos"])
        if repetido:
            return "Ya hay un gesto con ese nombre."
        if self._tipo() == "secuencia" and self.desde.currentData() == self.hasta.currentData():
            return "Las dos poses de la secuencia tienen que ser distintas."
        if self._tipo() == "secuencia" and self._dos_manos():
            return "Las secuencias son de una mano: elige otra mano o graba una pose o un movimiento."
        return None

    def _actualizar_botones(self):
        paso = self.paginas.currentIndex()
        if paso == 1:
            self.boton_siguiente.setEnabled(len(self.muestras) >= MUESTRAS_MINIMAS and not self.grabando)
        else:
            self.boton_siguiente.setEnabled(True)
        n = len(self.muestras)
        libre = not self.grabando and not self.temporizador.isActive() and not self.automatico
        self.boton_grabar.setEnabled(libre)
        self.boton_auto.setEnabled(libre or self.automatico)
        self.boton_auto.setText(tr("Parar") if self.automatico else
                                (tr("Grabar las {n} seguidas", n=MUESTRAS_RECOMENDADAS) if n == 0 else
                                 tr("Grabar {n} más seguidas", n=max(1, MUESTRAS_RECOMENDADAS - n))))
        self.boton_borrar.setEnabled(n > 0 and libre)

    # ---------- Paso 1: datos ----------

    def _rellenar_poses(self):
        for combo in (self.desde, self.hasta):
            combo.clear()
            for pose in configuracion.poses_disponibles(self.config):
                combo.addItem(tr(configuracion.nombre_gesto(pose)), pose)
        self.hasta.setCurrentIndex(1)
        self._mostrar_campos_secuencia()

    def _mostrar_campos_secuencia(self):
        es_secuencia = self._tipo() == "secuencia"
        self.descripcion_tipo.setText(tr(DESCRIPCION_TIPOS.get(self._tipo(), "")))
        for w in (self.desde, self.hasta, self.etiqueta_desde, self.etiqueta_hasta):
            w.setVisible(es_secuencia)
        if not self.editando:
            self._borrar_muestras()  # las muestras de otro tipo no sirven

    def _al_cambiar_mano(self):
        """Las muestras de una mano no sirven para un gesto de dos (ni al revés)."""
        if self.muestras and dos_manos.es_doble(self.muestras[0]) != self._dos_manos():
            self._borrar_muestras()

    # ---------- Paso 2: grabar ----------

    def _preparar_grabar(self):
        if self._dos_manos():
            self.instrucciones.setText(
                tr("Enseña las dos manos a la cámara: cuenta la forma de cada mano y cómo se mueven "
                   "una respecto de la otra. La izquierda se ve en otro color. Graba al menos {n} muestras.",
                   n=MUESTRAS_MINIMAS))
            self._mostrar_progreso()
            return
        if self._tipo() == "pose":
            self.instrucciones.setText(
                tr("Pon la mano en la forma que quieras y mantenla quieta. Tras la cuenta atrás se graba "
                   "{s} s. Graba {n} muestras moviendo un poco la mano entre una y otra (más cerca, más "
                   "lejos, algo girada).", s=f"{SEGUNDOS_POSE:.1f}", n=MUESTRAS_RECOMENDADAS))
        else:
            self.instrucciones.setText(
                tr("Pon la mano en la forma con la que harás el gesto: cuenta tanto la forma como el "
                   "recorrido. Tras la cuenta atrás, haz el movimiento: la grabación empieza sola al "
                   "mover la mano y termina al pararla (máximo {s} s). Graba al menos {n} muestras.",
                   s=f"{SEGUNDOS_MOVIMIENTO:.0f}", n=MUESTRAS_MINIMAS))
        self._mostrar_progreso()

    def _mostrar_progreso(self):
        n = len(self.muestras)
        self.contador.setText(tr("Muestra {i} de {n}", i=min(n + 1, MUESTRAS_RECOMENDADAS), n=MUESTRAS_RECOMENDADAS)
                              if n < MUESTRAS_RECOMENDADAS else tr("{n} muestras grabadas", n=n))
        self.puntos_muestras.poner(n)
        self._mostrar_miniaturas()
        self._actualizar_botones()

    def _mostrar_miniaturas(self):
        """Una miniatura por muestra (el esqueleto o el recorrido). Clic = borrarla.
        La muestra que se parece poco a las demás se marca en rojo y se ofrece regrabarla.
        Con todas grabadas, un resumen de calidad."""
        while self.fila_miniaturas.count():
            elemento = self.fila_miniaturas.takeAt(0)
            if elemento.widget():
                elemento.widget().deleteLater()
        tipo = self._tipo()
        puntuaciones = pers.consistencia(self.muestras, tipo) if tipo != "secuencia" else []
        self.rara = pers.muestra_rara(self.muestras, tipo) if tipo != "secuencia" else None
        for i, muestra in enumerate(self.muestras):
            boton = QPushButton(objectName="miniatura", cursor=Qt.PointingHandCursor)
            boton.setIcon(dibujar_muestra(muestra, tipo, self.config["interfaz"]["color"],
                                          "#ff3b30" if i == self.rara else None))
            boton.setIconSize(QSize(46, 46))
            boton.setFixedSize(54, 54)
            boton.setToolTip(tr("Muestra {i} · parecido con las demás: {p}", i=i + 1, p=f"{puntuaciones[i]:.0%}")
                             + "\n" + tr("Clic para borrarla"))
            boton.clicked.connect(lambda _=False, n=i: self._borrar_muestra(n))
            self.fila_miniaturas.addWidget(boton)
        self.fila_miniaturas.addStretch()
        self.caja_miniaturas.setVisible(bool(self.muestras))

        libre = not self.grabando and not self.automatico
        self.boton_descartar.setVisible(self.rara is not None and libre)
        if self.rara is not None:
            self.boton_descartar.setText(tr("Descartar la muestra {i} y regrabarla", i=self.rara + 1))
        if len(self.muestras) < 2:
            self.calidad.setText("")
        elif self.rara is not None:
            self.calidad.setText(tr("⚠ La muestra {i} se parece poco a las demás ({p}): quizá la mano tenía "
                                    "otra forma o hiciste otro recorrido.",
                                    i=self.rara + 1, p=f"{puntuaciones[self.rara]:.0%}"))
        elif len(self.muestras) >= MUESTRAS_MINIMAS:
            self.calidad.setText(self._texto_resumen(tipo))
        else:
            self.calidad.setText(tr("✔ Muestras coherentes (parecido medio {p}).",
                                    p=f"{sum(puntuaciones) / len(puntuaciones):.0%}"))

    def _texto_resumen(self, tipo):
        """Resumen de calidad: cuántas muestras buenas y cuánto se parecen entre sí."""
        r = pers.resumen_calidad(self.muestras, tipo)
        texto = tr("✔ Resumen: {buenas} de {total} muestras buenas.", buenas=r["buenas"], total=r["total"])
        if tipo == "movimiento":
            texto += " " + tr("Parecido entre ellas: forma {f}, recorrido {r}.",
                              f=f"{r['forma']:.0%}", r=f"{r['recorrido']:.0%}")
        else:
            texto += " " + tr("Parecido entre ellas: {f}.", f=f"{r['forma']:.0%}")
        return texto

    def _descartar_rara(self):
        """Borra la muestra que se parece poco a las demás y graba otra en su lugar."""
        if self.rara is None or self.grabando or self.automatico:
            return
        self._borrar_muestra(self.rara)
        self._empezar_cuenta_atras(3)

    def _borrar_muestra(self, indice):
        if self.grabando or self.automatico:
            return
        del self.muestras[indice]
        if self._tipo() == "pose" and indice < len(self.etiquetas):
            del self.etiquetas[indice]
        if self._tipo() == "movimiento" and indice < len(self.duraciones):
            del self.duraciones[indice]
        self.estado_grabacion.setText(tr("Muestra {i} borrada.", i=indice + 1))
        self._mostrar_progreso()

    def _grabar_seguidas(self):
        """Graba las muestras que faltan una detrás de otra, sin tener que pulsar cada vez."""
        if self.automatico:
            self.automatico = False
            self.temporizador.stop()
            self.camara_grabar.superponer("")
            self.estado_grabacion.setText(tr("Parado."))
            self._actualizar_botones()
            return
        self.automatico = True
        self._empezar_cuenta_atras(3)

    def _siguiente_automatica(self):
        """Tras una muestra en modo seguido: pausa breve para recolocar la mano, y otra."""
        if not self.automatico:
            return
        if len(self.muestras) >= MUESTRAS_RECOMENDADAS:
            self.automatico = False
            self.estado_grabacion.setText(tr("✔ Listo. Pulsa «Siguiente» para probarlo."))
            self._actualizar_botones()
            return
        consejo = "Mueve un poco la mano (más cerca, más lejos, algo girada)" if self._tipo() == "pose" \
            else "Vuelve a la posición de inicio"
        self.estado_grabacion.setText(tr("✔ Muestra grabada. {consejo}…", consejo=tr(consejo)))
        self._actualizar_botones()
        QTimer.singleShot(900, lambda: self.automatico and self._empezar_cuenta_atras(2))

    def _empezar_cuenta_atras(self, segundos=3):
        self.cuenta = segundos
        self.camara_grabar.superponer(str(segundos))
        if not self.automatico:
            self.estado_grabacion.setText(tr("Prepárate…"))
        self.temporizador.start()
        self._actualizar_botones()

    def _tic_cuenta_atras(self):
        self.cuenta -= 1
        if self.cuenta > 0:
            self.camara_grabar.superponer(str(self.cuenta))
            return
        self.temporizador.stop()
        self.grabando = self._tipo()
        self.inicio_grabacion = time.monotonic()
        self.recogido = []
        self.seguidor.vaciar()
        self.seguidor_dos.vaciar()
        self.rastro = {}
        self.camara_grabar.poner_rastro({})
        self.boton_descartar.hide()
        if self.grabando == "pose":
            self.camara_grabar.superponer(tr("● Grabando"))
            self.estado_grabacion.setText(tr("Grabando…"))
        else:
            self.camara_grabar.superponer(tr("¡Ahora!"))
            self.estado_grabacion.setText(tr("Esperando a que muevas la mano…"))
        self._actualizar_botones()

    def _recoger(self, datos, ahora):
        """Durante la grabación, guarda lo que llega de cada fotograma."""
        manos = self._manos(datos)
        ambas = self._dos_manos()
        if ambas:
            # Solo cuentan los fotogramas en que se ven las dos manos
            vistas = manos if len(manos) == 2 else {}
        else:
            elegida = self._mano_elegida(datos)
            vistas = {elegida["lectura"]["mano"]: elegida} if elegida else {}
        if self.grabando == "pose":
            if vistas and ambas:
                self.recogido.append((dos_manos.pose_doble(vistas["izquierda"]["lectura"], vistas["derecha"]["lectura"]),
                                      "None"))
            elif vistas:
                (dato,) = vistas.values()
                lectura = dato["lectura"]
                self.recogido.append((pers.normalizar_pose(lectura["mundo"], lectura["mano"]),
                                      etiqueta_principal(dato["poses"])))
            if ahora - self.inicio_grabacion >= SEGUNDOS_POSE:
                self._terminar_pose()
        elif self.grabando == "movimiento":
            transcurrido = ahora - self.inicio_grabacion
            seguidor = self.seguidor_dos if ambas else self.seguidor
            if vistas:
                if ambas:
                    self.seguidor_dos.anadir(ahora, vistas["izquierda"]["lectura"], vistas["derecha"]["lectura"])
                else:
                    self.seguidor.anadir(ahora, next(iter(vistas.values()))["lectura"])
                # Rastro en directo: el centro de la palma de cada mano en la imagen
                for mano, dato in vistas.items():
                    palma = [dato["lectura"]["puntos"][i] for i in (0, 5, 9, 13, 17)]
                    self.rastro.setdefault(mano, []).append((sum(x for x, _ in palma) / 5,
                                                             sum(y for _, y in palma) / 5))
                self.camara_grabar.poner_rastro(self.rastro)
            movido = seguidor.se_ha_movido(ahora, transcurrido + 0.1)
            if movido and self.camara_grabar.texto_grande:
                self.camara_grabar.superponer("")
                self.estado_grabacion.setText(tr("Grabando… para la mano para terminar."))
            # Fin automático: la mano (o las manos) se ha movido y luego se ha quedado quieta
            if movido and seguidor.quieto(ahora, SEGUNDOS_PARADA):
                self._terminar_movimiento(ahora)
            elif transcurrido >= SEGUNDOS_MOVIMIENTO:
                self._terminar_movimiento(ahora)

    def _terminar_pose(self):
        self.grabando = None
        self.camara_grabar.superponer("")
        if len(self.recogido) < 5:
            self.estado_grabacion.setText(tr("✖ No se veían bien las dos manos. Vuelve a intentarlo.") if self._dos_manos()
                                          else tr("✖ No se veía bien la mano. Vuelve a intentarlo."))
        else:
            formas = [p for p, _ in self.recogido]
            self.muestras.append(dos_manos.media_poses_dobles(formas) if self._dos_manos() else pers.media_poses(formas))
            etiquetas = [e for _, e in self.recogido]
            self.etiquetas.append(max(set(etiquetas), key=etiquetas.count))
            self.estado_grabacion.setText(tr("✔ Muestra grabada."))
        self._mostrar_progreso()
        self._siguiente_automatica()

    def _terminar_movimiento(self, ahora):
        self.grabando = None
        self.camara_grabar.superponer("")
        # Se recorta solo lo que la mano se ha movido (sin los ratos quieta de los extremos)
        segundos = ahora - self.inicio_grabacion + 0.5
        if self._dos_manos():
            grabado = dos_manos.muestra_movimiento(self.seguidor_dos, ahora, segundos)
        else:
            grabado = pers.muestra_movimiento(self.seguidor, ahora, segundos)
        if grabado is None:
            self.estado_grabacion.setText(tr("✖ No se ha detectado movimiento suficiente "
                                          "(¿se veía la mano?). Vuelve a intentarlo."))
        else:
            muestra, duracion = grabado
            self.duraciones.append(duracion)
            self.muestras.append(muestra)
            self.estado_grabacion.setText(tr("✔ Muestra grabada."))
        self.seguidor.vaciar()
        self.seguidor_dos.vaciar()
        self._mostrar_progreso()
        self._siguiente_automatica()

    def _borrar_muestras(self):
        self.muestras, self.etiquetas, self.duraciones = [], [], []
        self.rara, self.rastro = None, {}
        self.automatico = False
        if hasattr(self, "estado_grabacion"):
            self.estado_grabacion.setText("")
            self._mostrar_progreso()

    # ---------- Paso 3: probar ----------

    def _gesto_provisional(self):
        """El gesto tal como quedaría, para probarlo y compararlo con los demás."""
        gesto = {"id": self.editando["id"] if self.editando else "__nuevo__",
                 "nombre": self.nombre.text().strip(), "tipo": self._tipo(),
                 "mano": self.mano.currentData(), "personalizado": True,
                 "muestras": self.muestras, "sensibilidad": self.sensibilidad.valor(),
                 "duracion": sum(self.duraciones) / len(self.duraciones) if self.duraciones else 1.0}
        if self.editando and not self.muestras:
            gesto["muestras"] = self.editando["muestras"]
        if gesto["tipo"] == "movimiento" and self.umbrales_auto:
            gesto.update(umbral_forma=self.umbrales_auto["forma"],
                         umbral_recorrido=self.umbrales_auto["recorrido"])
        return gesto

    def _preparar_probar(self):
        self.seguidor.vaciar()
        self.ultima_evaluacion = None
        self.medidor.poner(0.0, umbral_pose(self.sensibilidad.valor()))
        self.texto_parecido.setText("—")
        self.reconocido.setText("")
        self.umbrales_auto = None
        gesto = self._gesto_provisional()
        otros = [g for g in self.config["gestos"] if g is not self.editando]
        avisos = pers.parecidos(gesto, otros, self.etiquetas, configuracion.NOMBRES_GESTOS)
        self.textos_avisos = [tr("⚠ Se parece mucho a «{nombre}» ({p}).", nombre=nombre, p=f"{p:.0%}") for nombre, p in avisos]
        if gesto["tipo"] == "movimiento":
            # Umbrales de forma y de recorrido calculados con tus muestras y comprobados con
            # tus otros movimientos (y con los gestos de fondo, si los hubiera)
            self.umbrales_auto = pers.umbrales_sugeridos(gesto["muestras"], otros)
            for nombre, forma, recorrido in self.umbrales_auto["confusiones"]:
                self.textos_avisos.append(tr("⚠ Se confunde con «{nombre}» (forma {f}, recorrido {r}): se ha "
                                             "subido el umbral para separarlos.", nombre=nombre,
                                             f=f"{forma:.0%}", r=f"{recorrido:.0%}"))
            self.recomendada = 0.5   # la sensibilidad media deja los umbrales tal cual se han calculado
            self.sensibilidad.poner(0.5)
        elif not self.editando or self.muestras:
            # Sensibilidad recomendada según lo parecidas que son tus muestras y los otros gestos
            self.recomendada = pers.sensibilidad_recomendada(pers.consistencia(gesto["muestras"], gesto["tipo"]),
                                                             max((p for _, p in avisos), default=0.0))
            self.sensibilidad.poner(self.recomendada)
        self.avisos.setText(tr("\n").join(self.textos_avisos))
        self.avisos.setVisible(bool(self.textos_avisos))
        es_movimiento = gesto["tipo"] == "movimiento"
        self.linea_recorrido.setVisible(es_movimiento)
        self.linea_relacion.setVisible(es_movimiento and self._dos_manos())
        self.seguidor_dos.vaciar()
        self._poner_lineas(None)
        self._actualizar_umbral(self.sensibilidad.valor())

    def _actualizar_umbral(self, sensibilidad):
        if self._tipo() == "movimiento" and self.umbrales_auto:
            forma, recorrido = pers.umbrales(self._gesto_provisional())
            texto = tr("Se reconoce con forma desde {f} y recorrido desde {r}", f=f"{forma:.0%}", r=f"{recorrido:.0%}")
        else:
            texto = tr("Se reconoce a partir de {p} de parecido", p=f"{umbral_pose(sensibilidad):.0%}")
        if getattr(self, "recomendada", None) is not None:
            texto += ("  ·  " + tr("recomendada según tus muestras") if abs(sensibilidad - self.recomendada) < 0.01
                      else "  ·  " + tr("recomendada: {p}", p=f"{self.recomendada:.0%}"))
        self.texto_umbral.setText(texto)

    def _poner_lineas(self, evaluacion):
        """Puntuación de FORMA y de RECORRIDO (con su umbral) y los dedos que no coinciden."""
        if evaluacion is None:
            self.linea_forma.setText(tr("Forma: —"))
            self.linea_recorrido.setText(tr("Recorrido: —"))
            self.linea_relacion.setText(tr("Relación entre las manos: —"))
            self.linea_dedos.hide()
            return

        def linea(nombre, valor, umbral):
            marca = "✔" if valor >= umbral else "✖"
            return tr("{marca} {nombre}: {p} (umbral {u})", marca=marca, nombre=nombre,
                      p=f"{valor:.0%}", u=f"{umbral:.0%}")

        self.linea_forma.setText(linea(tr("Forma"), evaluacion["forma"], evaluacion["umbral_forma"]))
        if "relacion" in evaluacion:
            # Dos manos: el recorrido de las manos y su relación cuentan por separado, y para
            # el umbral de recorrido manda el peor de los dos
            self.linea_recorrido.setText(linea(tr("Recorrido"), evaluacion["solo_recorrido"], evaluacion["umbral_recorrido"]))
            self.linea_relacion.setText(linea(tr("Relación entre las manos"), evaluacion["relacion"],
                                              evaluacion["umbral_recorrido"]))
        elif "recorrido" in evaluacion:
            self.linea_recorrido.setText(linea(tr("Recorrido"), evaluacion["recorrido"], evaluacion["umbral_recorrido"]))
        dedos = evaluacion.get("dedos") or []

        def nombre_dedo(d):
            if isinstance(d, (list, tuple)):   # dos manos: [mano, dedo]
                return tr("{dedo} ({mano})", dedo=tr(DEDOS[d[1]]), mano=tr(d[0]))
            return tr(DEDOS[d])

        self.linea_dedos.setText(tr("✖ Dedos en el estado contrario al grabado: {dedos}",
                                    dedos=", ".join(nombre_dedo(d) for d in dedos)))
        self.linea_dedos.setVisible(bool(dedos))

    def _probar(self, datos, ahora):
        gesto = self._gesto_provisional()
        clave = pers.clave(gesto["id"])
        detalles = {}
        otra_mano = False
        umbral = SUPERA_MOVIMIENTO if gesto["tipo"] == "movimiento" else umbral_pose(self.sensibilidad.valor())
        if self._dos_manos():
            manos = self._manos(datos)
            if len(manos) < 2:
                self.seguidor_dos.vaciar()   # hacen falta las dos a la vista
                parecido = 0.0
            else:
                izq, der = manos["izquierda"]["lectura"], manos["derecha"]["lectura"]
                if gesto["tipo"] == "movimiento":
                    self.seguidor_dos.anadir(ahora, izq, der)
                parecido = dos_manos.puntuar(izq, der, [gesto], self.seguidor_dos, ahora, detalles).get(clave, 0.0)
        else:
            elegida = self._mano_elegida(datos)
            otra_mano = bool(datos) and elegida is None   # se ve una mano, pero no la del gesto
            if elegida is None:
                self.seguidor.vaciar()
                parecido = 0.0
            else:
                if gesto["tipo"] == "movimiento":
                    self.seguidor.anadir(ahora, elegida["lectura"])
                parecido = pers.puntuar(elegida["lectura"], [gesto], self.seguidor, ahora, detalles).get(clave, 0.0)
        evaluacion = detalles.get(clave)
        if gesto["tipo"] == "pose":
            self._poner_lineas({**(evaluacion or {"forma": 0.0}), "umbral_forma": umbral})
        elif evaluacion is not None and evaluacion is not self.ultima_evaluacion:
            # Movimiento: se evalúa al pararse la mano. El resultado se queda a la vista
            # hasta el siguiente movimiento, para poder leer qué ha fallado
            self.ultima_evaluacion = evaluacion
            self._poner_lineas(evaluacion)
        if otra_mano:
            parecido = 0.0  # se ha hecho con la otra mano
        self.medidor.poner(parecido, umbral)
        self.texto_parecido.setText(f"{parecido:.0%}")
        if parecido >= umbral:
            self.reconocido.setText(tr("✔ Reconocido"))
            self.camara_probar.poner_gesto(f"{gesto['nombre'] or 'Tu gesto'} · reconocido", "circle-check", 1.0)
            self.reconocido_hasta = ahora + 1.0
            if gesto["tipo"] == "movimiento":
                self.seguidor.vaciar()  # como en el uso real: tras reconocerlo se empieza de cero
                self.seguidor_dos.vaciar()
        elif ahora > self.reconocido_hasta:
            self.reconocido.setText("")
            self.camara_probar.poner_gesto(None)

    # ---------- Paso 4: acción ----------

    def _preparar_accion(self):
        tipo = self._tipo()
        if self.editando:
            self.accion_elegida = dict(self.editando["accion"])
            self.activar.setChecked(self.editando["activo"])
        elif tipo == "movimiento" and self.accion_elegida["tipo"] in acciones.DELICADAS:
            self.accion_elegida = {"tipo": "ninguna"}
        # Un movimiento no se puede "mantener": no admite acciones delicadas
        self.editor_accion.poner(self.accion_elegida, permitir_delicadas=tipo != "movimiento")
        if tipo == "secuencia":
            texto = (f"Secuencia: {configuracion.nombre_gesto(self.desde.currentData())} → "
                     f"{configuracion.nombre_gesto(self.hasta.currentData())}")
            self.avisos_final.hide()
        else:
            texto = tr("{n} muestras grabadas", n=len(self.muestras) or len(self.editando["muestras"])) + "."
            self.avisos_final.setText(tr("\n").join(getattr(self, "textos_avisos", [])))
            self.avisos_final.setVisible(bool(getattr(self, "textos_avisos", [])))
        self.resumen.setText(f"«{self.nombre.text().strip()}» · {texto}")

    def _guardar(self):
        accion = dict(self.accion_elegida)
        tipo = self._tipo()

        if self.editando:  # regrabar: se cambian las muestras y lo editado, se conserva el resto
            gesto = self.editando
            gesto.update(nombre=self.nombre.text().strip(), mano=self.mano.currentData(),
                         sensibilidad=self.sensibilidad.valor(), accion=accion,
                         activo=self.activar.isChecked(), revisar=False)
            if self.muestras:
                gesto["muestras"] = copy.deepcopy(self.muestras)
                if tipo == "movimiento" and self.duraciones:
                    gesto["duracion"] = sum(self.duraciones) / len(self.duraciones)
            if tipo == "movimiento" and self.umbrales_auto:
                gesto.update(umbral_forma=self.umbrales_auto["forma"],
                             umbral_recorrido=self.umbrales_auto["recorrido"])
            pers.marcar_antiguos([gesto])   # regrabado con forma: deja de ser "método antiguo"
        else:
            nombre = self.nombre.text().strip()
            gesto = {"id": configuracion.nuevo_id(self.config, nombre), "nombre": nombre,
                     "tipo": tipo, "mano": self.mano.currentData(), "accion": accion,
                     "sensibilidad": self.sensibilidad.valor(), "activo": self.activar.isChecked()}
            if tipo == "secuencia":
                gesto.update(desde=self.desde.currentData(), hasta=self.hasta.currentData())
            else:
                gesto.update(personalizado=True, muestras=copy.deepcopy(self.muestras))
                if tipo == "pose":
                    gesto["pose"] = pers.clave(gesto["id"])
                else:
                    gesto["duracion"] = sum(self.duraciones) / len(self.duraciones)
                    gesto.update(umbral_forma=self.umbrales_auto["forma"],
                                 umbral_recorrido=self.umbrales_auto["recorrido"])
            configuracion.completar_gesto(gesto)
            self.config["gestos"].append(gesto)

        configuracion.registrar_nombres(self.config)
        self.guardado.emit(gesto["id"])
        self.nuevo()

    # ---------- Datos que llegan del hilo de cámara ----------

    def al_fotograma(self, imagen):
        paso = self.paginas.currentIndex()
        if paso == 1:
            self.camara_grabar.mostrar(imagen)
        elif paso == 2:
            self.camara_probar.mostrar(imagen)

    def al_mano(self, datos):
        ahora = time.monotonic()
        paso = self.paginas.currentIndex()
        if paso == 1:
            manos = self._manos(datos)
            if len(manos) == 2:
                texto = "🙌  " + tr("Las dos manos detectadas")
                estilo = f"background: rgba(52,199,89,0.16); color: {TEMA.c['exito']};"
            elif datos and self._dos_manos():
                texto = "✋  " + tr("Solo se ve una mano: enseña las dos")
                estilo = "background: rgba(255,159,10,0.16);"
            elif datos:
                mano = datos["lectura"]["mano"]
                texto = "✋  " + tr("Mano {mano} detectada", mano=tr(mano))
                estilo = f"background: rgba(52,199,89,0.16); color: {TEMA.c['exito']};"
            else:
                texto = "No se ve la mano: ponla delante de la cámara"
                estilo = "background: rgba(142,142,147,0.16);"
            if texto != self.indicador_mano.text():   # (cambiar el estilo cada fotograma es caro)
                self.indicador_mano.setText(texto)
                self.indicador_mano.setStyleSheet(estilo)
        if paso == 1 and self.grabando:
            self._recoger(datos, ahora)
        elif paso == 2:
            self._probar(datos, ahora)

    def al_cambiar_camara(self, encendida):
        if not encendida:
            for vista in (self.camara_grabar, self.camara_probar):
                vista.apagar()
