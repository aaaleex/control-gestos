"""Pantalla Inicio: cámara grande con el esqueleto de cristal y el gesto en una cápsula
flotante (con el anillo de retención al mantenerlo) y, a la derecha, el reconocimiento (con su
interruptor), lo que se ve ahora y el historial reciente. Con la cámara apagada, en lugar del
visor hay un panel que explica cómo encenderla.

Mantiene las mismas señales y funciones que la página anterior (main.py las usa).
"""
from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar, QSizePolicy, QStackedWidget, QVBoxLayout,
                               QWidget)

from sistema.atajos import legible
from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton, Interruptor
from interfaz.componentes.historial import ListaHistorial
from interfaz.componentes.primeros_pasos import TarjetaPrimerosPasos
from interfaz.componentes.panel import Panel, TituloTarjeta, panel_con_capa
from interfaz.componentes.vista_camara import VistaCamara
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import ICONOS_GESTOS, icono_de_gesto, pixmap
from interfaz.idioma import nombre_accion, nombre_gesto, nombre_pose, tr, trn

ANCHO_COLUMNA = 340
ANCHO_MINIMO_VISOR, ALTO_MINIMO_VISOR = 400, 240
MAX_ACTIVOS = 5   # filas de «Gestos activos» que caben con la ventana a su tamaño inicial


class VisorApagado(Panel):
    """Lo que ocupa el sitio de la cámara mientras está apagada: icono, explicación y botón."""
    encender = Signal()

    def __init__(self):
        super().__init__(radio=tokens.RADIO_VISOR, sombra=False)
        capa = QVBoxLayout(self)
        capa.setContentsMargins(tokens.ESPACIO["xl"], tokens.ESPACIO["xl"], tokens.ESPACIO["xl"], tokens.ESPACIO["xl"])
        capa.setSpacing(tokens.ESPACIO["s"])
        capa.addStretch(1)
        self.icono = QLabel(alignment=Qt.AlignCenter)
        capa.addWidget(self.icono)
        capa.addSpacing(tokens.ESPACIO["xs"])
        titulo = QLabel(tr("Tu cámara está apagada"), objectName="titulo_vacio", alignment=Qt.AlignCenter)
        titulo.setWordWrap(True)
        capa.addWidget(titulo)
        texto = QLabel(tr("El vídeo se procesa 100% en tu equipo y nunca se guarda"), objectName="secundario",
                       alignment=Qt.AlignCenter)
        texto.setWordWrap(True)
        capa.addWidget(texto)
        capa.addSpacing(tokens.ESPACIO["m"])
        self.boton = Boton(tr("Encender cámara"), "camera", "boton_principal")
        self.boton.setMinimumHeight(tokens.ALTO_BOTON["medio"])
        self.boton.clicked.connect(self.encender)
        capa.addWidget(self.boton, alignment=Qt.AlignHCenter)
        capa.addStretch(1)
        self.aplicar_tema()

    def aplicar_tema(self):
        super().aplicar_tema()
        lado = tokens.ICONO_ESTADO_VACIO
        self.icono.setPixmap(pixmap("camera-off", TEMA.c["secundario"], lado, grosor=1.6))


class FilaActivo(QFrame):
    """Una fila de «Gestos activos»: icono y nombre a la izquierda; la acción, a la derecha."""

    def __init__(self, gesto, ultima=False):
        super().__init__(objectName="fila_activo_ultima" if ultima else "fila_activo")
        self.setMinimumHeight(tokens.ALTO_FILA_ACTIVO)
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(tokens.ESPACIO["m"])
        self.icono = QLabel()
        self.icono.setFixedWidth(24)
        self.icono.setPixmap(pixmap(icono_de_gesto(gesto), TEMA.acento, 20))
        capa.addWidget(self.icono)
        nombre = QLabel(nombre_gesto(gesto), objectName="nombre_fila")
        nombre.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)
        capa.addWidget(nombre)
        accion = QLabel(nombre_accion(gesto["accion"]), objectName="secundario")
        accion.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        accion.setWordWrap(True)   # en ventanas estrechas pasa a dos líneas en lugar de cortarse
        capa.addWidget(accion, stretch=1)
        self.setAccessibleName(f"{nombre_gesto(gesto)}: {nombre_accion(gesto['accion'])}")


class PantallaInicio(QWidget):
    pedir_alternar = Signal()  # el usuario pulsa el interruptor
    pedir_gestos = Signal()    # ir a la pantalla Gestos
    pedir_deshacer = Signal()  # deshacer la última acción
    pedir_pantalla = Signal(str)          # «Primeros pasos»: ir a esa pantalla
    primeros_pasos_cerrados = Signal()
    fps_cambiado = Signal(float)   # fps de la cámara, al ritmo de los textos (barra de título)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.activo = False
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
        capa.addLayout(cabecera)
        capa.addSpacing(14)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(tokens.ESPACIO["l"])
        capa.addLayout(cuerpo, stretch=1)

        # --- Cámara (arriba, llenando el recuadro sin franjas) y gestos activos debajo ---
        self.columna_camara = QVBoxLayout()
        self.columna_camara.setSpacing(0)
        cuerpo.addLayout(self.columna_camara, stretch=1)
        self.camara = VistaCamara(tr("Activa el reconocimiento para encender la cámara"),
                                  minimo=(ANCHO_MINIMO_VISOR, ALTO_MINIMO_VISOR), radio=tokens.RADIO_VISOR,
                                  encuadre="recortar")
        # Ancho, el que haya; alto, el que sobre entre 240 px y el de la imagen a ese ancho
        self.camara.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.camara.proporcion_cambiada.connect(self._ajustar_camara)
        self.apagado = VisorApagado()
        self.apagado.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.apagado.setMinimumSize(ANCHO_MINIMO_VISOR, ALTO_MINIMO_VISOR)
        self.apagado.encender.connect(self.pedir_alternar)
        # Uno u otro, nunca los dos (así el alto mínimo de la página no salta al cambiar)
        self.visor = QStackedWidget()
        self.visor.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.visor.setMinimumSize(ANCHO_MINIMO_VISOR, ALTO_MINIMO_VISOR)
        self.visor.addWidget(self.camara)
        self.visor.addWidget(self.apagado)
        self.visor.setCurrentWidget(self.apagado)
        # El visor se lleva casi todo el alto que sobre (hasta su máximo); el resto, abajo
        self.columna_camara.addWidget(self.visor, stretch=100)
        self.panel_activos, c = panel_con_capa(titulo=tr("Gestos activos"), espacio=0)
        self.lista_activos = QVBoxLayout()
        self.lista_activos.setSpacing(0)
        c.addLayout(self.lista_activos)
        self.columna_camara.addSpacing(tokens.ESPACIO["m"])
        self.columna_camara.addWidget(self.panel_activos)
        self.columna_camara.addStretch(1)

        # --- Columna derecha ---
        columna = QVBoxLayout()
        columna.setSpacing(tokens.ESPACIO["m"])
        cuerpo.addLayout(columna)

        # El reconocimiento es la tarjeta protagonista: su interruptor es el único control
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
        # «Primeros pasos» tras el tutorial, en el sitio de «Ahora» mientras se ve (se oculta
        # sola al completarla o al cerrarla, y «Ahora» vuelve)
        self.primeros = TarjetaPrimerosPasos(config, self.pedir_pantalla.emit, self.primeros_pasos_cerrados.emit,
                                             lambda visible: self.panel_ahora.setVisible(not visible))
        self.primeros.panel.setFixedWidth(ANCHO_COLUMNA)
        columna.insertWidget(columna.indexOf(self.panel_ahora), self.primeros.panel)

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
        """El visor crece con la ventana hasta el alto de la imagen a su ancho (más, serían
        franjas); con menos sitio, la imagen se recorta centrada. Solo depende del ancho: el
        alto mínimo de la página no cambia y la ventana no crece sola."""
        maximo = int(max(ALTO_MINIMO_VISOR, self.camara.alto_para(self.visor.width())))
        if self.visor.maximumHeight() != maximo:
            self.visor.setMaximumHeight(maximo)

    def _ver_camara(self, si):
        """El visor de la cámara o, apagada, el panel que explica cómo encenderla."""
        self.visor.setCurrentWidget(self.camara if si else self.apagado)

    def empezar_carga(self):
        """La cámara se está encendiendo: el visor, con su estado de carga."""
        self._ver_camara(True)
        self.camara.empezar_carga()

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
        self._ver_camara(activo)
        self._pintar_estado()

    def _pintar_estado(self):
        activo = self.activo
        self.texto_estado.setText(tr("Activo") if activo else tr("En pausa"))
        self.interruptor.setAccessibleName(tr("Pausar el reconocimiento") if activo else tr("Activar el reconocimiento"))
        self.panel_estado.poner_resaltado(activo)
        self.texto_estado.setStyleSheet(f"color: {TEMA.acento_texto if activo else TEMA.c['secundario']};")
        n = sum(1 for g in self.config["gestos"] if g["activo"])
        self.subtitulo.setText(
            trn("Reconociendo tus gestos · 1 activo", "Reconociendo tus gestos · {n} activos", n) if activo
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
        # Cápsula flotante: el gesto y, si se está manteniendo uno, cuánto falta para que se
        # dispare (lo calcula el detector: el anillo solo cambia mientras hay una pose en curso)
        gesto_id, progreso = datos.get("progreso") or (None, 0.0)
        gesto = next((g for g in self.config["gestos"] if g["id"] == gesto_id), None) if gesto_id else None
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
            partes.append(trn("1 dedo", "{n} dedos", datos["dedos"]))
        if datos["fps"]:
            partes.append(f"{datos['fps']:.0f} fps")
            self.fps_cambiado.emit(float(datos["fps"]))
        self.detalle.setText("  ·  ".join(partes) or "—")

    # ---------- Textos ----------

    def actualizar_activos(self):
        activos = [g for g in self.config["gestos"] if g["activo"]]
        n = len(activos)
        # «Gestos activos»: una fila por gesto (icono y nombre; la acción a la derecha)
        for w in self.filas_activos:
            w.deleteLater()
        self.filas_activos = []
        if not activos:
            vacio = QLabel(tr("Ningún gesto activo. Actívalos en «Gestos»."), objectName="secundario")
            vacio.setWordWrap(True)
            self.filas_activos.append(vacio)
        visibles = activos[:MAX_ACTIVOS]
        for i, g in enumerate(visibles):
            self.filas_activos.append(FilaActivo(g, ultima=i == len(visibles) - 1))
        if n > MAX_ACTIVOS:
            mas = QLabel(tr("y {n} más…", n=n - MAX_ACTIVOS), objectName="tenue")
            mas.setContentsMargins(0, tokens.ESPACIO["s"], 0, 0)
            self.filas_activos.append(mas)
        for w in self.filas_activos:
            self.lista_activos.addWidget(w)
        # Cuando la lista ya tenga su tamaño nuevo, se recoloca la cámara
        QTimer.singleShot(0, self._ajustar_camara)
        self.texto_activos.setText(tr("Ningún gesto activo") if n == 0 else trn("1 gesto activo", "{n} gestos activos", n))
        self._pintar_estado()

    def poner_deshacer(self, disponible, descripcion="", atajo=""):
        self.boton_deshacer.setEnabled(disponible)
        ayuda = tr("Deshacer: {que}", que=tr(descripcion)) if disponible else tr("No hay nada que deshacer")
        self.boton_deshacer.setToolTip(ayuda + (f" ({atajo})" if atajo else ""))

    def poner_atajo(self, texto):
        self.ayuda_atajo.setText(tr("Atajo: {atajo}", atajo=texto))

    def anadir_historial(self, gesto, resultado, icono="zap", correcto=True):
        self.historial.anadir(gesto, resultado, icono, correcto)

