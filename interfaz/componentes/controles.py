"""Controles a juego con el cristal: botón con resorte, interruptor animado, selector
segmentado con cápsula deslizante, deslizador con valor y muestra de color.

Todos se pueden usar con el teclado (Tab para llegar, Espacio/Intro o flechas para cambiar)
y enseñan un anillo de foco del color principal.
"""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPalette, QPen
from PySide6.QtWidgets import (QAbstractButton, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
                               QStyle, QStyleOptionButton, QStylePainter, QWidget)

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.panel import pintar_cristal
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono, pixmap


def mezclar(color1, color2, t):
    """Color intermedio entre dos QColor (t de 0 a 1)."""
    t = max(0.0, min(1.0, t))
    return QColor(round(color1.red() + (color2.red() - color1.red()) * t),
                  round(color1.green() + (color2.green() - color1.green()) * t),
                  round(color1.blue() + (color2.blue() - color1.blue()) * t),
                  round(color1.alpha() + (color2.alpha() - color1.alpha()) * t))


def pintar_foco(p, rect, radio):
    """Anillo de foco (solo cuando se llega con el teclado)."""
    p.save()
    p.setBrush(Qt.NoBrush)
    grosor = tokens.FOCO["grosor"]
    p.setPen(QPen(QColor(TEMA.acento), grosor))
    p.drawRoundedRect(rect.adjusted(grosor / 2, grosor / 2, -grosor / 2, -grosor / 2), radio, radio)
    p.restore()


def _foco_de_teclado(widget):
    """True si el foco ha llegado con el teclado (no enseñamos el anillo al hacer clic)."""
    return getattr(widget, "_foco_teclado", False)


class _ConFocoDeTeclado:
    """Mezcla para recordar si el foco llegó con Tab (para pintar el anillo solo entonces)."""

    def focusInEvent(self, e):
        self._foco_teclado = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self._foco_teclado = False
        super().focusOutEvent(e)


class Boton(_ConFocoDeTeclado, QPushButton):
    """Botón con "resorte": se encoge un poco al pulsarlo y rebota al soltarlo.

    nombre_objeto: None (cristal), "boton_principal" (color), "boton_plano" (solo texto),
    "boton_icono" (solo icono) o "boton_peligro". poner_insignia(texto) añade a la derecha una
    insignia discreta (p. ej. el atajo de teclado)."""

    def __init__(self, texto="", icono_nombre=None, nombre_objeto=None, padre=None, ayuda=None):
        super().__init__("", padre)
        self.icono_derecha = False
        self.icono_nombre = icono_nombre
        self.insignia = ""
        self.setText(texto)
        if nombre_objeto:
            self.setObjectName(nombre_objeto)
        if ayuda:
            self.setToolTip(ayuda)
            if not texto:
                self.setAccessibleName(ayuda)
        self.presion = 0.0
        self.setCursor(Qt.PointingHandCursor)
        TEMA.registrar(self)
        self.aplicar_tema()

    def setText(self, texto):
        """Qt no deja separar icono y texto con la hoja de estilos: un espacio hace de hueco."""
        texto = texto.strip(" ")
        if texto and self.icono_nombre:
            texto = f"{texto} " if self.icono_derecha else f" {texto}"
        super().setText(texto)

    def poner_icono_a_la_derecha(self):
        self.icono_derecha = True
        self.setLayoutDirection(Qt.RightToLeft)
        self.setText(self.text())

    def poner_icono(self, nombre):
        self.icono_nombre = nombre
        self.aplicar_tema()

    def poner_insignia(self, texto):
        self.insignia = texto
        self.updateGeometry()
        self.update()

    def _rect_insignia(self):
        fuente = self._fuente_insignia()
        ancho = QFontMetrics(fuente).horizontalAdvance(self.insignia) + 2 * tokens.ESPACIO["s"]
        alto = QFontMetrics(fuente).height() + tokens.ESPACIO["xs"]
        return QRectF(self.width() - tokens.ESPACIO["l"] - ancho, (self.height() - alto) / 2, ancho, alto)

    def _fuente_insignia(self):
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        return fuente

    def sizeHint(self):
        tamano = super().sizeHint()
        if self.insignia:
            # Sitio a los dos lados para que el texto, centrado, no la pise
            tamano.setWidth(tamano.width() + 2 * (self._rect_insignia().width() + tokens.ESPACIO["l"]))
        return tamano

    def _pintar_insignia(self, p):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        caja = self._rect_insignia()
        texto = self.palette().color(QPalette.ButtonText)
        fondo = QColor(texto)
        fondo.setAlphaF(tokens.TINTE_INSIGNIA)
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(caja, caja.height() / 2, caja.height() / 2)
        p.setFont(self._fuente_insignia())
        p.setPen(texto)
        p.drawText(caja, Qt.AlignCenter, self.insignia)
        p.restore()

    def aplicar_tema(self):
        if self.icono_nombre:
            nombre = self.objectName()
            if nombre == "boton_principal":
                color = tokens.texto_sobre(TEMA.acento)
            elif nombre == "boton_plano":
                color = TEMA.acento
            elif nombre == "boton_peligro":
                color = TEMA.c["error"]
            elif nombre == "chip_estado":
                color = TEMA.c["secundario"]
            elif nombre == "chip_vivo":
                color = TEMA.c["en_vivo"]
            elif nombre == "boton_borde_peligro":
                color = TEMA.c["peligro"] if self.isEnabled() else TEMA.c["tenue"]
            else:
                color = TEMA.c["texto"]
            lado = 12 if self.icono_nombre == "punto" else 18
            self.setIcon(icono(self.icono_nombre, color, lado))
            self.setIconSize(QSize(lado, lado))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.EnabledChange and self.objectName() == "boton_borde_peligro":
            self.aplicar_tema()

    def _presion(self, valor):
        self.presion = valor
        self.update()

    def mousePressEvent(self, e):
        animar_valor(self, self.presion, 1.0, "instante", self._presion, clave="presion")
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        animar_valor(self, self.presion, 0.0, "lenta", self._presion, "resorte", clave="presion")
        super().mouseReleaseEvent(e)

    def paintEvent(self, e):
        p = QStylePainter(self)
        if self.presion:
            escala = 1 - 0.05 * self.presion
            centro = QPointF(self.width() / 2, self.height() / 2)
            p.translate(centro)
            p.scale(escala, escala)
            p.translate(-centro)
        opcion = QStyleOptionButton()
        self.initStyleOption(opcion)
        p.drawControl(QStyle.CE_PushButton, opcion)
        if self.insignia:
            self._pintar_insignia(p)
        if self.hasFocus() and self.focusPolicy() != Qt.NoFocus and _foco_de_teclado(self):
            p.setRenderHint(QPainter.Antialiasing)
            pintar_foco(p, QRectF(self.rect()), self.height() / 2)


class Interruptor(_ConFocoDeTeclado, QAbstractButton):
    """Interruptor tipo iOS: la bolita se desliza con rebote y el carril cambia de color.
    grande=True para el de Inicio."""

    def __init__(self, padre=None, grande=False, nombre_accesible=""):
        super().__init__(padre)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        if nombre_accesible:
            self.setAccessibleName(nombre_accesible)
        self.grande = grande
        self.posicion = 0.0   # 0 = apagado, 1 = encendido (animado; puede pasarse un poco por el rebote)
        self.presion = 0.0    # la bolita se ensancha mientras se pulsa (como en iOS)
        self.toggled.connect(self._al_cambiar)
        TEMA.registrar(self)

    def _al_cambiar(self, encendido):
        animar_valor(self, self.posicion, 1.0 if encendido else 0.0, "normal", self._mover, "resorte",
                     clave="posicion")

    def setChecked(self, encendido):
        if self.signalsBlocked():  # cargando datos: sin animación
            super().setChecked(encendido)
            self._mover(1.0 if encendido else 0.0)
        else:
            super().setChecked(encendido)

    def _mover(self, valor):
        self.posicion = valor
        self.update()

    def _presionar(self, valor):
        self.presion = valor
        self.update()

    def mousePressEvent(self, e):
        animar_valor(self, self.presion, 1.0, "rapida", self._presionar, clave="presion")
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        animar_valor(self, self.presion, 0.0, "normal", self._presionar, clave="presion")
        super().mouseReleaseEvent(e)

    def sizeHint(self):
        return QSize(76, 42) if self.grande else QSize(52, 31)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        t = max(0.0, min(1.0, self.posicion))
        apagado = QColor(TEMA.c["control_apagado"])
        if not self.isEnabled():
            apagado.setAlpha(120)
        fondo = mezclar(apagado, QColor(TEMA.acento), t)
        if not self.isEnabled():
            fondo.setAlpha(110)
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        lado = r.height() - 4
        ancho = lado + lado * 0.28 * self.presion
        x = r.left() + 2 + (r.width() - ancho - 4) * self.posicion
        bolita = QRectF(x, r.top() + 2, ancho, lado)
        p.setBrush(QColor(0, 0, 0, 38))
        p.drawRoundedRect(bolita.translated(0, 1.2), lado / 2, lado / 2)
        p.setBrush(QColor("white") if TEMA.claro else QColor(255, 255, 255, 235))
        p.drawRoundedRect(bolita, lado / 2, lado / 2)
        if self.hasFocus() and _foco_de_teclado(self):
            pintar_foco(p, QRectF(self.rect()), self.height() / 2)


class Segmentado(_ConFocoDeTeclado, QWidget):
    """Selector segmentado de cristal: la cápsula activa se desliza (y se estira, como una gota)
    al cambiar. Con el teclado: flechas izquierda/derecha."""
    cambiado = Signal(int)

    def __init__(self, opciones, padre=None, nombre_accesible=""):
        super().__init__(padre)
        self.opciones = list(opciones)
        self.indice = 0
        self.pos_capsula = 0.0  # índice animado (vale 1.4 durante la animación de 1 a 2, etc.)
        self.estirar = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setFixedHeight(38)
        if nombre_accesible:
            self.setAccessibleName(nombre_accesible)
        TEMA.registrar(self)

    def sizeHint(self):
        fm = self.fontMetrics()
        ancho = max((fm.horizontalAdvance(o) for o in self.opciones), default=40) + 34
        return QSize(ancho * len(self.opciones) + 8, 38)

    def poner(self, indice, animar=True):
        """Elige una opción (sin emitir `cambiado`)."""
        if indice == self.indice:
            return
        desde = self.pos_capsula
        self.indice = indice
        if animar:
            animar_valor(self, desde, indice, "capsula", self._mover, "capsula", clave="capsula")
            # La cápsula se estira mientras se desliza y vuelve a su tamaño
            animar_valor(self, 0, 1, "normal", lambda v: self._estirar(4 * v * (1 - v)), "suave",
                         clave="estirar")
        else:
            self._mover(indice)

    def _elegir(self, indice):
        if 0 <= indice < len(self.opciones) and indice != self.indice:
            self.poner(indice)
            self.cambiado.emit(indice)

    def _mover(self, valor):
        self.pos_capsula = valor
        self.update()

    def _estirar(self, valor):
        self.estirar = valor
        self.update()

    def _rect_opcion(self, i):
        ancho = (self.width() - 8) / max(1, len(self.opciones))
        return QRectF(4 + i * ancho, 4, ancho, self.height() - 8)

    def mousePressEvent(self, e):
        for i in range(len(self.opciones)):
            if self._rect_opcion(i).contains(e.position()):
                self._elegir(i)
                return

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Left:
            self._elegir(self.indice - 1)
        elif e.key() == Qt.Key_Right:
            self._elegir(self.indice + 1)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(118, 118, 128, 30 if TEMA.claro else 60))  # carril
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        ancho = self._rect_opcion(0).width()
        capsula = QRectF(4 + self.pos_capsula * ancho - self.estirar * 6, 4 + self.estirar,
                         ancho + self.estirar * 12, self.height() - 8 - 2 * self.estirar)
        pintar_cristal(p, capsula, capsula.height() / 2, sombra=False, intensidad=1.5)
        fuente = QFont(self.font())
        for i, texto in enumerate(self.opciones):
            fuente.setWeight(QFont.DemiBold if i == self.indice else QFont.Normal)
            p.setFont(fuente)
            p.setPen(QColor(TEMA.c["texto"] if i == self.indice else TEMA.c["secundario"]))
            p.drawText(self._rect_opcion(i), Qt.AlignCenter, texto)
        if self.hasFocus() and _foco_de_teclado(self):
            pintar_foco(p, r, r.height() / 2)


class Deslizador(QWidget):
    """Deslizador horizontal que muestra su valor. Trabaja con números decimales."""
    cambiado = Signal(float)

    def __init__(self, minimo, maximo, paso, formato="{:.2f}", nombre_accesible=""):
        super().__init__()
        self.paso, self.formato = paso, formato
        capa = QHBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        self.barra = QSlider(Qt.Horizontal)
        self.barra.setRange(round(minimo / paso), round(maximo / paso))
        self.barra.setCursor(Qt.PointingHandCursor)
        if nombre_accesible:
            self.barra.setAccessibleName(nombre_accesible)
        self.texto = QLabel(objectName="secundario")
        self.texto.setMinimumWidth(52)
        self.texto.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        capa.addWidget(self.barra, stretch=1)
        capa.addWidget(self.texto)
        self.barra.valueChanged.connect(self._al_mover)
        self._al_mover(self.barra.value(), avisar=False)

    def _al_mover(self, valor, avisar=True):
        numero = round(valor * self.paso, 4)
        self.texto.setText(self.formato.format(numero))
        if avisar:
            self.cambiado.emit(numero)

    def valor(self):
        return round(self.barra.value() * self.paso, 4)

    def poner(self, numero):
        """Cambia el valor sin avisar (para cargar datos)."""
        self.barra.blockSignals(True)
        self.barra.setValue(round(numero / self.paso))
        self.barra.blockSignals(False)
        self.texto.setText(self.formato.format(self.valor()))


class MuestraColor(_ConFocoDeTeclado, QAbstractButton):
    """Círculo de color para elegir paleta; marcado, lleva un aro alrededor. `marca`: icono
    centrado en el círculo (el del color propio lleva un cuentagotas)."""

    def __init__(self, color, nombre, padre=None, marca=None):
        super().__init__(padre)
        self.color = color
        self.marca = marca
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setToolTip(nombre)
        self.setAccessibleName(nombre)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedSize(38, 38)
        TEMA.registrar(self)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self.isChecked() or (self.hasFocus() and _foco_de_teclado(self)):
            p.setPen(QPen(QColor(self.color), 2.2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(1.5, 1.5, -1.5, -1.5))
        p.setPen(QPen(QColor(255, 255, 255, 170), 1))
        p.setBrush(QColor(self.color))
        p.drawEllipse(r.adjusted(6, 6, -6, -6))
        if self.marca:
            lado = 14
            icono = pixmap(self.marca, tokens.texto_sobre(self.color), lado)
            p.drawPixmap(int(r.center().x() - lado / 2), int(r.center().y() - lado / 2), icono)


class TextoRecortado(QLabel):
    """Etiqueta de una línea que, si no cabe, termina en «…» (el texto entero, en la ayuda)."""

    def __init__(self, texto="", objectName=None):
        super().__init__(texto)
        if objectName:
            self.setObjectName(objectName)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def setText(self, texto):
        super().setText(texto)
        self.setToolTip(texto)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(self.palette().color(QPalette.WindowText))
        p.setFont(self.font())
        r = self.contentsRect()
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, self.fontMetrics().elidedText(self.text(), Qt.ElideRight, r.width()))
