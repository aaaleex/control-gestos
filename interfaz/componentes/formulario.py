"""Piezas de formulario a juego con el cristal, compatibles con las de Qt que sustituyen.

- SelectorOpciones: selector segmentado que se usa como un QComboBox (addItem, currentData,
  findData, setCurrentIndex, currentIndexChanged...). Para 2-4 opciones cortas.
- CasillaInterruptor: interruptor con texto que se usa como un QCheckBox (isChecked,
  setChecked, toggled).
- Plegable: bloque con un encabezado que lo abre y lo cierra (teclado: Tab y Espacio).
- seccion(): panel de cristal con título, descripción y un formulario.
- pagina_con_scroll(): página con título y contenido desplazable que reparte las secciones
  en dos columnas si la ventana es ancha.
"""
import shiboken6
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton, Interruptor, Segmentado
from interfaz.componentes.panel import Panel, TituloTarjeta
from interfaz.idioma import tr


class SelectorOpciones(Segmentado):
    """Segmentado con la forma de uso de un QComboBox."""
    currentIndexChanged = Signal(int)

    def __init__(self, padre=None, nombre_accesible=""):
        super().__init__([], padre, nombre_accesible)
        self.datos = []
        self.cambiado.connect(self.currentIndexChanged)

    def addItem(self, texto, dato=None):
        self.opciones.append(texto)
        self.datos.append(dato)
        if len(self.opciones) == 1:
            self.indice = 0
            self.pos_capsula = 0.0
        self.updateGeometry()
        self.update()

    def clear(self):
        self.opciones, self.datos = [], []
        self.indice = 0
        self.update()

    def count(self):
        return len(self.opciones)

    def currentIndex(self):
        return self.indice

    def currentData(self):
        return self.datos[self.indice] if self.datos else None

    def currentText(self):
        return self.opciones[self.indice] if self.opciones else ""

    def findData(self, dato):
        return self.datos.index(dato) if dato in self.datos else -1

    def setCurrentIndex(self, indice):
        if 0 <= indice < len(self.opciones) and indice != self.indice:
            self.poner(indice, animar=self.isVisible())
            if not self.signalsBlocked():
                self.currentIndexChanged.emit(indice)

    def setItemText(self, indice, texto):
        self.opciones[indice] = texto
        self.update()


class Plegable(QWidget):
    """Encabezado con flecha y un formulario debajo que se abre y se cierra (cerrado al
    empezar). `cambiado(abierto)` avisa para recordarlo."""
    cambiado = Signal(bool)

    def __init__(self, titulo, abierto=False, padre=None):
        super().__init__(padre)
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(10)
        self.encabezado = Boton(titulo, "chevron-right", "boton_plano")
        self.encabezado.setCheckable(True)
        self.encabezado.toggled.connect(self.abrir)
        capa.addWidget(self.encabezado, alignment=Qt.AlignLeft)
        self.contenido = QWidget()
        self.formulario = QFormLayout(self.contenido)
        self.formulario.setContentsMargins(0, 0, 0, 0)
        self.formulario.setVerticalSpacing(12)
        self.formulario.setHorizontalSpacing(20)
        self.formulario.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.formulario.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.formulario.setRowWrapPolicy(QFormLayout.WrapLongRows)
        capa.addWidget(self.contenido)
        self.encabezado.blockSignals(True)
        self.encabezado.setChecked(abierto)
        self.encabezado.blockSignals(False)
        self._pintar(abierto)

    def abrir(self, abierto):
        self._pintar(abierto)
        self.cambiado.emit(abierto)

    def _pintar(self, abierto):
        self.contenido.setVisible(abierto)
        self.encabezado.poner_icono("chevron-down" if abierto else "chevron-right")
        self.encabezado.setAccessibleDescription(tr("Abierto") if abierto else tr("Cerrado"))


class CasillaInterruptor(QWidget):
    """Texto a la izquierda e interruptor a la derecha, con la forma de uso de un QCheckBox."""
    toggled = Signal(bool)

    def __init__(self, texto, descripcion="", padre=None):
        super().__init__(padre)
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 2, 0, 2)
        textos = QVBoxLayout()
        textos.setSpacing(1)
        self.etiqueta = QLabel(texto, objectName="nombre_fila")
        self.etiqueta.setWordWrap(True)
        textos.addWidget(self.etiqueta)
        if descripcion:
            d = QLabel(descripcion, objectName="secundario")
            d.setWordWrap(True)
            textos.addWidget(d)
        capa.addLayout(textos, stretch=1)
        self.interruptor = Interruptor(nombre_accesible=texto)
        self.interruptor.toggled.connect(self._al_cambiar)
        capa.addWidget(self.interruptor, alignment=Qt.AlignVCenter)

    def _al_cambiar(self, valor):
        if not self.signalsBlocked():
            self.toggled.emit(valor)

    def isChecked(self):
        return self.interruptor.isChecked()

    def setChecked(self, valor):
        if self.signalsBlocked():   # cargando datos: sin animación ni avisos
            self.interruptor.blockSignals(True)
            self.interruptor.setChecked(valor)
            self.interruptor.blockSignals(False)
        else:
            self.interruptor.setChecked(valor)

    def setText(self, texto):
        self.etiqueta.setText(texto)

    def mousePressEvent(self, e):
        if self.isEnabled():
            self.interruptor.toggle()   # pulsar en el texto también cambia el interruptor


def seccion(titulo, descripcion=None):
    """Panel de cristal con título en mayúsculas, descripción y un formulario dentro."""
    marco = Panel()
    capa = QVBoxLayout(marco)
    m = marco.margen + 4
    capa.setContentsMargins(m + 2, m, m + 2, m)
    capa.setSpacing(10)
    capa.addWidget(TituloTarjeta(titulo))
    if descripcion:
        texto = QLabel(descripcion, objectName="secundario")
        texto.setWordWrap(True)
        capa.addWidget(texto)
    formulario = QFormLayout()
    formulario.setVerticalSpacing(12)
    formulario.setHorizontalSpacing(20)
    formulario.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    formulario.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
    formulario.setRowWrapPolicy(QFormLayout.WrapLongRows)
    capa.addLayout(formulario)
    return marco, formulario


class Columnas(QWidget):
    """Reparte los paneles en una o dos columnas (la más corta recibe el siguiente).
    Tiene la forma de uso de una QVBoxLayout para las páginas antiguas."""
    ANCHO_DOS_COLUMNAS = 800

    def __init__(self):
        super().__init__()
        self.paneles = []
        self.capa = QHBoxLayout(self)
        self.capa.setContentsMargins(0, 0, 0, 0)
        self.capa.setSpacing(4)
        self.columnas = [QVBoxLayout(), QVBoxLayout()]
        for c in self.columnas:
            c.setSpacing(0)
            self.capa.addLayout(c, stretch=1)
        self.dos = None

    def addWidget(self, w, *args, **kwargs):
        self.paneles.append(w)
        self._colocar(forzar=True)

    def insertWidget(self, posicion, w, *args, **kwargs):
        self.paneles.insert(posicion, w)
        self._colocar(forzar=True)

    def addLayout(self, capa, *args, **kwargs):
        envoltorio = QWidget()
        envoltorio.setLayout(capa)
        self.addWidget(envoltorio)

    def addStretch(self, *args):
        pass   # cada columna ya termina con un hueco elástico

    def addSpacing(self, *args):
        pass

    def _colocar(self, forzar=False):
        # Dos columnas solo si caben los paneles más anchos (si no, se cortarían por la derecha)
        minimo = max((max(w.minimumSizeHint().width(), w.minimumWidth()) for w in self.paneles), default=0)
        dos = self.width() >= max(self.ANCHO_DOS_COLUMNAS, 2 * minimo + self.capa.spacing())
        if dos == self.dos and not forzar:
            return
        self.dos = dos
        self.capa.setStretch(1, 1 if dos else 0)   # en una columna, la segunda no ocupa sitio
        for c in self.columnas:
            while c.count():
                # Borrar el elemento viejo: si sigue vivo, el panel le avisa a él (y no al
                # nuevo) cuando cambia de alto, y la columna no crece
                shiboken6.delete(c.takeAt(0))
        altos = [0, 0]
        for w in self.paneles:
            i = altos.index(min(altos)) if dos else 0
            self.columnas[i].addWidget(w)
            altos[i] += w.sizeHint().height()
        for c in self.columnas:
            c.addStretch(1)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._colocar()


def pagina_con_scroll(titulo, subtitulo=""):
    """Página con título y contenido desplazable. Devuelve (página, contenedor de secciones)."""
    pagina = _PaginaAnimada()
    exterior = QVBoxLayout(pagina)
    exterior.setContentsMargins(28, 6, 20, 0)
    exterior.setSpacing(2)
    exterior.addWidget(QLabel(titulo, objectName="titulo_pagina"))
    if subtitulo:
        exterior.addWidget(QLabel(subtitulo, objectName="subtitulo_pagina"))
    exterior.addSpacing(8)
    desplazable = QScrollArea(widgetResizable=True)
    desplazable.setFrameShape(QScrollArea.NoFrame)
    columnas = Columnas()
    columnas.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
    contenido = QWidget()
    capa = QVBoxLayout(contenido)
    capa.setContentsMargins(0, 0, 4, 24)
    capa.addWidget(columnas)
    capa.addStretch(1)
    desplazable.setWidget(contenido)
    exterior.addWidget(desplazable)
    pagina.columnas = columnas
    return pagina, columnas


class _PaginaAnimada(QWidget):
    """Al mostrarse, sus paneles aparecen escalonados."""
    columnas = None

    def showEvent(self, e):
        super().showEvent(e)
        if self.columnas is not None:
            escalonar(self.columnas.paneles)
