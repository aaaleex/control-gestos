"""Medidores del tutorial: una escala con tres zonas (mal · bien · mal) y una marca.

Sirve para la luz (oscura · bien · demasiada) y para la distancia (lejos · bien · cerca). La
zona buena va resaltada y la marca se mueve suave hasta el valor. Encima, el nombre, el estado
con su icono (no solo el color: ✓ o ⚠) y una frase que dice qué hacer.
"""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap


class Escala(QWidget):
    def __init__(self, zona_buena, etiquetas):
        super().__init__()
        self.zona = zona_buena          # (desde, hasta) en 0-1
        self.etiquetas = etiquetas      # (izquierda, centro, derecha)
        self.valor = None               # None: aún no hay medida (sin marca)
        self.mostrado = 0.0
        self.bien = False
        self.setFixedHeight(tokens.TUTORIAL["alto_escala"])
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(240, tokens.TUTORIAL["alto_escala"])

    def poner(self, valor, bien):
        self.bien = bien
        if valor is None:
            self.valor = None
            self.update()
            return
        valor = max(0.0, min(1.0, valor))
        if self.valor is None:
            self.mostrado = valor
        elif abs(valor - self.valor) < 0.004:
            return
        desde = self.mostrado
        self.valor = valor
        animar_valor(self, desde, valor, "normal", self._mover, "salida", clave="marca")

    def _mover(self, valor):
        self.mostrado = valor
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        marca = tokens.TUTORIAL["marca_luz"]
        carril = tokens.TUTORIAL["carril"]
        r = QRectF(marca, marca + 3 - carril / 2, self.width() - 2 * marca, carril)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["control_apagado"]))
        p.drawRoundedRect(r, carril / 2, carril / 2)
        desde, hasta = self.zona
        bueno = QRectF(r.left() + r.width() * desde, r.top(), r.width() * (hasta - desde), r.height())
        color_bueno = QColor(c["exito"])
        color_bueno.setAlpha(150)
        p.setBrush(color_bueno)
        p.drawRoundedRect(bueno, carril / 2, carril / 2)
        if self.valor is not None:
            centro = QPointF(r.left() + r.width() * self.mostrado, r.center().y())
            p.setBrush(QColor(c["opaco_panel"]))
            p.setPen(QPen(QColor(c["exito"] if self.bien else c["aviso"]), 3))
            p.drawEllipse(centro, marca, marca)
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pie"])
        p.setFont(fuente)
        p.setPen(QColor(c["secundario"]))
        abajo = r.center().y() + marca + 3
        alto = self.height() - abajo
        izquierda, centro_texto, derecha = self.etiquetas
        # Los extremos se alinean con los bordes (aunque su zona sea estrecha, no se cortan)
        todo = QRectF(0, abajo, self.width(), alto)
        p.drawText(todo, Qt.AlignLeft | Qt.AlignTop, izquierda)
        p.drawText(todo, Qt.AlignRight | Qt.AlignTop, derecha)
        p.drawText(QRectF(bueno.left(), abajo, bueno.width(), alto), Qt.AlignHCenter | Qt.AlignTop, centro_texto)


class Medidor(QWidget):
    """Título con icono, estado (icono + texto) y la escala debajo."""

    def __init__(self, icono, titulo, zona_buena, etiquetas):
        super().__init__()
        self.icono_nombre = icono
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(tokens.ESPACIO["xs"])
        fila = QHBoxLayout()
        fila.setSpacing(tokens.ESPACIO["s"])
        self.icono = QLabel()
        fila.addWidget(self.icono)
        self.titulo = QLabel(titulo, objectName="nombre_fila")
        fila.addWidget(self.titulo)
        fila.addStretch(1)
        self.marca_estado = QLabel()
        fila.addWidget(self.marca_estado)
        capa.addLayout(fila)
        self.escala = Escala(zona_buena, etiquetas)
        capa.addWidget(self.escala)
        self.texto = QLabel(objectName="secundario")
        self.texto.setWordWrap(True)
        capa.addWidget(self.texto)
        self.estado = None
        self.setAccessibleName(titulo)
        TEMA.registrar(self)
        self.aplicar_tema()

    def poner(self, valor, bien, texto):
        """`bien`: True (✓), False (⚠) o None (aún no se sabe)."""
        self.escala.poner(valor, bool(bien))
        if (bien, texto) != self.estado:
            self.estado = (bien, texto)
            self.texto.setText(texto)
            self.setAccessibleDescription(texto)
            self.aplicar_tema()

    def aplicar_tema(self):
        lado = tokens.TUTORIAL["icono_gesto"] + 2
        self.icono.setPixmap(pixmap(self.icono_nombre, TEMA.c["secundario"], lado))
        bien = self.estado[0] if self.estado else None
        if bien is None:
            self.marca_estado.setPixmap(pixmap("hourglass", TEMA.c["tenue"], lado))
        else:
            self.marca_estado.setPixmap(pixmap("circle-check" if bien else "triangle-alert",
                                               TEMA.c["exito"] if bien else TEMA.c["aviso"], lado))
