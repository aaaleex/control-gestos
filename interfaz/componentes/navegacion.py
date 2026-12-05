"""Barra lateral de navegación: un panel de cristal flotante con las secciones.

La sección activa se marca con una cápsula de cristal que se desliza hasta la nueva al
cambiar, estirándose a medio camino (como una gota) y asentándose con un pequeño rebote.
Se pinta todo en un solo widget: es mucho más barato que un botón por entrada.
Teclado: flechas arriba/abajo para moverse, Intro o Espacio para entrar.
"""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.controles import _ConFocoDeTeclado, pintar_foco
from interfaz.componentes.panel import Panel, pintar_cristal
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.idioma import tr


def _qcolor(texto):
    """QColor de un color de los tokens, también los "rgba(r, g, b, a)" de la hoja de estilos."""
    if texto.startswith("rgba("):
        r, g, b, a = (float(v) for v in texto[5:-1].split(","))
        return QColor(int(r), int(g), int(b), int(a * 255))
    return QColor(texto)


class MenuNavegacion(_ConFocoDeTeclado, QWidget):
    """Lista de secciones pintada a mano. `entradas`: [(clave, icono, texto, abajo), ...]
    (abajo=True la coloca al pie de la barra, p. ej. "Acerca de" o "Salir")."""
    elegido = Signal(str)        # clave de la sección elegida
    accion = Signal(str)         # entradas que no son secciones (p. ej. "salir")

    def __init__(self, entradas, acciones=(), padre=None):
        super().__init__(padre)
        self.entradas = [dict(clave=c, icono=i, texto=t, abajo=a) for c, i, t, a in entradas]
        self.atajos = {}   # clave -> "Ctrl+2" (lo pone la ventana)
        self.acciones = set(acciones)  # claves que emiten `accion` en lugar de cambiar de sección
        self.activa = 0
        self.foco = 0            # entrada con el foco del teclado
        self.encima = -1         # entrada bajo el ratón
        self.pos = 0.0           # posición animada (índice) de la cápsula
        self.estirar = 0.0
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.setAccessibleName(tr("Secciones"))
        TEMA.registrar(self)

    # ---------- Geometría ----------

    def sizeHint(self):
        return QSize(tokens.ANCHO_LATERAL - 24, len(self.entradas) * tokens.ALTO_ENTRADA_MENU + 30)

    def minimumSizeHint(self):
        return self.sizeHint()

    def _rect(self, i):
        """Rectángulo de la entrada i (las de "abajo" se cuentan desde el pie)."""
        alto = tokens.ALTO_ENTRADA_MENU
        if not self.entradas[i]["abajo"]:
            fila = sum(1 for e in self.entradas[:i] if not e["abajo"])
            y = fila * alto
        else:
            abajo = [j for j, e in enumerate(self.entradas) if e["abajo"]]
            y = self.height() - (len(abajo) - abajo.index(i)) * alto
        return QRectF(0, y, self.width(), alto)

    def _rect_capsula(self, posicion):
        """Rectángulo de la cápsula en una posición intermedia entre dos entradas."""
        abajo = int(posicion)
        arriba = min(abajo + 1, len(self.entradas) - 1)
        t = posicion - abajo
        r1, r2 = self._rect(abajo), self._rect(arriba)
        y = r1.top() + (r2.top() - r1.top()) * t
        r = QRectF(r1.left(), y, r1.width(), r1.height()).adjusted(2, 2, -2, -2)
        # Morfología: a medio camino se alarga y estrecha un poco
        return r.adjusted(self.estirar * 5, -self.estirar * 7, -self.estirar * 5, self.estirar * 7)

    def _indice_en(self, punto):
        for i in range(len(self.entradas)):
            if self._rect(i).contains(punto):
                return i
        return -1

    # ---------- Cambiar de sección ----------

    def indice_de(self, clave):
        return next((i for i, e in enumerate(self.entradas) if e["clave"] == clave), -1)

    def poner(self, clave, animar=True):
        """Marca una sección como activa (sin emitir `elegido`)."""
        i = self.indice_de(clave)
        if i < 0 or i == self.activa:
            return
        desde = self.pos
        self.activa = self.foco = i
        if animar and TEMA.animaciones:
            animar_valor(self, desde, i, "capsula", self._mover, "capsula", clave="capsula")
            animar_valor(self, 0, 1, "capsula", lambda v: self._estirar(4 * v * (1 - v)), "suave",
                         clave="estirar")
        else:
            self._mover(i)

    def _mover(self, valor):
        self.pos = max(0.0, min(valor, len(self.entradas) - 1))
        self.update()

    def _estirar(self, valor):
        self.estirar = valor
        self.update()

    def _pulsar(self, i):
        if i < 0:
            return
        clave = self.entradas[i]["clave"]
        if clave in self.acciones:
            self.accion.emit(clave)
            return
        self.poner(clave)
        self.elegido.emit(clave)

    # ---------- Eventos ----------

    def mouseMoveEvent(self, e):
        i = self._indice_en(e.position())
        if i != self.encima:
            self.encima = i
            self.setToolTip(self._ayuda(i) if i >= 0 else "")
            self.update()

    def _ayuda(self, i):
        """Tooltip de una entrada: su nombre y, si tiene, su atajo (Ctrl+1…9)."""
        texto = tr(self.entradas[i]["texto"])
        atajo = self.atajos.get(self.entradas[i]["clave"])
        return f"{texto}  ·  {atajo}" if atajo else texto

    def leaveEvent(self, e):
        self.encima = -1
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._pulsar(self._indice_en(e.position()))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Down, Qt.Key_Up):
            paso = 1 if e.key() == Qt.Key_Down else -1
            self.foco = (self.foco + paso) % len(self.entradas)
            self.update()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._pulsar(self.foco)
        else:
            super().keyPressEvent(e)

    def resizeEvent(self, e):
        self._mover(self.activa)  # las entradas de abajo cambian de sitio
        super().resizeEvent(e)

    # ---------- Pintar ----------

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = TEMA.c
        sobria = TEMA.solida
        radio = tokens.RADIO["control"] if sobria else tokens.RADIO["panel"] - tokens.MARGEN_PANEL
        # Resalte al pasar el ratón
        if 0 <= self.encima != self.activa:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 12) if TEMA.claro else QColor(255, 255, 255, 14))
            p.drawRoundedRect(self._rect(self.encima).adjusted(2, 2, -2, -2), radio, radio)
        capsula = self._rect_capsula(self.pos)
        if sobria:
            # Sobria: fondo gris muy suave y una barrita del color principal a la izquierda
            p.setPen(Qt.NoPen)
            p.setBrush(_qcolor(c["seleccion"]) if "seleccion" in c else QColor(128, 128, 128, 30))
            p.drawRoundedRect(capsula, radio, radio)
            p.setBrush(QColor(TEMA.acento))
            barra = QRectF(capsula.left() + 1, capsula.center().y() - 8, 3, 16)
            p.drawRoundedRect(barra, 1.5, 1.5)
        else:
            # Cápsula activa: cristal con un toque del color principal
            pintar_cristal(p, capsula, min(radio, capsula.height() / 2), sombra=False, intensidad=1.6)
            tinte = QColor(TEMA.acento)
            tinte.setAlpha(26 if TEMA.claro else 46)
            p.setPen(Qt.NoPen)
            p.setBrush(tinte)
            p.drawRoundedRect(capsula, min(radio, capsula.height() / 2), min(radio, capsula.height() / 2))

        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO["medio"] - 0.5)
        for i, entrada in enumerate(self.entradas):
            r = self._rect(i)
            activa = i == self.activa
            normal = c["secundario"] if sobria else c["texto"]
            color = TEMA.acento_texto if activa else (c["error"] if entrada["clave"] == "salir" else normal)
            imagen = pixmap(entrada["icono"], color, 19, grosor=2.2 if activa else None)
            p.drawPixmap(QPointF(r.left() + 16, r.center().y() - 9.5), imagen)
            fuente.setWeight(QFont.DemiBold if activa else QFont.Normal)
            p.setFont(fuente)
            texto = c["texto"] if (activa or not sobria) else c["secundario"]
            p.setPen(QColor(texto if entrada["clave"] != "salir" else c["error"]))
            p.drawText(r.adjusted(48, 0, -8, 0), Qt.AlignVCenter | Qt.AlignLeft, tr(entrada["texto"]))
        if self.hasFocus() and getattr(self, "_foco_teclado", False):
            pintar_foco(p, self._rect(self.foco).adjusted(1, 1, -1, -1), radio)


class BarraLateral(Panel):
    """Menú con un pie (versión). En Cristal es un panel flotante; en las direcciones sobrias
    (Grafito, Claro editorial) es una columna pegada al borde, que pinta el fondo de la
    ventana (tema/fondo.py): aquí no se pinta nada."""

    def __init__(self, entradas, acciones=(), pie=""):
        super().__init__()
        self.setFixedWidth(tokens.ANCHO_LATERAL)
        capa = QVBoxLayout(self)
        self.capa = capa
        self._margenes_menu()
        capa.setSpacing(6)
        self.menu = MenuNavegacion(entradas, acciones)
        capa.addWidget(self.menu, stretch=1)
        if pie:
            etiqueta = QLabel(pie, objectName="tenue")
            etiqueta.setContentsMargins(16, 4, 0, 0)
            capa.addWidget(etiqueta)

    def _margenes_menu(self):
        if TEMA.solida and TEMA.columna:
            self.capa.setContentsMargins(12, 14, 12, 12)
        else:
            m = self.margen
            self.capa.setContentsMargins(m + 6, m + 8, m + 6, m)

    def aplicar_tema(self):
        super().aplicar_tema()
        self._margenes_menu()

    def paintEvent(self, evento):
        if TEMA.solida and TEMA.columna:
            return   # la columna la pinta el fondo de la ventana
        super().paintEvent(evento)
