"""Selectores visuales de Apariencia, con la misma forma de uso que el Segmentado
(`cambiado(indice)`, `poner(indice, animar)`, `indice`):

- SelectorEsquina: un monitor pequeño con sus cuatro esquinas; la elegida se ilumina con el
  color principal. Teclado: flechas para moverse entre esquinas.
- SelectorTarjetas: tarjetas cuadradas con una miniatura pintada (QPainter) y el nombre
  debajo; la elegida va marcada. Se reparten en tantas columnas como quepan.
  Teclado: flechas izquierda/derecha.
"""
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from interfaz.componentes.controles import _ConFocoDeTeclado, _foco_de_teclado, pintar_foco
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA

# Orden de las esquinas (el de POSICIONES en Apariencia)
ESQUINAS = ("arriba_izquierda", "arriba_derecha", "abajo_izquierda", "abajo_derecha")


class SelectorEsquina(_ConFocoDeTeclado, QWidget):
    """Monitor con cuatro esquinas que se pueden pulsar."""
    cambiado = Signal(int)

    def __init__(self, nombres, nombre_accesible=""):
        super().__init__()
        self.nombres = list(nombres)   # textos de cada esquina (para la ayuda y la accesibilidad)
        self.indice = 0
        self.encima = None
        self.setFixedSize(*tokens.DIAGRAMA_MONITOR)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(nombre_accesible)
        TEMA.registrar(self)
        self._describir()

    def poner(self, indice, animar=True):
        if indice != self.indice:
            self.indice = indice
            self._describir()
            self.update()

    def _elegir(self, indice):
        if 0 <= indice < 4 and indice != self.indice:
            self.poner(indice)
            self.cambiado.emit(indice)

    def _describir(self):
        self.setAccessibleDescription(self.nombres[self.indice])
        self.setToolTip(self.nombres[self.indice])

    def _pantalla(self):
        """El recuadro de la pantalla (el resto es el pie del monitor)."""
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        return QRectF(r.left(), r.top(), r.width(), r.height() - 10)

    def _rect_esquina(self, i):
        pantalla = self._pantalla().adjusted(5, 5, -5, -5)
        ancho, alto = pantalla.width() * 0.36, pantalla.height() * 0.36
        x = pantalla.left() if i % 2 == 0 else pantalla.right() - ancho
        y = pantalla.top() if i < 2 else pantalla.bottom() - alto
        return QRectF(x, y, ancho, alto)

    def _esquina_en(self, punto):
        """La esquina más cercana al punto (toda la pantalla es pulsable, por cuadrantes)."""
        pantalla = self._pantalla()
        if not pantalla.contains(punto):
            return None
        derecha = punto.x() >= pantalla.center().x()
        abajo = punto.y() >= pantalla.center().y()
        return (2 if abajo else 0) + (1 if derecha else 0)

    def mouseMoveEvent(self, e):
        encima = self._esquina_en(e.position())
        if encima != self.encima:
            self.encima = encima
            self.update()

    def leaveEvent(self, e):
        self.encima = None
        self.update()

    def mousePressEvent(self, e):
        esquina = self._esquina_en(e.position())
        if esquina is not None:
            self._elegir(esquina)

    def keyPressEvent(self, e):
        fila, columna = divmod(self.indice, 2)
        if e.key() in (Qt.Key_Left, Qt.Key_Right):
            self._elegir(fila * 2 + (0 if e.key() == Qt.Key_Left else 1))
        elif e.key() in (Qt.Key_Up, Qt.Key_Down):
            self._elegir((0 if e.key() == Qt.Key_Up else 2) + columna)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        radio = tokens.RADIO["pequeno"]
        pantalla = self._pantalla()
        # Pie del monitor
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["borde_solido"]))
        pie = QRectF(pantalla.center().x() - 14, pantalla.bottom() + 3, 28, 5)
        p.drawRoundedRect(pie, 2.5, 2.5)
        # Pantalla
        p.setPen(QPen(QColor(c["borde_solido"]), 1.5))
        p.setBrush(QColor(c["solido2"]))
        p.drawRoundedRect(pantalla.adjusted(0.75, 0.75, -0.75, -0.75), radio, radio)
        for i in range(4):
            caja = self._rect_esquina(i)
            if i == self.indice:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(TEMA.acento))
            else:
                p.setPen(QPen(QColor(c["tenue"]), 1, Qt.DashLine) if i == self.encima else Qt.NoPen)
                tinte = QColor(TEMA.acento if i == self.encima else c["tenue"])
                tinte.setAlphaF(tokens.TINTE_ACTIVO["fondo"] * (2 if i == self.encima else 1.5))
                p.setBrush(tinte)
            p.drawRoundedRect(caja, 3, 3)
        if self.hasFocus() and _foco_de_teclado(self):
            pintar_foco(p, pantalla, radio)


class TarjetaOpcion(_ConFocoDeTeclado, QAbstractButton):
    """Tarjeta cuadrada con una miniatura y el nombre debajo."""

    def __init__(self, texto, pintor):
        super().__init__()
        self.setText(texto)
        self.pintor = pintor          # pintor(p, rect): dibuja la miniatura
        self._cache = None
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(texto)
        self.setObjectName("tarjeta_opcion")
        lado = tokens.MINIATURA_ESTILO
        self.setFixedSize(lado + 8, lado + 8 + self.fontMetrics().height() + 8)

    def sizeHint(self):
        return self.size()

    def olvidar(self):
        """La miniatura se vuelve a pintar (ha cambiado el tema o las opciones de la mano)."""
        self._cache = None
        self.update()

    def _miniatura(self, lado):
        escala = self.devicePixelRatioF()
        if self._cache is None or self._cache.devicePixelRatio() != escala:
            imagen = QPixmap(round(lado * escala), round(lado * escala))
            imagen.setDevicePixelRatio(escala)
            imagen.fill(Qt.transparent)
            p = QPainter(imagen)
            p.setRenderHint(QPainter.Antialiasing)
            forma = QPainterPath()
            forma.addRoundedRect(QRectF(0, 0, lado, lado), tokens.RADIO["control"], tokens.RADIO["control"])
            p.setClipPath(forma)
            self.pintor(p, QRectF(0, 0, lado, lado))
            p.end()
            self._cache = imagen
        return self._cache

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lado = tokens.MINIATURA_ESTILO
        caja = QRectF(4, 4, lado, lado)
        p.drawPixmap(caja.topLeft(), self._miniatura(lado))
        radio = tokens.RADIO["control"]
        elegida = self.isChecked()
        p.setBrush(Qt.NoBrush)
        if elegida:
            p.setPen(QPen(QColor(TEMA.acento), 2))
            p.drawRoundedRect(caja.adjusted(-2, -2, 2, 2), radio + 2, radio + 2)
        else:
            p.setPen(QPen(QColor(TEMA.c["borde_solido"]), 1))
            p.drawRoundedRect(caja.adjusted(0.5, 0.5, -0.5, -0.5), radio, radio)
        fuente = QFont(self.font())
        fuente.setWeight(QFont.DemiBold if elegida else QFont.Normal)
        p.setFont(fuente)
        p.setPen(QColor(TEMA.acento_texto if elegida else TEMA.c["secundario"]))
        p.drawText(QRectF(0, caja.bottom() + 4, self.width(), self.height() - caja.bottom() - 4),
                   Qt.AlignHCenter | Qt.AlignTop, self.text())
        if self.hasFocus() and _foco_de_teclado(self):
            pintar_foco(p, caja.adjusted(-3, -3, 3, 3), radio + 3)


class SelectorTarjetas(QWidget):
    """Fila (o rejilla, si no caben) de TarjetaOpcion. opciones: [(texto, pintor)].
    Las tarjetas se colocan a mano según el ancho (alto por ancho, sin layout)."""
    cambiado = Signal(int)

    def __init__(self, opciones, nombre_accesible=""):
        super().__init__()
        self.indice = 0
        self.espacio = tokens.ESPACIO["s"]
        self.tarjetas = [TarjetaOpcion(texto, pintor) for texto, pintor in opciones]
        politica = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        politica.setHeightForWidth(True)
        self.setSizePolicy(politica)
        self.setAccessibleName(nombre_accesible)
        for i, tarjeta in enumerate(self.tarjetas):
            tarjeta.setParent(self)
            tarjeta.clicked.connect(lambda _=False, n=i: self._elegir(n))
            tarjeta.installEventFilter(self)
        self.tarjetas[0].setChecked(True)
        TEMA.registrar(self)

    def aplicar_tema(self):
        self.refrescar()

    def refrescar(self):
        for tarjeta in self.tarjetas:
            tarjeta.olvidar()

    def poner(self, indice, animar=True):
        self.indice = indice
        self.tarjetas[indice].setChecked(True)

    def _elegir(self, indice):
        if 0 <= indice < len(self.tarjetas) and indice != self.indice:
            self.poner(indice)
            self.cambiado.emit(indice)
        elif 0 <= indice < len(self.tarjetas):
            self.tarjetas[indice].setChecked(True)

    def eventFilter(self, objeto, e):
        # Flechas: pasar a la tarjeta de al lado (y elegirla), como en un grupo de opciones
        if e.type() == e.Type.KeyPress and e.key() in (Qt.Key_Left, Qt.Key_Right):
            actual = self.tarjetas.index(objeto)
            siguiente = actual + (1 if e.key() == Qt.Key_Right else -1)
            if 0 <= siguiente < len(self.tarjetas):
                self.tarjetas[siguiente].setFocus(Qt.TabFocusReason)
                self._elegir(siguiente)
            return True
        return super().eventFilter(objeto, e)

    def _columnas(self, ancho):
        paso = self.tarjetas[0].width() + self.espacio
        return max(1, min(len(self.tarjetas), (ancho + self.espacio) // paso))

    def heightForWidth(self, ancho):
        filas = -(-len(self.tarjetas) // self._columnas(ancho))
        return filas * self.tarjetas[0].height() + (filas - 1) * self.espacio

    def sizeHint(self):
        t = self.tarjetas[0]
        ancho = len(self.tarjetas) * (t.width() + self.espacio) - self.espacio
        return QSize(ancho, self.heightForWidth(ancho))

    def minimumSizeHint(self):
        """Una tarjeta de ancho: con menos sitio, pasan a más filas."""
        t = self.tarjetas[0]
        return QSize(t.width(), t.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        columnas = self._columnas(self.width())
        for i, tarjeta in enumerate(self.tarjetas):
            fila, columna = divmod(i, columnas)
            tarjeta.move(columna * (tarjeta.width() + self.espacio), fila * (tarjeta.height() + self.espacio))
