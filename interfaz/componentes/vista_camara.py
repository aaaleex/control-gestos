"""Vista de la cámara con esquinas redondeadas, esqueleto de cristal y cápsula flotante.

- Encuadre (`encuadre`): "bandas" (la imagen entera, centrada, con bandas del color de la
  cámara si sobra sitio), "ajustar" (la imagen entera y el marco se ajusta a ella, arriba:
  sin bandas; para grabar y practicar, donde la mano nunca debe quedar fuera) o "recortar"
  (la imagen llena el recuadro y se recorta por los lados, centrada: Inicio).
- El esqueleto se dibuja encima, en su propia capa, con los puntos suavizados de la señal
  `esqueletos` (`poner_esqueletos`). Entre dos detecciones se interpola, y mientras se mueve
  se repinta a la frecuencia de la pantalla: se ve fluido aunque la cámara vaya a 30 fps.
  Con dos manos se dibujan las dos, cada una con su color (la izquierda, naranja).
- Cápsula flotante abajo (`poner_gesto`): cristal esmerilado DE VERDAD (desenfoca la imagen
  de la cámara que tiene debajo), icono del gesto, nombre y anillo de progreso.
- Texto grande en el centro (`superponer`): cuenta atrás del asistente, "¡Ahora!"...
- Rastro (`poner_rastro`): el recorrido que se está grabando, como una línea.
- Apagada: superficie oscura con un icono y un texto.

Coste: solo se repinta este recuadro. La imagen llega como mucho a tokens.FPS_CAMARA y se
escala UNA vez por fotograma al tamaño de la vista (lo que más gasta, unos ms); los
repintados del esqueleto entre fotogramas solo copian esa imagen ya escalada. El desenfoque
de la cápsula reduce un trozo pequeño de la imagen y lo amplía suavizado (barato).
"""
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QTransform)
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.esqueleto import color_mano, pintar_anillo, pintar_esqueletos
from motor.seguimiento import Interpolador
from interfaz.tema import tokens
from interfaz.idioma import tr
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap

ALTO_CAPSULA = 56
_mapas = {}   # (ancho, alto) -> mapas de la lente, calculados una vez


def _mapas_lente(ancho, alto):
    """Desplazamientos de una lente con forma de cápsula: cerca del borde se toma la imagen
    más hacia dentro (como el canto grueso de un cristal), en el centro casi no cambia."""
    if (ancho, alto) not in _mapas:
        import numpy as np
        ys, xs = np.mgrid[0:alto, 0:ancho].astype(np.float32)
        cx, cy, radio = (ancho - 1) / 2, (alto - 1) / 2, alto / 2
        # Distancia al borde de la cápsula, de 0 (centro) a 1 (borde)
        dx = np.clip(np.abs(xs - cx) - (cx - radio), 0, None) / radio
        dy = np.abs(ys - cy) / radio
        borde = np.clip(np.sqrt(dx ** 2 + dy ** 2), 0, 1)
        fuerza = 0.42 * borde ** 3
        mapa_x = np.clip(np.rint(cx + (xs - cx) * (1 - fuerza * (dx > 0))), 0, ancho - 1).astype(np.intp)
        mapa_y = np.clip(np.rint(cy + (ys - cy) * (1 - fuerza)), 0, alto - 1).astype(np.intp)
        _mapas[(ancho, alto)] = (mapa_x, mapa_y)
    return _mapas[(ancho, alto)]


def refractar(trozo):
    """Refracción real (Efectos avanzados): el trozo de imagen visto a través de la cápsula,
    con un desenfoque suave. Se hace con NumPy (un solo hilo: con OpenCV, sus hilos internos
    disparaban la CPU) sobre un trozo pequeño (~250x40 px), y el desenfoque con Qt."""
    import numpy as np
    trozo = trozo.convertToFormat(QImage.Format_RGB32)
    ancho, alto = trozo.width(), trozo.height()
    if ancho < 8 or alto < 8:
        return trozo
    datos = np.frombuffer(trozo.constBits(), np.uint8, trozo.sizeInBytes()).reshape(alto, trozo.bytesPerLine())
    pixeles = datos[:, :ancho * 4].reshape(alto, ancho, 4)
    mapa_x, mapa_y = _mapas_lente(ancho, alto)
    doblado = np.ascontiguousarray(pixeles[mapa_y, mapa_x])
    imagen = QImage(doblado.data, ancho, alto, ancho * 4, QImage.Format_RGB32).copy()
    # Desenfoque suave: reducir a 1/3 y volver a ampliar (al pintar)
    return imagen.scaled(max(1, ancho // 3), max(1, alto // 3), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

class VistaCamara(QWidget):
    proporcion_cambiada = Signal()   # la imagen nueva tiene otra forma (p. ej. 4:3 en vez de 16:9)

    @property
    def radio(self):
        """El radio pedido o el de los paneles de la dirección visual en uso."""
        return tokens.RADIO["panel"] if self._radio_fijo is None else self._radio_fijo

    def __init__(self, texto_apagada="Cámara apagada", minimo=(420, 300), radio=None, capsula=True,
                 encuadre="bandas"):
        super().__init__()
        self.texto_apagada = texto_apagada
        self._radio_fijo = radio
        self.con_capsula = capsula
        self.encuadre = encuadre
        self._proporcion = 16 / 9   # la de la última imagen (se mantiene con la cámara apagada)
        self.ultima_imagen = None   # QImage
        self._escalada = None       # la última imagen ya escalada al tamaño de la vista (QPixmap)
        self._ultimo_repintado = 0.0
        self.interpolador = Interpolador()   # esqueletos entre dos detecciones
        self._animacion = QTimer(self)
        self._animacion.setTimerType(Qt.PreciseTimer)
        self._animacion.timeout.connect(self._animar)
        self.rastro = {}            # {mano: [(x, y)] normalizados 0-1}: recorrido que se graba
        self.texto_grande = ""
        self.escala_texto = 1.0
        self.gesto = None           # (texto, icono, progreso)
        # Cargando: desde que se enciende hasta la primera imagen (brillo que recorre el recuadro)
        self.cargando = False
        self._fase_carga = 0.0
        self._reloj_carga = QTimer(self)
        self._reloj_carga.setInterval(33)
        self._reloj_carga.timeout.connect(self._avanzar_carga)
        self.setMinimumSize(*minimo)
        # "Ignored": el tamaño de la imagen no empuja al de la ventana (evita que crezca sola)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setAttribute(Qt.WA_OpaquePaintEvent, False)
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(640, 480)

    def aplicar_tema(self):
        self._fuente = None   # la fuente puede haber cambiado

    # ---------- Datos ----------

    def mostrar(self, imagen):
        if self.cargando:
            self._terminar_carga()
        cambia = imagen.height() and abs(imagen.width() / imagen.height() - self.proporcion()) > 0.01
        self.ultima_imagen = imagen
        if cambia:
            self._proporcion = imagen.width() / imagen.height()
            self.proporcion_cambiada.emit()
            self.update()
        self._escalada = None
        ahora = time.monotonic()
        if ahora - self._ultimo_repintado >= 1 / tokens.FPS_CAMARA - 0.004:
            self._ultimo_repintado = ahora
            self.update(self._rect_visible().toAlignedRect().adjusted(-2, -2, 2, 2))   # solo la imagen

    def poner_esqueletos(self, esqueletos):
        """Lo que emite el hilo en `esqueletos` (lista, vacía si no hay mano)."""
        self.interpolador.anadir(esqueletos or [], time.monotonic())
        if not self._animacion.isActive() and self.isVisible():
            # A la frecuencia de la pantalla (60 Hz si no se sabe)
            pantalla = self.screen() or QGuiApplication.primaryScreen()
            hz = pantalla.refreshRate() if pantalla else 60
            self._animacion.start(max(4, int(1000 / max(30, min(hz, 240)))))

    def _animar(self):
        """Repinta el esqueleto mientras se mueve; cuando llega a la última pose, se para."""
        if not self.isVisible() or not self.interpolador.animando(time.monotonic()):
            self._animacion.stop()
        if self.ultima_imagen is not None:
            self.update(self._rect_visible().toAlignedRect().adjusted(-2, -2, 2, 2))

    def poner_rastro(self, puntos):
        """Recorrido que se está grabando: [(x, y)] normalizados 0-1, o {mano: [(x, y)]} con dos
        manos, o [] para quitarlo."""
        self.rastro = dict(puntos) if isinstance(puntos, dict) else ({"derecha": list(puntos)} if puntos else {})

    def poner_gesto(self, texto, icono="hand", progreso=0.0):
        nuevo = (texto, icono, progreso) if texto else None
        if nuevo != self.gesto:
            self.gesto = nuevo
            if self.ultima_imagen is None:
                self.update()   # con imagen, el próximo fotograma ya lo repinta (no pintar dos veces)

    def superponer(self, texto):
        """Texto grande en el centro. Cada texto nuevo entra con un "latido" (cuenta atrás)."""
        texto = texto or ""
        if texto and texto != self.texto_grande:
            animar_valor(self, 1.45, 1.0, "lenta", self._latido, "resorte", clave="latido")
        self.texto_grande = texto
        self.update()

    def _latido(self, valor):
        self.escala_texto = valor
        self.update()

    def empezar_carga(self):
        """La cámara se está encendiendo: estado de carga hasta que llegue la primera imagen."""
        if self.ultima_imagen is not None:
            return
        self.cargando = True
        self._fase_carga = 0.0
        if TEMA.animaciones:
            self._reloj_carga.start()
        self.update()

    def _terminar_carga(self):
        self.cargando = False
        self._reloj_carga.stop()

    def _avanzar_carga(self):
        self._fase_carga = (self._fase_carga + 0.022) % 1.0
        self.update()

    def apagar(self):
        self._terminar_carga()
        self.ultima_imagen = None
        self._escalada = None
        self.interpolador.vaciar()
        self._animacion.stop()
        self.rastro = {}
        self.gesto = None
        self.update()

    # ---------- Geometría ----------

    def _rect_imagen(self):
        """Dónde va la imagen entera: lo más grande posible sin recortarla (centrada, o arriba
        si el marco se ajusta a ella) o, al recortar, cubriendo todo el recuadro."""
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        proporcion = self.proporcion()
        if self.encuadre == "recortar":
            ancho = max(r.width(), r.height() * proporcion)
        else:
            ancho = min(r.width(), r.height() * proporcion)
        alto = ancho / proporcion
        arriba = r.top() if self.encuadre == "ajustar" else r.center().y() - alto / 2
        return QRectF(r.center().x() - ancho / 2, arriba, ancho, alto)

    def _rect_marco(self):
        """El recuadro redondeado que se ve: toda la vista o, al ajustarse, solo la imagen."""
        if self.encuadre == "ajustar":
            return self._rect_imagen()
        return QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

    def _rect_visible(self):
        """La parte de la imagen que se ve (al recortar, la imagen se sale del marco)."""
        return self._rect_imagen().intersected(self._rect_marco())

    def proporcion(self):
        """Ancho / alto de la imagen (la última que llegó; 16:9 si aún no ha llegado ninguna)."""
        return self._proporcion

    def alto_para(self, ancho):
        """Alto que ocupa la imagen entera a ese ancho (para ajustar el contenedor)."""
        return ancho / self.proporcion()

    def _fuente_capsula(self):
        """Fuente de la cápsula (creada una vez: crearla en cada fotograma es caro)."""
        if getattr(self, "_fuente", None) is None:
            self._fuente = QFont(self.font())
            self._fuente.setPointSizeF(tokens.TAMANO["subtitulo"])
            self._fuente.setWeight(QFont.DemiBold)
            self._medidas = QFontMetricsF(self._fuente)
            self._anchos = {}
        return self._fuente

    def _rect_capsula(self):
        marco = self._rect_visible()
        texto = self.gesto[0] if self.gesto else ""
        self._fuente_capsula()
        if texto not in self._anchos:
            self._anchos[texto] = self._medidas.horizontalAdvance(texto)
        ancho_texto = self._anchos[texto]
        # icono con anillo (el alto de la cápsula) + márgenes (22 + 24) alrededor del texto
        ancho = min(marco.width() - 32, max(200, ancho_texto + ALTO_CAPSULA + 46))
        return QRectF(marco.center().x() - ancho / 2, marco.bottom() - ALTO_CAPSULA - 18, ancho, ALTO_CAPSULA)

    # ---------- Pintar ----------

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        # El marco ocupa toda la vista; la imagen va dentro con su proporción (bandas del
        # color de la cámara si sobra sitio): sin huecos fuera del marco ni imagen deformada
        r = self._rect_marco()
        forma = QPainterPath()
        forma.addRoundedRect(r, self.radio, self.radio)
        if self.ultima_imagen is None or self.texto_grande:
            p.setClipPath(forma)
        elif self.encuadre == "recortar":
            p.setClipRect(r)   # el esqueleto no se sale del marco (un rectángulo recorta barato)
        if self.ultima_imagen is None and self.cargando:
            self._pintar_cargando(p, r)
        elif self.ultima_imagen is None:
            self._pintar_apagada(p, r)
            if self.con_capsula and self.gesto:   # imagen oculta en Apariencia: la cápsula sí
                self._pintar_capsula(p, None)
        else:
            destino = self._rect_imagen()
            self._pintar_imagen(p, r, destino)
            def a_pantalla(x, y):
                return QPointF(destino.left() + x * destino.width(), destino.top() + y * destino.height())
            for mano, rastro in self.rastro.items():
                if len(rastro) > 1:
                    pluma = QPen(QColor(color_mano(mano, len(self.rastro) > 1)), max(3.0, destino.width() / 160),
                                 Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                    p.setPen(pluma)
                    p.drawPolyline([a_pantalla(x, y) for x, y in rastro])
            pintar_esqueletos(p, self.interpolador.en(time.monotonic()), a_pantalla,
                              escala=min(1.3, destino.width() / 900))
            if self.con_capsula and self.gesto:
                self._pintar_capsula(p, destino)
        if self.texto_grande:
            self._pintar_texto_grande(p, r)
        p.setClipping(False)
        # Marco de cristal: borde fino de luz, más claro arriba
        borde = QLinearGradient(r.topLeft(), r.bottomLeft())
        borde.setColorAt(0, QColor(255, 255, 255, 150 if TEMA.claro else 70))
        borde.setColorAt(1, QColor(255, 255, 255, 40 if TEMA.claro else 18))
        p.setPen(QPen(borde, 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(forma)

    def _pintar_imagen(self, p, r, destino):
        """La imagen escalada a la vista, recortada con las esquinas redondas. Se escala una
        vez por fotograma (o al cambiar de tamaño); los repintados del esqueleto entre
        fotogramas reutilizan la imagen ya escalada. Al recortar, solo se escala la parte que
        se ve (no la imagen entera, más grande que la vista)."""
        dpr = self.devicePixelRatioF()
        visible = destino.intersected(r)
        tamano = QSize(round(visible.width() * dpr), round(visible.height() * dpr))
        if self._escalada is None or self._escalada.size() != tamano:
            imagen = self.ultima_imagen
            if visible != destino:
                sx, sy = imagen.width() / destino.width(), imagen.height() / destino.height()
                imagen = imagen.copy(QRectF((visible.left() - destino.left()) * sx, (visible.top() - destino.top()) * sy,
                                            visible.width() * sx, visible.height() * sy).toRect())
            escalada = imagen.scaled(tamano, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self._escalada = QPixmap.fromImage(escalada)
            self._escalada.setDevicePixelRatio(dpr)
        p.save()
        forma = QPainterPath()
        forma.addRoundedRect(r, self.radio, self.radio)
        p.setClipPath(forma)
        if visible.width() < r.width() - 1 or visible.height() < r.height() - 1:
            p.fillRect(r, QColor(TEMA.c["camara"]))
        p.drawPixmap(visible.topLeft(), self._escalada)
        p.restore()

    def _pintar_cargando(self, p, r):
        """Esqueleto de carga: el recuadro con un brillo suave que lo recorre y el texto."""
        base = QColor(TEMA.c["camara"])
        p.fillRect(r, base.lighter(125))
        if TEMA.animaciones:
            x = r.left() - r.width() * 0.5 + self._fase_carga * r.width() * 2.0
            brillo = QLinearGradient(QPointF(x - r.width() * 0.3, 0), QPointF(x + r.width() * 0.3, 0))
            brillo.setColorAt(0, QColor(255, 255, 255, 0))
            brillo.setColorAt(0.5, QColor(255, 255, 255, 38))
            brillo.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(r, brillo)
        icono = pixmap("camera", "#c2c2cc", 44, grosor=1.6)
        p.drawPixmap(QPointF(r.center().x() - 22, r.center().y() - 40), icono)
        p.setPen(QColor("#d0d0d8"))
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["medio"])
        p.setFont(fuente)
        p.drawText(QRectF(r.left(), r.center().y() + 14, r.width(), 30), Qt.AlignCenter, tr("Iniciando cámara…"))

    def _pintar_apagada(self, p, r):
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        base = QColor(TEMA.c["camara"])
        g.setColorAt(0, base.lighter(135))
        g.setColorAt(1, base)
        p.fillRect(r, g)
        icono = pixmap("camera-off", "#9a9aa4", 44, grosor=1.6)
        p.drawPixmap(QPointF(r.center().x() - 22, r.center().y() - 40), icono)
        p.setPen(QColor("#b9b9c2"))
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["medio"])
        p.setFont(fuente)
        p.drawText(QRectF(r.left(), r.center().y() + 14, r.width(), 30), Qt.AlignCenter, self.texto_apagada)

    def _pintar_capsula(self, p, destino):
        texto, icono, progreso = self.gesto
        c = self._rect_capsula()
        radio = c.height() / 2
        p.setPen(Qt.NoPen)
        # Cristal esmerilado: el trozo de imagen de debajo, muy reducido y ampliado de nuevo
        # (se pinta como pincel del rectángulo redondeado: sin recortes, que son caros)
        imagen = self.ultima_imagen
        origen = None
        if imagen is not None and destino is not None:
            sx = imagen.width() / destino.width()
            sy = imagen.height() / destino.height()
            origen = QRectF((c.left() - destino.left()) * sx, (c.top() - destino.top()) * sy,
                            c.width() * sx, c.height() * sy).toRect().intersected(imagen.rect())
        if origen is not None and not origen.isEmpty():
            # Una vez por fotograma: los repintados del esqueleto entre fotogramas lo reutilizan
            clave = (id(imagen), origen.getRect(), TEMA.efectos_avanzados)
            if getattr(self, "_trozo", (None, None))[0] != clave:
                if TEMA.efectos_avanzados:
                    trozo = refractar(imagen.copy(origen))   # lente: el borde dobla lo de debajo
                else:
                    trozo = imagen.copy(origen).scaled(max(1, origen.width() // 10), max(1, origen.height() // 10),
                                                       Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                self._trozo = (clave, trozo)
            trozo = self._trozo[1]
            pincel = QBrush(trozo)
            pincel.setTransform(QTransform.fromTranslate(c.left(), c.top()).scale(
                c.width() / trozo.width(), c.height() / trozo.height()))
            p.setBrush(pincel)
            p.drawRoundedRect(c, radio, radio)
        p.setBrush(QColor(18, 20, 28, 120))   # tinte oscuro: el texto blanco se lee siempre
        p.drawRoundedRect(c, radio, radio)
        brillo = QLinearGradient(c.topLeft(), c.bottomLeft())
        brillo.setColorAt(0, QColor(255, 255, 255, 60))
        brillo.setColorAt(0.5, QColor(255, 255, 255, 0))
        p.setBrush(brillo)
        p.setPen(QPen(QColor(255, 255, 255, 110), 1))
        p.drawRoundedRect(c, radio, radio)
        # Anillo de retención alrededor del icono: se llena mientras se mantiene la pose
        anillo = tokens.ANILLO_RETENCION
        hueco = (c.height() - anillo["lado"]) / 2
        aro = QRectF(c.left() + hueco, c.top() + hueco, anillo["lado"], anillo["lado"])
        pintar_anillo(p, aro, progreso, TEMA.acento, grosor=anillo["grosor"])
        lado = 20
        p.drawPixmap(QPointF(aro.center().x() - lado / 2, aro.center().y() - lado / 2), pixmap(icono, "#ffffff", lado))
        p.setFont(self._fuente_capsula())
        p.setPen(QColor("white"))
        caja = c.adjusted(hueco + aro.width() + 14, 0, -20, 0)
        p.drawText(caja, Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(texto, Qt.ElideRight, int(caja.width())))

    def _pintar_texto_grande(self, p, r):
        p.save()
        p.translate(r.center())
        p.scale(self.escala_texto, self.escala_texto)
        p.translate(-r.center())
        p.setOpacity(max(0.0, min(1.0, 1.0 - (self.escala_texto - 1.0) * 1.6)))
        self._texto_grande(p, r)
        p.restore()

    def _texto_grande(self, p, r):
        fuente = QFont(tokens.FUENTE_TITULOS)
        fuente.setPointSizeF(64 if len(self.texto_grande) <= 2 else 34)
        fuente.setWeight(QFont.Bold)
        p.setFont(fuente)
        ancho = max(150, p.fontMetrics().horizontalAdvance(self.texto_grande) + 70)
        alto = 150 if len(self.texto_grande) <= 2 else 100
        caja = QRectF(r.center().x() - ancho / 2, r.center().y() - alto / 2, ancho, alto)
        p.setPen(QPen(QColor(255, 255, 255, 140), 1.2))
        p.setBrush(QColor(10, 12, 18, 120))
        p.drawRoundedRect(caja, alto / 2, alto / 2)
        p.setPen(QColor("white"))
        p.drawText(caja, Qt.AlignCenter, self.texto_grande)
