"""Pantalla Inicio: cámara grande con el esqueleto de cristal y el gesto en una cápsula
flotante (con anillo de progreso al mantenerlo), interruptor grande para activar y, a la
derecha, el estado, lo que se ve ahora y el historial reciente.

Mantiene las mismas señales y funciones que la página anterior (main.py las usa).
"""
import time

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from nucleo import acciones
from sistema.atajos import legible
from nucleo.config import nombre_gesto
from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton, Interruptor, TextoRecortado
from interfaz.componentes.historial import ListaHistorial
from interfaz.componentes.panel import TituloTarjeta, panel_con_capa
from interfaz.componentes.vista_camara import VistaCamara
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import ICONOS_GESTOS, icono_de_gesto, pixmap
from servicios.progreso import SeguidorProgreso
from interfaz.idioma import nombre_accion, nombre_gesto, nombre_pose, tr

ANCHO_COLUMNA = 340
MAX_ACTIVOS = 8


class PantallaInicio(QWidget):
    pedir_alternar = Signal()  # el usuario pulsa el interruptor
    pedir_gestos = Signal()    # ir a la pantalla Gestos
    pedir_deshacer = Signal()  # deshacer la última acción

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.activo = False
        self.progreso = SeguidorProgreso(config, acciones.es_delicada)
        # Los textos de «Ahora» cambian con cada fotograma: se escriben unas pocas veces por
        # segundo (cambiar un texto obliga a recolocar y repintar, y a 30 fps gastaba mucho)
        self.datos_pendientes = None
        self.temporizador_textos = QTimer(self, interval=1000 // tokens.FPS_TEXTOS)
        self.temporizador_textos.timeout.connect(self._escribir_textos)
        TEMA.registrar(self)

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 6, 24, 20)
        capa.setSpacing(4)

        # --- Cabecera: título y estado ---
        cabecera = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(QLabel(tr("Inicio"), objectName="titulo_pagina"))
        self.subtitulo = QLabel(objectName="subtitulo_pagina")
        textos.addWidget(self.subtitulo)
        cabecera.addLayout(textos, stretch=1)
        # Acción principal siempre a la vista: activar o pausar el reconocimiento
        self.boton_activar = Boton(tr("Activar"), "play", "boton_principal")
        self.boton_activar.setAccessibleName(tr("Activar o pausar el reconocimiento"))
        self.boton_activar.clicked.connect(self.pedir_alternar)
        cabecera.addWidget(self.boton_activar, alignment=Qt.AlignBottom)
        capa.addLayout(cabecera)
        capa.addSpacing(14)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(tokens.ESPACIO["l"])
        capa.addLayout(cuerpo, stretch=1)

        # --- Cámara (arriba, entera, en 4:3) y gestos activos debajo ---
        self.columna_camara = QVBoxLayout()
        self.columna_camara.setSpacing(0)
        cuerpo.addLayout(self.columna_camara, stretch=1)
        self.camara = VistaCamara(tr("Activa el reconocimiento para encender la cámara"), minimo=(400, 240))
        # Alto fijo (lo calcula resizeEvent según el ancho); ancho, el que haya
        self.camara.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.camara.proporcion_cambiada.connect(self._ajustar_camara)
        self.columna_camara.addWidget(self.camara)
        self.panel_activos, c = panel_con_capa(titulo=tr("Gestos activos"), espacio=4)
        self.rejilla_activos = QGridLayout()
        self.rejilla_activos.setHorizontalSpacing(18)
        self.rejilla_activos.setVerticalSpacing(6)
        c.addLayout(self.rejilla_activos)
        c.addStretch(1)
        self.columna_camara.addSpacing(tokens.ESPACIO["m"])
        self.columna_camara.addWidget(self.panel_activos)
        self.columna_camara.addStretch(1)

        # --- Columna derecha ---
        columna = QVBoxLayout()
        columna.setSpacing(tokens.ESPACIO["m"])
        cuerpo.addLayout(columna)

        self.panel_estado, c = panel_con_capa(titulo=tr("Reconocimiento"))
        fila = QHBoxLayout()
        estado = QVBoxLayout()
        estado.setSpacing(0)
        self.texto_estado = QLabel(objectName="estado_texto")
        self.ayuda_atajo = QLabel(objectName="secundario")
        estado.addWidget(self.texto_estado)
        estado.addWidget(self.ayuda_atajo)
        fila.addLayout(estado, stretch=1)
        self.interruptor = Interruptor(grande=True, nombre_accesible=tr("Activar el reconocimiento"))
        self.interruptor.toggled.connect(self._al_interruptor)
        fila.addWidget(self.interruptor, alignment=Qt.AlignVCenter)
        c.addLayout(fila)
        self.ayuda_atajo.setText(tr("Atajo: {atajo}", atajo=legible(config["atajos"]["activar_desactivar"])))
        columna.addWidget(self.panel_estado)

        self.panel_ahora, c = panel_con_capa(titulo=tr("Ahora"), sombra=True, espacio=6)
        self.mano = QLabel(tr("Sin mano"), objectName="nombre_fila")
        self.confianza = QProgressBar(maximum=100, textVisible=False)
        self.confianza.setAccessibleName(tr("Confianza"))
        self.detalle = QLabel(objectName="secundario")
        for w in (self.mano, self.confianza, self.detalle):
            c.addWidget(w)
        columna.addWidget(self.panel_ahora)

        self.panel_reciente, c = panel_con_capa()
        titulo = QHBoxLayout()
        self.titulo_reciente = TituloTarjeta(tr("Reciente"))
        titulo.addWidget(self.titulo_reciente, stretch=1)
        self.boton_deshacer = Boton(tr("Deshacer"), "undo-2", "boton_plano")
        self.boton_deshacer.clicked.connect(self.pedir_deshacer)
        titulo.addWidget(self.boton_deshacer)
        c.addLayout(titulo)
        self.poner_deshacer(False)
        self.historial = ListaHistorial()
        c.addWidget(self.historial, stretch=1)
        pie = QHBoxLayout()
        self.texto_activos = QLabel(objectName="secundario")
        pie.addWidget(self.texto_activos, stretch=1)
        gestionar = Boton(tr("Gestos"), "chevron-right", "boton_plano")
        gestionar.poner_icono_a_la_derecha()
        gestionar.clicked.connect(self.pedir_gestos)
        pie.addWidget(gestionar)
        c.addLayout(pie)
        columna.addWidget(self.panel_reciente, stretch=1)
        for panel in (self.panel_estado, self.panel_ahora, self.panel_reciente):
            panel.setFixedWidth(ANCHO_COLUMNA)
        self.filas_activos = []

        self.actualizar_activos()
        self.mostrar_activo(False)

    def showEvent(self, e):
        super().showEvent(e)
        escalonar([self.panel_estado, self.panel_ahora, self.panel_reciente, self.panel_activos])

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ajustar_camara()

    def _ajustar_camara(self):
        """La cámara ocupa el alto que deja «Gestos activos» (cuyo alto depende de cuántos
        gestos haya), pero no más del que pide su imagen a ese ancho: sin franjas negras
        grandes en ventanas estrechas. La imagen nunca se deforma (VistaCamara._rect_imagen)."""
        arriba = self.camara.mapTo(self, QPoint(0, 0)).y()   # donde empieza la cámara
        disponible = self.height() - arriba - 20              # menos el margen de abajo
        activos = self.panel_activos.sizeHint().height() + tokens.ESPACIO["m"]
        a_su_forma = self.camara.width() / self.camara.proporcion()
        self.camara.setFixedHeight(int(max(240, min(disponible - activos, a_su_forma))))

    def aplicar_tema(self):
        self._pintar_estado()
        if hasattr(self, "filas_activos"):
            self.actualizar_activos()   # iconos con el color nuevo

    # ---------- Estado ----------

    def _al_interruptor(self, encendido):
        if encendido != self.activo:
            self.pedir_alternar.emit()

    def mostrar_activo(self, activo):
        self.activo = activo
        self.interruptor.blockSignals(True)
        self.interruptor.setChecked(activo)
        self.interruptor.blockSignals(False)
        self.interruptor._al_cambiar(activo)  # animar la bolita aunque venga de fuera
        if not activo:
            self.camara.apagar()
            self.mostrar_deteccion({"etiqueta": None, "confianza": 0, "mano": None, "dedos": None, "fps": 0})
        self._pintar_estado()

    def _pintar_estado(self):
        activo = self.activo
        self.texto_estado.setText(tr("Activo") if activo else tr("En pausa"))
        self.boton_activar.setText(tr("Pausar") if activo else tr("Activar"))
        self.boton_activar.setObjectName("boton_secundario" if activo else "boton_principal")
        self.boton_activar.poner_icono("pause" if activo else "play")
        self.boton_activar.style().unpolish(self.boton_activar)
        self.boton_activar.style().polish(self.boton_activar)
        self.texto_estado.setStyleSheet(f"color: {TEMA.acento if activo else TEMA.c['secundario']};")
        n = sum(1 for g in self.config["gestos"] if g["activo"])
        self.subtitulo.setText(
            tr("Reconociendo tus gestos · {n} activos", n=n) if activo
            else tr("La cámara está apagada. Actívalo con el interruptor o con el atajo."))

    # ---------- Lo que llega del hilo de la cámara ----------

    def mostrar_fotograma(self, imagen):
        self.camara.mostrar(imagen)

    def poner_esqueletos(self, esqueletos):
        self.camara.poner_esqueletos(esqueletos)

    def mostrar_deteccion(self, datos):
        etiqueta = datos["etiqueta"]
        hay_pose = etiqueta not in (None, "None")
        self.datos_pendientes = datos
        if not self.temporizador_textos.isActive():
            self._escribir_textos()
            self.temporizador_textos.start()
        # Cápsula flotante: el gesto y, si se está manteniendo uno, su progreso (a ritmo de cámara)
        gesto, progreso = self.progreso.actualizar(etiqueta, datos["mano"], time.monotonic())
        if gesto is not None:
            texto = f"{nombre_gesto(gesto)} · {nombre_accion(gesto['accion'])}"
            self.camara.poner_gesto(texto, icono_de_gesto(gesto), progreso)
        elif hay_pose:
            self.camara.poner_gesto(nombre_pose(etiqueta), ICONOS_GESTOS.get(etiqueta, "hand"), 0.0)
        else:
            self.camara.poner_gesto(None)

    def _escribir_textos(self):
        datos = self.datos_pendientes
        if datos is None:
            self.temporizador_textos.stop()   # no ha llegado nada nuevo: dormir
            return
        self.datos_pendientes = None
        etiqueta = datos["etiqueta"]
        hay_pose = etiqueta not in (None, "None")
        if etiqueta is None:
            self.mano.setText(tr("Sin mano"))
        else:
            self.mano.setText(tr("Mano {mano}", mano=tr(datos["mano"])) if datos["mano"] else tr("Mano a la vista"))
        porcentaje = int(datos["confianza"] * 100) if hay_pose else 0
        self.confianza.setValue(porcentaje)
        partes = []
        if hay_pose:
            partes.append(f"{nombre_pose(etiqueta)} · {porcentaje} %")
        if datos["dedos"] is not None:
            partes.append(tr("{n} dedos", n=datos["dedos"]))
        if datos["fps"]:
            partes.append(f"{datos['fps']:.0f} fps")
        self.detalle.setText("  ·  ".join(partes) or "—")

    def gesto_ejecutado(self, gesto_id):
        """El detector ha disparado un gesto: el anillo vuelve a empezar."""
        self.progreso.disparado(time.monotonic())

    # ---------- Textos ----------

    def actualizar_activos(self):
        activos = [g for g in self.config["gestos"] if g["activo"]]
        n = len(activos)
        # Rejilla de «Gestos activos»: icono, gesto y lo que hace (dos columnas)
        for w in self.filas_activos:
            w.deleteLater()
        self.filas_activos = []
        if not activos:
            vacio = QLabel(tr("Ningún gesto activo. Actívalos en «Gestos»."), objectName="secundario")
            self.rejilla_activos.addWidget(vacio, 0, 0)
            self.filas_activos.append(vacio)
        for i, g in enumerate(activos[:MAX_ACTIVOS]):
            icono = QLabel()
            icono.setPixmap(pixmap(icono_de_gesto(g), TEMA.acento, 20))
            icono.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
            # Gesto arriba y lo que hace debajo: en una sola línea las dos cosas se cortaban
            texto = QWidget()
            lineas = QVBoxLayout(texto)
            lineas.setContentsMargins(0, 0, 0, 4)
            lineas.setSpacing(0)
            lineas.addWidget(TextoRecortado(nombre_gesto(g), objectName="nombre_fila"))
            lineas.addWidget(TextoRecortado(nombre_accion(g["accion"]), objectName="secundario"))
            fila, col = i // 2, (i % 2) * 2
            self.rejilla_activos.addWidget(icono, fila, col)
            self.rejilla_activos.addWidget(texto, fila, col + 1)
            self.rejilla_activos.setColumnStretch(col + 1, 1)
            self.filas_activos += [icono, texto]
        if n > MAX_ACTIVOS:
            mas = QLabel(tr("y {n} más…", n=n - MAX_ACTIVOS), objectName="tenue")
            self.rejilla_activos.addWidget(mas, MAX_ACTIVOS // 2, 1)
            self.filas_activos.append(mas)
        # Cuando la rejilla ya tenga su tamaño nuevo, se recoloca la cámara
        QTimer.singleShot(0, self._ajustar_camara)
        self.texto_activos.setText(tr("Ningún gesto activo") if n == 0 else (tr("1 gesto activo") if n == 1 else tr("{n} gestos activos", n=n)))
        self._pintar_estado()

    def poner_deshacer(self, disponible, descripcion="", atajo=""):
        self.boton_deshacer.setEnabled(disponible)
        ayuda = tr("Deshacer: {que}", que=tr(descripcion)) if disponible else tr("No hay nada que deshacer")
        self.boton_deshacer.setToolTip(ayuda + (f" ({atajo})" if atajo else ""))

    def poner_atajo(self, texto):
        self.ayuda_atajo.setText(tr("Atajo: {atajo}", atajo=texto))

    def anadir_historial(self, gesto, resultado, icono="zap", correcto=True):
        self.historial.anadir(gesto, resultado, icono, correcto)

