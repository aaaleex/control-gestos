"""Tarjeta de un gesto (pantalla Gestos): icono, nombre, acción, interruptor y sensibilidad.

- Clic en la tarjeta: se elige (se ve con un borde del color principal) y se abre su detalle.
- Asa ⠿ a la izquierda: arrastrar para cambiar el orden (se suelta encima de otra tarjeta y
  se coloca delante de ella).
"""
from PySide6.QtCore import QMimeData, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from nucleo import acciones
from interfaz.componentes.controles import Deslizador, Interruptor, TextoRecortado
from interfaz.componentes.panel import Panel
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono_de_gesto, pixmap
from servicios.lista_gestos import TIPOS
from interfaz.idioma import nombre_accion, nombre_gesto, tr

TIPO_ARRASTRE = "application/x-control-gestos-gesto"


class Asa(QLabel):
    """Asa para arrastrar la tarjeta."""

    def __init__(self, tarjeta):
        super().__init__()
        self.tarjeta = tarjeta
        self.setFixedSize(18, 36)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip(tr("Arrastra para cambiar el orden"))
        self.setAccessibleName(tr("Arrastrar para cambiar el orden"))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        datos = QMimeData()
        datos.setData(TIPO_ARRASTRE, self.tarjeta.gesto["id"].encode())
        arrastre = QDrag(self)
        arrastre.setMimeData(datos)
        imagen = self.tarjeta.grab()
        arrastre.setPixmap(imagen.scaledToWidth(int(imagen.width() * 0.9 / imagen.devicePixelRatio()),
                                                Qt.SmoothTransformation))
        arrastre.setHotSpot(e.position().toPoint())
        self.tarjeta.arrastrando = True
        self.tarjeta.update()
        arrastre.exec(Qt.MoveAction)
        self.tarjeta.arrastrando = False
        self.tarjeta.update()


class TarjetaGesto(Panel):
    elegida = Signal(str)                  # id del gesto
    interruptor_cambiado = Signal(str, bool)
    sensibilidad_cambiada = Signal(str, float)
    soltada_encima = Signal(str, str)      # (gesto arrastrado, gesto delante del que va)

    def __init__(self, gesto):
        super().__init__(radio=tokens.RADIO["tarjeta"])
        self.gesto = gesto
        self.seleccionada = False
        self.encima = False
        self.arrastrando = False
        self.destino = False                # otra tarjeta pasa por encima al arrastrar
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptDrops(True)
        self.setMinimumWidth(230)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(gesto["nombre"])

        capa = QVBoxLayout(self)
        capa.setContentsMargins(10, 10, 16, 12)
        capa.setSpacing(6)
        arriba = QHBoxLayout()
        arriba.setSpacing(8)
        self.asa = Asa(self)
        arriba.addWidget(self.asa)
        self.icono = QLabel()
        self.icono.setFixedSize(40, 40)
        self.icono.setAlignment(Qt.AlignCenter)
        arriba.addWidget(self.icono)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        self.nombre = TextoRecortado(objectName="nombre_fila")
        self.tipo = TextoRecortado(objectName="tenue")
        textos.addWidget(self.nombre)
        textos.addWidget(self.tipo)
        arriba.addLayout(textos, stretch=1)
        capa.addLayout(arriba)

        # Acción e interruptor en la segunda fila: así el nombre del gesto tiene todo el ancho
        # de la tarjeta y no se corta («Palma abie…»)
        medio = QHBoxLayout()
        medio.setContentsMargins(26, 0, 0, 0)
        medio.setSpacing(8)
        self.accion = TextoRecortado(objectName="secundario")
        medio.addWidget(self.accion, stretch=1)
        self.interruptor = Interruptor(nombre_accesible=tr("Activar {nombre}", nombre=nombre_gesto(gesto)))
        self.interruptor.toggled.connect(lambda si: self.interruptor_cambiado.emit(self.gesto["id"], si))
        medio.addWidget(self.interruptor)
        capa.addLayout(medio)
        fila = QHBoxLayout()
        fila.setContentsMargins(26, 0, 0, 0)
        self.icono_sensibilidad = QLabel()
        self.icono_sensibilidad.setToolTip(tr("Sensibilidad: más alta, se reconoce antes pero se confunde más"))
        fila.addWidget(self.icono_sensibilidad)
        self.sensibilidad = Deslizador(0.1, 0.9, 0.05, "{:.0%}", nombre_accesible=tr("Sensibilidad"))
        self.sensibilidad.cambiado.connect(lambda v: self.sensibilidad_cambiada.emit(self.gesto["id"], v))
        fila.addWidget(self.sensibilidad, stretch=1)
        capa.addLayout(fila)
        # Los textos largos acaban en «…» (TextoRecortado) en lugar de ensanchar la tarjeta:
        # así caben dos columnas en ventanas normales
        self.refrescar()

    def poner_arrastrable(self, si):
        self.asa.setVisible(si)

    def refrescar(self, gesto=None):
        """Vuelve a poner los datos del gesto (tras cambiarlo en el detalle, por ejemplo)."""
        g = self.gesto = gesto or self.gesto
        self.interruptor.blockSignals(True)
        self.interruptor.setChecked(g["activo"])
        self.interruptor.blockSignals(False)
        self.nombre.setText(nombre_gesto(g))
        origen = "" if g.get("predefinido") else "  ·  " + tr("creado por ti")
        self.tipo.setText(tr(TIPOS[g["tipo"]]) + origen)
        accion = nombre_accion(g["accion"])
        if g.get("metodo_antiguo"):
            self.accion.setText(tr("⚠ Método antiguo · regrábalo"))
        elif g.get("revisar"):
            self.accion.setText(tr("⚠ Revisa la acción · {accion}", accion=accion))
        else:
            self.accion.setText(accion)
        self.sensibilidad.poner(g["sensibilidad"])
        self.aplicar_tema()

    def aplicar_tema(self):
        super().aplicar_tema()
        activo = self.gesto["activo"]
        self.icono.setPixmap(pixmap(icono_de_gesto(self.gesto), TEMA.acento if activo else TEMA.c["tenue"], 24))
        self.asa.setPixmap(pixmap("grip-vertical", TEMA.c["tenue"], 16))
        self.icono_sensibilidad.setPixmap(pixmap("sliders-horizontal", TEMA.c["tenue"], 15))

    # ---------- Ratón y teclado ----------

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.elegida.emit(self.gesto["id"])

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.elegida.emit(self.gesto["id"])
        else:
            super().keyPressEvent(e)

    def enterEvent(self, e):
        self.encima = True
        self.update()

    def leaveEvent(self, e):
        self.encima = False
        self.update()

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(TIPO_ARRASTRE) and bytes(e.mimeData().data(TIPO_ARRASTRE)).decode() != self.gesto["id"]:
            self.destino = True
            self.update()
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.destino = False
        self.update()

    def dropEvent(self, e):
        self.destino = False
        self.update()
        origen = bytes(e.mimeData().data(TIPO_ARRASTRE)).decode()
        e.acceptProposedAction()
        self.soltada_encima.emit(origen, self.gesto["id"])

    # ---------- Pintar ----------

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.arrastrando:
            p.setOpacity(0.35)
        p.drawPixmap(0, 0, self._imagen())
        r = self.rect_cristal()
        if self.encima and not self.seleccionada:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 50) if TEMA.claro else QColor(255, 255, 255, 12))
            p.drawRoundedRect(r, self.radio, self.radio)
        if self.seleccionada or self.hasFocus():
            p.setPen(QPen(QColor(TEMA.acento), 2 if self.seleccionada else 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), self.radio - 1, self.radio - 1)
        if self.destino:   # línea a la izquierda: "se colocará aquí delante"
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(TEMA.acento))
            p.drawRoundedRect(QRectF(r.left() - 6, r.top() + 10, 4, r.height() - 20), 2, 2)
