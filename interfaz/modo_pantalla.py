"""Modo pantalla (experimental): la mano controla el ratón y se ve proyectada sobre el
escritorio. Ni tu cuerpo ni el fondo: SOLO la mano (ver motor/modo_pantalla.py para los
gestos y motor/proyeccion.py para la geometría).

La superposición es una ventana sin marco, transparente, siempre encima, sin icono en la
barra de tareas, que no roba el foco y que los clics atraviesan. Va en el monitor elegido
y respeta su escalado (HiDPI). Mientras está oculta (atajo «mostrar u ocultar la mano»)
no se pinta nada ni se recorta la mano: no gasta.

Fluidez sin gastar: la mano se interpola entre fotogramas de la cámara y se repinta a la
frecuencia de la pantalla, pero solo el recuadro donde está la mano, y solo mientras se
mueve. La mano de cristal (lo más caro de pintar) se vuelve a dibujar como mucho a 30 fps;
entre medias se desplaza la imagen ya pintada.

Mano de cristal líquido (calidad media y alta): la dibuja la GPU en una capa aparte
(interfaz/cristal_gpu.py), justo debajo de esta ventana, con refracción del escritorio. En
calidad baja, con transparencia reducida o si la GPU no puede, se usa el cristal de siempre.
El cristal sigue a la mano con un retardo muy leve y se estira al moverla (motor/liquido.py).
"""
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from pynput.mouse import Button
from pynput.mouse import Controller as Raton

from interfaz import cristal_gpu
from interfaz.componentes.controles import Boton, Deslizador
from interfaz.componentes.esqueleto import opacidad_final
from interfaz.componentes.formulario import CasillaInterruptor, pagina_con_scroll, seccion
from interfaz.idioma import tr
from interfaz.mano_proyectada import caja_mano, capa_cristal, pintar_estela, pintar_mano, pintar_recorte
from interfaz.tema.estado import TEMA
from interfaz.puntero_pellizco import (DURACION_ONDA, caja_puntero, opacidad_hilo, pintar_hilo, pintar_puntero,
                                      radio_anillo)
from motor.modo_pantalla import ANCLA, CalibradorPellizco, ControlPuntero, distancia_puntas
from motor.proyeccion import Calibrador, Estela, escala_uniforme, proyectar, zona_activa
from motor.liquido import MovimientoLiquido, calidad_elegida
from motor.seguimiento import Interpolador
from nucleo import tema_cristal
from sistema import pantallas
from sistema.atajos import legible

REPINTAR_CRISTAL = 1 / 30   # la mano de cristal se vuelve a pintar como mucho a esta frecuencia
MARGEN_SUCIO = 24           # píxeles de más al repintar el recuadro de la mano


class Superposicion(QWidget):
    """Ventana a pantalla completa, siempre encima, que deja pasar el ratón."""
    captura_cambiada = Signal(bool)   # la captura del escritorio empieza o termina (para avisar)

    def __init__(self, config):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.config = config
        self.interpolador = Interpolador()
        self.estela = Estela()
        self.recorte = None       # {"mano", "imagen", "rect", "ancla", "aspecto"} (estilo «real»)
        self.calibracion = None   # estado del Calibrador mientras se calibra
        self.mensaje = None       # (texto, hasta) para un aviso breve en la píldora
        self.cursor = None        # (x, y) del puntero en coordenadas de esta ventana (donde se hace clic)
        self._cursor_visto = None # el que se dibuja: va hacia `cursor` con suavidad (a la frecuencia de la pantalla)
        self.hay_mano = False
        self.estado = "sin_mano"
        self.cercania = 0.0
        self.apertura = 1.0       # distancia normalizada entre pulgar e índice (tamaño del anillo)
        self.pulso = None         # instante del último pellizco (onda y destello)
        self.calib_pellizco = None   # estado del CalibradorPellizco mientras se calibra
        self._manos = []          # [(puntos en píxeles, esqueleto)] del último repintado
        self._recorrido = []      # estela
        self._cristal = {}        # mano -> (capa, caja, ancla, instante): mano de cristal ya pintada
        self._sucio_anterior = QRectF()
        self.gpu = cristal_gpu.CapaCristalGPU() if cristal_gpu.disponible() else None
        self.usando_gpu = False
        self.calidad = "bajo"
        self.pintados = 0
        self._liquido = {}        # mano -> MovimientoLiquido (retardo y estiramiento)
        self._ultimo_paso = None
        self._pantalla = None
        self._temporizador = QTimer(self)
        self._temporizador.setTimerType(Qt.PreciseTimer)
        self._temporizador.timeout.connect(self._paso)

    # ---------- Mostrar y ocultar ----------

    def mostrar(self, pantalla):
        self._pantalla = pantalla
        self.setGeometry(pantalla.geometry())
        if self.windowHandle() is not None:
            self.windowHandle().setScreen(pantalla)
        self.show()
        # El cristal no debe verse a sí mismo (ni el puntero ni la píldora) en la captura
        from sistema.captura_escritorio import excluir_de_captura
        excluir_de_captura(self.winId())
        hz = pantalla.refreshRate() or 60
        self._temporizador.setInterval(max(4, int(1000 / max(30, min(hz, 240)))))
        self._despertar()

    def ocultar(self):
        self.hide()
        self._temporizador.stop()
        if self.gpu is not None:
            self.gpu.ocultar()   # sin captura ni dibujo mientras está oculta
        self.usando_gpu = False
        self._liquido = {}
        self._ultimo_paso = None
        self._avisar_captura()
        self.interpolador.vaciar()
        self.estela.vaciar()
        self.recorte = None
        self._manos, self._recorrido, self._cristal = [], [], {}

    def poner_esqueletos(self, esqueletos):
        self.interpolador.anadir(esqueletos, time.monotonic())
        self._despertar()

    def avisar(self, texto, segundos=1.6):
        self.mensaje = (texto, time.monotonic() + segundos)
        self._despertar()

    def _despertar(self):
        if self.isVisible() and not self._temporizador.isActive():
            self._temporizador.start()

    # ---------- Cada fotograma de la pantalla ----------

    def _opciones(self):
        return self.config["modo_pantalla"]

    def _color(self):
        return QColor(self._opciones().get("tinte") or TEMA.acento)

    def _opciones_puntero(self):
        return self._opciones().get("puntero", {})

    def _color_puntero(self):
        return QColor(self._opciones_puntero().get("color") or self._color())

    def pellizco(self):
        """Acaba de pulsar: onda y destello."""
        self.pulso = time.monotonic()
        self._despertar()

    def _paso(self):
        """Calcula dónde va cada mano y repinta solo lo que cambia."""
        ahora = time.monotonic()
        op = self._opciones()
        zona, ancho, alto = zona_activa(op), self.width(), self.height()
        self._manos = [(proyectar(e["puntos"], zona, ancho, alto, e.get("aspecto", 16 / 9), op["tamano"],
                                  op["espejo"]), e) for e in self.interpolador.en(ahora)]
        dt = ahora - self._ultimo_paso if self._ultimo_paso is not None else 0.0
        self._ultimo_paso = ahora
        self._actualizar_cristal(op, dt, ahora)
        # Estela de la punta del índice (sin animaciones, no hay estela)
        if op["estela"] and TEMA.animaciones and self._manos:
            punta = self._manos[0][0][8]
            self.estela.anadir(ahora, punta[0], punta[1])
        elif not self._manos or not op["estela"]:
            self.estela.vaciar()
        self._recorrido = self.estela.recorrido(ahora) if op["estela"] and TEMA.animaciones else []
        if self.mensaje and ahora > self.mensaje[1]:
            self.mensaje = None
        # El puntero dibujado alcanza al de verdad en ~1 fotograma de la cámara (sin saltos)
        moviendo_puntero = False
        if self.cursor is None:
            self._cursor_visto = None
        elif self._cursor_visto is None:
            self._cursor_visto = self.cursor
        else:
            (vx, vy), (cx, cy) = self._cursor_visto, self.cursor
            f = min(1.0, (self._temporizador.interval() / 1000) / (1 / 30))
            self._cursor_visto = (vx + (cx - vx) * f, vy + (cy - vy) * f)
            moviendo_puntero = abs(cx - vx) + abs(cy - vy) > 0.5
        animando_pulso = self.pulso is not None and ahora - self.pulso < DURACION_ONDA + 0.05

        sucio = QRectF(self._rect_pildora()).adjusted(-8, -8, 8, 12)
        for pts, _ in self._manos:
            sucio = sucio.united(caja_mano(pts, MARGEN_SUCIO + 20))
        for x, y, _ in self._recorrido:
            sucio = sucio.united(QRectF(x - 20, y - 20, 40, 40))
        tamano_puntero = self._opciones_puntero().get("tamano", 1.0)
        for punto in (self.cursor, self._cursor_visto):
            if punto:
                sucio = sucio.united(caja_puntero(punto[0], punto[1], tamano_puntero))
        if self.calibracion or self.calib_pellizco:
            sucio = QRectF(self.rect())
        self.update(sucio.united(self._sucio_anterior).toAlignedRect())
        self._sucio_anterior = sucio
        # Quieto: se para hasta que llegue algo nuevo (no gasta)
        if not self.interpolador.animando(ahora) and not self._recorrido and not self.calibracion \
                and not self.calib_pellizco and not self.mensaje and not moviendo_puntero and not animando_pulso:
            self._temporizador.stop()

    def _actualizar_cristal(self, op, dt, ahora):
        """Retardo líquido de la mano de cristal y, en calidad media o alta, la capa por GPU."""
        material = self.config["cristal"]["material"]
        cristal = op["estilo"] == "cristal"
        if cristal and material["retardo"] > 0 and TEMA.animaciones:
            vistas = set()
            for i, (pts, esqueleto) in enumerate(self._manos):
                mano = esqueleto["mano"]
                vistas.add(mano)
                movimiento = self._liquido.setdefault(mano, MovimientoLiquido())
                self._manos[i] = (movimiento.aplicar(pts, dt, material["retardo"], material["estiramiento"]),
                                  esqueleto)
            for mano in set(self._liquido) - vistas:
                del self._liquido[mano]
        if self.gpu is None:
            self.usando_gpu, self.calidad = False, "bajo"
            return
        self.calidad = calidad_elegida(material["calidad"], self.gpu.calidad_auto, TEMA.reducida)
        quiere = cristal and self.calidad != "bajo" and self.isVisible() and self._pantalla is not None
        if quiere and not self.gpu.visible:
            quiere = self.gpu.mostrar(self._pantalla, material["captura"])
            self.raise_()   # el puntero y la píldora, por encima del cristal
        elif not quiere and self.gpu.visible:
            self.gpu.ocultar()
        if quiere and self.gpu.capturando != material["captura"]:
            self.gpu.poner_captura(material["captura"])
        self.usando_gpu = quiere
        self._avisar_captura()
        if quiere:
            from interfaz.tema.fondo_pantalla import color_fondo
            fondo = color_fondo() if material["origen"] == "adaptativo" else None
            tinte = tema_cristal.colores(material, TEMA.modo, ahora, fondo)["mano"]
            opacidades = [op["opacidad"] * opacidad_final(e["opacidad"], e.get("confianza", 1.0))
                          for _, e in self._manos]
            self.gpu.pintar([(e["mano"], pts) for pts, e in self._manos], material, self.calidad, tinte, opacidades)

    def _avisar_captura(self):
        capturando = bool(self.gpu is not None and self.gpu.capturando)
        if capturando != getattr(self, "_capturando_avisado", False):
            self._capturando_avisado = capturando
            self.captura_cambiada.emit(capturando)

    # ---------- Pintar ----------

    def paintEvent(self, evento):
        self.pintados += 1   # (diagnóstico: fotogramas pintados)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        op = self._opciones()
        color = self._color()
        if self.calibracion:
            self._pintar_calibracion(p)
        if self._recorrido:
            palma = max(10.0, abs(self._manos[0][0][17][0] - self._manos[0][0][5][0])) if self._manos else 30
            pintar_estela(p, self._recorrido, color, 0.0 if TEMA.reducida else op["brillo"], grosor=palma * 0.22)
        for pts, esqueleto in self._manos:
            p.setOpacity(op["opacidad"] * opacidad_final(esqueleto["opacidad"], esqueleto.get("confianza", 1.0)))
            if op["estilo"] == "real" and self._pintar_recorte(p, pts, esqueleto):
                continue
            if op["estilo"] == "cristal" and self.usando_gpu:
                continue   # la pinta la capa por GPU, justo debajo
            if op["estilo"] in ("cristal", "real"):
                self._pintar_cristal(p, pts, esqueleto["mano"], color, op)
            else:
                pintar_mano(p, pts, op["estilo"], op, color, TEMA.reducida)
        p.setOpacity(1.0)
        if self.calib_pellizco:
            self._pintar_calibracion_pellizco(p)
        elif self._cursor_visto and self.hay_mano and not self.calibracion:
            self._pintar_puntero(p)
        self._pintar_aviso(p)
        p.end()

    def _pintar_cristal(self, p, pts, mano, color, op):
        """Mano de cristal: se vuelve a pintar como mucho a 30 fps; entre medias se desplaza."""
        ahora = time.monotonic()
        ancla = QPointF(*pts[ANCLA][:2])
        clave = (color.name(), op["brillo"], TEMA.reducida, op["tamano"])
        guardada = self._cristal.get(mano)
        if guardada is None or ahora - guardada[3] > REPINTAR_CRISTAL or guardada[4] != clave:
            capa, caja = capa_cristal(pts, color, op["brillo"], TEMA.reducida, self.devicePixelRatioF())
            guardada = (capa, caja, ancla, ahora, clave)
            self._cristal[mano] = guardada
        capa, caja, ancla_guardada = guardada[:3]
        p.drawImage(caja.topLeft() + (ancla - ancla_guardada), capa)

    def _pintar_recorte(self, p, pts, esqueleto):
        """Mano real recortada, en el sitio de la mano proyectada. False si no hay recorte."""
        r = self.recorte
        if not r or r["mano"] != esqueleto["mano"]:
            return False
        op = self._opciones()
        zona = zona_activa(op)
        escala = escala_uniforme(zona, self.width(), self.height(), r["aspecto"]) * op["tamano"]
        ax, ay = r["ancla"]
        cx, cy = pts[ANCLA][0], pts[ANCLA][1]
        x0, y0, x1, y1 = r["rect"]
        izquierda = cx + (x0 - ax) * r["aspecto"] * escala
        derecha = cx + (x1 - ax) * r["aspecto"] * escala
        imagen = r["imagen"]
        if not op["espejo"]:   # al revés que en un espejo: se voltea alrededor del nudillo
            izquierda, derecha = 2 * cx - derecha, 2 * cx - izquierda
            imagen = imagen.mirrored(True, False)
        destino = QRectF(izquierda, cy + (y0 - ay) * escala, derecha - izquierda, (y1 - y0) * escala)
        pintar_recorte(p, imagen, destino)
        return True

    def _pintar_calibracion(self, p):
        """Velo suave y la diana de la esquina que hay que señalar, con su progreso."""
        p.fillRect(self.rect(), QColor(0, 0, 0, 70))
        estado = self.calibracion
        margen = 0.08
        x = self.width() * (margen if estado["esquina"] == "arriba_izquierda" else 1 - margen)
        y = self.height() * (margen if estado["esquina"] == "arriba_izquierda" else 1 - margen)
        centro = QPointF(x, y)
        color = self._color()
        p.setPen(QPen(QColor(255, 255, 255, 230), 3))
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawEllipse(centro, 34, 34)
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(centro, 6, 6)
        if estado["progreso"] > 0:
            p.setPen(QPen(color, 6, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(x - 44, y - 44, 88, 88), 90 * 16, int(-360 * 16 * estado["progreso"]))

    def _pintar_puntero(self, p):
        """Aro que se va cerrando al juntar los dedos (como en el Vision Pro) y se llena al
        hacer clic; flechas al hacer scroll; "‖" en pausa."""
        x, y = self._cursor_visto
        centro = QPointF(x, y)
        color = self._color()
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

        # Entre el pulgar y el índice: anillo (o punto, o cruz) que se cierra al acercar los
        # dedos y se llena al pellizcar. Opcional: hilo de cristal entre las dos puntas
        op = self._opciones_puntero()
        brillo = 0.0 if TEMA.reducida else op.get("brillo", 0.6)
        color = self._color_puntero()
        if op.get("hilo", True) and self._manos and estado != "arrastrando":
            pts = self._manos[0][0]
            pintar_hilo(p, pts[4], pts[8], color, brillo, opacidad_hilo(self.cercania))
        desde = time.monotonic() - self.pulso if self.pulso is not None else None
        pintar_puntero(p, x, y, color, self.apertura, self.cercania, estado in ("pulsado", "arrastrando"),
                       desde, op.get("forma", "anillo"), op.get("tamano", 1.0), brillo, TEMA.animaciones)

    def _pintar_calibracion_pellizco(self, p):
        """En el centro: el anillo con la apertura de ahora y el progreso del paso."""
        estado = self.calib_pellizco
        p.fillRect(self.rect(), QColor(0, 0, 0, 60))
        x, y = self.width() / 2, self.height() / 2
        color = self._color_puntero()
        pintar_puntero(p, x, y, color, self.apertura, 0.0, False, None, "anillo", 3.0, 0.6, TEMA.animaciones)
        if estado["progreso"] > 0:
            r = radio_anillo(self.apertura, 0.0, 3.0) + 16
            p.setPen(QPen(color, 6, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(x - r, y - r, 2 * r, 2 * r), 90 * 16, int(-360 * 16 * estado["progreso"]))

    def _texto_aviso(self):
        if self.mensaje:
            return self.mensaje[0]
        if self.calib_pellizco:
            if self.calib_pellizco["paso"] == "abrir":
                return tr("Pellizco 1/2: separa bien el pulgar y el índice y mantenlos quietos")
            return tr("Pellizco 2/2: junta el pulgar y el índice como para hacer clic y mantenlos")
        if self.calibracion:
            if self.calibracion["esquina"] == "arriba_izquierda":
                return tr("Calibrar: lleva la mano a la esquina de arriba a la izquierda y mantenla quieta")
            return tr("Ahora a la esquina de abajo a la derecha y mantenla quieta")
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
        if self.gpu is not None and self.gpu.capturando:
            # Privacidad: se avisa siempre que se está capturando lo de detrás de la mano
            texto += "     ◉ " + tr("Captura del escritorio activa (solo en memoria)")
        return texto

    def _rect_pildora(self):
        fuente = QFont("Segoe UI Variable Text", 11, QFont.DemiBold)
        from PySide6.QtGui import QFontMetrics
        ancho = QFontMetrics(fuente).horizontalAdvance(self._texto_aviso()) + 48
        return QRectF((self.width() - ancho) / 2, 16, ancho, 40)

    def _pintar_aviso(self, p):
        """Píldora de cristal arriba: qué está pasando y cómo salir."""
        texto = self._texto_aviso()
        p.setFont(QFont("Segoe UI Variable Text", 11, QFont.DemiBold))
        caja = self._rect_pildora()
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
        acento = self._color().name()
        colores = {"pulsado": acento, "arrastrando": acento, "pausa": "#8e8e93", "scroll": "#5e5ce6",
                   "apuntando": "#ff9f0a"}
        punto = acento if (self.calibracion or self.calib_pellizco or self.mensaje) else (
            colores.get(self.estado, "#34c759") if self.hay_mano else "#ff3b30")
        p.setBrush(QColor(punto))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(caja.left() + 22, caja.center().y()), 5, 5)
        p.setPen(QColor("#1d1d1f"))
        p.drawText(caja.adjusted(18, 0, 0, 0), Qt.AlignCenter, texto)


class ModoPantalla(QObject):
    cambiado = Signal(bool)          # activo o no
    pedir_camara = Signal(bool)
    recorte_pedido = Signal(bool)    # el hilo de la cámara debe (o no) recortar la mano
    calibracion_cambiada = Signal(str)   # "marcando", "terminado" o "cancelado"
    pellizco_calibrado = Signal(str)     # "midiendo", "terminado", "cancelado" o "fallido"

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.activo = False
        self.raton = Raton()
        self.superposicion = Superposicion(config)
        self.control = None
        self.calibrador = None
        self.calibrador_pellizco = None
        self.sonido = None   # "tic" al pellizcar (se crea la primera vez que hace falta)
        self.pantalla = None
        self.fisico = (0, 0, 1, 1)   # rectángulo de la pantalla en píxeles reales (los del ratón)

    def _opciones(self):
        return self.config["modo_pantalla"]

    def _elegir_pantalla(self):
        """Monitor elegido (o el principal) y su rectángulo en píxeles reales."""
        self.pantalla = pantallas.elegir(self._opciones().get("monitor", ""))
        self.fisico = pantallas.rectangulo_fisico(self.pantalla)

    def _escala(self):
        """Píxeles reales por píxel lógico de la pantalla elegida."""
        return self.fisico[2] / max(1, self.pantalla.geometry().width())

    def alternar(self):
        self.desactivar() if self.activo else self.activar()

    def activar(self):
        if self.activo:
            return
        self._elegir_pantalla()
        self.control = ControlPuntero(self.fisico[2], self.fisico[3], self._opciones())
        self.activo = True
        self.pedir_camara.emit(True)
        self._actualizar_superposicion()
        self.cambiado.emit(True)

    def desactivar(self):
        if not self.activo:
            return
        if self.control and self.control.pulsado:
            self.raton.release(Button.left)  # que no se quede el botón pulsado
        if self.calibrador:
            self._fin_calibracion("cancelado")
        if self.calibrador_pellizco:
            self._fin_calibracion_pellizco("cancelado")
        self.activo = False
        self._actualizar_superposicion()
        self.pedir_camara.emit(False)
        self.cambiado.emit(False)

    # ---------- Superposición ----------

    def visible(self):
        calibrando = self.calibrador is not None or self.calibrador_pellizco is not None
        return self.activo and (self._opciones()["mano_visible"] or calibrando)

    def _actualizar_superposicion(self):
        """Muestra u oculta la superposición, y pide el recorte solo si de verdad hace falta."""
        if self.visible():
            if not self.superposicion.isVisible():
                self.superposicion.mostrar(self.pantalla)
        else:
            self.superposicion.ocultar()
        # Sin el modelo descargado no se pide (se ve la mano de cristal, sin errores)
        from motor.segmentacion import modelo_listo
        self.recorte_pedido.emit(self.visible() and self._opciones()["estilo"] == "real" and modelo_listo())

    def alternar_mano(self):
        """Atajo: mostrar u ocultar la mano proyectada. Devuelve si queda visible."""
        op = self._opciones()
        op["mano_visible"] = not op["mano_visible"]
        self._actualizar_superposicion()
        return op["mano_visible"]

    def opciones_cambiadas(self):
        """Estilo, monitor... cambiados en Apariencia o en la página: se aplican al momento."""
        if not self.activo:
            return
        anterior = self.pantalla
        self._elegir_pantalla()
        if self.pantalla is not anterior:
            self.control = ControlPuntero(self.fisico[2], self.fisico[3], self._opciones())
            self.superposicion.ocultar()
        self.superposicion._cristal = {}
        self._actualizar_superposicion()

    # ---------- Calibración ----------

    def calibrar(self):
        """Empieza a calibrar la zona de la cámara (enciende el modo si hace falta)."""
        if not self.activo:
            self.activar()
        self.calibrador = Calibrador(time.monotonic())
        self.superposicion.calibracion = self.calibrador.actualizar(None, time.monotonic())
        self._actualizar_superposicion()
        self.calibracion_cambiada.emit("marcando")

    def cancelar_calibracion(self):
        if self.calibrador:
            self._fin_calibracion("cancelado")

    def _fin_calibracion(self, estado):
        if estado == "terminado":
            self._opciones()["zona"] = list(self.calibrador.zona)
            self.superposicion.avisar(tr("Área de la cámara calibrada"))
        self.calibrador = None
        self.superposicion.calibracion = None
        self._actualizar_superposicion()
        self.calibracion_cambiada.emit(estado)

    def calibrar_pellizco(self):
        """Calibración guiada del pellizco: dedos separados y luego juntos (enciende el modo)."""
        if not self.activo:
            self.activar()
        self.calibrador_pellizco = CalibradorPellizco(time.monotonic())
        self.superposicion.calib_pellizco = self.calibrador_pellizco.actualizar(None, time.monotonic())
        self._actualizar_superposicion()
        self.pellizco_calibrado.emit("midiendo")

    def cancelar_calibracion_pellizco(self):
        if self.calibrador_pellizco:
            self._fin_calibracion_pellizco("cancelado")

    def _fin_calibracion_pellizco(self, estado):
        if estado == "terminado":
            op = self._opciones()
            op["pellizco_pulsar"], op["pellizco_soltar"] = self.calibrador_pellizco.umbrales
            self.superposicion.avisar(tr("Pellizco calibrado"))
        elif estado == "fallido":
            self.superposicion.avisar(tr("No se notaba la diferencia: prueba a separar más los dedos"), 3)
        self.calibrador_pellizco = None
        self.superposicion.calib_pellizco = None
        self._actualizar_superposicion()
        self.pellizco_calibrado.emit(estado)

    def _sonar(self):
        """Un "tic" suave al pellizcar (si está activado en Apariencia → Puntero)."""
        if not self._opciones().get("puntero", {}).get("sonido"):
            return
        if self.sonido is None:
            from interfaz.sonido import crear_tic
            self.sonido = crear_tic(self)
        if self.sonido is not None:
            self.sonido.play()

    # ---------- Datos del hilo de cámara ----------

    def al_esqueletos(self, esqueletos):
        if self.visible():
            self.superposicion.poner_esqueletos(esqueletos)

    def al_recorte(self, datos):
        if self.visible():
            self.superposicion.recorte = datos

    def al_mano(self, datos):
        if not self.activo or self.control is None:
            return
        lectura = datos["lectura"] if datos else None
        s = self.superposicion
        if self.calibrador:
            # Calibrando: el nudillo del índice marca las esquinas; el ratón no se mueve
            punto = tuple(lectura["puntos"][ANCLA][:2]) if lectura else None
            s.calibracion = self.calibrador.actualizar(punto, time.monotonic())
            s._despertar()
            if s.calibracion["estado"] != "marcando":
                self._fin_calibracion(s.calibracion["estado"])
            return
        if self.calibrador_pellizco:
            # Calibrando el pellizco: solo se mide la distancia entre las puntas; ni clics ni movimiento
            distancia = distancia_puntas(lectura["mundo"], 4, 8) if lectura else None
            if distancia is not None:
                s.apertura = distancia
            s.calib_pellizco = self.calibrador_pellizco.actualizar(distancia, time.monotonic())
            s._despertar()
            if s.calib_pellizco["estado"] != "midiendo":
                self._fin_calibracion_pellizco(s.calib_pellizco["estado"])
            return
        x0, y0 = self.fisico[0], self.fisico[1]
        for evento in self.control.actualizar(lectura, time.monotonic()):
            tipo = evento[0]
            if tipo == "mover":
                self.raton.position = (int(x0 + evento[1]), int(y0 + evento[2]))
            elif tipo == "pulsar":
                self.raton.press(Button.left)
                s.pellizco()
                self._sonar()
            elif tipo == "soltar":
                self.raton.release(Button.left)
            elif tipo == "clic_derecho":
                self.raton.click(Button.right)
            elif tipo == "scroll":
                self.raton.scroll(0, evento[1])
        s.hay_mano = lectura is not None or self.control.estado != "sin_mano"
        cambio = (s.estado, round(s.cercania, 2)) != (self.control.estado, round(self.control.cercania, 2))
        s.estado = self.control.estado
        s.cercania = self.control.cercania
        s.apertura = self.control.apertura
        escala = self._escala()
        s.cursor = (self.control.posicion[0] / escala, self.control.posicion[1] / escala)
        if cambio or lectura is not None:
            s._despertar()


def _fila_ayuda(nombre_icono, titulo, texto):
    """Fila de «Cómo se usa»: icono de línea a la izquierda; nombre y explicación a la derecha."""
    from interfaz.tema.iconos import pixmap
    fila = QWidget()
    capa = QHBoxLayout(fila)
    capa.setContentsMargins(0, 0, 0, 0)
    capa.setSpacing(12)
    icono = QLabel()
    # Del color principal, también cuando cambia el tema
    icono.aplicar_tema = lambda: icono.setPixmap(pixmap(nombre_icono, TEMA.acento, 20))
    icono.aplicar_tema()
    TEMA.registrar(icono)
    icono.setFixedWidth(24)
    icono.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
    capa.addWidget(icono)
    textos = QVBoxLayout()
    textos.setSpacing(2)
    textos.addWidget(QLabel(titulo, objectName="nombre_fila"))
    explicacion = QLabel(texto, objectName="secundario", wordWrap=True)
    textos.addWidget(explicacion)
    capa.addLayout(textos, stretch=1)
    return fila


class PaginaModoPantalla(QWidget):
    alternar = Signal()
    cambiado = Signal()
    calibrar = Signal()
    cancelar_calibracion = Signal()
    opciones_cambiadas = Signal()   # monitor o zona: el modo pantalla los aplica al momento
    calibrar_pellizco = Signal()
    cancelar_pellizco = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        opciones = config["modo_pantalla"]
        pagina, capa = pagina_con_scroll(tr("Modo pantalla"), tr("Experimental: la mano mueve el ratón."))
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)

        marco, f = seccion(
            tr("Controla el ordenador con la mano"),
            tr("Tu mano aparece sobre el escritorio (sin tu imagen ni el fondo) y mueve el puntero. "
               "Los clics atraviesan la mano: no estorba. Mientras está activo, los gestos normales "
               "no ejecutan acciones."))
        self.boton = Boton(tr("Activar el modo pantalla"), "mouse-pointer-2", "boton_principal")
        self.boton.clicked.connect(self.alternar)
        f.addRow(self.boton)
        self.ayuda_atajo = QLabel(objectName="secundario", wordWrap=True)
        f.addRow(self.ayuda_atajo)
        f.addRow(QLabel(tr("El aspecto de la mano (cristal, real, esqueleto o puntero) se elige en Apariencia."),
                        objectName="secundario", wordWrap=True))
        capa.addWidget(marco)

        marco, f = seccion(tr("Cómo se usa"))
        # Cada fila: icono de línea (la misma familia que el resto), el gesto y debajo qué hace
        for icono_fila, gesto, accion in (
                ("hand", "Mueve la mano", "Mueve el puntero, que está entre las puntas del pulgar y el índice: "
                                          "justo donde pellizcas."),
                ("pointer", "Pulgar + índice", "Clic. El aro se va cerrando al juntar los dedos. Mantén pellizcado y "
                                               "mueve para arrastrar (p. ej. una ventana por su barra de arriba). Dos "
                                               "pellizcos rápidos = doble clic."),
                ("mouse-pointer-2", "Pulgar + corazón", "Clic derecho."),
                ("scroll", "Índice y corazón estirados", "Scroll: sube o baja la mano desde donde empezaste "
                                                         "(más lejos = más rápido)."),
                ("grab", "Puño", "Pausa: el puntero se queda quieto. Abre la mano para seguir.")):
            f.addRow(_fila_ayuda(icono_fila, tr(gesto), tr(accion)))
        capa.addWidget(marco)

        # --- Pantalla y área de la cámara ---
        marco, f = seccion(tr("Pantalla y área de la cámara"),
                           tr("Calibrar: señala con la mano la esquina de arriba a la izquierda y luego la de "
                              "abajo a la derecha. Esa parte de la cámara pasa a ser toda la pantalla."))
        self.monitor = QComboBox()
        self.monitor.setAccessibleName(tr("Pantalla donde se proyecta"))
        f.addRow(tr("Pantalla"), self.monitor)
        botones = QHBoxLayout()
        self.boton_calibrar = Boton(tr("Calibrar el área"), "target")
        self.boton_calibrar.clicked.connect(self._pulsar_calibrar)
        self.boton_zona = Boton(tr("Usar el área automática"), "rotate-ccw", "boton_plano")
        self.boton_zona.clicked.connect(self._quitar_zona)
        botones.addWidget(self.boton_calibrar)
        botones.addWidget(self.boton_zona)
        botones.addStretch(1)
        f.addRow(botones)
        self.texto_zona = QLabel(objectName="secundario", wordWrap=True)
        f.addRow(self.texto_zona)
        capa.addWidget(marco)

        # --- Pellizco ---
        marco, f = seccion(tr("Pellizco"),
                           tr("Cuánto hay que juntar el pulgar y el índice para hacer clic, medido según el "
                              "tamaño de tu mano (da igual lo cerca que estés de la cámara)."))
        self.pulsar = Deslizador(0.10, 0.50, 0.01, "{:.2f}", nombre_accesible=tr("Distancia para hacer clic"))
        self.soltar = Deslizador(0.20, 0.80, 0.01, "{:.2f}", nombre_accesible=tr("Distancia para soltar"))
        f.addRow(tr("Hacer clic por debajo de"), self.pulsar)
        f.addRow(tr("Soltar por encima de"), self.soltar)
        f.addRow(QLabel(tr("Soltar tiene que ser mayor que hacer clic: así el clic no parpadea."),
                        objectName="secundario", wordWrap=True))
        botones = QHBoxLayout()
        self.boton_pellizco = Boton(tr("Calibrar el pellizco"), "hand")
        self.boton_pellizco.clicked.connect(self._pulsar_calibrar_pellizco)
        boton_pellizco_defecto = Boton(tr("Valores recomendados"), "rotate-ccw", "boton_plano")
        boton_pellizco_defecto.clicked.connect(self._pellizco_recomendado)
        botones.addWidget(self.boton_pellizco)
        botones.addWidget(boton_pellizco_defecto)
        botones.addStretch(1)
        f.addRow(botones)
        self.texto_pellizco = QLabel(tr("Calibrar: separa los dedos un segundo y luego pellízcalos otro segundo."),
                                     objectName="secundario", wordWrap=True)
        f.addRow(self.texto_pellizco)
        capa.addWidget(marco)

        marco, f = seccion(tr("Ajustes"))
        self.suavizado = Deslizador(0.0, 1.0, 0.05, "{:.0%}", nombre_accesible=tr("Suavizado del puntero"))
        self.margen = Deslizador(0.0, 0.3, 0.01, "{:.0%}", nombre_accesible=tr("Margen de la cámara"))
        self.derecho = CasillaInterruptor(tr("Pulgar + corazón = clic derecho"))
        self.scroll = CasillaInterruptor(tr("Índice y corazón estirados = scroll"))
        f.addRow(tr("Suavizado del puntero"), self.suavizado)
        f.addRow(tr("Margen de la cámara"), self.margen)
        f.addRow(QLabel(tr("Más margen = llegas a las esquinas moviendo menos la mano (si no has calibrado el área)."),
                        objectName="secundario", wordWrap=True))
        for w in (self.derecho, self.scroll):
            f.addRow(w)
        capa.addWidget(marco)
        capa.addStretch()

        self.suavizado.poner(opciones["suavizado"])
        self.margen.poner(opciones["margen"])
        self.derecho.setChecked(opciones["clic_derecho"])
        self.scroll.setChecked(opciones["scroll"])
        for control, clave in ((self.suavizado, "suavizado"), (self.margen, "margen")):
            control.cambiado.connect(lambda v, c=clave: self._poner(c, v))
        for control, clave in ((self.derecho, "clic_derecho"), (self.scroll, "scroll")):
            control.toggled.connect(lambda v, c=clave: self._poner(c, v))
        self.monitor.currentIndexChanged.connect(self._poner_monitor)
        self.pulsar.poner(opciones["pellizco_pulsar"])
        self.soltar.poner(opciones["pellizco_soltar"])
        self.pulsar.cambiado.connect(lambda v: self._poner("pellizco_pulsar", v))
        self.soltar.cambiado.connect(lambda v: self._poner("pellizco_soltar", v))
        self.calibrando_pellizco = False
        self.calibrando = False
        self.mostrar_activo(False)
        self.listar_pantallas()
        self.mostrar_zona()

    def showEvent(self, e):
        super().showEvent(e)
        self.listar_pantallas()   # se puede haber conectado o quitado un monitor

    def listar_pantallas(self):
        self.monitor.blockSignals(True)
        self.monitor.clear()
        principal = QGuiApplication.primaryScreen()
        elegido = self.config["modo_pantalla"].get("monitor", "")
        for i, pantalla in enumerate(QGuiApplication.screens()):
            texto = tr("Pantalla {descripcion}", descripcion=pantallas.descripcion(pantalla, i + 1))
            if pantalla is principal:
                texto += " · " + tr("principal")
            self.monitor.addItem(texto, "" if pantalla is principal else pantalla.name())
        indice = self.monitor.findData(elegido)
        self.monitor.setCurrentIndex(indice if indice >= 0 else 0)
        self.monitor.setEnabled(self.monitor.count() > 1)
        self.monitor.blockSignals(False)

    def _poner_monitor(self):
        self._poner("monitor", self.monitor.currentData() or "")
        self.opciones_cambiadas.emit()

    def _poner(self, clave, valor):
        self.config["modo_pantalla"][clave] = valor
        self.cambiado.emit()

    def _pulsar_calibrar(self):
        if self.calibrando:
            self.cancelar_calibracion.emit()
        else:
            self.calibrar.emit()

    def _pulsar_calibrar_pellizco(self):
        if self.calibrando_pellizco:
            self.cancelar_pellizco.emit()
        else:
            self.calibrar_pellizco.emit()

    def _pellizco_recomendado(self):
        from nucleo.config import POR_DEFECTO
        for control, clave in ((self.pulsar, "pellizco_pulsar"), (self.soltar, "pellizco_soltar")):
            control.poner(POR_DEFECTO["modo_pantalla"][clave])
            self._poner(clave, POR_DEFECTO["modo_pantalla"][clave])

    def mostrar_pellizco(self, estado):
        """Lo que va pasando con la calibración del pellizco (lo avisa el modo pantalla)."""
        self.calibrando_pellizco = estado == "midiendo"
        self.boton_pellizco.setText(tr("Cancelar") if self.calibrando_pellizco else tr("Calibrar el pellizco"))
        op = self.config["modo_pantalla"]
        textos = {
            "midiendo": tr("Calibrando… sigue las indicaciones que aparecen arriba en la pantalla."),
            "terminado": tr("Listo: clic por debajo de {a} y soltar por encima de {b}.",
                            a=f"{op['pellizco_pulsar']:.2f}", b=f"{op['pellizco_soltar']:.2f}"),
            "fallido": tr("No se notaba la diferencia entre los dedos separados y juntos. Prueba otra vez "
                          "separándolos más."),
            "cancelado": tr("Calibración cancelada: siguen los valores de antes."),
        }
        self.texto_pellizco.setText(textos.get(estado, ""))
        if estado == "terminado":
            self.pulsar.poner(op["pellizco_pulsar"])
            self.soltar.poner(op["pellizco_soltar"])
            self.cambiado.emit()

    def _quitar_zona(self):
        self._poner("zona", None)
        self.mostrar_zona()

    def mostrar_calibracion(self, estado):
        """Lo que va pasando con la calibración (lo avisa el modo pantalla)."""
        self.calibrando = estado == "marcando"
        self.boton_calibrar.setText(tr("Cancelar la calibración") if self.calibrando else tr("Calibrar el área"))
        if estado == "terminado":
            self.cambiado.emit()
        self.mostrar_zona(tr("Calibración cancelada: sigue el área de antes.") if estado == "cancelado" else None)

    def mostrar_zona(self, aviso=None):
        zona = self.config["modo_pantalla"].get("zona")
        if self.calibrando:
            texto = tr("Calibrando… sigue las indicaciones que aparecen arriba en la pantalla.")
        elif aviso:
            texto = aviso
        elif zona:
            x0, y0, x1, y1 = (f"{v:.0%}" for v in zona)
            texto = tr("Área calibrada: del {x0} al {x1} de ancho y del {y0} al {y1} de alto de la cámara.",
                       x0=x0, x1=x1, y0=y0, y1=y1)
        else:
            texto = tr("Área automática (según el margen).")
        self.texto_zona.setText(texto)
        self.boton_zona.setEnabled(bool(zona) and not self.calibrando)

    def mostrar_activo(self, activo):
        self.boton.setText(tr("Salir del modo pantalla") if activo else tr("Activar el modo pantalla"))
        self.boton.setObjectName("boton_peligro" if activo else "boton_principal")
        self.boton.poner_icono("x" if activo else "mouse-pointer-2")
        self.boton.style().unpolish(self.boton)
        self.boton.style().polish(self.boton)
        atajos = self.config["atajos"]
        self.ayuda_atajo.setText(tr("Atajos: {modo} para entrar y salir; {mano} para mostrar u ocultar la mano.",
                                    modo=legible(atajos["modo_pantalla"]), mano=legible(atajos["mostrar_mano"])))
