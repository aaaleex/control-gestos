"""Indicador de pasos de un asistente y medidor circular de parecido.

IndicadorPasos: círculos numerados unidos por una línea; los hechos llevan ✓, el actual se
marca con una cápsula de cristal del color principal y la línea se va llenando (animada).

MedidorParecido: anillo grande con el porcentaje en el centro y una marca en el umbral a
partir del cual se reconoce el gesto; se pone del color de éxito al superarlo.

PildorasMuestras: una píldora horizontal por muestra que hay que grabar; se rellena con el
color principal al grabar cada una.
"""
import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.panel import pintar_cristal
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.idioma import tr


class IndicadorPasos(QWidget):
    def __init__(self, pasos):
        super().__init__()
        self.pasos = list(pasos)
        self.actual = 0
        self.saltados = set()   # pasos que no se usan (p. ej. grabar en una secuencia)
        self.avance = 0.0       # posición animada de la cápsula/línea
        self.setFixedHeight(52)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Pasos"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(560, 52)

    def poner(self, paso, saltados=()):
        self.saltados = set(saltados)
        desde = self.avance
        self.actual = paso
        self.setAccessibleDescription(tr("Paso {i} de {n}: {nombre}", i=paso + 1, n=len(self.pasos), nombre=self.pasos[paso]))
        animar_valor(self, desde, paso, "capsula", self._mover, "capsula", clave="avance")

    def _mover(self, valor):
        self.avance = valor
        self.update()

    def _centro(self, i):
        ancho = self.width() / len(self.pasos)
        return QPointF(ancho * (i + 0.5), 18)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        acento = QColor(TEMA.acento)
        n = len(self.pasos)
        # Línea de fondo y línea hecha (hasta la posición animada)
        y = self._centro(0).y()
        p.setPen(QPen(QColor(128, 128, 140, 60), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(self._centro(0), self._centro(n - 1))
        x_fin = self._centro(0).x() + (self._centro(n - 1).x() - self._centro(0).x()) * (self.avance / max(1, n - 1))
        p.setPen(QPen(acento, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(self._centro(0), QPointF(x_fin, y))
        fuente = QFont(self.font())
        for i, nombre in enumerate(self.pasos):
            centro = self._centro(i)
            hecho = i < self.actual and i not in self.saltados
            actual = i == self.actual
            radio = 13
            if actual:
                capsula = QRectF(centro.x() - 17, centro.y() - 17, 34, 34)
                pintar_cristal(p, capsula, 17, sombra=False, intensidad=1.6)
            p.setPen(Qt.NoPen)
            if hecho or actual:
                p.setBrush(acento)
            else:
                fondo = QColor(c["control_apagado"])
                fondo.setAlpha(140 if i in self.saltados else 255)
                p.setBrush(fondo)
            p.drawEllipse(centro, radio, radio)
            p.setPen(QColor(tokens.texto_sobre(TEMA.acento)) if (hecho or actual) else QColor(c["secundario"]))
            fuente.setWeight(QFont.Bold)
            fuente.setPointSizeF(tokens.TAMANO["pequeno"])
            p.setFont(fuente)
            p.drawText(QRectF(centro.x() - radio, centro.y() - radio, 2 * radio, 2 * radio), Qt.AlignCenter,
                       "✓" if hecho else ("–" if i in self.saltados and i < self.actual else str(i + 1)))
            fuente.setWeight(QFont.DemiBold if actual else QFont.Normal)
            fuente.setPointSizeF(tokens.TAMANO["pequeno"])
            p.setFont(fuente)
            p.setPen(QColor(c["texto"] if actual else c["secundario"]))
            p.drawText(QRectF(centro.x() - 60, centro.y() + 18, 120, 18), Qt.AlignCenter, nombre)


class MedidorParecido(QWidget):
    """Anillo con el parecido actual (0-1) y una marca en el umbral de reconocimiento."""

    def __init__(self):
        super().__init__()
        self.valor = 0.0
        self.mostrado = 0.0
        self.umbral = 0.5
        self.setMinimumSize(150, 150)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setAccessibleName(tr("Parecido"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(170, 170)

    def poner(self, valor, umbral):
        self.umbral = umbral
        valor = max(0.0, min(1.0, valor))
        if abs(valor - self.valor) > 0.005:
            self.valor = valor
            self.mostrado = valor   # llega a ritmo de cámara: ya se ve fluido sin suavizar
            self.setAccessibleDescription(f"{valor:.0%}")
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lado = min(self.width(), self.height()) - 12
        r = QRectF((self.width() - lado) / 2, (self.height() - lado) / 2, lado, lado)
        grosor = max(8.0, lado * 0.075)
        dentro = r.adjusted(grosor / 2, grosor / 2, -grosor / 2, -grosor / 2)
        reconocido = self.valor >= self.umbral
        color = QColor(TEMA.c["exito"] if reconocido else TEMA.acento)
        pluma = QPen(QColor(128, 128, 140, 55), grosor)
        pluma.setCapStyle(Qt.FlatCap)
        p.setPen(pluma)
        p.drawEllipse(dentro)
        pluma.setColor(color)
        pluma.setCapStyle(Qt.RoundCap)
        p.setPen(pluma)
        if self.mostrado > 0.01:
            p.drawArc(dentro, 90 * 16, -round(360 * 16 * self.mostrado))
        # Marca del umbral
        angulo = math.radians(90 - 360 * self.umbral)
        centro = dentro.center()
        radio = dentro.width() / 2
        a = QPointF(centro.x() + math.cos(angulo) * (radio - grosor), centro.y() - math.sin(angulo) * (radio - grosor))
        b = QPointF(centro.x() + math.cos(angulo) * (radio + grosor), centro.y() - math.sin(angulo) * (radio + grosor))
        p.setPen(QPen(QColor(TEMA.c["texto"]), 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(a, b)
        # Porcentaje en el centro
        fuente = QFont(tokens.FUENTE_TITULOS)
        fuente.setPointSizeF(max(14, lado * 0.16))
        fuente.setWeight(QFont.Bold)
        p.setFont(fuente)
        p.setPen(QColor(TEMA.c["texto"]))
        p.drawText(dentro.adjusted(0, -lado * 0.06, 0, -lado * 0.06), Qt.AlignCenter, f"{self.valor:.0%}")
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        p.setFont(fuente)
        p.setPen(QColor(TEMA.c["exito"] if reconocido else TEMA.c["secundario"]))
        p.drawText(dentro.adjusted(0, lado * 0.22, 0, 0), Qt.AlignHCenter | Qt.AlignVCenter,
                   tr("reconocido") if reconocido else tr("parecido"))


class PildorasMuestras(QWidget):
    """Progreso de las muestras grabadas: `total` píldoras, las `hechas` del color principal."""

    def __init__(self, total):
        super().__init__()
        self.total = total
        self.hechas = 0
        datos = tokens.PILDORA_MUESTRA
        self.setFixedSize(total * datos["ancho"] + (total - 1) * datos["espacio"], datos["alto"] + 4)
        TEMA.registrar(self)
        self._describir()

    def poner(self, hechas):
        if hechas != self.hechas:
            self.hechas = hechas
            self._describir()
            self.update()

    def _describir(self):
        self.setAccessibleName(tr("{hechas} de {total} muestras grabadas", hechas=min(self.hechas, self.total),
                                  total=self.total))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        datos = tokens.PILDORA_MUESTRA
        for i in range(self.total):
            p.setBrush(QColor(TEMA.acento if i < self.hechas else TEMA.c["control_apagado"]))
            caja = QRectF(i * (datos["ancho"] + datos["espacio"]), 2, datos["ancho"], datos["alto"])
            p.drawRoundedRect(caja, datos["radio"], datos["radio"])
