"""Pantalla Apariencia: aspecto (modo, paleta, cristal, animaciones), imagen de la cámara,
vista flotante y aviso flotante. Todos los cambios se ven al momento.

Escribe en config["interfaz"]. Señales: `cambiado` (guardar), `aplicar` (volver a aplicar el
tema y las ventanas flotantes) y `probar_aviso`.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QHBoxLayout, QLabel, QScrollArea,
                               QVBoxLayout, QWidget)

from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton, Deslizador, Interruptor, MuestraColor, Segmentado
from interfaz.componentes.panel import panel_con_capa
from interfaz.componentes.vista_previa import VistaPrevia
from interfaz.tema import sistema, tokens
from interfaz.tema.estado import TEMA
from interfaz.idioma import tr

MODOS = [("auto", "Automático"), ("claro", "Claro"), ("oscuro", "Oscuro")]
FONDOS = [("acrilico", "Acrílico"), ("mica", "Mica")]
POSICIONES = [("arriba_izquierda", "↖ Arriba izq."), ("arriba_derecha", "↗ Arriba der."),
              ("abajo_izquierda", "↙ Abajo izq."), ("abajo_derecha", "↘ Abajo der.")]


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

    def __init__(self, config, info_fondo=lambda: ""):
        super().__init__()
        self.interfaz = config["interfaz"]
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
                        self._panel_vista(), self._panel_aviso(), self._panel_sistema()]
        for panel in (self.paneles[0], self.paneles[3]):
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
        self.modo = Segmentado([tr(t) for _, t in MODOS], nombre_accesible=tr("Modo"))
        self.modo.cambiado.connect(lambda i: self._poner("modo", MODOS[i][0], True))
        capa.addWidget(fila(tr("Modo"), self.modo, tr("Automático sigue a Windows."), apilar=True))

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
        self.muestra_propia = MuestraColor("#888888", "Color propio…")
        self.muestra_propia.clicked.connect(self._elegir_color)
        self.grupo_paletas.addButton(self.muestra_propia)
        capa_colores.addWidget(self.muestra_propia)
        capa_colores.addStretch(1)
        capa.addWidget(fila(tr("Color principal"), colores,
                            tr("Cada paleta cambia también los colores del fondo. El último círculo es un color tuyo."),
                            apilar=True))

        self.fondo_animado = Interruptor(nombre_accesible=tr("Fondo animado"))
        self.fondo_animado.toggled.connect(lambda si: self._poner("fondo_animado", si, True))
        capa.addWidget(fila(tr("Fondo animado"), self.fondo_animado,
                            tr("Manchas de color que se mueven muy despacio detrás del cristal.")))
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
        capa.addWidget(fila(tr("Efectos avanzados"), self.avanzados, tr("Refracción real en la cápsula del gesto sobre la cámara (gasta algo más de CPU).")))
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
        capa.addWidget(fila(tr("Esqueleto de la mano"), self.esqueleto, tr("Puntos y líneas de cristal sobre tu mano.")))
        return panel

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
        self.posicion_aviso = Segmentado([t.split(" ", 1)[0] for _, t in POSICIONES], nombre_accesible=tr("Posición del aviso"))
        self.posicion_aviso.cambiado.connect(lambda i: self._poner("posicion_aviso", POSICIONES[i][0]))
        capa.addWidget(fila(tr("Posición"), self.posicion_aviso))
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
        self.aplicar_tema()

    def _poner(self, clave, valor, repintar=False):
        self.interfaz[clave] = valor
        if repintar:
            self.aplicar.emit()
        self.cambiado.emit()

    def _elegir_paleta(self, nombre):
        self.interfaz["color_propio"] = ""   # elegir una paleta quita el color propio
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
