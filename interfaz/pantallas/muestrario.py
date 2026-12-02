"""Pantalla de ejemplo del sistema de diseño (fase A).

Arriba, los ajustes de apariencia con efecto inmediato (modo, paleta, transparencia,
animaciones, fondo de Windows); abajo, todos los controles y una lista con aparición
escalonada. En la fase C esta pantalla se convierte en «Apariencia».
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea,
                               QVBoxLayout, QWidget)

from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton, Deslizador, Interruptor, MuestraColor, Segmentado
from interfaz.componentes.panel import Panel, panel_con_capa
from interfaz.tema import sistema, tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap

MODOS = [("auto", "Automático"), ("claro", "Claro"), ("oscuro", "Oscuro")]
FONDOS = [("acrilico", "Acrílico"), ("mica", "Mica")]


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
    capa.addLayout(textos, stretch=1)
    if apilar:
        capa.setSpacing(8)
        capa.addWidget(control)
    else:
        capa.addWidget(control, alignment=Qt.AlignRight | Qt.AlignVCenter)
    return w


class FilaLista(Panel):
    """Fila de ejemplo con icono, textos e interruptor (así serán las tarjetas de gestos)."""

    def __init__(self, icono, titulo, detalle, activo=True):
        super().__init__(radio=tokens.RADIO["tarjeta"], sombra=False)
        self.icono = icono
        capa = QHBoxLayout(self)
        capa.setContentsMargins(14, 10, 14, 10)
        capa.setSpacing(12)
        self.imagen = QLabel()
        self.imagen.setFixedSize(36, 36)
        self.imagen.setAlignment(Qt.AlignCenter)
        capa.addWidget(self.imagen)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(QLabel(titulo, objectName="nombre_fila"))
        textos.addWidget(QLabel(detalle, objectName="secundario"))
        capa.addLayout(textos, stretch=1)
        interruptor = Interruptor(nombre_accesible=titulo)
        interruptor.blockSignals(True)
        interruptor.setChecked(activo)
        interruptor.blockSignals(False)
        capa.addWidget(interruptor)
        self.aplicar_tema()

    def aplicar_tema(self):
        self.imagen.setPixmap(pixmap(self.icono, TEMA.acento, 24))


class Muestrario(QWidget):
    """`preferencias_cambiadas(dict)`: el usuario ha cambiado algo de la apariencia."""
    preferencias_cambiadas = Signal(dict)

    def __init__(self, preferencias, info_fondo=lambda: ""):
        super().__init__()
        self.preferencias = preferencias
        self.info_fondo = info_fondo
        TEMA.registrar(self)

        desplazable = QScrollArea()
        desplazable.setWidgetResizable(True)
        desplazable.setFrameShape(QScrollArea.NoFrame)
        contenido = QWidget()
        desplazable.setWidget(contenido)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(desplazable)

        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(28, 6, 28, 24)
        capa.setSpacing(6)
        capa.addWidget(QLabel("Apariencia", objectName="titulo_pagina"))
        subtitulo = QLabel("Pantalla de ejemplo del sistema de diseño Liquid Glass: los cambios se ven al momento.",
                           objectName="subtitulo_pagina")
        subtitulo.setWordWrap(True)
        capa.addWidget(subtitulo)
        capa.addSpacing(8)

        rejilla = QGridLayout()
        rejilla.setSpacing(4)
        rejilla.setColumnStretch(0, 3)
        rejilla.setColumnStretch(1, 2)
        rejilla.addWidget(self._panel_apariencia(), 0, 0, 2, 1)
        rejilla.addWidget(self._panel_sistema(), 0, 1)
        rejilla.addWidget(self._panel_controles(), 1, 1)
        rejilla.addWidget(self._panel_lista(), 2, 0, 1, 2)
        capa.addLayout(rejilla)
        capa.addStretch(1)
        self._cargar()

    # ---------- Paneles ----------

    def _panel_apariencia(self):
        panel, capa = panel_con_capa(titulo="Aspecto", espacio=6)
        self.modo = Segmentado([t for _, t in MODOS], nombre_accesible="Modo")
        self.modo.cambiado.connect(lambda i: self._cambiar("modo", MODOS[i][0]))
        capa.addWidget(fila("Modo", self.modo, "Automático sigue a Windows.", apilar=True))

        colores = QWidget()
        capa_colores = QHBoxLayout(colores)
        capa_colores.setContentsMargins(0, 0, 0, 0)
        capa_colores.setSpacing(2)
        self.grupo_paletas = QButtonGroup(self)
        self.muestras = {}
        for nombre, datos in tokens.PALETAS.items():
            muestra = MuestraColor(datos["acento"], nombre)
            muestra.clicked.connect(lambda _=False, n=nombre: self._cambiar("paleta", n))
            self.grupo_paletas.addButton(muestra)
            self.muestras[nombre] = muestra
            capa_colores.addWidget(muestra)
        capa.addWidget(fila("Paleta", colores, "Color principal y colores del fondo."))

        self.fondo_animado = Interruptor(nombre_accesible="Fondo animado")
        self.fondo_animado.toggled.connect(lambda si: self._cambiar("fondo_animado", si))
        capa.addWidget(fila("Fondo animado", self.fondo_animado,
                            "Manchas de color que se mueven muy despacio detrás del cristal."))
        self.reducida = Interruptor(nombre_accesible="Transparencia reducida")
        self.reducida.toggled.connect(lambda si: self._cambiar("transparencia_reducida", si))
        capa.addWidget(fila("Transparencia reducida", self.reducida,
                            "Superficies opacas en lugar de cristal: más legible y más ligero."))
        self.animaciones = Interruptor(nombre_accesible="Animaciones")
        self.animaciones.toggled.connect(lambda si: self._cambiar("animaciones", si))
        self.fila_animaciones = fila("Animaciones", self.animaciones, "Transiciones, rebotes y aparición escalonada.")
        capa.addWidget(self.fila_animaciones)
        self.fondo_sistema = Segmentado([t for _, t in FONDOS], nombre_accesible="Fondo de Windows")
        self.fondo_sistema.cambiado.connect(lambda i: self._cambiar("fondo_sistema", FONDOS[i][0]))
        self.fila_fondo = fila("Fondo de Windows", self.fondo_sistema,
                               "Acrílico desenfoca lo que hay detrás; Mica tiñe con tu fondo de escritorio.",
                               apilar=True)
        capa.addWidget(self.fila_fondo)
        self.avanzados = Interruptor(nombre_accesible="Efectos avanzados")
        self.avanzados.setEnabled(False)
        capa.addWidget(fila("Efectos avanzados", self.avanzados, "Refracción en la cápsula del gesto (fase E)."))
        return panel

    def _panel_sistema(self):
        panel, capa = panel_con_capa(titulo="Tu sistema", espacio=4)
        self.texto_sistema = QLabel(objectName="secundario")
        self.texto_sistema.setWordWrap(True)
        self.texto_sistema.setTextFormat(Qt.RichText)
        capa.addWidget(self.texto_sistema)
        capa.addStretch(1)
        return panel

    def _panel_controles(self):
        panel, capa = panel_con_capa(titulo="Controles", espacio=10)
        botones = QHBoxLayout()
        botones.setSpacing(8)
        botones.addWidget(Boton("Activar", "power", "boton_principal"))
        botones.addWidget(Boton("Probar", "play"))
        botones.addWidget(Boton("Editar", None, "boton_plano"))
        botones.addWidget(Boton("", "trash-2", "boton_icono", ayuda="Borrar"))
        botones.addStretch(1)
        capa.addLayout(botones)
        buscador = QLineEdit(placeholderText="Buscar…")
        buscador.setClearButtonEnabled(True)
        capa.addWidget(buscador)
        capa.addWidget(Segmentado(["Todos", "Poses", "Movimientos", "Míos"], nombre_accesible="Filtro"))
        deslizador = Deslizador(0.5, 1.0, 0.05, "{:.0%}", nombre_accesible="Sensibilidad")
        deslizador.poner(0.75)
        capa.addWidget(fila("Sensibilidad", deslizador))
        return panel

    def _panel_lista(self):
        panel, capa = panel_con_capa(titulo="Lista con aparición escalonada", espacio=6)
        self.filas = [
            FilaLista("thumbs-up", "Pulgar arriba", "Subir el volumen"),
            FilaLista("grab", "Puño cerrado", "Minimizar la ventana actual"),
            FilaLista("scissors", "Victoria", "Captura de pantalla", activo=False),
            FilaLista("move-right", "Deslizar a la derecha", "Siguiente canción"),
        ]
        cuadricula = QGridLayout()
        cuadricula.setSpacing(8)
        for i, f in enumerate(self.filas):
            cuadricula.addWidget(f, i // 2, i % 2)
        capa.addLayout(cuadricula)
        repetir = Boton("Volver a animar", "refresh-cw", "boton_plano")
        repetir.clicked.connect(lambda: escalonar(self.filas))
        capa.addWidget(repetir, alignment=Qt.AlignLeft)
        return panel

    # ---------- Datos ----------

    def _cargar(self):
        """Pone los controles según las preferencias (sin animar ni avisar)."""
        pref = self.preferencias
        claves = [m for m, _ in MODOS]
        self.modo.poner(claves.index(pref.get("modo", "auto")) if pref.get("modo") in claves else 0, animar=False)
        muestra = self.muestras.get(pref.get("paleta"), self.muestras[tokens.PALETA_POR_DEFECTO])
        muestra.setChecked(True)
        for interruptor, clave in ((self.fondo_animado, "fondo_animado"), (self.reducida, "transparencia_reducida"),
                                   (self.animaciones, "animaciones")):
            interruptor.blockSignals(True)
            interruptor.setChecked(bool(pref.get(clave, True if clave != "transparencia_reducida" else False)))
            interruptor.blockSignals(False)
        self.fondo_sistema.poner(1 if pref.get("fondo_sistema") == "mica" else 0, animar=False)
        self.aplicar_tema()

    def _cambiar(self, clave, valor):
        if clave == "paleta":
            self.preferencias["color"] = ""   # elegir una paleta quita el color propio
        self.preferencias[clave] = valor
        self.preferencias_cambiadas.emit(self.preferencias)

    def aplicar_tema(self):
        """Lo que depende del estado real (p. ej. lo que Windows no permite)."""
        self.fondo_sistema.setEnabled(TEMA.tipo_fondo == "nativo")
        self.fila_fondo.setEnabled(TEMA.tipo_fondo == "nativo")
        self.fondo_animado.setEnabled(TEMA.animaciones and not TEMA.reducida)
        nota = self.fila_animaciones.findChildren(QLabel)[-1]
        if not TEMA.animaciones_por_windows:
            nota.setText("Windows tiene desactivados los efectos de animación: se respeta.")
        else:
            nota.setText("Transiciones, rebotes y aparición escalonada.")
        si_no = lambda v: "sí" if v else "no"  # noqa: E731
        self.texto_sistema.setText(
            f"<b>{sistema.nombre_windows()}</b><br>"
            f"Fondo en uso: {self.info_fondo() or '—'}<br>"
            f"Modo de Windows: {sistema.modo_sistema()}<br>"
            f"Transparencia de Windows: {si_no(not TEMA.reducida_por_windows)}<br>"
            f"Animaciones de Windows: {si_no(TEMA.animaciones_por_windows)}")
