"""Pantalla Apariencia: aspecto (modo, paleta, cristal, animaciones), mano del modo
pantalla, imagen de la cámara, vista flotante y aviso flotante. Todos los cambios se ven al
momento.

Escribe en config["interfaz"] y config["modo_pantalla"] (la mano proyectada). Señales:
`cambiado` (guardar), `aplicar` (volver a aplicar el tema y las ventanas flotantes),
`mano_cambiada` (el modo pantalla aplica el estilo nuevo) y `probar_aviso`.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QHBoxLayout, QLabel, QScrollArea,
                               QVBoxLayout, QWidget)

from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.editor_esqueleto import EditorEsqueleto
from interfaz.componentes.controles import Boton, Deslizador, Interruptor, MuestraColor, Segmentado
from interfaz.componentes.panel import panel_con_capa
from interfaz.componentes.selectores import SelectorEsquina, SelectorTarjetas
from interfaz.componentes.vista_mano import DescargaModelo, VistaMano, pintar_miniatura
from interfaz.componentes.vista_previa import VistaPrevia
from interfaz.tema import sistema, tokens
from interfaz.tema.estado import TEMA
from interfaz.idioma import tr

MODOS = [("auto", "Automático"), ("claro", "Claro"), ("oscuro", "Oscuro")]
# Aspecto general (interfaz/tema/tokens.py, DIRECCIONES)
DIRECCIONES = [("grafito", "Grafito"), ("cristal", "Cristal"), ("editorial", "Claro editorial")]
FONDOS = [("acrilico", "Acrílico"), ("mica", "Mica")]
# Estilos de la mano proyectada del modo pantalla
ESTILOS = [("cristal", "Cristal"), ("contorno", "Contorno"), ("silueta", "Silueta"), ("real", "Real"),
           ("esqueleto", "Esqueleto"), ("puntero", "Puntero")]
# Formas del puntero del pellizco (entre el pulgar y el índice)
FORMAS = [("anillo", "Anillo"), ("punto", "Punto"), ("cruz", "Cruz")]
POSICIONES = [("arriba_izquierda", "↖ Arriba izq."), ("arriba_derecha", "↗ Arriba der."),
              ("abajo_izquierda", "↙ Abajo izq."), ("abajo_derecha", "↘ Abajo der.")]
# Las mismas esquinas, dichas enteras (ayuda y lector de pantalla del diagrama del monitor)
ESQUINAS = ["Arriba a la izquierda", "Arriba a la derecha", "Abajo a la izquierda", "Abajo a la derecha"]


def fila(titulo, control, descripcion="", apilar=False):
    """Fila de ajuste: título (y descripción) a la izquierda y control a la derecha;
    con apilar=True, el control va debajo (para selectores anchos)."""
    w = QWidget()
    capa = QVBoxLayout(w) if apilar else QHBoxLayout(w)
    capa.setContentsMargins(0, 4, 0, 4)
    textos = QVBoxLayout()
    textos.setSpacing(1)
    textos.addWidget(QLabel(titulo, objectName="nombre_fila"))
    if descripcion:
        d = QLabel(descripcion, objectName="secundario")
        d.setWordWrap(True)
        textos.addWidget(d)
    capa.addLayout(textos, stretch=0 if apilar else 1)
    if apilar:
        capa.setSpacing(8)
        capa.addWidget(control)
    else:
        capa.addWidget(control, alignment=Qt.AlignRight | Qt.AlignVCenter)
    return w


class PantallaApariencia(QWidget):
    cambiado = Signal()
    aplicar = Signal()
    probar_aviso = Signal()
    mano_cambiada = Signal()

    def __init__(self, config, info_fondo=lambda: ""):
        super().__init__()
        self.interfaz = config["interfaz"]
        self.op_mano = config["modo_pantalla"]
        # Los colores de la mano, el puntero y la interfaz salen del tema «Liquid Glass»
        # (nucleo/tema_cristal.py): al elegirlos aquí también se guardan allí
        self.material = config["cristal"]["material"]
        self.descarga = None
        self.info_fondo = info_fondo
        TEMA.registrar(self)

        desplazable = QScrollArea(widgetResizable=True)
        desplazable.setFrameShape(QScrollArea.NoFrame)
        contenido = QWidget()
        desplazable.setWidget(contenido)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(desplazable)

        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(28, 6, 24, 24)
        capa.setSpacing(4)
        capa.addWidget(QLabel(tr("Apariencia"), objectName="titulo_pagina"))
        capa.addWidget(QLabel(tr("Los cambios se ven al momento."), objectName="subtitulo_pagina"))
        capa.addSpacing(8)

        # Dos columnas que crecen por separado (cada panel con su alto natural)
        columnas = QHBoxLayout()
        columnas.setSpacing(4)
        izquierda, derecha = QVBoxLayout(), QVBoxLayout()
        izquierda.setSpacing(0)
        derecha.setSpacing(0)
        self.paneles = [self._panel_aspecto(), self._panel_previa(), self._panel_camara(),
                        self._panel_vista(), self._panel_aviso(), self._panel_sistema(), self._panel_mano(),
                        self._panel_esqueleto()]
        for panel in (self.paneles[0], self.paneles[6], self.paneles[7], self.paneles[3]):
            izquierda.addWidget(panel)
        for panel in (self.paneles[1], self.paneles[2], self.paneles[4], self.paneles[5]):
            derecha.addWidget(panel)
        izquierda.addStretch(1)
        derecha.addStretch(1)
        columnas.addLayout(izquierda, stretch=3)
        columnas.addLayout(derecha, stretch=2)
        capa.addLayout(columnas)
        capa.addStretch(1)
        self.cargar()

    def showEvent(self, e):
        super().showEvent(e)
        escalonar(self.paneles)

    # ---------- Paneles ----------

    def _panel_aspecto(self):
        panel, capa = panel_con_capa(titulo=tr("Aspecto"), espacio=6)
        self.direccion = Segmentado([tr(t) for _, t in DIRECCIONES], nombre_accesible=tr("Estilo de la interfaz"))
        self.direccion.cambiado.connect(lambda i: self._poner("direccion", DIRECCIONES[i][0], True))
        capa.addWidget(fila(tr("Estilo"), self.direccion,
                            tr("Grafito: sobrio, con superficies sólidas. Cristal: translúcido (Liquid Glass). "
                               "Claro editorial: claro y minimalista."), apilar=True))
        self.modo = Segmentado([tr(t) for _, t in MODOS], nombre_accesible=tr("Modo"))
        self.modo.cambiado.connect(lambda i: self._poner("modo", MODOS[i][0], True))
        self.fila_modo = fila(tr("Modo"), self.modo, tr("Automático sigue a Windows."), apilar=True)
        capa.addWidget(self.fila_modo)

        colores = QWidget()
        capa_colores = QHBoxLayout(colores)
        capa_colores.setContentsMargins(0, 0, 0, 0)
        capa_colores.setSpacing(2)
        self.grupo_paletas = QButtonGroup(self)
        self.muestras = {}
        for nombre, datos in tokens.PALETAS.items():
            muestra = MuestraColor(datos["acento"], tr(nombre))
            muestra.clicked.connect(lambda _=False, n=nombre: self._elegir_paleta(n))
            self.grupo_paletas.addButton(muestra)
            self.muestras[nombre] = muestra
            capa_colores.addWidget(muestra)
        self.muestra_propia = MuestraColor("#888888", tr("Color propio…"), marca="pipette")
        self.muestra_propia.clicked.connect(self._elegir_color)
        self.grupo_paletas.addButton(self.muestra_propia)
        capa_colores.addWidget(self.muestra_propia)
        capa_colores.addStretch(1)
        capa.addWidget(fila(tr("Color principal"), colores,
                            tr("Cada paleta cambia también los colores del fondo. El último círculo es un color tuyo."),
                            apilar=True))

        self.fondo_animado = Interruptor(nombre_accesible=tr("Fondo animado"))
        self.fondo_animado.toggled.connect(lambda si: self._poner("fondo_animado", si, True))
        self.fila_fondo_animado = fila(tr("Fondo animado"), self.fondo_animado,
                                       tr("Manchas de color que se mueven muy despacio detrás del cristal."))
        capa.addWidget(self.fila_fondo_animado)
        self.reducida = Interruptor(nombre_accesible=tr("Transparencia reducida"))
        self.reducida.toggled.connect(lambda si: self._poner("transparencia_reducida", si, True))
        capa.addWidget(fila(tr("Transparencia reducida"), self.reducida,
                            tr("Superficies opacas en lugar de cristal: más legible y más ligero.")))
        self.animaciones = Interruptor(nombre_accesible=tr("Animaciones"))
        self.animaciones.toggled.connect(lambda si: self._poner("animaciones", si, True))
        self.fila_animaciones = fila(tr("Animaciones"), self.animaciones, " ")
        self.nota_animaciones = self.fila_animaciones.findChildren(QLabel)[-1]
        capa.addWidget(self.fila_animaciones)
        self.fondo_sistema = Segmentado([tr(t) for _, t in FONDOS], nombre_accesible=tr("Fondo de Windows"))
        self.fondo_sistema.cambiado.connect(lambda i: self._poner("fondo_sistema", FONDOS[i][0], True))
        self.fila_fondo = fila(tr("Fondo de Windows"), self.fondo_sistema,
                               tr("Acrílico desenfoca lo que hay detrás; Mica tiñe con tu fondo de escritorio."),
                               apilar=True)
        capa.addWidget(self.fila_fondo)
        self.avanzados = Interruptor(nombre_accesible=tr("Efectos avanzados"))
        self.avanzados.toggled.connect(lambda si: self._poner("efectos_avanzados", si, True))
        self.fila_avanzados = fila(tr("Efectos avanzados"), self.avanzados,
                                   tr("Refracción real en la cápsula del gesto sobre la cámara (gasta algo más de CPU)."))
        capa.addWidget(self.fila_avanzados)
        return panel

    def _panel_previa(self):
        panel, capa = panel_con_capa(titulo=tr("Vista previa"), espacio=6)
        capa.addWidget(VistaPrevia())
        return panel

    def _panel_sistema(self):
        panel, capa = panel_con_capa(titulo=tr("Tu sistema"), espacio=4)
        self.texto_sistema = QLabel(objectName="secundario")
        self.texto_sistema.setWordWrap(True)
        self.texto_sistema.setTextFormat(Qt.RichText)
        capa.addWidget(self.texto_sistema)
        return panel

    def _panel_camara(self):
        panel, capa = panel_con_capa(titulo=tr("Imagen de la cámara"), espacio=4)
        self.mostrar_camara = Interruptor(nombre_accesible=tr("Mostrar la imagen en Inicio"))
        self.mostrar_camara.toggled.connect(lambda si: self._poner("mostrar_camara", si))
        capa.addWidget(fila(tr("Mostrar la imagen en Inicio"), self.mostrar_camara))
        self.esqueleto = Interruptor(nombre_accesible=tr("Dibujar el esqueleto de la mano"))
        self.esqueleto.toggled.connect(lambda si: self._poner("esqueleto", si))
        capa.addWidget(fila(tr("Esqueleto de la mano"), self.esqueleto,
                            tr("Encima de tu mano; el estilo se elige en «Esqueleto de la mano».")))
        return panel

    def _panel_esqueleto(self):
        """Cómo se dibuja el esqueleto (en la cámara y en el modo pantalla)."""
        panel, capa = panel_con_capa(titulo=tr("Esqueleto de la mano"), espacio=6)
        capa.addWidget(QLabel(tr("Se usa en la imagen de la cámara y en el modo pantalla (estilo «Esqueleto»)."),
                              objectName="secundario", wordWrap=True))
        self.editor_esqueleto = EditorEsqueleto(self.interfaz)
        self.editor_esqueleto.cambiado.connect(self._esqueleto_cambiado)
        capa.addWidget(self.editor_esqueleto)
        return panel

    def _esqueleto_cambiado(self):
        self.vista_mano.update()
        self.mano_cambiada.emit()
        self.cambiado.emit()

    def _panel_mano(self):
        """La mano proyectada sobre el escritorio en el modo pantalla."""
        panel, capa = panel_con_capa(titulo=tr("Mano en el modo pantalla"), espacio=6)
        self.estilo_mano = SelectorTarjetas(
            [(tr(t), lambda p, r, e=e: pintar_miniatura(p, r, e, self.op_mano)) for e, t in ESTILOS],
            nombre_accesible=tr("Estilo de la mano"))
        self.estilo_mano.cambiado.connect(lambda i: self._poner_mano("estilo", ESTILOS[i][0]))
        capa.addWidget(fila(tr("Estilo"), self.estilo_mano,
                            tr("Cristal, contorno luminoso o silueta sólida: una mano dibujada, sin píxeles de "
                               "la cámara. Real: tu mano recortada. Esqueleto: con el estilo de abajo. Puntero: "
                               "solo el punto del pellizco."), apilar=True))
        self.vista_mano = VistaMano(self.op_mano)
        capa.addWidget(self.vista_mano)
        # Estilo «real»: el modelo de segmentación y su consumo
        self.fila_real = QWidget()
        capa_real = QVBoxLayout(self.fila_real)
        capa_real.setContentsMargins(0, 2, 0, 2)
        capa_real.setSpacing(6)
        self.texto_real = QLabel(objectName="secundario", wordWrap=True)
        capa_real.addWidget(self.texto_real)
        self.boton_descargar = Boton(tr("Descargar el modelo (244 KB)"), "download")
        self.boton_descargar.setToolTip(tr("Modelo oficial de MediaPipe, desde la web de Google. Se comprueba su "
                                           "huella SHA-256 antes de usarlo."))
        self.boton_descargar.clicked.connect(self._descargar_modelo)
        capa_real.addWidget(self.boton_descargar, alignment=Qt.AlignLeft)
        capa.addWidget(self.fila_real)

        self.opacidad_mano = Deslizador(0.2, 1.0, 0.05, "{:.0%}", nombre_accesible=tr("Opacidad de la mano"))
        self.opacidad_mano.cambiado.connect(lambda v: self._poner_mano("opacidad", v))
        capa.addWidget(fila(tr("Opacidad"), self.opacidad_mano, apilar=True))
        self.tamano_mano = Deslizador(0.6, 1.6, 0.05, "{:.0%}", nombre_accesible=tr("Tamaño de la mano"))
        self.tamano_mano.cambiado.connect(lambda v: self._poner_mano("tamano", v))
        capa.addWidget(fila(tr("Tamaño"), self.tamano_mano, apilar=True))
        self.brillo_mano = Deslizador(0.0, 1.0, 0.05, "{:.0%}", nombre_accesible=tr("Brillo de la mano"))
        self.brillo_mano.cambiado.connect(lambda v: self._poner_mano("brillo", v))
        capa.addWidget(fila(tr("Brillo"), self.brillo_mano, tr("Resplandor alrededor de la mano y de la estela."),
                            apilar=True))
        colores = QWidget()
        capa_colores = QHBoxLayout(colores)
        capa_colores.setContentsMargins(0, 0, 0, 0)
        self.muestra_tinte = MuestraColor("#888888", tr("Color de la mano"))
        self.muestra_tinte.setCheckable(False)
        self.muestra_tinte.clicked.connect(self._elegir_tinte)
        self.boton_tinte = Boton(tr("Usar el color principal"), "rotate-ccw", "boton_plano")
        self.boton_tinte.clicked.connect(lambda: self._poner_mano("tinte", ""))
        capa_colores.addWidget(self.muestra_tinte)
        capa_colores.addWidget(self.boton_tinte)
        capa_colores.addStretch(1)
        capa.addWidget(fila(tr("Color"), colores, apilar=True))
        self.estela_mano = Interruptor(nombre_accesible=tr("Estela"))
        self.estela_mano.toggled.connect(lambda si: self._poner_mano("estela", si))
        capa.addWidget(fila(tr("Estela"), self.estela_mano, tr("Rastro de luz detrás de la punta del índice al moverla.")))
        self.espejo_mano = Interruptor(nombre_accesible=tr("Como en un espejo"))
        self.espejo_mano.toggled.connect(lambda si: self._poner_mano("espejo", si))
        capa.addWidget(fila(tr("Como en un espejo"), self.espejo_mano,
                            tr("Desactivado, la mano se ve al revés (como la vería otra persona).")))

        # --- Puntero: entre el pulgar y el índice (donde se hace el clic) ---
        separador = QLabel(tr("Puntero"), objectName="nombre_fila")
        separador.setContentsMargins(0, 10, 0, 0)
        capa.addWidget(separador)
        capa.addWidget(QLabel(tr("Está entre las puntas del pulgar y el índice: se cierra al juntarlos y se "
                                 "llena al hacer clic."), objectName="secundario", wordWrap=True))
        self.forma_puntero = Segmentado([tr(t) for _, t in FORMAS], nombre_accesible=tr("Forma del puntero"))
        self.forma_puntero.cambiado.connect(lambda i: self._poner_puntero("forma", FORMAS[i][0]))
        capa.addWidget(fila(tr("Forma"), self.forma_puntero, apilar=True))
        self.tamano_puntero = Deslizador(0.6, 1.8, 0.05, "{:.0%}", nombre_accesible=tr("Tamaño del puntero"))
        self.tamano_puntero.cambiado.connect(lambda v: self._poner_puntero("tamano", v))
        capa.addWidget(fila(tr("Tamaño del puntero"), self.tamano_puntero, apilar=True))
        self.brillo_puntero = Deslizador(0.0, 1.0, 0.05, "{:.0%}", nombre_accesible=tr("Brillo del puntero"))
        self.brillo_puntero.cambiado.connect(lambda v: self._poner_puntero("brillo", v))
        capa.addWidget(fila(tr("Brillo del puntero"), self.brillo_puntero, apilar=True))
        colores = QWidget()
        capa_colores = QHBoxLayout(colores)
        capa_colores.setContentsMargins(0, 0, 0, 0)
        self.muestra_puntero = MuestraColor("#888888", tr("Color del puntero"))
        self.muestra_puntero.setCheckable(False)
        self.muestra_puntero.clicked.connect(self._elegir_color_puntero)
        self.boton_color_puntero = Boton(tr("Como la mano"), "rotate-ccw", "boton_plano")
        self.boton_color_puntero.clicked.connect(lambda: self._poner_puntero("color", ""))
        capa_colores.addWidget(self.muestra_puntero)
        capa_colores.addWidget(self.boton_color_puntero)
        capa_colores.addStretch(1)
        capa.addWidget(fila(tr("Color del puntero"), colores, apilar=True))
        self.hilo_puntero = Interruptor(nombre_accesible=tr("Hilo entre los dedos"))
        self.hilo_puntero.toggled.connect(lambda si: self._poner_puntero("hilo", si))
        capa.addWidget(fila(tr("Hilo entre los dedos"), self.hilo_puntero,
                            tr("Una línea fina de cristal entre las puntas del pulgar y el índice.")))
        self.sonido_puntero = Interruptor(nombre_accesible=tr("Sonido al hacer clic"))
        self.sonido_puntero.toggled.connect(lambda si: self._poner_puntero("sonido", si))
        capa.addWidget(fila(tr("Sonido al hacer clic"), self.sonido_puntero, tr("Un «tic» suave al pellizcar.")))
        return panel

    def _poner_puntero(self, clave, valor):
        self.op_mano["puntero"][clave] = valor
        if clave == "color":
            self.material["color_puntero"] = valor
        self._actualizar_mano()
        self.mano_cambiada.emit()
        self.cambiado.emit()

    def _elegir_color_puntero(self):
        actual = self.op_mano["puntero"].get("color") or self.op_mano.get("tinte") or TEMA.acento
        color = QColorDialog.getColor(QColor(actual), self, tr("Color del puntero"))
        if color.isValid():
            self._poner_puntero("color", color.name())

    def _poner_mano(self, clave, valor):
        self.op_mano[clave] = valor
        if clave == "tinte":
            self.material["color_mano"] = valor
        self._actualizar_mano()
        self.mano_cambiada.emit()
        self.cambiado.emit()

    def _actualizar_mano(self):
        """Vista previa, color y estado del estilo «real»."""
        from motor.segmentacion import modelo_listo
        op = self.op_mano
        self.vista_mano.update()
        self.estilo_mano.refrescar()
        self.muestra_tinte.color = op.get("tinte") or TEMA.acento
        self.muestra_tinte.update()
        self.boton_tinte.setEnabled(bool(op.get("tinte")))
        puntero = op["puntero"]
        self.muestra_puntero.color = puntero.get("color") or op.get("tinte") or TEMA.acento
        self.muestra_puntero.update()
        self.boton_color_puntero.setEnabled(bool(puntero.get("color")))
        real = op["estilo"] == "real"
        self.fila_real.setVisible(real)
        if not real:
            return
        descargando = self.descarga is not None and self.descarga.isRunning()
        listo = not descargando and modelo_listo()
        self.boton_descargar.setVisible(not listo)
        self.boton_descargar.setEnabled(not descargando)
        if listo:
            self.texto_real.setText(tr("Gasta más CPU que el cristal (unos 13 ms más por fotograma): si el "
                                       "equipo va justo, usa Cristal."))
        elif not descargando:
            self.texto_real.setText(tr("Necesita el modelo de segmentación de MediaPipe. Mientras no esté, se "
                                       "ve la mano de cristal."))

    def _descargar_modelo(self):
        self.descarga = DescargaModelo(self)
        self.descarga.progreso.connect(
            lambda v: self.texto_real.setText(tr("Descargando… {p}", p=f"{v:.0%}")))
        self.descarga.terminado.connect(self._fin_descarga)
        self.texto_real.setText(tr("Descargando…"))
        self.descarga.start()
        self._actualizar_mano()

    def _fin_descarga(self, bien, error):
        self._actualizar_mano()
        if bien:
            self.mano_cambiada.emit()   # el modo pantalla ya puede recortar
        else:
            self.texto_real.setText(tr("No se ha podido descargar el modelo: {error}", error=error))
            self.boton_descargar.setText(tr("Reintentar la descarga"))

    def _elegir_tinte(self):
        color = QColorDialog.getColor(QColor(self.op_mano.get("tinte") or TEMA.acento), self, tr("Color de la mano"))
        if color.isValid():
            self._poner_mano("tinte", color.name())

    def _panel_vista(self):
        panel, capa = panel_con_capa(titulo=tr("Vista flotante"), espacio=4)
        self.vista = Interruptor(nombre_accesible=tr("Mostrar la vista flotante"))
        self.vista.toggled.connect(lambda si: self._poner("vista_flotante", si, True))
        capa.addWidget(fila(tr("Mostrar la vista flotante"), self.vista,
                            tr("Mini imagen de la cámara, siempre encima, mientras el reconocimiento está activo.")))
        self.tamano = Deslizador(200, 520, 10, "{:.0f} px", nombre_accesible=tr("Tamaño"))
        self.tamano.cambiado.connect(lambda v: self._poner("tamano_vista", int(v), True))
        capa.addWidget(fila(tr("Tamaño"), self.tamano, apilar=True))
        self.posicion_vista = Segmentado([tr(t) for _, t in POSICIONES], nombre_accesible=tr("Posición de la vista"))
        self.posicion_vista.cambiado.connect(lambda i: self._poner("posicion_vista", POSICIONES[i][0], True))
        capa.addWidget(fila(tr("Posición"), self.posicion_vista, apilar=True))
        return panel

    def _panel_aviso(self):
        panel, capa = panel_con_capa(titulo=tr("Aviso al ejecutar una acción"), espacio=4)
        self.aviso = Interruptor(nombre_accesible=tr("Mostrar el aviso"))
        self.aviso.toggled.connect(lambda si: self._poner("aviso", si))
        capa.addWidget(fila(tr("Mostrar el aviso"), self.aviso, tr("Aparece un momento sin quitarte el foco.")))
        # Un monitor con sus cuatro esquinas: se pulsa (o se elige con las flechas) donde sale
        self.posicion_aviso = SelectorEsquina([tr(t) for t in ESQUINAS], nombre_accesible=tr("Posición del aviso"))
        self.posicion_aviso.cambiado.connect(lambda i: self._poner("posicion_aviso", POSICIONES[i][0]))
        capa.addWidget(fila(tr("Posición"), self.posicion_aviso, tr("Esquina de la pantalla donde aparece.")))
        self.duracion = Deslizador(0.5, 5.0, 0.1, "{:.1f} s", nombre_accesible=tr("Duración del aviso"))
        self.duracion.cambiado.connect(lambda v: self._poner("duracion_aviso", v))
        capa.addWidget(fila(tr("Duración"), self.duracion, apilar=True))
        probar = Boton(tr("Probar el aviso"), "bell")
        probar.clicked.connect(self.probar_aviso)
        capa.addWidget(probar, alignment=Qt.AlignLeft)
        return panel

    # ---------- Datos ----------

    def cargar(self):
        """Pone los controles con los valores de la configuración (sin animar ni avisar)."""
        i = self.interfaz
        direcciones = [d for d, _ in DIRECCIONES]
        self.direccion.poner(direcciones.index(i.get("direccion", "grafito"))
                             if i.get("direccion", "grafito") in direcciones else 0, animar=False)
        claves = [m for m, _ in MODOS]
        self.modo.poner(claves.index(i["modo"]) if i["modo"] in claves else 0, animar=False)
        if i.get("color_propio"):
            self.muestra_propia.color = i["color_propio"]
            self.muestra_propia.setChecked(True)
        else:
            self.muestras.get(i["paleta"], self.muestras[tokens.PALETA_POR_DEFECTO]).setChecked(True)
        for interruptor, clave in ((self.fondo_animado, "fondo_animado"), (self.reducida, "transparencia_reducida"),
                                   (self.animaciones, "animaciones"), (self.mostrar_camara, "mostrar_camara"),
                                   (self.avanzados, "efectos_avanzados"),
                                   (self.esqueleto, "esqueleto"), (self.vista, "vista_flotante"), (self.aviso, "aviso")):
            interruptor.blockSignals(True)
            interruptor.setChecked(bool(i[clave]))
            interruptor.blockSignals(False)
        self.fondo_sistema.poner(1 if i["fondo_sistema"] == "mica" else 0, animar=False)
        posiciones = [p for p, _ in POSICIONES]
        self.posicion_vista.poner(posiciones.index(i["posicion_vista"]) if i["posicion_vista"] in posiciones else 3, animar=False)
        self.posicion_aviso.poner(posiciones.index(i["posicion_aviso"]) if i["posicion_aviso"] in posiciones else 1, animar=False)
        self.tamano.poner(i["tamano_vista"])
        self.duracion.poner(i["duracion_aviso"])
        op = self.op_mano
        estilos = [e for e, _ in ESTILOS]
        self.estilo_mano.poner(estilos.index(op["estilo"]) if op["estilo"] in estilos else 0, animar=False)
        for control, clave in ((self.opacidad_mano, "opacidad"), (self.tamano_mano, "tamano"),
                               (self.brillo_mano, "brillo")):
            control.blockSignals(True)
            control.poner(op[clave])
            control.blockSignals(False)
        for interruptor, clave in ((self.estela_mano, "estela"), (self.espejo_mano, "espejo")):
            interruptor.blockSignals(True)
            interruptor.setChecked(bool(op[clave]))
            interruptor.blockSignals(False)
        puntero = op["puntero"]
        formas = [f for f, _ in FORMAS]
        self.forma_puntero.poner(formas.index(puntero["forma"]) if puntero["forma"] in formas else 0, animar=False)
        for control, clave in ((self.tamano_puntero, "tamano"), (self.brillo_puntero, "brillo")):
            control.poner(puntero[clave])
        for interruptor, clave in ((self.hilo_puntero, "hilo"), (self.sonido_puntero, "sonido")):
            interruptor.blockSignals(True)
            interruptor.setChecked(bool(puntero[clave]))
            interruptor.blockSignals(False)
        self._actualizar_mano()
        self.aplicar_tema()

    def _poner(self, clave, valor, repintar=False):
        self.interfaz[clave] = valor
        if clave == "color_propio":
            self.material["color_interfaz"] = valor
        if repintar:
            self.aplicar.emit()
        self.cambiado.emit()

    def _elegir_paleta(self, nombre):
        self.interfaz["color_propio"] = ""   # elegir una paleta quita el color propio
        self.material["color_interfaz"] = ""
        self._poner("paleta", nombre, True)

    def _elegir_color(self):
        actual = self.interfaz.get("color_propio") or TEMA.acento
        color = QColorDialog.getColor(QColor(actual), self, tr("Color principal"))
        if color.isValid():
            self.muestra_propia.color = color.name()
            self._poner("color_propio", color.name(), True)
        else:
            self.cargar()  # cancelado: volver a marcar lo que había

    def aplicar_tema(self):
        """Lo que depende del estado real (p. ej. lo que Windows no permite)."""
        if hasattr(self, "vista_mano"):
            self._actualizar_mano()
        # Lo que solo tiene sentido con cristal se oculta en las direcciones sobrias
        cristal = not TEMA.datos_direccion["solida"]
        for f in (self.fila_fondo_animado, self.fila_fondo, self.fila_avanzados):
            f.setVisible(cristal)
        self.fila_modo.setEnabled(TEMA.datos_direccion["modo"] is None)
        self.fila_fondo.setEnabled(TEMA.tipo_fondo == "nativo")
        self.fondo_animado.setEnabled(TEMA.animaciones and not TEMA.reducida)
        self.avanzados.setEnabled(not TEMA.reducida)
        if not TEMA.animaciones_por_windows:
            self.nota_animaciones.setText(tr("Windows tiene desactivados los efectos de animación: se respeta."))
        else:
            self.nota_animaciones.setText(tr("Transiciones, rebotes y aparición escalonada."))
        if TEMA.reducida_por_windows:
            self.reducida.setToolTip(tr("Windows tiene desactivada la transparencia: se usan superficies opacas."))
        si_no = lambda v: tr("sí") if v else tr("no")  # noqa: E731
        self.texto_sistema.setText(
            f"<b>{sistema.nombre_windows()}</b><br>"
            + tr("Fondo en uso: {fondo}", fondo=tr(self.info_fondo() or "—")) + "<br>"
            + tr("Modo de Windows: {modo}", modo=tr(sistema.modo_sistema())) + "<br>"
            + tr("Transparencia de Windows: {v}", v=si_no(not TEMA.reducida_por_windows)) + "<br>"
            + tr("Animaciones de Windows: {v}", v=si_no(TEMA.animaciones_por_windows)))
