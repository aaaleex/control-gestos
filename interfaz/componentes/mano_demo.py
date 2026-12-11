"""Mano de demostración: enseña cómo se hace un gesto con una mano dibujada (tutorial).

La mano se pinta con los estilos de siempre (interfaz/mano_estilos.py, el del modo pantalla)
a partir de las poses sintéticas (motor/poses_sinteticas.py). Cada pose se dibuja UNA vez en
una imagen guardada; la animación solo mueve y funde esas imágenes, así que cuesta muy poco.
El reloj solo corre mientras la mano se ve y si las animaciones están activadas; si no, se
queda quieta en el fotograma clave (con una flecha en los movimientos).

Un guion es una lista de fotogramas clave Clave(t, pose, x, y, anillo, alfa): segundos desde el
principio, pose, desplazamiento (-1..1, fracción de medio ancho y medio alto), anillo de
progreso alrededor (0-1) y opacidad. Entre dos claves se interpola; al final vuelve a empezar.
"""
import time
from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.esqueleto import pintar_anillo
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.idioma import tr


class Clave(NamedTuple):
    t: float
    pose: str
    x: float = 0.0
    y: float = 0.0
    anillo: float = 0.0
    alfa: float = 1.0


# Pose del reconocedor -> pose sintética que se dibuja
POSE_DIBUJO = {"Thumb_Up": "pulgar_arriba", "Thumb_Down": "pulgar_abajo", "Victory": "victoria",
               "OK": "pellizco", "Pellizco": "pellizco", "Open_Palm": "abierta", "Closed_Fist": "puno",
               "Pointing_Up": "indice"}
DIRECCIONES = {"derecha": (1, 0), "izquierda": (-1, 0), "arriba": (0, -1), "abajo": (0, 1)}
RECORRIDO = 0.55   # cuánto se desplaza la mano al deslizar (fracción de medio ancho)


def guion_pose(pose):
    return [Clave(0.0, "abierta"), Clave(0.5, "abierta"), Clave(0.9, pose), Clave(1.0, pose),
            Clave(2.0, pose, anillo=1.0), Clave(2.7, pose, anillo=1.0), Clave(3.1, "abierta"), Clave(3.5, "abierta")]


def guion_movimiento(direccion):
    dx, dy = DIRECCIONES.get(direccion, (1, 0))
    a, b = (-dx * RECORRIDO, -dy * RECORRIDO), (dx * RECORRIDO, dy * RECORRIDO)
    return [Clave(0.0, "abierta", *a, alfa=0.0), Clave(0.3, "abierta", *a), Clave(0.7, "abierta", *a),
            Clave(1.1, "abierta", *b), Clave(1.6, "abierta", *b), Clave(1.9, "abierta", *b, alfa=0.0),
            Clave(2.1, "abierta", *a, alfa=0.0)]


def guion_secuencia(desde, hasta):
    return [Clave(0.0, desde), Clave(1.1, desde), Clave(1.5, hasta), Clave(2.6, hasta), Clave(3.0, desde),
            Clave(3.2, desde)]


def guion_bienvenida():
    """Un pulgar arriba mantenido (el anillo se llena) y luego un deslizamiento."""
    m = RECORRIDO
    return [Clave(0.0, "abierta"), Clave(0.6, "abierta"), Clave(1.0, "pulgar_arriba"),
            Clave(1.1, "pulgar_arriba"), Clave(2.1, "pulgar_arriba", anillo=1.0),
            Clave(2.7, "pulgar_arriba", anillo=1.0), Clave(3.1, "abierta"), Clave(3.4, "abierta"),
            Clave(3.7, "abierta", -m), Clave(4.1, "abierta", m), Clave(4.5, "abierta", m),
            Clave(4.8, "abierta", m, alfa=0.0), Clave(5.0, "abierta", alfa=0.0), Clave(5.3, "abierta")]


def guion_de(gesto):
    """Guion para un gesto de la configuración (pose, secuencia o movimiento)."""
    if gesto["tipo"] == "pose":
        return guion_pose(POSE_DIBUJO.get(gesto["pose"], "abierta"))
    if gesto["tipo"] == "secuencia":
        return guion_secuencia(POSE_DIBUJO.get(gesto["desde"], "abierta"), POSE_DIBUJO.get(gesto["hasta"], "puno"))
    return guion_movimiento(gesto.get("movimiento", "derecha"))


def direccion_de(gesto):
    return DIRECCIONES.get(gesto.get("movimiento")) if gesto and gesto["tipo"] == "movimiento" else None


def en(guion, segundos):
    """(clave_a, clave_b, f): las dos claves entre las que se está y cuánto se ha avanzado."""
    total = guion[-1].t
    t = segundos % total if total > 0 else 0.0
    for a, b in zip(guion, guion[1:]):
        if a.t <= t <= b.t:
            f = 0.0 if b.t == a.t else (t - a.t) / (b.t - a.t)
            return a, b, f * f * (3 - 2 * f)   # suave al empezar y al acabar
    return guion[-1], guion[-1], 0.0


def quieta(guion):
    """Fotograma que se enseña sin animaciones: el de más anillo (la pose hecha) o el primero."""
    return max(guion, key=lambda c: (c.anillo, c.alfa, -abs(c.x) - abs(c.y)))


def puntos_pose(pose, cx, cy, tamano):
    from motor.poses_sinteticas import en_pixeles
    if pose == "pulgar_abajo":
        pts = en_pixeles("pulgar_arriba", cx, cy, tamano)
        return [(x, 2 * cy - y, z) for x, y, z in pts]
    return en_pixeles(pose, cx, cy, tamano)


class ManoDemo(QWidget):
    _imagenes = {}   # (pose, lado, dpr, estilo, color, modo) -> QPixmap, compartidas

    def __init__(self, opciones=None, lado=None, nombre_accesible=""):
        super().__init__()
        self.opciones = opciones if opciones is not None else {}   # config["modo_pantalla"]
        self.lado = lado or tokens.TUTORIAL["mano_demo"]
        self.guion = guion_bienvenida()
        self.flecha = None
        self.exito = 0.0
        self._ultima_caja = None
        self._inicio = time.monotonic()
        self._reloj = QTimer(self)
        self._reloj.setInterval(1000 // tokens.FPS_CAMARA)
        self._reloj.timeout.connect(self._avanzar)
        self.setMinimumSize(self.lado, self.lado)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(nombre_accesible or tr("Demostración del gesto"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(self.lado * 2, self.lado)

    def poner(self, guion, flecha=None):
        self.guion = guion
        self.flecha = flecha
        self.exito = 0.0
        self._inicio = time.monotonic()
        self._decidir()
        self.update()

    def poner_gesto(self, gesto):
        self.poner(guion_de(gesto), direccion_de(gesto))

    def celebrar(self):
        """Un instante de «¡conseguido!»: anillo verde y un visto que aparece creciendo."""
        animar_valor(self, 0.0, 1.0, "lenta", self._poner_exito, "resorte", clave="exito")

    def _poner_exito(self, valor):
        self.exito = valor
        self.update()

    def aplicar_tema(self):
        ManoDemo._imagenes.clear()
        self._decidir()

    # ---------- Reloj: solo mientras se ve ----------

    def animada(self):
        return TEMA.animaciones and len(self.guion) > 1 and self.isVisible() and not self.exito

    def _decidir(self):
        if self.animada():
            if not self._reloj.isActive():
                self._reloj.start()
        else:
            self._reloj.stop()

    def _avanzar(self):
        ventana = self.window()
        if not self.isVisible() or (ventana is not None and ventana.isMinimized()):
            self._reloj.stop()
            return
        # Solo se repinta donde estaba la mano y donde está ahora (no todo el ancho)
        caja = self._caja(*self._estado()[:2])
        zona = caja if self._ultima_caja is None else caja.united(self._ultima_caja)
        self.update(zona.adjusted(-3, -3, 3, 3).toAlignedRect())

    def _estado(self):
        """(x, y, anillo, alfa, clave_a, clave_b, f) del momento actual del guion."""
        if TEMA.animaciones and not self.exito:
            a, b, f = en(self.guion, time.monotonic() - self._inicio)
        else:
            a = b = quieta(self.guion)
            f = 0.0
        return (a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f, a.anillo + (b.anillo - a.anillo) * f,
                a.alfa + (b.alfa - a.alfa) * f, a, b, f)

    def _caja(self, x, y):
        lado = self.lado
        centro = QPointF(self.width() / 2 + x * (self.width() - lado) / 2,
                         self.height() / 2 + y * (self.height() - lado) / 2)
        return QRectF(centro.x() - lado / 2, centro.y() - lado / 2, lado, lado)

    def showEvent(self, e):
        super().showEvent(e)
        self._decidir()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._reloj.stop()

    # ---------- Pintar ----------

    def _estilo(self):
        estilo = self.opciones.get("estilo", "silueta")
        return estilo if estilo in ("cristal", "contorno", "silueta") else "silueta"

    def _imagen(self, pose):
        dpr = self.devicePixelRatioF()
        clave = (pose, self.lado, dpr, self._estilo(), TEMA.acento, TEMA.modo)
        if clave not in ManoDemo._imagenes:
            from interfaz.mano_proyectada import pintar_mano
            imagen = QPixmap(round(self.lado * dpr), round(self.lado * dpr))
            imagen.setDevicePixelRatio(dpr)
            imagen.fill(Qt.transparent)
            p = QPainter(imagen)
            p.setRenderHint(QPainter.Antialiasing)
            pts = puntos_pose(pose, self.lado / 2, self.lado / 2, self.lado * 0.8)
            pintar_mano(p, pts, self._estilo(), self.opciones, QColor(TEMA.acento), TEMA.reducida)
            p.end()
            ManoDemo._imagenes[clave] = imagen
        return ManoDemo._imagenes[clave]

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        x, y, anillo, alfa, a, b, f = self._estado()
        lado = self.lado
        if self.flecha:
            self._pintar_flecha(p)
        caja = self._caja(x, y)
        self._ultima_caja = caja
        if a.pose == b.pose or f <= 0:
            p.setOpacity(alfa)
            p.drawPixmap(caja.topLeft(), self._imagen(a.pose))
        else:
            p.setOpacity(alfa * (1 - f))
            p.drawPixmap(caja.topLeft(), self._imagen(a.pose))
            p.setOpacity(alfa * f)
            p.drawPixmap(caja.topLeft(), self._imagen(b.pose))
        p.setOpacity(1.0)
        aro = caja.adjusted(lado * 0.02, lado * 0.02, -lado * 0.02, -lado * 0.02)
        fondo = QColor(TEMA.c["texto"])
        fondo.setAlpha(28)
        if self.exito:
            pintar_anillo(p, aro, 1.0, TEMA.c["exito"], grosor=4, fondo=fondo)
            self._pintar_visto(p, caja)
        elif anillo > 0.01:
            pintar_anillo(p, aro, anillo, TEMA.c["exito"] if anillo >= 0.99 else TEMA.acento, grosor=3, fondo=fondo)

    def _pintar_flecha(self, p):
        dx, dy = self.flecha
        c = QPointF(self.width() / 2, self.height() / 2)
        largo = (self.width() if dx else self.height()) * 0.36
        a = QPointF(c.x() - dx * largo, c.y() - dy * largo)
        b = QPointF(c.x() + dx * largo, c.y() + dy * largo)
        color = QColor(TEMA.c["secundario"])
        color.setAlpha(120)
        pluma = QPen(color, 3, Qt.DashLine, Qt.RoundCap)
        p.setPen(pluma)
        p.drawLine(a, b)
        punta = QPainterPath()
        n = QPointF(-dy, dx)
        punta.moveTo(b)
        punta.lineTo(b - QPointF(dx, dy) * 12 + n * 7)
        punta.moveTo(b)
        punta.lineTo(b - QPointF(dx, dy) * 12 - n * 7)
        p.setPen(QPen(color, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(punta)

    def _pintar_visto(self, p, caja):
        lado = 40 * max(0.0, self.exito)
        if lado < 2:
            return
        centro = QPointF(caja.right() - caja.width() * 0.16, caja.top() + caja.height() * 0.16)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEMA.c["exito"]))
        p.drawEllipse(centro, lado * 0.6, lado * 0.6)
        icono = pixmap("check", tokens.texto_sobre(TEMA.c["exito"]), max(1, round(lado * 0.7)), grosor=3)
        p.drawPixmap(QPointF(centro.x() - icono.width() / icono.devicePixelRatio() / 2,
                             centro.y() - icono.height() / icono.devicePixelRatio() / 2), icono)
