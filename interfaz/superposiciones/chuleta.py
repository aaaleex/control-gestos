"""Chuleta: todos tus gestos activos con su acción, de un vistazo. Pincha uno para editarlo.
Se abre con el atajo global (Ctrl+Alt+H por defecto), desde la bandeja o con Ctrl+K."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QScrollArea, QWidget

from nucleo import acciones
from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton
from interfaz.componentes.panel import pintar_cristal
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono_de_gesto, pixmap
from interfaz.componentes.superposicion import Superposicion
from servicios.lista_gestos import subtitulo_chuleta
from interfaz.idioma import nombre_accion, nombre_gesto, tr


class FichaGesto(QWidget):
    """Gesto en la chuleta: icono, nombre, qué hacer y qué hace."""
    pulsada = Signal(str)

    def __init__(self, gesto):
        super().__init__()
        self.gesto = gesto
        self.encima = False
        self.setFixedHeight(74)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setToolTip(tr("Pincha para editarlo"))
        self.setAccessibleName(f"{nombre_gesto(gesto)}: {nombre_accion(gesto['accion'])}")

    def sizeHint(self):
        return QSize(300, 74)

    def enterEvent(self, e):
        self.encima = True
        self.update()

    def leaveEvent(self, e):
        self.encima = False
        self.update()

    def mousePressEvent(self, e):
        self.pulsada.emit(self.gesto["id"])

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.pulsada.emit(self.gesto["id"])
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        pintar_cristal(p, r, 16, sombra=False, intensidad=1.5 if self.encima or self.hasFocus() else 1.0)
        circulo = QRectF(r.left() + 12, r.center().y() - 20, 40, 40)
        fondo = QColor(TEMA.acento)
        fondo.setAlpha(36)
        p.setPen(Qt.NoPen)
        p.setBrush(fondo)
        p.drawEllipse(circulo)
        p.drawPixmap(QPointF(circulo.left() + 9, circulo.top() + 9), pixmap(icono_de_gesto(self.gesto), TEMA.acento, 22))
        fuente = QFont(self.font())
        fuente.setWeight(QFont.DemiBold)
        p.setFont(fuente)
        p.setPen(QColor(TEMA.c["texto"]))
        texto = r.adjusted(64, 10, -10, -r.height() / 2)
        p.drawText(texto, Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(nombre_accion(self.gesto["accion"]), Qt.ElideRight, int(texto.width())))
        fuente.setWeight(QFont.Normal)
        fuente.setPointSizeF(tokens.TAMANO["pequeno"])
        p.setFont(fuente)
        p.setPen(QColor(TEMA.c["secundario"]))
        abajo = r.adjusted(64, r.height() / 2, -10, -10)
        p.drawText(abajo, Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(subtitulo_chuleta(nombre_gesto(self.gesto), self.gesto, tr), Qt.ElideRight, int(abajo.width())))


class Chuleta(Superposicion):
    editar = Signal(str)   # id del gesto a abrir en Gestos

    def __init__(self, ventana, config):
        super().__init__(ventana, ancho=860, alto=620)
        self.config = config
        cabecera = QHBoxLayout()
        textos = QWidget()
        capa_textos = QGridLayout(textos)
        capa_textos.setContentsMargins(0, 0, 0, 0)
        capa_textos.addWidget(QLabel(tr("Tus gestos"), objectName="titulo_seccion"), 0, 0)
        self.subtitulo = QLabel(objectName="secundario")
        capa_textos.addWidget(self.subtitulo, 1, 0)
        cabecera.addWidget(textos, stretch=1)
        cerrar = Boton("", "x", "boton_icono", ayuda=tr("Cerrar (Esc)"))
        cerrar.clicked.connect(self.cerrar)
        cabecera.addWidget(cerrar, alignment=Qt.AlignTop)
        self.capa.addLayout(cabecera)
        desplazable = QScrollArea(widgetResizable=True)
        desplazable.setFrameShape(QScrollArea.NoFrame)
        self.contenido = QWidget()
        self.rejilla = QGridLayout(self.contenido)
        self.rejilla.setContentsMargins(0, 4, 6, 4)
        self.rejilla.setSpacing(8)
        self.rejilla.setAlignment(Qt.AlignTop)
        desplazable.setWidget(self.contenido)
        self.capa.addWidget(desplazable, stretch=1)
        self.vacio = QLabel(tr("No tienes ningún gesto activo. Actívalos en «Gestos»."), objectName="secundario",
                            alignment=Qt.AlignCenter)
        self.capa.addWidget(self.vacio)
        self.fichas = []

    def al_abrir(self):
        for ficha in self.fichas:
            ficha.deleteLater()
        self.fichas = []
        activos = [g for g in self.config["gestos"] if g["activo"]]
        atajo = self.config["atajos"].get("chuleta", "")
        from sistema.atajos import legible
        self.subtitulo.setText(tr("{n} gestos activos · pincha uno para editarlo", n=len(activos))
                               + (" · " + tr("atajo {atajo}", atajo=legible(atajo)) if atajo else ""))
        self.vacio.setVisible(not activos)
        for i, g in enumerate(activos):
            ficha = FichaGesto(g)
            ficha.pulsada.connect(self._editar)
            self.rejilla.addWidget(ficha, i // 2, i % 2)
            self.fichas.append(ficha)
        escalonar(self.fichas)
        if self.fichas:
            self.fichas[0].setFocus()

    def _editar(self, gesto_id):
        self.cerrar()
        self.editar.emit(gesto_id)
