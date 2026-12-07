"""Pantalla Práctica: te propone uno de tus gestos activos y comprueba si lo haces. No se
ejecuta ninguna acción. Puntos, racha (🔥) y mejor racha para aprenderlos jugando.

La aplicación le pasa los gestos reconocidos (`gesto_hecho`) en lugar de ejecutarlos.
"""
import time

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from nucleo import acciones
from interfaz.componentes.animaciones import animar_valor
from interfaz.componentes.controles import Boton
from interfaz.componentes.panel import Panel, TituloTarjeta, panel_con_capa
from interfaz.componentes.vista_camara import VistaCamara
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono_de_gesto, pixmap
from servicios.lista_gestos import descripcion
from servicios.practica import SEGUNDOS_POR_GESTO, Practica
from interfaz.idioma import nombre_accion, nombre_gesto, tr, trn


# Hacia dónde se mece el icono del gesto objetivo (los movimientos, en su dirección)
DIRECCION_VAIVEN = {"derecha": (1, 0), "izquierda": (-1, 0), "arriba": (0, -1), "abajo": (0, 1)}


def direccion_vaiven(gesto):
    """(dx, dy) del vaivén del icono, o None si el gesto es una pose quieta."""
    if gesto is None or gesto["tipo"] not in ("movimiento", "secuencia"):
        return None
    if gesto["tipo"] == "movimiento" and not gesto.get("personalizado"):
        return DIRECCION_VAIVEN.get(gesto.get("movimiento"), (1, 0))
    return (1, 0)


class IconoVaiven(QWidget):
    """Icono grande del gesto. En los movimientos y secuencias se mece unos píxeles (solo
    mientras se ve y si las animaciones están activadas): así se entiende que hay que mover."""

    def __init__(self, alto):
        super().__init__()
        self.imagen = None
        self.direccion = None
        self.fase = 0.0
        self.setMinimumHeight(alto)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.animacion = QVariantAnimation(self, startValue=0.0, endValue=1.0, loopCount=-1)
        self.animacion.setDuration(tokens.VAIVEN["duracion"])
        self.animacion.valueChanged.connect(self._mover)

    def sizeHint(self):
        return QSize(120, self.minimumHeight())

    def poner(self, imagen, direccion=None):
        self.imagen, self.direccion = imagen, direccion
        self._decidir()
        self.update()

    def _decidir(self):
        mecer = self.direccion is not None and TEMA.animaciones and self.isVisible()
        if mecer and self.animacion.state() != QVariantAnimation.Running:
            self.animacion.start()
        elif not mecer and self.animacion.state() == QVariantAnimation.Running:
            self.animacion.stop()
            self._mover(0.0)

    def _mover(self, valor):
        self.fase = valor
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._decidir()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._decidir()

    def paintEvent(self, e):
        if self.imagen is None:
            return
        p = QPainter(self)
        curva = QEasingCurve(QEasingCurve.InOutSine)
        # 0 -> 1 -> 0 a lo largo de cada vuelta, con la curva suave en las dos mitades
        ida = 1 - abs(1 - 2 * self.fase)
        desplazamiento = tokens.VAIVEN["distancia"] * curva.valueForProgress(ida) if self.direccion else 0.0
        dx, dy = self.direccion or (0, 0)
        lado = self.imagen.deviceIndependentSize()
        x = (self.width() - lado.width()) / 2 + dx * desplazamiento
        y = (self.height() - lado.height()) / 2 + dy * desplazamiento
        p.drawPixmap(QPointF(x, y), self.imagen)


class TarjetaObjetivo(Panel):
    """El gesto que hay que hacer, grande. Se tiñe de verde o rojo un momento al acertar o fallar."""

    def __init__(self):
        super().__init__(radio=tokens.RADIO["panel"])
        self.destello = 0.0
        self.color_destello = QColor(TEMA.c["exito"])
        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 22, 28, 22)
        capa.setSpacing(6)
        capa.addWidget(TituloTarjeta(tr("HAZ ESTE GESTO")), alignment=Qt.AlignHCenter)
        self.icono = IconoVaiven(96)
        capa.addWidget(self.icono)
        self.nombre = QLabel(objectName="gesto_grande", alignment=Qt.AlignCenter)
        self.nombre.setWordWrap(True)
        self.como = QLabel(objectName="secundario", alignment=Qt.AlignCenter)
        self.como.setWordWrap(True)
        self.accion = QLabel(objectName="tenue", alignment=Qt.AlignCenter)
        for w in (self.nombre, self.como, self.accion):
            capa.addWidget(w)
        self.tiempo = QProgressBar(maximum=1000, textVisible=False)
        self.tiempo.setAccessibleName(tr("Tiempo que queda"))
        capa.addWidget(self.tiempo)
        self.gesto = None

    def poner(self, gesto):
        self.gesto = gesto
        if gesto is None:
            self.icono.poner(pixmap("target", TEMA.c["tenue"], 72, grosor=1.5))
            self.nombre.setText("—")
            self.como.setText("")
            self.accion.setText("")
            return
        self.icono.poner(pixmap(icono_de_gesto(gesto), TEMA.acento, 80, grosor=1.6), direccion_vaiven(gesto))
        self.nombre.setText(nombre_gesto(gesto))
        self.como.setText(descripcion(gesto, tr))
        self.accion.setText(tr("(en uso normal: {accion})", accion=nombre_accion(gesto["accion"])))

    def aplicar_tema(self):
        super().aplicar_tema()
        self.poner(self.gesto)

    def destellar(self, acierto):
        self.color_destello = QColor(TEMA.c["exito"] if acierto else TEMA.c["error"])
        animar_valor(self, 1.0, 0.0, "lenta", self._destello, "salida", clave="destello")

    def _destello(self, valor):
        self.destello = valor
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.destello > 0:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            color = QColor(self.color_destello)
            color.setAlphaF(0.28 * self.destello)
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(self.rect_cristal()), self.radio, self.radio)


class PantallaPractica(QWidget):
    pedir_camara = Signal(bool)
    resultado = Signal(bool, int)   # acierto, racha (para las estadísticas)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.juego = Practica(config["gestos"])
        self.jugando = False
        self.inicio_objetivo = 0.0
        self.reloj = QTimer(self, interval=50)
        self.reloj.timeout.connect(self._tic)
        TEMA.registrar(self)

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 6, 24, 20)
        capa.setSpacing(4)
        capa.addWidget(QLabel(tr("Práctica"), objectName="titulo_pagina"))
        capa.addWidget(QLabel(tr("Aprende tus gestos jugando. Aquí no se ejecuta ninguna acción."), objectName="subtitulo_pagina"))
        capa.addSpacing(10)
        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(10)
        capa.addLayout(cuerpo, stretch=1)
        # La imagen entera (sin recortar: la mano nunca queda fuera) y el marco ajustado a ella
        self.camara = VistaCamara(tr("Pulsa «Empezar» para encender la cámara"), minimo=(380, 280),
                                  radio=tokens.RADIO_VISOR, encuadre="ajustar")
        cuerpo.addWidget(self.camara, stretch=1)

        columna = QVBoxLayout()
        columna.setSpacing(0)
        cuerpo.addLayout(columna)
        self.objetivo = TarjetaObjetivo()
        self.objetivo.setFixedWidth(360)
        columna.addWidget(self.objetivo)
        self.panel_marcador, c = panel_con_capa(titulo=tr("Marcador"))
        self.panel_marcador.setFixedWidth(360)
        fila = QHBoxLayout()
        self.puntos = QLabel("0", objectName="numero_enorme")
        fila.addWidget(self.puntos)
        datos = QVBoxLayout()
        self.racha = QLabel(objectName="titulo_seccion")
        self.mejor = QLabel(objectName="secundario")
        self.cuenta = QLabel(objectName="secundario")
        for w in (self.racha, self.mejor, self.cuenta):
            datos.addWidget(w)
        fila.addLayout(datos, stretch=1)
        c.addLayout(fila)
        self.mensaje = QLabel(objectName="nombre_fila", alignment=Qt.AlignCenter)
        c.addWidget(self.mensaje)
        botones = QHBoxLayout()
        self.boton = Boton(tr("Empezar"), "play", "boton_principal")
        self.boton.clicked.connect(self._alternar)
        self.pasar = Boton(tr("Pasar"), "chevron-right")
        self.pasar.clicked.connect(self._pasar)
        botones.addWidget(self.boton, stretch=1)
        botones.addWidget(self.pasar)
        c.addLayout(botones)
        columna.addWidget(self.panel_marcador)
        columna.addStretch(1)
        self._pintar_marcador()
        self.objetivo.poner(None)

    # ---------- Juego ----------

    def _alternar(self):
        if self.jugando:
            self.parar()
        else:
            self.empezar()

    def empezar(self):
        objetivo = self.juego.empezar()
        if objetivo is None:
            self.mensaje.setText(tr("Activa algún gesto en «Gestos» para practicarlo."))
            return
        self.jugando = True
        self.pedir_camara.emit(True)
        self.boton.setText(tr("Parar"))
        self.boton.poner_icono("pause")
        self._nuevo_objetivo(objetivo)
        self.reloj.start()

    def parar(self):
        if not self.jugando:
            return
        self.jugando = False
        self.reloj.stop()
        self.pedir_camara.emit(False)
        self.boton.setText(tr("Empezar"))
        self.boton.poner_icono("play")
        self.mensaje.setText(tr("Fin: {p} puntos · mejor racha {r}", p=self.juego.puntos, r=self.juego.mejor_racha))
        self.camara.poner_gesto(None)

    def _nuevo_objetivo(self, objetivo):
        self.objetivo.poner(objetivo)
        self.inicio_objetivo = time.monotonic()
        self._pintar_marcador()

    def _pasar(self):
        if self.jugando:
            self.juego.tiempo_agotado()
            self.resultado.emit(False, 0)
            self._nuevo_objetivo(self.juego.siguiente())

    def _tic(self):
        restante = 1 - (time.monotonic() - self.inicio_objetivo) / SEGUNDOS_POR_GESTO
        self.objetivo.tiempo.setValue(max(0, int(restante * 1000)))
        if restante <= 0:
            self.juego.tiempo_agotado()
            self.resultado.emit(False, 0)
            self.objetivo.destellar(False)
            self.mensaje.setText(tr("¡Se acabó el tiempo! Prueba con este otro."))
            self._nuevo_objetivo(self.juego.siguiente())

    def gesto_hecho(self, gesto_id):
        """La aplicación ha reconocido un gesto mientras se practica."""
        if not self.jugando:
            return
        resultado, ganados = self.juego.gesto_hecho(gesto_id)
        if resultado is None:
            return
        acierto = resultado == "acierto"
        self.resultado.emit(acierto, self.juego.racha)
        self.objetivo.destellar(acierto)
        if acierto:
            # El «¡Bien!» va solo en la cápsula de la cámara (no repetido en el marcador)
            self.mensaje.setText("")
            self.camara.poner_gesto(tr("¡Bien! +{n}", n=ganados), "circle-check", 1.0)
            self._nuevo_objetivo(self.juego.siguiente())
        else:
            hecho = next((g["nombre"] for g in self.config["gestos"] if g["id"] == gesto_id), "otro gesto")
            self.mensaje.setText(tr("Eso era «{gesto}». ¡Inténtalo otra vez!", gesto=hecho))
            self._pintar_marcador()

    def _pintar_marcador(self):
        j = self.juego
        self.puntos.setText(str(j.puntos))
        self.racha.setText("🔥 " + tr("Racha {n}", n=j.racha) if j.racha else tr("Racha {n}", n=0))
        self.mejor.setText(tr("Mejor racha: {n}", n=j.mejor_racha))
        self.cuenta.setText(trn("1 acierto", "{n} aciertos", j.aciertos) + " · " + trn("1 fallo", "{n} fallos", j.fallos))
        self.pasar.setEnabled(self.jugando)

    # ---------- Cámara y pantalla ----------

    def al_fotograma(self, imagen):
        if self.isVisible():
            self.camara.mostrar(imagen)

    def poner_esqueletos(self, esqueletos):
        if self.isVisible():
            self.camara.poner_esqueletos(esqueletos)

    def al_cambiar_camara(self, encendida):
        if not encendida:
            self.camara.apagar()

    def al_salir(self):
        self.parar()

    def aplicar_tema(self):
        self._pintar_marcador()
        self.objetivo.icono._decidir()   # «reducir animaciones» puede haber cambiado
