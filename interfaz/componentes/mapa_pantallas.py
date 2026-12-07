"""Piezas de la página Modo pantalla para varios monitores y la cámara.

- MapaPantallas: tus monitores dibujados con su posición y proporción reales, la zona que
  cubre la cámara y un punto con tu mano en directo (con su tamaño a escala).
- EditorZona: la imagen de la cámara con el rectángulo de la zona activa; se ajusta
  arrastrando las esquinas o los bordes.
- MedidorDistancia: demasiado lejos / bien / demasiado cerca, con el rango recomendado.
"""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.idioma import tr
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from motor.escritorio import Lienzo


class MapaPantallas(QWidget):
    """Mapa de los monitores. Los apagados se ven tenues; el elegido (modos «una» y «seguir»)
    lleva el borde del color principal. Pulsar un monitor lo elige."""
    elegido = Signal(str)

    def __init__(self, padre=None):
        super().__init__(padre)
        self.setCursor(Qt.PointingHandCursor)   # cada monitor se elige pulsándolo
        self.monitores = []
        self.opciones = {}
        self.mano = None          # (u, v) de la mano en la zona activa (0-1), o None
        self.actual = None        # monitor actual en el modo «seguir»
        self.setFixedHeight(200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Mapa de las pantallas"))
        self.setMouseTracking(True)
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(420, 200)

    def poner(self, monitores, opciones, actual=None):
        self.monitores, self.opciones, self.actual = monitores, opciones, actual
        self.update()

    def poner_mano(self, uv):
        self.mano = uv
        self.update()

    def _transformacion(self):
        """(escala, desplazamiento x, desplazamiento y) para que quepan todos los monitores."""
        xs = [m["x"] for m in self.monitores] + [m["x"] + m["ancho"] for m in self.monitores]
        ys = [m["y"] for m in self.monitores] + [m["y"] + m["alto"] for m in self.monitores]
        ancho, alto = max(xs) - min(xs), max(ys) - min(ys)
        margen = 12
        escala = min((self.width() - 2 * margen) / max(1, ancho), (self.height() - 2 * margen) / max(1, alto))
        dx = (self.width() - ancho * escala) / 2 - min(xs) * escala
        dy = (self.height() - alto * escala) / 2 - min(ys) * escala
        return escala, dx, dy

    def _rect(self, m, t):
        escala, dx, dy = t
        return QRectF(m["x"] * escala + dx, m["y"] * escala + dy, m["ancho"] * escala, m["alto"] * escala)

    def _activos(self):
        apagados = set(self.opciones.get("monitores_apagados", []))
        return [m for m in self.monitores if m["nombre"] not in apagados] or self.monitores

    def _destino(self):
        """Los monitores a los que llega la mano según el modo."""
        modo = self.opciones.get("mapeo", "escritorio")
        activos = self._activos()
        if modo == "escritorio":
            return activos
        nombre = (self.actual or {}).get("nombre") if modo == "seguir" and self.actual else self.opciones.get("monitor", "")
        elegido = next((m for m in activos if m["nombre"] == nombre), None) or \
            next((m for m in activos if m.get("principal")), activos[0])
        return [elegido]

    def paintEvent(self, _evento):
        if not self.monitores:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._transformacion()
        activos = {m["nombre"] for m in self._activos()}
        destino = self._destino()
        nombres_destino = {m["nombre"] for m in destino}
        acento = QColor(TEMA.acento)
        texto = QColor(TEMA.c["texto"])
        secundario = QColor(TEMA.c["secundario"])
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        p.setFont(fuente)
        for i, m in enumerate(self.monitores):
            r = self._rect(m, t).adjusted(2, 2, -2, -2)
            activo = m["nombre"] in activos
            relleno = QColor(acento)
            relleno.setAlphaF(0.16 if m["nombre"] in nombres_destino else 0.05)
            if not activo:
                relleno = QColor(TEMA.c["solido2"])
            p.setBrush(relleno)
            borde = acento if m["nombre"] in nombres_destino else QColor(TEMA.c["borde_solido"])
            p.setPen(QPen(borde, 2 if m["nombre"] in nombres_destino else 1))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(texto if activo else secundario)
            etiqueta = f"{i + 1}" + (" · " + tr("principal") if m.get("principal") else "")
            p.drawText(r.adjusted(8, 6, -8, -6), Qt.AlignLeft | Qt.AlignTop, etiqueta)
            p.setPen(secundario)
            p.drawText(r.adjusted(8, 6, -8, -6), Qt.AlignLeft | Qt.AlignBottom,
                       f"{m['ancho']}×{m['alto']}" + ("" if activo else "  " + tr("(apagado)")))
        # La mano en directo, con su tamaño a escala (alto del monitor x tamaño)
        if self.mano is not None and destino:
            lienzo = Lienzo(destino)
            x, y, monitor = lienzo.a_real(*self.mano)
            escala, dx, dy = t
            centro = QPointF(x * escala + dx, y * escala + dy)
            largo = max(6.0, self.opciones.get("tamano_mano", 0.09) * monitor["alto"] * escala)
            mano = QColor(acento)
            mano.setAlphaF(0.35)
            p.setPen(Qt.NoPen)
            p.setBrush(mano)
            p.drawRoundedRect(QRectF(centro.x() - largo * 0.32, centro.y() - largo * 0.7, largo * 0.64, largo),
                              largo * 0.25, largo * 0.25)
            p.setBrush(acento)
            p.drawEllipse(centro, 3.5, 3.5)
        p.end()

    def mousePressEvent(self, evento):
        t = self._transformacion()
        for m in self.monitores:
            if self._rect(m, t).contains(evento.position()):
                self.elegido.emit(m["nombre"])
                return


class EditorZona(QWidget):
    """Imagen de la cámara con el rectángulo de la zona activa. Las esquinas y los bordes se
    arrastran; doble clic vuelve a la zona automática."""
    zona_cambiada = Signal(object)   # [x0, y0, x1, y1] o None
    TIRADOR = 10                      # píxeles alrededor de un borde para agarrarlo

    def __init__(self, padre=None):
        super().__init__(padre)
        self.imagen = None
        self.zona = (0.18, 0.11, 0.82, 0.69)
        self.mano = None   # (x, y) del nudillo en la imagen (0-1)
        self._arrastre = None
        # Alto fijo y cómodo: la imagen se encaja dentro sin deformarse (no crece sin límite)
        self.setMinimumWidth(280)
        self.setFixedHeight(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self.setAccessibleName(tr("Zona activa de la cámara"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(420, 240)

    def poner_zona(self, zona):
        self.zona = tuple(zona)
        self.update()

    def poner_imagen(self, imagen):
        self.imagen = imagen
        self.update()

    def poner_mano(self, punto):
        self.mano = punto
        self.update()

    def _marco(self):
        """Dónde va la imagen (sin deformarla) dentro del widget."""
        aspecto = (self.imagen.width() / max(1, self.imagen.height())) if self.imagen is not None else 16 / 9
        ancho = min(self.width(), self.height() * aspecto)
        alto = ancho / aspecto
        return QRectF((self.width() - ancho) / 2, (self.height() - alto) / 2, ancho, alto)

    def _rect_zona(self):
        m = self._marco()
        x0, y0, x1, y1 = self.zona
        return QRectF(m.left() + x0 * m.width(), m.top() + y0 * m.height(),
                      (x1 - x0) * m.width(), (y1 - y0) * m.height())

    def paintEvent(self, _evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        marco = self._marco()
        forma = QPainterPath()
        forma.addRoundedRect(marco, 10, 10)
        p.setClipPath(forma)
        if self.imagen is not None:
            p.drawImage(marco, self.imagen)
        else:
            p.fillRect(marco, QColor(TEMA.c["camara"]))
            p.setPen(QColor("#b9b9c2"))
            p.drawText(marco, Qt.AlignCenter, tr("Activa el reconocimiento para ver la cámara"))
        # Fuera de la zona, más oscuro
        zona = self._rect_zona()
        fuera = QPainterPath()
        fuera.addRect(marco)
        dentro = QPainterPath()
        dentro.addRect(zona)
        p.fillPath(fuera.subtracted(dentro), QColor(0, 0, 0, 110))
        p.setClipping(False)
        acento = QColor(TEMA.acento)
        p.setPen(QPen(acento, 2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(zona)
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(acento, 2))
        for esquina in (zona.topLeft(), zona.topRight(), zona.bottomLeft(), zona.bottomRight()):
            p.drawEllipse(esquina, 5, 5)
        if self.mano is not None:
            punto = QPointF(marco.left() + self.mano[0] * marco.width(), marco.top() + self.mano[1] * marco.height())
            p.setBrush(acento)
            p.setPen(QPen(QColor("#ffffff"), 2))
            p.drawEllipse(punto, 6, 6)
        p.end()

    # Arrastrar las esquinas o los bordes
    def _que_agarra(self, pos):
        z = self._rect_zona()
        t = self.TIRADOR
        izq, der = abs(pos.x() - z.left()) < t, abs(pos.x() - z.right()) < t
        arr, aba = abs(pos.y() - z.top()) < t, abs(pos.y() - z.bottom()) < t
        dentro_x = z.left() - t < pos.x() < z.right() + t
        dentro_y = z.top() - t < pos.y() < z.bottom() + t
        bordes = set()
        if izq and dentro_y:
            bordes.add("x0")
        if der and dentro_y:
            bordes.add("x1")
        if arr and dentro_x:
            bordes.add("y0")
        if aba and dentro_x:
            bordes.add("y1")
        if not bordes and z.contains(pos):
            bordes = {"mover"}
        return bordes

    def mousePressEvent(self, evento):
        bordes = self._que_agarra(evento.position())
        if bordes:
            self._arrastre = (bordes, evento.position(), self.zona)

    def mouseMoveEvent(self, evento):
        if self._arrastre is None:
            bordes = self._que_agarra(evento.position())
            cursores = {frozenset({"x0"}): Qt.SizeHorCursor, frozenset({"x1"}): Qt.SizeHorCursor,
                        frozenset({"y0"}): Qt.SizeVerCursor, frozenset({"y1"}): Qt.SizeVerCursor,
                        frozenset({"x0", "y0"}): Qt.SizeFDiagCursor, frozenset({"x1", "y1"}): Qt.SizeFDiagCursor,
                        frozenset({"x1", "y0"}): Qt.SizeBDiagCursor, frozenset({"x0", "y1"}): Qt.SizeBDiagCursor,
                        frozenset({"mover"}): Qt.SizeAllCursor}
            self.setCursor(cursores.get(frozenset(bordes), Qt.ArrowCursor))
            return
        bordes, inicio, (x0, y0, x1, y1) = self._arrastre
        marco = self._marco()
        dx = (evento.position().x() - inicio.x()) / marco.width()
        dy = (evento.position().y() - inicio.y()) / marco.height()
        minimo = 0.15
        if "mover" in bordes:
            dx = max(-x0, min(1 - x1, dx))
            dy = max(-y0, min(1 - y1, dy))
            x0, x1, y0, y1 = x0 + dx, x1 + dx, y0 + dy, y1 + dy
        if "x0" in bordes:
            x0 = max(0.0, min(x1 - minimo, x0 + dx))
        if "x1" in bordes:
            x1 = min(1.0, max(x0 + minimo, x1 + dx))
        if "y0" in bordes:
            y0 = max(0.0, min(y1 - minimo, y0 + dy))
        if "y1" in bordes:
            y1 = min(1.0, max(y0 + minimo, y1 + dy))
        self.zona = (x0, y0, x1, y1)
        self.update()

    def mouseReleaseEvent(self, _evento):
        if self._arrastre is not None:
            self._arrastre = None
            self.zona_cambiada.emit([round(v, 4) for v in self.zona])

    def mouseDoubleClickEvent(self, _evento):
        self.zona_cambiada.emit(None)


class MedidorDistancia(QWidget):
    """Barra «lejos · bien · cerca» con una marca en la distancia de ahora."""

    def __init__(self, padre=None):
        super().__init__(padre)
        self.valor = None   # tamaño de la palma en altos de imagen, o None sin mano
        self.setMinimumHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Distancia de la mano a la cámara"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(320, 40)

    def poner(self, valor):
        self.valor = valor
        estado = tr("Sin mano") if valor is None else self.estado()
        self.setAccessibleDescription(estado)
        self.update()

    def estado(self):
        from motor.calidad_mano import MUY_CERCA, MUY_LEJOS
        if self.valor is None:
            return ""
        return tr("Demasiado lejos") if self.valor < MUY_LEJOS else tr("Demasiado cerca") \
            if self.valor > MUY_CERCA else tr("Bien")

    def paintEvent(self, _evento):
        from motor.calidad_mano import MUY_CERCA, MUY_LEJOS
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        maximo = MUY_CERCA * 1.35
        barra = QRectF(0, 6, self.width(), 8)

        def x_de(valor):
            return barra.left() + min(1.0, max(0.0, valor / maximo)) * barra.width()
        aviso = QColor("#ff9f0a")
        bien = QColor(TEMA.c["exito"])
        for a, b, color in ((0, MUY_LEJOS, aviso), (MUY_LEJOS, MUY_CERCA, bien), (MUY_CERCA, maximo, aviso)):
            c = QColor(color)
            c.setAlphaF(0.35)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x_de(a), barra.top(), x_de(b) - x_de(a), barra.height()), 4, 4)
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        p.setFont(fuente)
        p.setPen(QColor(TEMA.c["secundario"]))
        p.drawText(QRectF(0, 18, self.width() / 3, 20), Qt.AlignLeft, tr("Lejos"))
        p.drawText(QRectF(self.width() / 3, 18, self.width() / 3, 20), Qt.AlignHCenter, tr("Bien"))
        p.drawText(QRectF(2 * self.width() / 3, 18, self.width() / 3, 20), Qt.AlignRight, tr("Cerca"))
        if self.valor is not None:
            x = x_de(self.valor)
            p.setBrush(QColor(TEMA.c["texto"]))
            p.setPen(QPen(QColor(TEMA.c["opaco_panel"]), 2))
            p.drawEllipse(QPointF(x, barra.center().y()), 7, 7)
        p.end()
