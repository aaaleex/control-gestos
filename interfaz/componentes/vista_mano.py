"""Vista previa de la mano proyectada del modo pantalla (Apariencia): una mano de ejemplo
sobre un escritorio simulado, en el estilo y con las opciones elegidas. Sin cámara."""
from PySide6.QtCore import QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.idioma import tr
from interfaz.mano_proyectada import pintar_estela, pintar_mano
from interfaz.puntero_pellizco import pintar_hilo, pintar_puntero
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA

from motor.poses_sinteticas import con_apertura, en_pixeles

# Mano derecha abierta en 2D (x, y relativos a la muñeca; y hacia abajo): la usa la vista
# previa del cristal por GPU (Ajustes → Liquid Glass), que no necesita profundidad
POSE = [(0.0, 0.0),
        (-0.035, -0.020), (-0.060, -0.045), (-0.080, -0.070), (-0.095, -0.095),
        (-0.030, -0.090), (-0.038, -0.130), (-0.043, -0.155), (-0.047, -0.178),
        (-0.005, -0.095), (-0.006, -0.140), (-0.007, -0.168), (-0.008, -0.192),
        (0.020, -0.090), (0.025, -0.132), (0.028, -0.157), (0.031, -0.178),
        (0.042, -0.078), (0.055, -0.108), (0.063, -0.127), (0.070, -0.145)]


def pintar_escritorio(p, r):
    fondo = QLinearGradient(r.topLeft(), r.bottomRight())
    fondo.setColorAt(0, QColor(tokens.ESCRITORIO_SIMULADO[0]))
    fondo.setColorAt(1, QColor(tokens.ESCRITORIO_SIMULADO[1]))
    p.fillRect(r, fondo)


def pintar_miniatura(p, r, estilo, opciones):
    """Miniatura de un estilo de mano (tarjetas de Apariencia), con el mismo pintor que el
    modo pantalla. «Real» no tiene cámara aquí: una silueta del tono de la piel."""
    pintar_escritorio(p, r)
    color = QColor(opciones.get("tinte") or TEMA.acento)
    pts = en_pixeles(con_apertura(0.6), r.center().x() + r.width() * 0.04, r.center().y() + r.height() * 0.04,
                     r.height() * 0.62)
    if estilo == "puntero":
        pintar_puntero(p, r.center().x(), r.center().y(), color, 0.8, 0.0, False, None,
                       opciones.get("puntero", {}).get("forma", "anillo"), 1.3, 0.0, False)
    elif estilo == "real":
        pintar_mano(p, pts, "silueta", opciones, QColor(tokens.PIEL_MINIATURA), True)
    else:
        pintar_mano(p, pts, estilo, opciones, color, True)


class VistaMano(QWidget):
    def __init__(self, opciones):
        super().__init__()
        self.opciones = opciones   # config["modo_pantalla"] (se lee al pintar)
        self.setMinimumHeight(210)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Vista previa de la mano proyectada"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(360, 210)

    def aplicar_tema(self):
        self.update()

    def _puntos(self, r):
        """Una mano a punto de pellizcar (así se ve el puntero entre el pulgar y el índice), en
        píxeles con profundidad y con el tamaño elegido."""
        tamano = r.height() * 0.58 * min(1.3, self.opciones.get("tamano", 1.0))
        return en_pixeles(con_apertura(0.3), r.center().x() + 10, r.center().y(), tamano,
                          espejo=not self.opciones.get("espejo", True))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        forma = QPainterPath()
        forma.addRoundedRect(r, 14, 14)
        p.setClipPath(forma)
        # Escritorio simulado: fondo, una ventana clara y otra oscura (para ver la translucidez)
        pintar_escritorio(p, r)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawRoundedRect(QRectF(r.left() + 18, r.top() + 22, r.width() * 0.46, r.height() * 0.62), 8, 8)
        p.setBrush(QColor(30, 32, 38, 235))
        p.drawRoundedRect(QRectF(r.center().x() + 6, r.top() + 46, r.width() * 0.42, r.height() * 0.5), 8, 8)

        op = self.opciones
        color = QColor(op.get("tinte") or TEMA.acento)
        pts = self._puntos(r)
        if op.get("estela", True) and TEMA.animaciones:
            # Estela detrás del puntero (como si la mano viniera de abajo a la izquierda)
            x, y = (pts[4][0] + pts[8][0]) / 2, (pts[4][1] + pts[8][1]) / 2
            recorrido = [(x - 80 + i * 8, y + 40 - i * 4, i / 10) for i in range(11)]
            pintar_estela(p, recorrido, color, 0.0 if TEMA.reducida else op.get("brillo", 0.6),
                          grosor=abs(pts[17][0] - pts[5][0]) * 0.22)
        p.setOpacity(op.get("opacidad", 0.9))
        estilo = op.get("estilo", "cristal")
        pintar_mano(p, pts, "cristal" if estilo == "real" else estilo, op, color, TEMA.reducida,
                    fondo_claro=False)
        p.setOpacity(1.0)
        # Puntero entre el pulgar y el índice, como en el modo pantalla
        puntero = op.get("puntero", {})
        color_puntero = QColor(puntero.get("color") or color)
        brillo = 0.0 if TEMA.reducida else puntero.get("brillo", 0.6)
        if puntero.get("hilo", True):
            pintar_hilo(p, pts[4], pts[8], color_puntero, brillo)
        medio = ((pts[4][0] + pts[8][0]) / 2, (pts[4][1] + pts[8][1]) / 2)
        pintar_puntero(p, medio[0], medio[1], color_puntero, 0.8, 0.0, False, None,
                       puntero.get("forma", "anillo"), puntero.get("tamano", 1.0), brillo, TEMA.animaciones)
        if estilo == "real":
            # Sin cámara no se puede enseñar tu mano: se explica sobre la vista previa
            caja = QRectF(r.left() + 12, r.bottom() - 40, r.width() - 24, 28)
            p.setBrush(QColor(0, 0, 0, 150))
            p.drawRoundedRect(caja, 14, 14)
            p.setPen(QColor("#ffffff"))
            fuente = QFont(self.font())
            fuente.setPointSizeF(max(8.5, fuente.pointSizeF() - 0.5))
            p.setFont(fuente)
            p.drawText(caja, Qt.AlignCenter, tr("Con la cámara verás aquí tu mano de verdad"))
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 120 if TEMA.claro else 50), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(forma)


class DescargaModelo(QThread):
    """Descarga el modelo de segmentación en otro hilo (la ventana no se congela)."""
    progreso = Signal(float)
    terminado = Signal(bool, str)   # ¿bien?, mensaje de error

    def run(self):
        from motor.segmentacion import ErrorModelo, descargar_modelo
        try:
            descargar_modelo(self.progreso.emit)
            self.terminado.emit(True, "")
        except ErrorModelo as error:
            self.terminado.emit(False, str(error))
