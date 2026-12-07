"""Vista previa de Apariencia: una ventana en miniatura pintada con el tema actual (fondo,
barra lateral con su cápsula, un panel con un interruptor y un botón, y el aviso flotante).
Se repinta sola al cambiar cualquier ajuste del aspecto."""
import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.componentes.panel import pintar_cristal
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.idioma import tr


class VistaPrevia(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Vista previa del aspecto"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(360, 200)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        forma = QPainterPath()
        forma.addRoundedRect(r, 16, 16)
        p.setClipPath(forma)
        # Fondo: degradado (como el de la ventana) y manchas de la paleta
        fondo = QLinearGradient(r.topLeft(), r.bottomRight())
        base = QColor(c["opaco_fondo"])
        fondo.setColorAt(0, base.lighter(104) if TEMA.claro else base.lighter(130))
        fondo.setColorAt(1, base)
        p.fillRect(r, fondo)
        if not TEMA.reducida:
            for i, color in enumerate(tokens.paleta(TEMA.paleta)["fondo"]):
                centro = QPointF(r.left() + r.width() * (0.2 + 0.35 * i), r.top() + r.height() * (0.3 + 0.25 * math.sin(i)))
                g = QRadialGradient(centro, r.width() * 0.45)
                col = QColor(color)
                col.setAlpha(c["manchas"] + 40)
                g.setColorAt(0, col)
                col.setAlpha(0)
                g.setColorAt(1, col)
                p.fillRect(r, g)
        # Barra lateral con la cápsula activa
        lateral = QRectF(r.left() + 10, r.top() + 10, r.width() * 0.26, r.height() - 20)
        pintar_cristal(p, lateral, 12, sombra=False)
        for i in range(4):
            fila = QRectF(lateral.left() + 6, lateral.top() + 10 + i * 24, lateral.width() - 12, 20)
            if i == 1:
                pintar_cristal(p, fila, 8, sombra=False, intensidad=1.6)
                tinte = QColor(TEMA.acento)
                tinte.setAlpha(40)
                p.setPen(Qt.NoPen)
                p.setBrush(tinte)
                p.drawRoundedRect(fila, 8, 8)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(TEMA.acento if i == 1 else c["tenue"]))
            p.drawEllipse(QPointF(fila.left() + 10, fila.center().y()), 3.5, 3.5)
            p.setBrush(QColor(c["texto"] if i == 1 else c["secundario"]))
            p.drawRoundedRect(QRectF(fila.left() + 19, fila.center().y() - 2.5, fila.width() * (0.55 - 0.08 * (i % 2)), 5), 2.5, 2.5)
        # Panel con título, interruptor y botón
        panel = QRectF(lateral.right() + 10, r.top() + 10, r.right() - lateral.right() - 20, r.height() * 0.55)
        pintar_cristal(p, panel, 14, sombra=True)
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        fuente.setWeight(QFont.DemiBold)
        p.setFont(fuente)
        p.setPen(QColor(c["texto"]))
        # Título corto y con sitio propio: no llega al interruptor en ningún idioma
        p.drawText(QRectF(panel.left() + 12, panel.top() + 8, panel.width() - 80, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   tr("Activo"))
        fuente.setWeight(QFont.Normal)
        p.setFont(fuente)
        p.setPen(QColor(c["secundario"]))
        p.drawText(QRectF(panel.left() + 12, panel.top() + 28, panel.width() - 80, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   tr("En vivo · {n} fps", n=30))
        interruptor = QRectF(panel.right() - 52, panel.top() + 14, 40, 24)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEMA.acento))
        p.drawRoundedRect(interruptor, 12, 12)
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(interruptor.right() - 22, interruptor.top() + 2, 20, 20))
        boton = QRectF(panel.left() + 12, panel.bottom() - 34, 92, 24)
        p.setBrush(QColor(TEMA.acento))
        p.drawRoundedRect(boton, 12, 12)
        p.setPen(QColor(tokens.texto_sobre(TEMA.acento)))
        p.drawText(boton, Qt.AlignCenter, tr("Activar"))
        # Aviso flotante (cápsula) abajo a la derecha
        aviso = QRectF(lateral.right() + 30, r.bottom() - 52, min(190, panel.width() - 20), 38)
        sombra = QColor(0, 0, 0, 30 if TEMA.claro else 70)
        p.setPen(Qt.NoPen)
        p.setBrush(sombra)
        p.drawRoundedRect(aviso.translated(0, 3), 19, 19)
        solido = QColor(c["solido"])
        solido.setAlpha(242)
        p.setBrush(solido)
        p.setPen(QPen(QColor(255, 255, 255, 200 if TEMA.claro else 70), 1))
        p.drawRoundedRect(aviso, 19, 19)
        circulo = QRectF(aviso.left() + 6, aviso.top() + 6, 26, 26)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEMA.acento))
        p.drawEllipse(circulo)
        p.drawPixmap(QPointF(circulo.left() + 5, circulo.top() + 5), pixmap("thumbs-up", tokens.texto_sobre(TEMA.acento), 16))
        p.setPen(QColor(c["texto"]))
        fuente.setWeight(QFont.DemiBold)
        p.setFont(fuente)
        p.drawText(aviso.adjusted(40, 0, -10, 0), Qt.AlignLeft | Qt.AlignVCenter, tr("Volumen +"))
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 120 if TEMA.claro else 40), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(forma)
