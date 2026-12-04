"""Mano de cristal líquido por GPU (calidad media y alta del modo pantalla).

Una ventana de Qt Quick transparente, del tamaño de la pantalla, que deja pasar el ratón y no
roba el foco (como la superposición de siempre, que queda por encima con el puntero y la
píldora). Para cada mano, un ShaderEffect (interfaz/qml/mano_cristal.qml) que dibuja la
mano con el shader interfaz/shaders/mano_cristal.frag.

Si la refracción está activada, cada fotograma se captura SOLO el recuadro del escritorio que
hay detrás de la mano (sistema/captura_escritorio.py: en memoria, nunca se guarda ni se envía)
y se le pasa al shader como textura. Esta ventana y la superposición se excluyen de la captura.

Al ocultarla se para todo: ni captura ni dibujo.
"""
import time
from pathlib import Path

from PySide6.QtCore import QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QImage, QVector4D
from PySide6.QtQuick import QQuickImageProvider, QQuickView

from motor.liquido import CalidadAutomatica
from nucleo import tema_cristal
from sistema.captura_escritorio import CapturaEscritorio, excluir_de_captura

QML = Path(__file__).resolve().parent / "qml" / "mano_cristal.qml"
MARGEN = 0.65   # recuadro alrededor de la mano, en anchos de palma (para la sombra y el bisel)


def disponible():
    """La capa por GPU necesita una pantalla de verdad (no la «offscreen» de las pruebas)."""
    return QGuiApplication.platformName() not in ("offscreen", "minimal")


class _Imagenes(QQuickImageProvider):
    """Da al QML la última captura de cada mano (image://escritorio/<mano>-<n>)."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self.imagenes = {}

    def requestImage(self, ident, tamano, pedido):
        imagen = self.imagenes.get(ident.split("-")[0])
        if imagen is None:
            vacia = QImage(2, 2, QImage.Format_ARGB32_Premultiplied)
            vacia.fill(0)
            return vacia
        return imagen


def caja(puntos, ancho, alto):
    """Recuadro (x, y, ancho, alto) en píxeles lógicos alrededor de la mano, dentro de la pantalla."""
    xs = [p[0] for p in puntos]
    ys = [p[1] for p in puntos]
    palma = max(12.0, ((puntos[5][0] - puntos[17][0]) ** 2 + (puntos[5][1] - puntos[17][1]) ** 2) ** 0.5)
    m = palma * MARGEN
    x0, y0 = max(0, int(min(xs) - m)), max(0, int(min(ys) - m))
    x1, y1 = min(ancho, int(max(xs) + m + palma * 0.2)), min(alto, int(max(ys) + m + palma * 0.3))
    return x0, y0, max(0, x1 - x0), max(0, y1 - y0)


class CapaCristalGPU:
    def __init__(self):
        self.vista = None
        self.captura = CapturaEscritorio()
        self.imagenes = _Imagenes()
        self.calidad_auto = CalidadAutomatica("alto")
        self.capturando = False      # para avisar en la píldora
        self._contador = 0
        self._ultimo_fotograma = None
        self._efectos = []
        self._monitor = None
        self.error = None

    # ---------- Crear, mostrar y ocultar ----------

    def _crear(self):
        if self.vista is not None:
            return self.error is None
        vista = QQuickView()
        vista.setFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                       | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        vista.setColor(Qt.transparent)
        vista.setResizeMode(QQuickView.SizeRootObjectToView)
        vista.engine().addImageProvider("escritorio", self.imagenes)
        vista.setSource(QUrl.fromLocalFile(str(QML)))
        self.vista = vista
        if vista.status() != QQuickView.Ready:
            self.error = "; ".join(e.toString() for e in vista.errors()) or "no se pudo cargar el QML"
            return False
        raiz = vista.rootObject()
        self._efectos = [raiz.findChild(object, f"mano{i}") for i in range(2)]
        vista.frameSwapped.connect(self._al_fotograma)
        return True

    def mostrar(self, pantalla, capturar):
        """Muestra la capa en esa pantalla. False si la GPU no puede (se usa la calidad baja)."""
        if not self._crear():
            return False
        if not self.vista.isVisible():
            self.vista.setGeometry(pantalla.geometry())
            self.vista.setScreen(pantalla)
            self.vista.show()
            excluir_de_captura(self.vista.winId())
        from sistema.pantallas import dispositivo
        self._monitor = dispositivo(pantalla)   # el nombre de Windows (el de Qt puede ser otro)
        self.poner_captura(capturar)
        return True

    def poner_captura(self, capturar):
        if capturar and self.vista is not None and self.vista.isVisible():
            self.capturando = self.captura.iniciar(self._monitor)
        else:
            self.captura.liberar()
            self.capturando = False
            self.imagenes.imagenes.clear()

    def ocultar(self):
        """Oculta y suelta todo: la captura (y su imagen en memoria) y lo dibujado."""
        self.captura.liberar()
        self.capturando = False
        self.imagenes.imagenes.clear()
        self._ultimo_fotograma = None
        if self.vista is not None:
            for efecto in self._efectos:
                efecto.setProperty("visible", False)
            self.vista.hide()

    @property
    def visible(self):
        return self.vista is not None and self.vista.isVisible()

    def _al_fotograma(self):
        ahora = time.monotonic()
        if self._ultimo_fotograma is not None:
            self.calidad_auto.fotograma(ahora - self._ultimo_fotograma, ahora)
        self._ultimo_fotograma = ahora

    # ---------- Cada fotograma ----------

    def pintar(self, manos, material, calidad, tinte, opacidades):
        """manos: [(mano, puntos en píxeles lógicos)]. Coloca cada recuadro y le da sus valores."""
        if not self.visible:
            return
        dpr = self.vista.devicePixelRatio()
        ancho, alto = self.vista.width(), self.vista.height()
        ahora = time.monotonic()
        for i, efecto in enumerate(self._efectos):
            if i >= len(manos):
                efecto.setProperty("visible", False)
                continue
            clave, puntos = manos[i]
            x, y, w, h = caja(puntos, ancho, alto)
            if w < 8 or h < 8:
                efecto.setProperty("visible", False)
                continue
            luz_fondo, con_fondo = (0.85 if tinte_claro(tinte) else 0.4), 0.0
            if self.capturando:
                fondo = self.captura.recortar(x * dpr, y * dpr, w * dpr, h * dpr)
                if fondo is not None:
                    con_fondo = 1.0
                    luz_fondo = float(fondo[::6, ::6, :3].mean()) / 255
                    clave_imagen = f"m{i}"
                    if self.imagenes.imagenes.get(clave_imagen + "_datos") is not fondo:
                        self._contador += 1
                        self.imagenes.imagenes[clave_imagen] = QImage(
                            fondo.data, fondo.shape[1], fondo.shape[0], fondo.strides[0],
                            QImage.Format_ARGB32).copy()
                        self.imagenes.imagenes[clave_imagen + "_datos"] = fondo
                        efecto.setProperty("fuente", f"image://escritorio/{clave_imagen}-{self._contador}")
            efecto.setProperty("x", x)
            efecto.setProperty("y", y)
            efecto.setProperty("width", w)
            efecto.setProperty("height", h)
            poner_valores(efecto, material, calidad, tinte, luz_fondo, con_fondo,
                          [(p[0] - x, p[1] - y) for p in puntos], ahora)
            efecto.setProperty("opacity", float(opacidades[i]))
            efecto.setProperty("visible", True)


def poner_valores(efecto, material, calidad, tinte, luz_fondo, con_fondo, puntos, ahora=0.0):
    """Da al ShaderEffect de una mano todos sus valores (tema, calidad y los 21 puntos en
    coordenadas del recuadro). Lo usan la capa del modo pantalla y la vista previa del editor."""
    valores = tema_cristal.uniformes(material, calidad, luz_fondo, tema_cristal.tinte_segun_fondo(tinte, luz_fondo))
    r, g, b, a = valores.pop("tinte")
    efecto.setProperty("tinte", QVector4D(r, g, b, a))
    for nombre, valor in valores.items():
        efecto.setProperty(nombre, float(valor))
    efecto.setProperty("con_fondo", float(con_fondo))
    efecto.setProperty("tiempo", ahora % 1000)
    for n, p in enumerate(puntos):
        efecto.setProperty(f"p{n}", QPointF(p[0], p[1]))


def tinte_claro(color):
    return tema_cristal.luminancia(color) > 0.45
