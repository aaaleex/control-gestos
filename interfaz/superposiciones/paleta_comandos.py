"""Paleta de comandos (Ctrl+K): escribe y elige una pantalla, un gesto, un ajuste o una orden.
Teclado: ↑ ↓ para moverse, Intro para elegir, Esc para cerrar."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QLineEdit, QSizePolicy, QWidget

from interfaz.componentes.panel import pintar_cristal
from interfaz.componentes.superposicion import Superposicion
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono, pixmap
from servicios import comandos as servicio
from interfaz.idioma import tr

ALTO_FILA = 50


class ListaResultados(QWidget):
    elegido = Signal(object)

    def __init__(self):
        super().__init__()
        self.resultados = []
        self.indice = 0
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName(tr("Resultados"))

    def sizeHint(self):
        return QSize(600, ALTO_FILA * 8)

    def poner(self, resultados):
        self.resultados = resultados
        self.indice = 0
        self._describir()
        self.update()

    def mover(self, paso):
        if self.resultados:
            self.indice = (self.indice + paso) % len(self.resultados)
            self._describir()
            self.update()

    def _describir(self):
        if self.resultados:
            c = self.resultados[self.indice]
            self.setAccessibleDescription(f"{c.titulo}. {c.subtitulo}")

    def actual(self):
        return self.resultados[self.indice] if self.resultados else None

    def mouseMoveEvent(self, e):
        i = int(e.position().y() // ALTO_FILA)
        if 0 <= i < len(self.resultados) and i != self.indice:
            self.indice = i
            self.update()

    def mousePressEvent(self, e):
        i = int(e.position().y() // ALTO_FILA)
        if 0 <= i < len(self.resultados):
            self.elegido.emit(self.resultados[i])

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        if not self.resultados:
            p.setPen(QColor(c["secundario"]))
            p.drawText(QRectF(self.rect()), Qt.AlignCenter, tr("No hay nada que coincida."))
            return
        fuente = QFont(self.font())
        for i, comando in enumerate(self.resultados):
            fila = QRectF(0, i * ALTO_FILA, self.width(), ALTO_FILA)
            if fila.top() > self.height():
                break
            if i == self.indice:
                pintar_cristal(p, fila.adjusted(2, 2, -2, -2), 14, sombra=False, intensidad=1.6)
                tinte = QColor(TEMA.acento)
                tinte.setAlpha(30)
                p.setPen(Qt.NoPen)
                p.setBrush(tinte)
                p.drawRoundedRect(fila.adjusted(2, 2, -2, -2), 14, 14)
            p.drawPixmap(QPointF(16, fila.center().y() - 10), pixmap(comando.icono, TEMA.acento if i == self.indice else c["secundario"], 20))
            fuente.setWeight(QFont.DemiBold)
            fuente.setPointSizeF(tokens.TAMANO["texto"])
            p.setFont(fuente)
            p.setPen(QColor(c["texto"]))
            arriba = fila.adjusted(50, 6, -120, -ALTO_FILA / 2 + 2) if comando.subtitulo else fila.adjusted(50, 0, -120, 0)
            p.drawText(arriba, Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(comando.titulo, Qt.ElideRight, int(arriba.width())))
            fuente.setWeight(QFont.Normal)
            fuente.setPointSizeF(tokens.TAMANO["pequeno"])
            p.setFont(fuente)
            if comando.subtitulo:
                p.setPen(QColor(c["secundario"]))
                abajo = fila.adjusted(50, ALTO_FILA / 2 - 2, -120, -6)
                p.drawText(abajo, Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(comando.subtitulo, Qt.ElideRight, int(abajo.width())))
            p.setPen(QColor(c["tenue"]))
            p.drawText(fila.adjusted(0, 0, -16, 0), Qt.AlignRight | Qt.AlignVCenter, tr(comando.grupo))


class CampoBusqueda(QLineEdit):
    """El campo pasa ↑ ↓ e Intro a la lista (el foco se queda escribiendo)."""
    mover = Signal(int)
    aceptar = Signal()
    escape = Signal()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Down:
            self.mover.emit(1)
        elif e.key() == Qt.Key_Up:
            self.mover.emit(-1)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.aceptar.emit()
        elif e.key() == Qt.Key_Escape:
            self.escape.emit()
        else:
            super().keyPressEvent(e)


class PaletaComandos(Superposicion):
    elegido = Signal(tuple)   # destino del comando (ver servicios/comandos.py)

    def __init__(self, ventana, config, pantallas_visibles):
        super().__init__(ventana, ancho=640, alto=520)
        self.config = config
        self.pantallas_visibles = pantallas_visibles
        self.campo = CampoBusqueda(objectName="buscador", placeholderText=tr("Buscar pantallas, gestos, ajustes u órdenes…"))
        self.campo.setMinimumHeight(40)
        self.campo.addAction(icono("search", TEMA.c["tenue"], 18), QLineEdit.LeadingPosition)
        self.capa.addWidget(self.campo)
        self.lista = ListaResultados()
        self.capa.addWidget(self.lista, stretch=1)
        self.comandos = []
        self.campo.textChanged.connect(lambda t: self.lista.poner(servicio.buscar(self.comandos, t)))
        self.campo.mover.connect(self.lista.mover)
        self.campo.aceptar.connect(lambda: self.lista.actual() and self._elegir(self.lista.actual()))
        self.campo.escape.connect(self.cerrar)
        self.lista.elegido.connect(self._elegir)

    def al_abrir(self):
        self.comandos = servicio.construir(self.config, self.pantallas_visibles, tr=tr)
        self.campo.clear()
        self.lista.poner(servicio.buscar(self.comandos, ""))
        self.campo.setFocus()

    def _elegir(self, comando):
        self.cerrar()
        self.elegido.emit(comando.destino)
