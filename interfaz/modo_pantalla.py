"""Modo pantalla (experimental): tu imagen ocupa toda la pantalla, semitransparente, y la
mano controla el ratón (ver motor/modo_pantalla.py para los gestos).

La imagen va en una ventana siempre encima pero "transparente al ratón": los clics la
atraviesan y llegan a las ventanas de debajo, así que se ve siempre pero no estorba.
La zona de la imagen que se muestra es la misma que se usa para el puntero, de modo que
tu dedo en pantalla coincide con donde está el puntero.
"""
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
from pynput.mouse import Button
from pynput.mouse import Controller as Raton

from sistema.atajos import legible
from interfaz.componentes.controles import Boton, Deslizador
from interfaz.componentes.esqueleto import pintar_esqueletos
from interfaz.componentes.formulario import CasillaInterruptor, pagina_con_scroll, seccion
from motor.modo_pantalla import ControlPuntero, zona_util
from interfaz.idioma import tr


class Superposicion(QWidget):
    """Ventana a pantalla completa, siempre encima, que deja pasar el ratón."""

    def __init__(self, config):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.config = config
        self.imagen = None
        self.esqueletos = []    # manos (puntos suavizados) para dibujar encima
        self.cursor = None      # (x, y) en coordenadas de esta ventana
        self.pulsado = False
        self.hay_mano = False
        self.estado = "sin_mano"
        self.cercania = 0.0

    def mostrar(self):
        pantalla = QGuiApplication.primaryScreen()
        self.setGeometry(pantalla.geometry())
        self.show()

    def paintEvent(self, evento):
        p = QPainter(self)
        opciones = self.config["modo_pantalla"]
        if self.imagen is not None:
            # Solo la zona útil de la cámara (la misma que usa el puntero), a toda la pantalla
            x0, y0, x1, y1 = zona_util(opciones["margen"])
            ancho, alto = self.imagen.width(), self.imagen.height()
            origen = QRectF(ancho * x0, alto * y0, ancho * (x1 - x0), alto * (y1 - y0))
            p.setOpacity(opciones["opacidad"])
            p.drawImage(QRectF(self.rect()), self.imagen, origen)
            p.setOpacity(1.0)
        p.setRenderHint(QPainter.Antialiasing)
        if self.esqueletos and opciones["esqueleto"]:
            x0, y0, x1, y1 = zona_util(opciones["margen"])
            def a_pantalla(x, y):
                return QPointF((x - x0) / (x1 - x0) * self.width(), (y - y0) / (y1 - y0) * self.height())
            pintar_esqueletos(p, self.esqueletos, a_pantalla, escala=1.3)
        if self.cursor and self.hay_mano:
            self._pintar_puntero(p)
        self._pintar_aviso(p)
        p.end()

    def _pintar_puntero(self, p):
        """Aro que se va cerrando al juntar los dedos (como en el Vision Pro) y se llena al
        hacer clic; flechas al hacer scroll; "‖" en pausa."""
        x, y = self.cursor
        centro = QPointF(x, y)
        color = QColor(self.config["interfaz"]["color"])
        blanco = QColor(255, 255, 255, 235)
        sombra = QColor(0, 0, 0, 70)
        estado = self.estado

        if estado == "pausa":
            p.setPen(QPen(QColor(255, 255, 255, 150), 2.5))
            p.setBrush(QColor(60, 60, 67, 110))
            p.drawEllipse(centro, 20, 20)
            p.setPen(QPen(blanco, 3, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x - 5, y - 7), QPointF(x - 5, y + 7))
            p.drawLine(QPointF(x + 5, y - 7), QPointF(x + 5, y + 7))
            return
        if estado == "scroll":
            p.setPen(QPen(sombra, 6, Qt.SolidLine, Qt.RoundCap))
            for signo in (-1, 1):
                p.drawLine(QPointF(x, y + signo * 8), QPointF(x, y + signo * 24))
            p.setPen(QPen(blanco, 3.5, Qt.SolidLine, Qt.RoundCap))
            for signo in (-1, 1):
                p.drawLine(QPointF(x, y + signo * 8), QPointF(x, y + signo * 24))
                p.drawLine(QPointF(x, y + signo * 24), QPointF(x - 7, y + signo * 17))
                p.drawLine(QPointF(x, y + signo * 24), QPointF(x + 7, y + signo * 17))
            return

        pulsado = estado in ("pulsado", "arrastrando")
        radio = 13 if pulsado else 22 - 8 * self.cercania  # se encoge al acercar los dedos
        # Sombra y relleno de cristal
        p.setPen(QPen(sombra, 5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(centro, radio, radio)
        p.setPen(QPen(blanco, 2.5))
        p.setBrush(color if pulsado else QColor(255, 255, 255, 45))
        p.drawEllipse(centro, radio, radio)
        # Progreso hacia el clic
        if not pulsado and self.cercania > 0.05:
            p.setPen(QPen(color, 4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(x - radio - 6, y - radio - 6, 2 * radio + 12, 2 * radio + 12),
                      90 * 16, int(-360 * 16 * self.cercania))
        if estado == "arrastrando":
            p.setPen(QPen(blanco, 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(centro, radio + 7, radio + 7)

    def _pintar_aviso(self, p):
        """Píldora de cristal arriba: qué está pasando y cómo salir."""
        atajo = legible(self.config["atajos"]["modo_pantalla"])
        textos = {
            "sin_mano": "Enseña la mano a la cámara",
            "moviendo": "Mueve la mano para mover el puntero · pellizca para hacer clic",
            "apuntando": "Junta los dedos para hacer clic",
            "pulsado": "Clic · mueve la mano para arrastrar",
            "arrastrando": "Arrastrando · abre los dedos para soltar",
            "scroll": "Scroll · sube o baja la mano",
            "pausa": "En pausa · abre la mano para seguir",
        }
        texto = f"{tr(textos.get(self.estado if self.hay_mano else 'sin_mano', ''))}     " + tr("{atajo} para salir", atajo=atajo)
        fuente = QFont("Segoe UI Variable Text", 11, QFont.DemiBold)
        p.setFont(fuente)
        ancho = p.fontMetrics().horizontalAdvance(texto) + 48
        caja = QRectF((self.width() - ancho) / 2, 16, ancho, 40)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))  # sombra suave
        p.drawRoundedRect(caja.translated(0, 3), 20, 20)
        fondo = QLinearGradient(caja.topLeft(), caja.bottomLeft())
        fondo.setColorAt(0, QColor(255, 255, 255, 235))
        fondo.setColorAt(1, QColor(245, 246, 250, 215))
        p.setBrush(fondo)
        p.setPen(QPen(QColor(255, 255, 255, 255), 1))
        p.drawRoundedRect(caja, 20, 20)
        # Punto de color: estado
        colores = {"pulsado": self.config["interfaz"]["color"], "arrastrando": self.config["interfaz"]["color"],
                   "pausa": "#8e8e93", "scroll": "#5e5ce6", "apuntando": "#ff9f0a"}
        p.setBrush(QColor(colores.get(self.estado, "#34c759") if self.hay_mano else "#ff3b30"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(caja.left() + 22, caja.center().y()), 5, 5)
        p.setPen(QColor("#1d1d1f"))
        p.drawText(caja.adjusted(18, 0, 0, 0), Qt.AlignCenter, texto)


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

    def al_esqueletos(self, esqueletos):
        if self.activo:
            self.superposicion.esqueletos = esqueletos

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
        s.hay_mano = lectura is not None or self.control.estado != "sin_mano"
        s.pulsado = self.control.pulsado
        s.estado = self.control.estado
        s.cercania = self.control.cercania
        s.cursor = (self.control.posicion[0] / escala, self.control.posicion[1] / escala)
        s.update()


class PaginaModoPantalla(QWidget):
    alternar = Signal()
    cambiado = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        opciones = config["modo_pantalla"]
        pagina, capa = pagina_con_scroll(tr("Modo pantalla"), tr("Experimental: la mano mueve el ratón."))
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)

        marco, f = seccion(
            tr("Controla el ordenador con la mano"),
            tr("Tu imagen ocupa toda la pantalla, semitransparente y siempre visible, pero no estorba: "
            "los clics la atraviesan. Tu mano mueve el puntero. Mientras está activo, los gestos "
            "normales no ejecutan acciones."))
        self.boton = Boton(tr("Activar el modo pantalla"), "mouse-pointer-2", "boton_principal")
        self.boton.clicked.connect(self.alternar)
        f.addRow(self.boton)
        self.ayuda_atajo = QLabel(objectName="secundario")
        f.addRow(self.ayuda_atajo)
        capa.addWidget(marco)

        marco, f = seccion(tr("Cómo se usa"))
        for gesto, accion in (("✋  Mueve la mano", "Mueve el puntero (sigue al nudillo del índice: no se "
                                                   "desvía al pellizcar)."),
                              ("👌  Pulgar + índice", "Clic. El aro se va cerrando al juntar los dedos. Mantén "
                                                     "pellizcado y mueve para arrastrar (p. ej. una ventana por su "
                                                     "barra de arriba). Dos pellizcos rápidos = doble clic."),
                              ("🤏  Pulgar + corazón", "Clic derecho."),
                              ("✌  Índice y corazón estirados", "Scroll: sube o baja la mano desde donde empezaste "
                                                               "(más lejos = más rápido)."),
                              ("✊  Puño", "Pausa: el puntero se queda quieto. Abre la mano para seguir.")):
            f.addRow(QLabel(tr(gesto), objectName="nombre_fila"), QLabel(tr(accion), wordWrap=True))
        capa.addWidget(marco)

        marco, f = seccion(tr("Ajustes"))
        self.opacidad = Deslizador(0.0, 0.8, 0.02, "{:.0%}")
        self.suavizado = Deslizador(0.0, 1.0, 0.05, "{:.0%}")
        self.margen = Deslizador(0.0, 0.3, 0.01, "{:.0%}")
        self.esqueleto = CasillaInterruptor(tr("Dibujar el esqueleto de la mano"))
        self.derecho = CasillaInterruptor(tr("Pulgar + corazón = clic derecho"))
        self.scroll = CasillaInterruptor(tr("Índice y corazón estirados = scroll"))
        f.addRow(tr("Cuánto se ve tu imagen"), self.opacidad)
        f.addRow(tr("Suavizado del puntero"), self.suavizado)
        f.addRow(tr("Margen de la cámara"), self.margen)
        f.addRow(QLabel(tr("Más margen = llegas a las esquinas moviendo menos la mano."),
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
        self.boton.setText(tr("Salir del modo pantalla") if activo else tr("Activar el modo pantalla"))
        self.boton.setObjectName("boton_peligro" if activo else "boton_principal")
        self.boton.poner_icono("x" if activo else "mouse-pointer-2")
        self.boton.style().unpolish(self.boton)
        self.boton.style().polish(self.boton)
        atajo = legible(self.config["atajos"]["modo_pantalla"])
        self.ayuda_atajo.setText(tr("Atajo para entrar y salir en cualquier momento: {atajo}", atajo=atajo))
