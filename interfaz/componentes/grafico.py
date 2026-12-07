"""Gráficos de barras pintados a mano, a juego con el cristal (sin librerías de gráficos).

- BarrasHorizontales: una fila por elemento (nombre, barra y número); la parte de la barra
  que fueron fallos va en un tono más suave.
- BarrasVerticales: columnas con etiquetas debajo (por horas, por días). Al pasar el ratón
  por una columna, una ayuda dice qué es y el total exacto (se calcula al momento, sin timers).
Las barras crecen al aparecer. Cada barra lleva su valor en la ayuda (accesibilidad).
"""
from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.idioma import tr


class _Grafico(QWidget):
    def __init__(self):
        super().__init__()
        self.datos = []
        self.crecer = 1.0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        TEMA.registrar(self)

    def poner(self, datos, animar=True):
        self.datos = list(datos)
        self.setAccessibleDescription("; ".join(f"{d[0]}: {d[1]}" for d in self.datos))
        if animar:
            animar_valor(self, 0.0, 1.0, "lenta", self._crecer, "salida", clave="crecer")
        else:
            self._crecer(1.0)
        self.updateGeometry()

    def _crecer(self, valor):
        self.crecer = valor
        self.update()

    def _fuente(self, tamano="pequeno", negrita=False):
        f = QFont(self.font())
        f.setPointSizeF(tokens.TAMANO[tamano])
        f.setWeight(QFont.DemiBold if negrita else QFont.Normal)
        return f


class BarrasHorizontales(_Grafico):
    """datos: [(nombre, valor, parte_suave)]"""
    ALTO = 34

    def sizeHint(self):
        return QSize(360, max(1, len(self.datos)) * self.ALTO + 4)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        if not self.datos:
            p.setPen(QColor(c["secundario"]))
            p.drawText(QRectF(self.rect()), Qt.AlignCenter, tr("Todavía no hay datos: aparecerán al usar tus gestos."))
            return
        maximo = max(d[1] for d in self.datos) or 1
        ancho_nombre = min(170, self.width() * 0.38)
        for i, (nombre, valor, suave) in enumerate(self.datos):
            y = i * self.ALTO
            p.setFont(self._fuente("texto"))
            p.setPen(QColor(c["texto"]))
            p.drawText(QRectF(0, y, ancho_nombre - 8, self.ALTO), Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(nombre, Qt.ElideRight, int(ancho_nombre - 8)))
            carril = QRectF(ancho_nombre, y + 9, self.width() - ancho_nombre - 46, self.ALTO - 18)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(128, 128, 140, 40))
            p.drawRoundedRect(carril, carril.height() / 2, carril.height() / 2)
            largo = carril.width() * valor / maximo * self.crecer
            if largo > 0:
                barra = QRectF(carril.left(), carril.top(), max(carril.height(), largo), carril.height())
                p.setBrush(QColor(TEMA.acento))
                p.drawRoundedRect(barra, barra.height() / 2, barra.height() / 2)
                if suave and valor:
                    parte = QRectF(barra.right() - barra.width() * suave / valor, barra.top(), barra.width() * suave / valor, barra.height())
                    color = QColor(TEMA.c["error"])
                    color.setAlpha(170)
                    p.setBrush(color)
                    p.drawRoundedRect(parte, parte.height() / 2, parte.height() / 2)
            p.setFont(self._fuente("pequeno", True))
            p.setPen(QColor(c["secundario"]))
            p.drawText(QRectF(self.width() - 42, y, 42, self.ALTO), Qt.AlignRight | Qt.AlignVCenter, str(valor))


class BarrasVerticales(_Grafico):
    """datos: [(etiqueta, valor)]; `cada` = cada cuántas columnas se escribe la etiqueta;
    `ayuda(indice, etiqueta, valor)` = texto de la ayuda de cada columna."""

    def __init__(self, cada=1, alto=150, ayuda=None):
        super().__init__()
        self.cada = cada
        self.ayuda = ayuda or (lambda i, etiqueta, valor: f"{etiqueta} · {valor}")
        self.setMinimumHeight(alto)

    def sizeHint(self):
        return QSize(360, self.minimumHeight())

    def columna_en(self, x):
        """Índice de la columna bajo la x dada (o None)."""
        if not self.datos or self.width() <= 0:
            return None
        i = int(x // (self.width() / len(self.datos)))
        return i if 0 <= i < len(self.datos) else None

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            i = self.columna_en(e.pos().x())
            if i is None or not any(d[1] for d in self.datos):
                QToolTip.hideText()
                e.ignore()
            else:
                etiqueta, valor = self.datos[i][:2]
                QToolTip.showText(e.globalPos(), self.ayuda(i, etiqueta, valor), self)
            return True
        return super().event(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        n = len(self.datos)
        if not n or not any(d[1] for d in self.datos):
            p.setPen(QColor(c["secundario"]))
            p.drawText(QRectF(self.rect()), Qt.AlignCenter, tr("Todavía no hay datos: aparecerán al usar tus gestos."))
            return
        maximo = max(d[1] for d in self.datos) or 1
        alto_etiqueta = 18
        zona = QRectF(0, 4, self.width(), self.height() - alto_etiqueta - 6)
        paso = zona.width() / n
        ancho = max(3.0, paso * 0.62)
        mayor = max(range(n), key=lambda i: self.datos[i][1])
        p.setFont(self._fuente("pie"))
        for i, (etiqueta, valor) in enumerate(self.datos):
            x = zona.left() + i * paso + (paso - ancho) / 2
            alto = zona.height() * valor / maximo * self.crecer
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(128, 128, 140, 34))
            p.drawRoundedRect(QRectF(x, zona.top(), ancho, zona.height()), ancho / 2, ancho / 2)
            if valor:
                color = QColor(TEMA.acento)
                if i != mayor:
                    color.setAlpha(170)
                p.setBrush(color)
                barra = QRectF(x, zona.bottom() - max(ancho, alto), ancho, max(ancho, alto))
                p.drawRoundedRect(barra, ancho / 2, ancho / 2)
            if i % self.cada == 0:
                p.setPen(QColor(c["tenue"]))
                p.drawText(QRectF(x - paso, zona.bottom() + 4, ancho + 2 * paso, alto_etiqueta), Qt.AlignCenter, etiqueta)
