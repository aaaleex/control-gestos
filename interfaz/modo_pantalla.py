"""Modo pantalla (experimental): tu imagen ocupa toda la pantalla, semitransparente, y la
mano controla el ratón (ver motor/modo_pantalla.py para los gestos).

La imagen va en una ventana siempre encima pero "transparente al ratón": los clics la
atraviesan y llegan a las ventanas de debajo, así que se ve siempre pero no estorba.
La zona de la imagen que se muestra es la misma que se usa para el puntero, de modo que
tu dedo en pantalla coincide con donde está el puntero.
"""
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QLabel, QPushButton, QVBoxLayout, QWidget)
from pynput.mouse import Button
from pynput.mouse import Controller as Raton

from atajos import legible
from interfaz.controles import Deslizador
from interfaz.pagina_apariencia import pagina_con_scroll, seccion
from motor.modo_pantalla import ControlPuntero


class Superposicion(QWidget):
    """Ventana a pantalla completa, siempre encima, que deja pasar el ratón."""

    def __init__(self, config):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.config = config
        self.imagen = None
        self.cursor = None      # (x, y) en coordenadas de esta ventana
        self.pulsado = False
        self.hay_mano = False

    def mostrar(self):
        pantalla = QGuiApplication.primaryScreen()
        self.setGeometry(pantalla.geometry())
        self.show()

    def paintEvent(self, evento):
        p = QPainter(self)
        opciones = self.config["modo_pantalla"]
        if self.imagen is not None:
            # Solo la zona útil de la cámara (sin el margen), estirada a toda la pantalla
            m = opciones["margen"]
            ancho, alto = self.imagen.width(), self.imagen.height()
            origen = QRectF(ancho * m, alto * m, ancho * (1 - 2 * m), alto * (1 - 2 * m))
            p.setOpacity(opciones["opacidad"])
            p.drawImage(QRectF(self.rect()), self.imagen, origen)
            p.setOpacity(1.0)
        p.setRenderHint(QPainter.Antialiasing)

        color = QColor(self.config["interfaz"]["color"])
        if self.cursor and self.hay_mano:
            x, y = self.cursor
            radio = 15 if self.pulsado else 22
            if self.pulsado:
                p.setBrush(color)
            else:
                p.setBrush(QColor(255, 255, 255, 40))
            p.setPen(QPen(QColor("white"), 3))
            p.drawEllipse(QPointF(x, y), radio, radio)

        # Aviso de arriba: qué está pasando y cómo salir
        atajo = legible(self.config["atajos"]["modo_pantalla"])
        texto = (f"Modo pantalla  ·  pellizca para hacer clic o arrastrar  ·  {atajo} para salir"
                 if self.hay_mano else f"Modo pantalla  ·  enseña la mano a la cámara  ·  {atajo} para salir")
        fuente = QFont("Segoe UI", 11, QFont.DemiBold)
        p.setFont(fuente)
        ancho_texto = p.fontMetrics().horizontalAdvance(texto) + 36
        caja = QRectF((self.width() - ancho_texto) / 2, 14, ancho_texto, 36)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 20, 24, 170))
        p.drawRoundedRect(caja, 18, 18)
        p.setPen(QColor("white"))
        p.drawText(caja, Qt.AlignCenter, texto)
        p.end()


class ModoPantalla(QObject):
    cambiado = Signal(bool)   # activo o no
    pedir_camara = Signal(bool)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.activo = False
        self.raton = Raton()
        self.superposicion = Superposicion(config)
        self.control = None
        self.ultimo_pintado = 0.0

    def _tamano_fisico(self):
        """Tamaño y posición de la pantalla principal en píxeles reales (los que usa el ratón)."""
        pantalla = QGuiApplication.primaryScreen()
        g, escala = pantalla.geometry(), pantalla.devicePixelRatio()
        return g.x() * escala, g.y() * escala, g.width() * escala, g.height() * escala, escala

    def alternar(self):
        self.desactivar() if self.activo else self.activar()

    def activar(self):
        if self.activo:
            return
        _, _, ancho, alto, _ = self._tamano_fisico()
        self.control = ControlPuntero(ancho, alto, self.config["modo_pantalla"])
        self.activo = True
        self.superposicion.imagen = None
        self.superposicion.mostrar()
        self.pedir_camara.emit(True)
        self.cambiado.emit(True)

    def desactivar(self):
        if not self.activo:
            return
        if self.control and self.control.pulsado:
            self.raton.release(Button.left)  # que no se quede el botón pulsado
        self.activo = False
        self.superposicion.hide()
        self.superposicion.imagen = None
        self.pedir_camara.emit(False)
        self.cambiado.emit(False)

    # ---------- Datos del hilo de cámara ----------

    def al_fotograma(self, imagen):
        if self.activo:
            self.superposicion.imagen = imagen

    def al_mano(self, datos):
        if not self.activo or self.control is None:
            return
        lectura = datos["lectura"] if datos else None
        x0, y0, _, _, escala = self._tamano_fisico()
        for evento in self.control.actualizar(lectura, time.monotonic()):
            tipo = evento[0]
            if tipo == "mover":
                self.raton.position = (int(x0 + evento[1]), int(y0 + evento[2]))
            elif tipo == "pulsar":
                self.raton.press(Button.left)
            elif tipo == "soltar":
                self.raton.release(Button.left)
            elif tipo == "clic_derecho":
                self.raton.click(Button.right)
            elif tipo == "scroll":
                self.raton.scroll(0, evento[1])
        s = self.superposicion
        s.hay_mano = lectura is not None
        s.pulsado = self.control.pulsado
        s.cursor = (self.control.posicion[0] / escala, self.control.posicion[1] / escala)
        s.update()


class PaginaModoPantalla(QWidget):
    alternar = Signal()
    cambiado = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        opciones = config["modo_pantalla"]
        pagina, capa = pagina_con_scroll("Modo pantalla  ·  experimental")
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)

        marco, f = seccion(
            "Controla el ordenador con la mano",
            "Tu imagen ocupa toda la pantalla, semitransparente y siempre visible, pero no estorba: "
            "los clics la atraviesan. Tu mano mueve el puntero. Mientras está activo, los gestos "
            "normales no ejecutan acciones.")
        self.boton = QPushButton(objectName="boton_principal", cursor=Qt.PointingHandCursor)
        self.boton.clicked.connect(self.alternar)
        f.addRow(self.boton)
        self.ayuda_atajo = QLabel(objectName="secundario")
        f.addRow(self.ayuda_atajo)
        capa.addWidget(marco)

        marco, f = seccion("Cómo se usa")
        for gesto, accion in (("👌  Pulgar + índice (pellizco)", "Clic. Mantén pellizcado y mueve para arrastrar "
                                                                 "(p. ej. una ventana por su barra de arriba)."),
                              ("✋  Mueve la mano", "Mueve el puntero (el punto entre el pulgar y el índice)."),
                              ("🤏  Pulgar + corazón", "Clic derecho."),
                              ("☝  Pulgar + anular y sube/baja la mano", "Scroll.")):
            f.addRow(QLabel(gesto, objectName="nombre_fila"), QLabel(accion, wordWrap=True))
        capa.addWidget(marco)

        marco, f = seccion("Ajustes")
        self.opacidad = Deslizador(0.0, 0.8, 0.02, "{:.0%}")
        self.suavizado = Deslizador(0.0, 1.0, 0.05, "{:.0%}")
        self.margen = Deslizador(0.0, 0.3, 0.01, "{:.0%}")
        self.esqueleto = QCheckBox("Dibujar el esqueleto de la mano")
        self.derecho = QCheckBox("Pulgar + corazón = clic derecho")
        self.scroll = QCheckBox("Pulgar + anular = scroll")
        f.addRow("Cuánto se ve tu imagen", self.opacidad)
        f.addRow("Suavizado del puntero", self.suavizado)
        f.addRow("Margen de la cámara", self.margen)
        f.addRow(QLabel("Más margen = llegas a las esquinas moviendo menos la mano.",
                        objectName="secundario", wordWrap=True))
        for w in (self.esqueleto, self.derecho, self.scroll):
            f.addRow(w)
        capa.addWidget(marco)
        capa.addStretch()

        self.opacidad.poner(opciones["opacidad"])
        self.suavizado.poner(opciones["suavizado"])
        self.margen.poner(opciones["margen"])
        self.esqueleto.setChecked(opciones["esqueleto"])
        self.derecho.setChecked(opciones["clic_derecho"])
        self.scroll.setChecked(opciones["scroll"])
        for control, clave in ((self.opacidad, "opacidad"), (self.suavizado, "suavizado"), (self.margen, "margen")):
            control.cambiado.connect(lambda v, c=clave: self._poner(c, v))
        for control, clave in ((self.esqueleto, "esqueleto"), (self.derecho, "clic_derecho"), (self.scroll, "scroll")):
            control.toggled.connect(lambda v, c=clave: self._poner(c, v))
        self.mostrar_activo(False)

    def _poner(self, clave, valor):
        self.config["modo_pantalla"][clave] = valor
        self.cambiado.emit()

    def mostrar_activo(self, activo):
        self.boton.setText("Salir del modo pantalla" if activo else "Activar el modo pantalla")
        self.boton.setProperty("activo", activo)
        self.boton.style().unpolish(self.boton)
        self.boton.style().polish(self.boton)
        atajo = legible(self.config["atajos"]["modo_pantalla"])
        self.ayuda_atajo.setText(f"Atajo para entrar y salir en cualquier momento: {atajo}")
