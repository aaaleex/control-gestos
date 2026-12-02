"""Aviso flotante al ejecutar una acción: una cápsula de cristal con el icono del gesto, lo
que ha pasado y (debajo, más pequeño) el gesto.

Animación: entra desde su esquina deslizándose y creciendo con un rebote suave, y sale
fundiéndose. Posición y duración, en Apariencia. Sin animaciones, aparece y desaparece.

Encima del escritorio no hay nada de la aplicación que desenfocar y tiene que leerse sobre
cualquier ventana, así que el cristal es casi opaco (con el brillo y el borde de luz).
"""
from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.flotantes.comun import Flotante, posicion_en_esquina
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap

ALTO = 64
SOMBRA = 14           # espacio alrededor para la sombra
DESLIZAMIENTO = 26    # píxeles que recorre al entrar


class _Capsula(QWidget):
    def __init__(self, padre):
        super().__init__(padre)
        self.texto, self.detalle, self.icono = "", "", "circle-check"
        self.escala = 1.0

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(SOMBRA, SOMBRA * 0.6, -SOMBRA, -SOMBRA * 1.4)
        if self.escala != 1.0:
            p.translate(r.center())
            p.scale(self.escala, self.escala)
            p.translate(-r.center())
        radio = r.height() / 2
        # Sombra suave en capas
        p.setPen(Qt.NoPen)
        for i in range(6, 0, -1):
            p.setBrush(QColor(0, 0, 0, 7 if TEMA.claro else 16))
            p.drawRoundedRect(r.adjusted(-i, -i * 0.3, i, i * 1.4), radio + i, radio + i)
        # Cristal: base casi opaca, brillo arriba y borde de luz
        base = QColor(TEMA.c["solido"])
        base.setAlpha(242)
        p.setBrush(base)
        p.drawRoundedRect(r, radio, radio)
        brillo = QLinearGradient(r.topLeft(), r.bottomLeft())
        brillo.setColorAt(0, QColor(255, 255, 255, 120 if TEMA.claro else 40))
        brillo.setColorAt(0.5, QColor(255, 255, 255, 0))
        p.setBrush(brillo)
        p.drawRoundedRect(r, radio, radio)
        borde = QLinearGradient(r.topLeft(), r.bottomLeft())
        borde.setColorAt(0, QColor(255, 255, 255, 240 if TEMA.claro else 100))
        borde.setColorAt(1, QColor(0, 0, 0, 25) if TEMA.claro else QColor(255, 255, 255, 18))
        p.setPen(QPen(borde, 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, radio, radio)
        # Icono en un círculo del color principal
        circulo = QRectF(r.left() + 10, r.top() + 10, r.height() - 20, r.height() - 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEMA.acento))
        p.drawEllipse(circulo)
        lado = 20
        p.drawPixmap(QPointF(circulo.center().x() - lado / 2, circulo.center().y() - lado / 2),
                     pixmap(self.icono, tokens.texto_sobre(TEMA.acento), lado))
        # Textos
        izquierda = circulo.right() + 12
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["medio"])
        fuente.setWeight(QFont.DemiBold)
        p.setFont(fuente)
        p.setPen(QColor(TEMA.c["texto"]))
        if self.detalle:
            p.drawText(QRectF(izquierda, r.top() + 9, r.right() - izquierda - 20, r.height() / 2 - 6),
                       Qt.AlignLeft | Qt.AlignVCenter, self.texto)
            fuente.setWeight(QFont.Normal)
            fuente.setPointSizeF(tokens.TAMANO["pequeno"])
            p.setFont(fuente)
            p.setPen(QColor(TEMA.c["secundario"]))
            p.drawText(QRectF(izquierda, r.center().y(), r.right() - izquierda - 20, r.height() / 2 - 8),
                       Qt.AlignLeft | Qt.AlignVCenter, self.detalle)
        else:
            p.drawText(QRectF(izquierda, r.top(), r.right() - izquierda - 20, r.height()),
                       Qt.AlignLeft | Qt.AlignVCenter, self.texto)


class AvisoFlotante(Flotante):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.capsula = _Capsula(self)
        self.destino = QPoint()
        self.desde = QPoint()
        self.temporizador = QTimer(self, singleShot=True)
        self.temporizador.timeout.connect(self._salir)

    def _tamano(self):
        fuerte = QFont(self.font())
        fuerte.setPointSizeF(tokens.TAMANO["medio"])
        fuerte.setWeight(QFont.DemiBold)
        normal = QFont(self.font())
        normal.setPointSizeF(tokens.TAMANO["pequeno"])
        texto = QFontMetrics(fuerte).horizontalAdvance(self.capsula.texto)
        detalle = QFontMetrics(normal).horizontalAdvance(self.capsula.detalle)
        ancho = min(520, max(220, max(texto, detalle) + ALTO + 46))
        return QSize(ancho + 2 * SOMBRA, ALTO + 2 * SOMBRA)

    def mostrar(self, texto, detalle="", icono="circle-check"):
        interfaz = self.config["interfaz"]
        if not interfaz["aviso"]:
            return
        salida = getattr(self, "_animacion_salir", None)   # un aviso nuevo corta la salida del anterior
        if salida is not None:
            try:
                salida.stop()
            except RuntimeError:
                pass
            self._animacion_salir = None
        self.capsula.texto, self.capsula.detalle, self.capsula.icono = texto, detalle, icono or "circle-check"
        tamano = self._tamano()
        self.setFixedSize(tamano)
        self.capsula.setGeometry(0, 0, tamano.width(), tamano.height())
        posicion = interfaz["posicion_aviso"]
        zona = QGuiApplication.primaryScreen().availableGeometry()
        # La esquina está calculada para la cápsula; la sombra sobresale un poco
        self.destino = posicion_en_esquina(tamano.width(), tamano.height(), posicion, zona) + QPoint(
            SOMBRA if "izquierda" in posicion else -SOMBRA // 2, 0)
        salto = -DESLIZAMIENTO if "arriba" in posicion else DESLIZAMIENTO
        ya_visible = self.isVisible() and self.windowOpacity() > 0.5
        self.desde = self.destino if ya_visible else self.destino + QPoint(0, salto)
        self.move(self.desde)
        self.setWindowOpacity(1.0 if ya_visible else 0.0)
        self.show()
        self.raise_()
        if ya_visible:   # ya estaba a la vista: un pequeño latido en lugar de volver a entrar
            animar_valor(self, 0.94, 1.0, "lenta", self._escala, "resorte", clave="entrar")
        else:
            animar_valor(self, 0.0, 1.0, "aviso", self._entrar, "resorte", clave="entrar")
        self.capsula.update()
        self.temporizador.start(int(interfaz["duracion_aviso"] * 1000))

    def _entrar(self, t):
        self.move(QPoint(round(self.desde.x() + (self.destino.x() - self.desde.x()) * t),
                         round(self.desde.y() + (self.destino.y() - self.desde.y()) * t)))
        self.setWindowOpacity(max(0.0, min(1.0, t * 1.8)))
        self._escala(0.9 + 0.1 * t)

    def _escala(self, valor):
        self.capsula.escala = valor
        self.capsula.update()

    def _salir(self):
        animar_valor(self, 1.0, 0.0, "normal", self.setWindowOpacity, "entrada", al_terminar=self.hide,
                     clave="salir")
