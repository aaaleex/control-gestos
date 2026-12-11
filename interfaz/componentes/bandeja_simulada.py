"""Esquina de la barra de tareas de Windows, dibujada (tutorial, «Dónde vive»): el icono de
control-gestos junto al reloj y, al lado, la ventanita de los iconos ocultos (^) por si
Windows lo ha escondido allí. El icono se señala con un aro del color principal."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.tema.logo import imagen_logo
from interfaz.idioma import tr

ICONO = 20
OTROS = ("globe", "volume-2", "sun")


class BandejaSimulada(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(round(tokens.BARRA_TAREAS_SIMULADA["alto"] * 2.4))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("El icono de control-gestos en la barra de tareas, junto al reloj"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(420, round(tokens.BARRA_TAREAS_SIMULADA["alto"] * 2.4))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fondo, texto, borde = tokens.BARRA_TAREAS_SIMULADA["oscuro" if not TEMA.claro else "claro"]
        alto = tokens.BARRA_TAREAS_SIMULADA["alto"]
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        barra = QRectF(r.left(), r.bottom() - alto, r.width(), alto)
        p.setPen(QPen(QColor(borde), 1))
        p.setBrush(QColor(fondo))
        p.drawRoundedRect(barra, tokens.RADIO["pequeno"], tokens.RADIO["pequeno"])
        # Reloj a la derecha, luego iconos del sistema, el nuestro y la flecha de ocultos
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        p.setFont(fuente)
        p.setPen(QColor(texto))
        reloj = QRectF(barra.right() - 70, barra.top(), 62, alto)
        p.drawText(reloj, Qt.AlignCenter, "12:34")
        x = reloj.left() - tokens.ESPACIO["s"]
        y = barra.center().y() - ICONO / 2
        for nombre in OTROS:
            x -= ICONO + tokens.ESPACIO["m"]
            p.drawPixmap(QPointF(x, y), pixmap(nombre, texto, ICONO))
        x -= ICONO + tokens.ESPACIO["l"]
        nuestro = QRectF(x, y, ICONO, ICONO)
        p.drawImage(nuestro, imagen_logo(ICONO * 3))
        self._senalar(p, nuestro)
        x -= ICONO + tokens.ESPACIO["l"]
        flecha = QRectF(x, y, ICONO, ICONO)
        p.save()
        p.translate(flecha.center())
        p.rotate(180)
        p.drawPixmap(QPointF(-ICONO / 2, -ICONO / 2), pixmap("chevron-down", texto, ICONO))
        p.restore()
        # Ventanita de los iconos ocultos, encima de la flecha
        lado = ICONO + tokens.ESPACIO["m"]
        ventana = QRectF(flecha.center().x() - lado * 1.5, r.top() + tokens.ESPACIO["xs"], lado * 3, lado + 8)
        p.setPen(QPen(QColor(borde), 1))
        p.setBrush(QColor(fondo))
        p.drawRoundedRect(ventana, tokens.RADIO["pequeno"], tokens.RADIO["pequeno"])
        for i, nombre in enumerate(("bell", None, "mic")):
            caja = QRectF(ventana.left() + 4 + i * lado + (lado - ICONO) / 2, ventana.center().y() - ICONO / 2, ICONO, ICONO)
            if nombre is None:
                p.setOpacity(0.55)
                p.drawImage(caja, imagen_logo(ICONO * 3))
                p.setOpacity(1.0)
            else:
                p.drawPixmap(caja.topLeft(), pixmap(nombre, texto, ICONO))
        pluma = QPen(QColor(TEMA.c["secundario"]), 1.4, Qt.DashLine)
        p.setPen(pluma)
        p.drawLine(QPointF(flecha.center().x(), ventana.bottom() + 2), QPointF(flecha.center().x(), flecha.top() - 4))

    def _senalar(self, p, caja):
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(TEMA.acento), 2.2))
        p.drawEllipse(caja.center(), ICONO * 0.95, ICONO * 0.95)
