"""Fondo de la ventana: un velo sobre el cristal de Windows y unas manchas de color muy
suaves que se mueven despacio (para que el cristal de los paneles tenga "algo detrás").

Coste: se dibuja en una imagen pequeña (1/8 de tamaño) que se amplía suavizada, a un fotograma
cada 2 segundos (tokens.FPS_FONDO), y se para del todo si la ventana está minimizada, en la
bandeja o en segundo plano (usando otra aplicación), o si se desactiva.
"""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtWidgets import QWidget

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA

ESCALA = 8  # la imagen de las manchas se calcula a 1/8 del tamaño de la ventana


class FondoAnimado(QWidget):
    def __init__(self, padre=None):
        super().__init__(padre)
        self.setObjectName("raiz")
        self.cristal = False   # ¿hay cristal de Windows detrás? (si no, fondo opaco)
        self.moviendo = False  # Windows 10: acrílico quitado mientras se mueve la ventana
        self.motivos_pausa = set()  # "minimizada", "oculta", "inactiva"...
        self.inicio = time.monotonic()
        self.cache = None
        self.temporizador = QTimer(self, interval=int(1000 / tokens.FPS_FONDO))
        self.temporizador.timeout.connect(self._tic)
        TEMA.registrar(self)

    def aplicar_tema(self):
        self.cache = None
        self._actualizar_temporizador()

    def pausar(self, pausado, motivo="general"):
        """Para (o reanuda) la animación por un motivo; solo se mueve si no queda ninguno."""
        if pausado:
            self.motivos_pausa.add(motivo)
        else:
            self.motivos_pausa.discard(motivo)
        self._actualizar_temporizador()

    @property
    def pausado(self):
        return bool(self.motivos_pausa)

    def _actualizar_temporizador(self):
        if TEMA.fondo_animado and not self.pausado:
            self.temporizador.start()
        else:
            self.temporizador.stop()
            self.cache = None
            self.update()

    def _tic(self):
        self.cache = None
        self.update()

    def _manchas(self):
        """Imagen pequeña con las manchas de color de la paleta (posición según el tiempo)."""
        ancho, alto = max(8, self.width() // ESCALA), max(8, self.height() // ESCALA)
        imagen = QImage(ancho, alto, QImage.Format_ARGB32_Premultiplied)
        imagen.fill(Qt.transparent)
        p = QPainter(imagen)
        t = (time.monotonic() - self.inicio) / (tokens.DURACION["fondo"] / 1000) if TEMA.fondo_animado else 0.0
        alfa = 120 if TEMA.modo == "claro" else 80
        bases = ((0.18, 0.22), (0.82, 0.30), (0.55, 0.85))
        for i, color in enumerate(tokens.paleta(TEMA.paleta)["fondo"]):
            bx, by = bases[i]
            x = (bx + 0.12 * math.sin(2 * math.pi * t + i * 2.1)) * ancho
            y = (by + 0.10 * math.cos(2 * math.pi * t * 0.8 + i * 1.3)) * alto
            radio = max(ancho, alto) * 0.65
            g = QRadialGradient(QPointF(x, y), radio)
            c = QColor(color)
            g.setColorAt(0, QColor(c.red(), c.green(), c.blue(), alfa))
            g.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
            p.fillRect(QRectF(0, 0, ancho, alto), g)
        p.end()
        return imagen

    def paintEvent(self, evento):
        p = QPainter(self)
        c = TEMA.c
        rect = QRectF(self.rect())
        if TEMA.reducida or not self.cristal or self.moviendo:
            # Sin cristal de Windows: degradado opaco
            g = QLinearGradient(rect.topLeft(), rect.bottomRight())
            base = QColor(c["opaco_fondo"])
            g.setColorAt(0, base.lighter(103) if TEMA.modo == "claro" else base.lighter(115))
            g.setColorAt(1, base)
            p.fillRect(rect, g)
        else:
            r, g_, b, a = c["velo"]
            p.fillRect(rect, QColor(r, g_, b, a))
        if not TEMA.reducida:
            if self.cache is None:
                self.cache = self._manchas()
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(rect, self.cache)
        p.end()
