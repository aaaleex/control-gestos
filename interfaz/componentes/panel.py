"""Panel de cristal pintado a mano (Liquid Glass).

Capas: sombra suave (fuera del cristal) · relleno esmerilado · reflejo especular arriba ·
borde de luz que brilla en dos esquinas opuestas · línea interior (grosor del cristal).
Con "Transparencia reducida" se pinta como una superficie opaca normal.

Radios concéntricos: `radio_interior()` da el radio que deben usar los elementos de dentro
para seguir la curva del panel (radio del panel - margen).
"""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA


def _color(tupla, factor=1.0):
    r, g, b, a = tupla
    return QColor(r, g, b, max(0, min(255, int(a * factor))))


def sombra_solida():
    """Color de la sombra sutil de las tarjetas sólidas, o None si el modo no la lleva."""
    color = TEMA.c.get("sombra_solida")
    return _color(color) if color and TEMA.solida else None


def _pintar_sombra_sutil(p, rect, radio, forma, color, widget_rect=None):
    """Sombra muy suave bajo una tarjeta sólida: capas concéntricas (sin efectos de Qt)."""
    datos = tokens.SOMBRA_SUTIL
    fuera = QPainterPath()
    fuera.addRect(widget_rect or rect.adjusted(-20, -20, 20, 20))
    p.save()
    p.setClipPath(fuera.subtracted(forma))
    p.setPen(Qt.NoPen)
    capas = datos["capas"]
    for i in range(capas, 0, -1):
        crece = i * datos["crece"]
        alfa = color.alpha() * 2 / capas * (1 - i / (capas + 1))
        p.setBrush(QColor(color.red(), color.green(), color.blue(), int(alfa)))
        p.drawRoundedRect(rect.adjusted(-crece, -crece * 0.5, crece, crece).translated(0, datos["bajada"]),
                          radio + crece, radio + crece)
    p.restore()


def pintar_cristal(p, rect, radio, sombra=True, intensidad=1.0, widget_rect=None):
    """Pinta una superficie de cristal en `rect` (lo usan el panel y otros componentes)."""
    c = TEMA.c
    forma = QPainterPath()
    forma.addRoundedRect(rect, radio, radio)

    if TEMA.solida:
        # Superficie sólida (Grafito, Claro editorial o transparencia reducida): relleno
        # liso y un borde fino de 1 px, sin reflejos (y, si el modo la pide, sombra sutil)
        color_sombra = sombra_solida()
        if sombra and color_sombra is not None:
            _pintar_sombra_sutil(p, rect, radio, forma, color_sombra, widget_rect)
        p.fillPath(forma, QColor(c["opaco_panel"]))
        borde = QPainterPath()
        borde.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), max(0.0, radio - 0.5), max(0.0, radio - 0.5))
        p.setPen(QPen(QColor(c["opaco_borde"]), 1))
        p.drawPath(borde)
        return forma

    if sombra:
        fuera = QPainterPath()
        fuera.addRect(widget_rect or rect.adjusted(-30, -30, 30, 30))
        p.save()
        p.setClipPath(fuera.subtracted(forma))
        p.setPen(Qt.NoPen)
        capas, crece_paso = tokens.SOMBRA["capas"], tokens.SOMBRA["crece"]
        base = _color(c["sombra"])
        for i in range(capas, 0, -1):
            crece = i * crece_paso
            alfa = base.alpha() / capas * (1 - i / (capas + 1))
            p.setBrush(QColor(base.red(), base.green(), base.blue(), int(alfa)))
            p.drawRoundedRect(rect.adjusted(-crece, -crece * 0.4, crece, crece * 1.3).translated(0, 2),
                              radio + crece, radio + crece)
        p.restore()

    # Relleno esmerilado
    relleno = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    relleno.setColorAt(0, _color(c["panel_arriba"], intensidad))
    relleno.setColorAt(1, _color(c["panel_abajo"], intensidad))
    p.fillPath(forma, relleno)

    # Reflejo especular en la parte de arriba
    p.save()
    p.setClipPath(forma)
    alto = min(rect.height() * tokens.BRILLO_ARRIBA, 150)
    reflejo = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.top() + alto)
    fuerza = c["reflejo"]
    reflejo.setColorAt(0, QColor(255, 255, 255, fuerza))
    reflejo.setColorAt(0.35, QColor(255, 255, 255, fuerza // 3))
    reflejo.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(QRectF(rect.left(), rect.top(), rect.width(), alto), reflejo)
    p.restore()

    # Borde de luz: intenso en las esquinas superior izquierda e inferior derecha
    borde = QLinearGradient(rect.topLeft(), rect.bottomRight())
    borde.setColorAt(0.0, _color(c["borde_luz"]))
    borde.setColorAt(0.28, _color(c["borde_tenue"]))
    borde.setColorAt(0.72, _color(c["borde_tenue"]))
    borde.setColorAt(1.0, _color(c["borde_calido"]))
    p.setPen(QPen(borde, 1.3))
    p.setBrush(Qt.NoBrush)
    p.drawPath(forma)

    # Línea interior: grosor del cristal
    interior = QPainterPath()
    interior.addRoundedRect(rect.adjusted(1.6, 1.6, -1.6, -1.6), max(1, radio - 1.6), max(1, radio - 1.6))
    p.setPen(QPen(_color(c["linea_interior"]), 1))
    p.drawPath(interior)
    return forma


class Panel(QFrame):
    """Panel de cristal. Su "cristal" se pinta una vez en una imagen y se reutiliza: solo se
    vuelve a pintar si cambia el tamaño o el tema. Así, cuando el fondo animado repinta la
    ventana, cada panel cuesta casi nada (pasar de ~13 ms a <1 ms por panel)."""

    def __init__(self, padre=None, radio=None, sombra=True, margen=None, clase_radio="panel"):
        super().__init__(padre)
        self._radio_fijo = radio
        self._clase_radio = clase_radio
        self.sombra_pedida = sombra
        self.margen = tokens.MARGEN_PANEL if margen is None else margen
        self._poner_margenes()
        self._cache = None
        self._clave_cache = None
        self.resaltado = False
        TEMA.registrar(self)

    @property
    def radio(self):
        """El radio pedido o, si no, el de la dirección visual en uso (tokens.RADIO)."""
        return tokens.RADIO[self._clase_radio] if self._radio_fijo is None else self._radio_fijo

    @property
    def con_sombra(self):
        """El cristal lleva sombra; las superficies sólidas, solo si el modo pide la sutil."""
        return self.sombra_pedida and (not TEMA.solida or sombra_solida() is not None)

    def _margen_sombra(self):
        if not self.con_sombra:
            return (0, 0, 0, 0)
        return tokens.SOMBRA_SUTIL["margen"] if TEMA.solida else tokens.SOMBRA["margen"]

    def _poner_margenes(self):
        # Sin sombra no hace falta dejarle sitio (así todo queda alineado al mismo borde)
        self.setContentsMargins(*self._margen_sombra())

    def poner_resaltado(self, si):
        """Tarjeta protagonista (p. ej. el reconocimiento activo): tinte y borde del acento."""
        if si != self.resaltado:
            self.resaltado = si
            self.update()

    def aplicar_tema(self):
        self._cache = None
        self._poner_margenes()

    def radio_interior(self):
        """Radio para lo que va dentro (curva concéntrica con la del panel)."""
        return max(6, self.radio - self.margen)

    def rect_cristal(self):
        izq, arr, der, aba = self._margen_sombra()
        return QRectF(self.rect()).adjusted(izq, arr, -der, -aba)

    def _imagen(self):
        escala = self.devicePixelRatioF()
        clave = (self.width(), self.height(), escala, TEMA.modo, TEMA.solida, TEMA.direccion, self.radio,
                 self.con_sombra)
        if self._cache is None or clave != self._clave_cache:
            imagen = QPixmap(round(self.width() * escala), round(self.height() * escala))
            imagen.setDevicePixelRatio(escala)
            imagen.fill(Qt.transparent)
            p = QPainter(imagen)
            p.setRenderHint(QPainter.Antialiasing)
            pintar_cristal(p, self.rect_cristal(), self.radio, self.con_sombra, widget_rect=QRectF(self.rect()))
            p.end()
            self._cache, self._clave_cache = imagen, clave
        return self._cache

    def paintEvent(self, evento):
        if self.width() <= 0 or self.height() <= 0:
            return
        p = QPainter(self)
        p.drawPixmap(0, 0, self._imagen())
        if self.resaltado:
            self._pintar_resalte(p)
        p.end()

    def _pintar_resalte(self, p):
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect_cristal().adjusted(0.5, 0.5, -0.5, -0.5)
        fondo = QColor(TEMA.acento)
        fondo.setAlphaF(tokens.TINTE_ACTIVO["fondo"])
        borde = QColor(TEMA.acento)
        borde.setAlphaF(tokens.TINTE_ACTIVO["borde"])
        p.setPen(QPen(borde, 1))
        p.setBrush(fondo)
        p.drawRoundedRect(r, self.radio, self.radio)


class TituloTarjeta(QLabel):
    """Título pequeño de un panel. En Cristal va en versalitas («CÓMO SE USA»); en las
    direcciones sobrias, en tipo de frase («Cómo se usa»). Cambia al momento con el tema."""

    def __init__(self, texto, padre=None):
        super().__init__(padre)
        self.setObjectName("titulo_tarjeta")
        self.original = texto
        TEMA.registrar(self)
        self.aplicar_tema()

    def setText(self, texto):
        self.original = texto
        self.aplicar_tema()

    def aplicar_tema(self):
        t = self.original
        if TEMA.datos_direccion["mayusculas"]:
            t = t.upper()
        elif t.isupper():   # escrito en mayúsculas: a tipo de frase
            t = t[:1] + t[1:].lower()
        QLabel.setText(self, t)


def panel_con_capa(padre=None, titulo=None, radio=None, sombra=True, espacio=10):
    """Panel con una QVBoxLayout ya puesta (y un título pequeño opcional, en mayúsculas)."""
    panel = Panel(padre, radio, sombra)
    capa = QVBoxLayout(panel)
    m = panel.margen + 4
    capa.setContentsMargins(m + 2, m, m + 2, m)
    capa.setSpacing(espacio)
    if titulo:
        capa.addWidget(TituloTarjeta(titulo))
    return panel, capa
