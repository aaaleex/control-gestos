"""Superposición del modo pantalla en TODOS los monitores.

Hay una ventana transparente por monitor (sin marco, siempre encima, sin icono en la barra
de tareas, sin robar el foco y que los clics atraviesan), cada una con el escalado de su
pantalla. Todas dibujan la misma «escena», calculada una vez por fotograma en píxeles REALES
del escritorio (los del ratón): la mano, el puntero y la estela. Cada ventana pinta solo lo
que cae en su monitor; si la mano cruza el borde entre dos, se ve la mitad en cada uno.

Fluidez sin gastar: la escena se recalcula a la frecuencia del monitor más rápido solo
mientras algo se mueve, y cada ventana repinta solo el recuadro que cambia. Oculta, no
gasta nada (ni dibujo ni captura del escritorio).
"""
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from interfaz import cristal_gpu
from interfaz.componentes.esqueleto import opacidad_final
from interfaz.idioma import tr
from interfaz.mano_proyectada import caja_mano, pintar_estela, pintar_recorte
from interfaz.puntero_pellizco import (DURACION_ONDA, caja_puntero, opacidad_hilo, pintar_hilo, pintar_puntero,
                                      radio_anillo)
from interfaz.tema.estado import TEMA
from motor.escritorio import contiene
from motor.liquido import MovimientoLiquido, calidad_elegida
from motor.modo_pantalla import ANCLA
from motor.proyeccion import Estela
from motor.seguimiento import Interpolador
from nucleo import tema_cristal
from sistema.atajos import legible

MARGEN_SUCIO = 24            # píxeles de más al repintar el recuadro de la mano
DURACION_CAMBIO = 0.6        # segundos que dura el destello al cambiar de monitor (modo «seguir»)


def _rect_local(r, monitor, escala):
    """Rectángulo en píxeles reales -> píxeles lógicos de la ventana de ese monitor."""
    return QRectF((r.x() - monitor["x"]) / escala, (r.y() - monitor["y"]) / escala,
                  r.width() / escala, r.height() / escala)


class Escena(QObject):
    """Lo que se ve en el modo pantalla, en píxeles reales; lo pintan las Superposiciones."""
    captura_cambiada = Signal(bool)   # la captura del escritorio empieza o termina (para avisar)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.proyector = None     # motor/escritorio.Proyector (lo pone ModoPantalla)
        self.interpolador = Interpolador()
        self.estela = Estela()
        self.recorte = None       # {"mano", "imagen", "rect", "ancla", "aspecto"} (estilo «real»)
        self.calibracion = None   # estado del Calibrador mientras se calibra la zona
        self.calib_pellizco = None   # estado del CalibradorPellizco
        self.mensaje = None       # (texto, hasta)
        self.cursor = None        # (x, y) reales del puntero (donde se hace clic)
        self.cursor_visto = None  # el que se dibuja: alcanza al de verdad con suavidad
        self.hay_mano = False
        self.estado = "sin_mano"
        self.cercania = 0.0       # 0-1: cuánto falta para el clic
        self.apertura = 1.0       # distancia normalizada entre pulgar e índice
        self.pulso = None         # instante del último pellizco (onda y destello)
        self.calidad_mano = None  # motor/calidad_mano.evaluar() de la última lectura
        self.manos = []           # [(puntos reales, esqueleto, monitor)]
        self.recorrido = []       # estela [(x, y, vida)]
        self.escala_ui = 1.0      # escalado del monitor de la mano (puntero del mismo tamaño en todos)
        self.fondo_claro = False  # ¿el fondo de escritorio es claro? (el cristal se adapta)
        self.superposiciones = {}  # nombre del monitor -> Superposicion
        self.gpu = cristal_gpu.CapaCristalGPU() if cristal_gpu.disponible() else None
        self.usando_gpu = False
        self.monitor_gpu = None
        self.calidad = "bajo"
        self.pintados = 0         # (diagnóstico)
        self._liquido = {}
        self._ultimo_paso = None
        self._sucio_anterior = QRectF()
        self._temporizador = QTimer(self)
        self._temporizador.setTimerType(Qt.PreciseTimer)
        self._temporizador.timeout.connect(self._paso)

    # ---------- Opciones ----------

    def opciones(self):
        return self.config["modo_pantalla"]

    def color(self):
        return QColor(self.opciones().get("tinte") or TEMA.acento)

    def opciones_puntero(self):
        return self.opciones().get("puntero", {})

    def color_puntero(self):
        return QColor(self.opciones_puntero().get("color") or self.color())

    # ---------- Mostrar y ocultar ----------

    def mostrar(self, monitores):
        """Una ventana por monitor (las de monitores que ya no están se cierran)."""
        from sistema.pantallas import qscreen
        self.fondo_claro = fondo_es_claro()
        nombres = {m["nombre"] for m in monitores}
        for nombre in list(self.superposiciones):
            if nombre not in nombres:
                self.superposiciones.pop(nombre).cerrar()
        hz = 60
        for m in monitores:
            pantalla = qscreen(m["nombre"])
            if pantalla is None:
                continue
            hz = max(hz, pantalla.refreshRate() or 60)
            s = self.superposiciones.get(m["nombre"])
            if s is None:
                s = self.superposiciones[m["nombre"]] = Superposicion(self, m)
            s.monitor = m
            s.mostrar(pantalla)
        self._temporizador.setInterval(max(4, int(1000 / max(30, min(hz, 240)))))
        self.despertar()

    def visible(self):
        return any(s.isVisible() for s in self.superposiciones.values())

    def ocultar(self):
        for s in self.superposiciones.values():
            s.hide()
        self._temporizador.stop()
        if self.gpu is not None:
            self.gpu.ocultar()   # sin captura ni dibujo mientras está oculta
        self.usando_gpu, self.monitor_gpu = False, None
        self._liquido, self._ultimo_paso = {}, None
        self._avisar_captura()
        self.interpolador.vaciar()
        self.estela.vaciar()
        self.recorte = None
        self.manos, self.recorrido = [], []
        for s in self.superposiciones.values():
            s.cache.vaciar()

    def cerrar(self):
        self.ocultar()
        for s in self.superposiciones.values():
            s.cerrar()
        self.superposiciones = {}

    def poner_esqueletos(self, esqueletos):
        self.interpolador.anadir(esqueletos, time.monotonic())
        self.despertar()

    def avisar(self, texto, segundos=1.6):
        self.mensaje = (texto, time.monotonic() + segundos)
        self.despertar()

    def pellizco(self):
        self.pulso = time.monotonic()
        self.despertar()

    def despertar(self):
        if self.visible() and not self._temporizador.isActive():
            self._temporizador.start()

    # ---------- Cada fotograma ----------

    def monitor_principal(self):
        """Donde va la píldora de avisos: el monitor de la mano, el del puntero o el elegido."""
        if self.manos:
            return self.manos[0][2]
        if self.cursor and self.proyector is not None:
            return self.proyector.monitor_en(*self.cursor)
        return self.proyector.elegido() if self.proyector is not None else None

    def _paso(self):
        ahora = time.monotonic()
        op = self.opciones()
        if self.proyector is None:
            return
        self.manos = []
        for e in self.interpolador.en(ahora):
            pts, monitor = self.proyector.proyectar(e["puntos"], e.get("aspecto", 16 / 9), e["mano"])
            self.manos.append((pts, e, monitor))
        if self.manos:
            self.escala_ui = self.manos[0][2].get("escala", 1.0)
        dt = ahora - self._ultimo_paso if self._ultimo_paso is not None else 0.0
        self._ultimo_paso = ahora
        self._movimiento_liquido(op, dt)
        self._actualizar_gpu(op, ahora)
        # Estela de la punta del índice (sin animaciones, no hay estela)
        if op["estela"] and TEMA.animaciones and self.manos:
            punta = self.manos[0][0][8]
            self.estela.anadir(ahora, punta[0], punta[1])
        elif not self.manos or not op["estela"]:
            self.estela.vaciar()
        self.recorrido = self.estela.recorrido(ahora) if op["estela"] and TEMA.animaciones else []
        if self.mensaje and ahora > self.mensaje[1]:
            self.mensaje = None
        # El puntero dibujado alcanza al de verdad en ~1 fotograma de la cámara (sin saltos)
        moviendo_puntero = False
        if self.cursor is None:
            self.cursor_visto = None
        elif self.cursor_visto is None or abs(self.cursor[0] - self.cursor_visto[0]) + \
                abs(self.cursor[1] - self.cursor_visto[1]) > 600:   # salto de monitor: sin estela
            self.cursor_visto = self.cursor
        else:
            (vx, vy), (cx, cy) = self.cursor_visto, self.cursor
            f = min(1.0, (self._temporizador.interval() / 1000) / (1 / 30))
            self.cursor_visto = (vx + (cx - vx) * f, vy + (cy - vy) * f)
            moviendo_puntero = abs(cx - vx) + abs(cy - vy) > 0.5
        animando_pulso = self.pulso is not None and ahora - self.pulso < DURACION_ONDA + 0.05
        cambio = self.proyector.cambio
        animando_cambio = cambio is not None and ahora - cambio[2] < DURACION_CAMBIO

        # Recuadro que cambia (en píxeles reales)
        sucio = QRectF()
        for pts, _, _ in self.manos:
            sucio = sucio.united(caja_mano(pts, MARGEN_SUCIO + 20))
        for x, y, _ in self.recorrido:
            sucio = sucio.united(QRectF(x - 20, y - 20, 40, 40))
        tamano = self.opciones_puntero().get("tamano", 1.0) * self.escala_ui
        for punto in (self.cursor, self.cursor_visto):
            if punto:
                sucio = sucio.united(caja_puntero(punto[0], punto[1], tamano))
        todo = bool(self.calibracion or self.calib_pellizco or animando_cambio)
        for s in self.superposiciones.values():
            s.refrescar(sucio.united(self._sucio_anterior), todo)
        self._sucio_anterior = sucio
        if not self.interpolador.animando(ahora) and not self.recorrido and not self.calibracion \
                and not self.calib_pellizco and not self.mensaje and not moviendo_puntero \
                and not animando_pulso and not animando_cambio:
            self._temporizador.stop()   # quieto: no gasta hasta que llegue algo nuevo

    def _movimiento_liquido(self, op, dt):
        """Retardo líquido de la mano de cristal (muy leve, configurable)."""
        material = self.config["cristal"]["material"]
        if op["estilo"] != "cristal" or material["retardo"] <= 0 or not TEMA.animaciones:
            self._liquido = {}
            return
        vistas = set()
        for i, (pts, esqueleto, monitor) in enumerate(self.manos):
            mano = esqueleto["mano"]
            vistas.add(mano)
            movimiento = self._liquido.setdefault(mano, MovimientoLiquido())
            self.manos[i] = (movimiento.aplicar(pts, dt, material["retardo"], material["estiramiento"]),
                             esqueleto, monitor)
        for mano in set(self._liquido) - vistas:
            del self._liquido[mano]

    def _actualizar_gpu(self, op, ahora):
        """Mano de cristal con refracción (calidad media o alta): la capa por GPU del monitor
        donde está la mano. Si la mano cruza a otro, la capa se va con ella."""
        if self.gpu is None:
            self.usando_gpu, self.calidad = False, "bajo"
            return
        material = self.config["cristal"]["material"]
        self.calidad = calidad_elegida(material["calidad"], self.gpu.calidad_auto, TEMA.reducida)
        monitor = self.manos[0][2] if self.manos else self.monitor_gpu
        quiere = op["estilo"] == "cristal" and op.get("refraccion", False) and self.calidad != "bajo" \
            and self.visible() and monitor is not None
        if quiere and (not self.gpu.visible or monitor is not self.monitor_gpu):
            from sistema.pantallas import qscreen
            self.gpu.ocultar()
            pantalla = qscreen(monitor["nombre"])
            quiere = pantalla is not None and self.gpu.mostrar(pantalla, material["captura"])
            self.monitor_gpu = monitor if quiere else None
            for s in self.superposiciones.values():
                s.raise_()   # el puntero y la píldora, por encima del cristal
        elif not quiere and self.gpu.visible:
            self.gpu.ocultar()
            self.monitor_gpu = None
        if quiere and self.gpu.capturando != material["captura"]:
            self.gpu.poner_captura(material["captura"])
        self.usando_gpu = quiere
        self._avisar_captura()
        if quiere:
            from interfaz.tema.fondo_pantalla import color_fondo
            fondo = color_fondo() if material["origen"] == "adaptativo" else None
            tinte = tema_cristal.colores(material, TEMA.modo, ahora, fondo)["mano"]
            m = self.monitor_gpu
            esc = m.get("escala", 1.0)
            locales = [(e["mano"], [((x - m["x"]) / esc, (y - m["y"]) / esc, z) for x, y, z in pts])
                       for pts, e, _ in self.manos]
            opacidades = [op["opacidad"] * opacidad_final(e["opacidad"], e.get("confianza", 1.0))
                          for _, e, _ in self.manos]
            self.gpu.pintar(locales, material, self.calidad, tinte, opacidades)

    def _avisar_captura(self):
        capturando = bool(self.gpu is not None and self.gpu.capturando)
        if capturando != getattr(self, "_capturando_avisado", False):
            self._capturando_avisado = capturando
            self.captura_cambiada.emit(capturando)

    # ---------- Textos ----------

    def texto_aviso(self):
        if self.mensaje:
            return self.mensaje[0]
        if self.calib_pellizco:
            if self.calib_pellizco["paso"] == "abrir":
                return tr("Pellizco 1/2: abre la mano, con el pulgar y el índice bien separados, y mantenla quieta")
            return tr("Pellizco 2/2: pellizca como para hacer clic y vuelve a abrir ({n}/{total})",
                      n=self.calib_pellizco.get("hechos", 0), total=self.calib_pellizco.get("total", 3))
        if self.calibracion:
            textos = {"arriba_izquierda": tr("la esquina de arriba a la izquierda"),
                      "arriba_derecha": tr("la esquina de arriba a la derecha"),
                      "abajo_derecha": tr("la esquina de abajo a la derecha"),
                      "abajo_izquierda": tr("la esquina de abajo a la izquierda")}
            return tr("Calibrar {n}/{total}: lleva la mano, cómoda, a {esquina} y mantenla quieta",
                      n=self.calibracion["paso"] + 1, total=self.calibracion.get("total", 4),
                      esquina=textos[self.calibracion["esquina"]])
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
        texto = tr(textos.get(self.estado if self.hay_mano else "sin_mano", ""))
        calidad = self.calidad_mano
        if calidad and self.hay_mano:
            if calidad["cortada"]:
                texto = tr("La mano se sale de la imagen: apártala un poco del borde")
            elif calidad["distancia"] == "cerca":
                texto = tr("Demasiado cerca de la cámara")
            elif calidad["distancia"] == "lejos":
                texto = tr("Demasiado lejos de la cámara")
        texto += "     " + tr("{atajo} para salir", atajo=atajo)
        if self.gpu is not None and self.gpu.capturando:
            # Privacidad: se avisa siempre que se está capturando lo de detrás de la mano
            texto += "     ◉ " + tr("Captura del escritorio activa (solo en memoria)")
        return texto


class Superposicion(QWidget):
    """La ventana de un monitor. Dibuja la escena en píxeles reales con la escala de su
    pantalla: así encaja con la de al lado aunque tengan escalados distintos."""

    def __init__(self, escena, monitor):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.escena = escena
        self.monitor = monitor
        from interfaz.mano_estilos import Cache
        self.cache = Cache()   # la mano ya pintada (se repinta como mucho a 30 fps)
        self._pildora_anterior = QRectF()

    def mostrar(self, pantalla):
        self.setGeometry(pantalla.geometry())
        if self.windowHandle() is not None:
            self.windowHandle().setScreen(pantalla)
        self.show()
        # El cristal no debe verse a sí mismo (ni el puntero ni la píldora) en la captura
        from sistema.captura_escritorio import excluir_de_captura
        excluir_de_captura(self.winId())

    def cerrar(self):
        self.hide()
        self.deleteLater()

    @property
    def escala(self):
        """Píxeles reales por píxel lógico de esta ventana."""
        return self.monitor["ancho"] / max(1, self.width())

    def es_principal(self):
        principal = self.escena.monitor_principal()
        return principal is not None and principal["nombre"] == self.monitor["nombre"]

    def refrescar(self, sucio_real, todo=False):
        if not self.isVisible():
            return
        if todo:
            self.update()
            return
        local = _rect_local(sucio_real, self.monitor, self.escala)
        pildora = self.rect_pildora() if self.es_principal() else QRectF()
        zona = local.united(pildora.adjusted(-8, -8, 8, 12)).united(self._pildora_anterior)
        self._pildora_anterior = pildora.adjusted(-8, -8, 8, 12)
        if zona.intersects(QRectF(self.rect())):
            self.update(zona.toAlignedRect())

    # ---------- Pintar ----------

    def paintEvent(self, evento):
        e = self.escena
        e.pintados += 1
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if e.calibracion or e.calib_pellizco:
            p.fillRect(self.rect(), QColor(0, 0, 0, 60))
        # Todo lo de la escena, en píxeles reales del escritorio
        p.save()
        p.scale(1 / self.escala, 1 / self.escala)
        p.translate(-self.monitor["x"], -self.monitor["y"])
        self._pintar_escena(p)
        p.restore()
        if e.calib_pellizco and self.es_principal():
            self._pintar_calibracion_pellizco(p)
        self._pintar_cambio_monitor(p)
        if self.es_principal():
            self._pintar_aviso(p)
        p.end()

    def _visible_aqui(self, caja):
        m = self.monitor
        return caja.intersects(QRectF(m["x"], m["y"], m["ancho"], m["alto"]))

    def _pintar_escena(self, p):
        e = self.escena
        op = e.opciones()
        color = e.color()
        if e.calibracion:
            self._pintar_calibracion(p)
        if e.recorrido:
            pts0 = e.manos[0][0] if e.manos else None
            palma = max(10.0, abs(pts0[17][0] - pts0[5][0])) if pts0 else 30
            pintar_estela(p, e.recorrido, color, 0.0 if TEMA.reducida else op["brillo"], grosor=palma * 0.22)
        for pts, esqueleto, _monitor in e.manos:
            if not self._visible_aqui(caja_mano(pts, 30)):
                continue
            p.setOpacity(op["opacidad"] * opacidad_final(esqueleto["opacidad"], esqueleto.get("confianza", 1.0)))
            if op["estilo"] == "real" and self._pintar_recorte(p, pts, esqueleto):
                continue
            if op["estilo"] == "cristal" and e.usando_gpu:
                continue   # la pinta la capa por GPU, justo debajo
            dibujar_mano(p, pts, esqueleto, op, color, self.cache, e.fondo_claro)
        p.setOpacity(1.0)
        if e.cursor_visto and e.hay_mano and not e.calibracion and not e.calib_pellizco:
            if self._visible_aqui(caja_puntero(e.cursor_visto[0], e.cursor_visto[1], 2.0)):
                self._pintar_puntero(p)

    def _pintar_recorte(self, p, pts, esqueleto):
        """Mano real recortada, en el sitio de la mano proyectada. False si no hay recorte."""
        e = self.escena
        r = e.recorte
        if not r or r["mano"] != esqueleto["mano"] or e.proyector is None:
            return False
        escala = e.proyector._escalas.get(esqueleto["mano"])
        if not escala:
            return False
        ax, ay = r["ancla"]
        cx, cy = pts[ANCLA][0], pts[ANCLA][1]
        x0, y0, x1, y1 = r["rect"]
        izquierda = cx + (x0 - ax) * r["aspecto"] * escala
        derecha = cx + (x1 - ax) * r["aspecto"] * escala
        imagen = r["imagen"]
        if not e.opciones()["espejo"]:   # al revés que en un espejo: se voltea alrededor del nudillo
            izquierda, derecha = 2 * cx - derecha, 2 * cx - izquierda
            imagen = imagen.mirrored(True, False)
        destino = QRectF(izquierda, cy + (y0 - ay) * escala, derecha - izquierda, (y1 - y0) * escala)
        pintar_recorte(p, imagen, destino)
        return True

    def _pintar_calibracion(self, p):
        """Las cuatro dianas (en los rincones del escritorio que cubre la cámara): la que toca,
        con su progreso; las ya marcadas, rellenas."""
        e = self.escena
        estado = e.calibracion
        lienzo = e.proyector.lienzo()
        m = 0.07
        posiciones = {"arriba_izquierda": (m, m), "arriba_derecha": (1 - m, m),
                      "abajo_derecha": (1 - m, 1 - m), "abajo_izquierda": (m, 1 - m)}
        color = e.color()
        esc = e.escala_ui
        for i, (nombre, (u, v)) in enumerate(posiciones.items()):
            x, y, _ = lienzo.a_real(u, v)
            centro = QPointF(x, y)
            actual = nombre == estado["esquina"] and estado["estado"] == "marcando"
            hecha = i < estado["paso"]
            if not (actual or hecha):
                p.setPen(QPen(QColor(255, 255, 255, 90), 2 * esc))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(centro, 18 * esc, 18 * esc)
                continue
            p.setPen(QPen(QColor(255, 255, 255, 230), 3 * esc))
            p.setBrush(QColor(color) if hecha else QColor(255, 255, 255, 40))
            p.drawEllipse(centro, 34 * esc, 34 * esc)
            if actual:
                p.setBrush(QColor(color))
                p.setPen(Qt.NoPen)
                p.drawEllipse(centro, 6 * esc, 6 * esc)
                if estado["progreso"] > 0:
                    r = 44 * esc
                    p.setPen(QPen(color, 6 * esc, Qt.SolidLine, Qt.RoundCap))
                    p.setBrush(Qt.NoBrush)
                    p.drawArc(QRectF(x - r, y - r, 2 * r, 2 * r), 90 * 16, int(-360 * 16 * estado["progreso"]))

    def _pintar_puntero(self, p):
        """Aro entre el pulgar y el índice que se cierra al juntar los dedos y se llena al hacer
        clic; flechas al hacer scroll; «‖» en pausa. Mismo tamaño real en todos los monitores."""
        e = self.escena
        x, y = e.cursor_visto
        centro = QPointF(x, y)
        esc = e.escala_ui
        blanco = QColor(255, 255, 255, 235)
        sombra = QColor(0, 0, 0, 70)
        if e.estado == "pausa":
            p.setPen(QPen(QColor(255, 255, 255, 150), 2.5 * esc))
            p.setBrush(QColor(60, 60, 67, 110))
            p.drawEllipse(centro, 20 * esc, 20 * esc)
            p.setPen(QPen(blanco, 3 * esc, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x - 5 * esc, y - 7 * esc), QPointF(x - 5 * esc, y + 7 * esc))
            p.drawLine(QPointF(x + 5 * esc, y - 7 * esc), QPointF(x + 5 * esc, y + 7 * esc))
            return
        if e.estado == "scroll":
            for pluma in (QPen(sombra, 6 * esc, Qt.SolidLine, Qt.RoundCap), QPen(blanco, 3.5 * esc, Qt.SolidLine, Qt.RoundCap)):
                p.setPen(pluma)
                for signo in (-1, 1):
                    p.drawLine(QPointF(x, y + signo * 8 * esc), QPointF(x, y + signo * 24 * esc))
                    p.drawLine(QPointF(x, y + signo * 24 * esc), QPointF(x - 7 * esc, y + signo * 17 * esc))
                    p.drawLine(QPointF(x, y + signo * 24 * esc), QPointF(x + 7 * esc, y + signo * 17 * esc))
            return
        op = e.opciones_puntero()
        brillo = 0.0 if TEMA.reducida else op.get("brillo", 0.6)
        color = e.color_puntero()
        if op.get("hilo", True) and e.manos and e.estado != "arrastrando":
            pts = e.manos[0][0]
            pintar_hilo(p, pts[4], pts[8], color, brillo, opacidad_hilo(e.cercania))
        desde = time.monotonic() - e.pulso if e.pulso is not None else None
        pintar_puntero(p, x, y, color, e.apertura, e.cercania, e.estado in ("pulsado", "arrastrando"),
                       desde, op.get("forma", "anillo"), op.get("tamano", 1.0) * esc, brillo, TEMA.animaciones)

    def _pintar_calibracion_pellizco(self, p):
        """En el centro: el anillo con la apertura de ahora y el progreso del paso."""
        e = self.escena
        estado = e.calib_pellizco
        x, y = self.width() / 2, self.height() / 2
        color = e.color_puntero()
        pintar_puntero(p, x, y, color, e.apertura, 0.0, False, None, "anillo", 3.0, 0.6, TEMA.animaciones)
        if estado["progreso"] > 0:
            r = radio_anillo(e.apertura, 0.0, 3.0) + 16
            p.setPen(QPen(color, 6, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(x - r, y - r, 2 * r, 2 * r), 90 * 16, int(-360 * 16 * estado["progreso"]))

    def _pintar_cambio_monitor(self, p):
        """Modo «seguir»: al pasar a este monitor, un borde de luz que se desvanece."""
        e = self.escena
        cambio = e.proyector.cambio if e.proyector is not None else None
        if not cambio or cambio[1]["nombre"] != self.monitor["nombre"]:
            return
        t = (time.monotonic() - cambio[2]) / DURACION_CAMBIO
        if not 0 <= t < 1:
            return
        color = QColor(e.color())
        color.setAlphaF(0.55 * (1 - t))
        p.setPen(QPen(color, 6))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(3, 3, -3, -3), 12, 12)

    def rect_pildora(self):
        fuente = QFont("Segoe UI Variable Text", 11, QFont.DemiBold)
        ancho = QFontMetrics(fuente).horizontalAdvance(self.escena.texto_aviso()) + 48
        # Arriba; si la mano o el puntero andan por arriba, abajo (para no taparlos)
        arriba = True
        punto = self.escena.cursor_visto
        if punto is not None:
            y_local = (punto[1] - self.monitor["y"]) / self.escala
            arriba = y_local > self.height() * 0.2
        y = 16 if arriba else self.height() - 56 - 48   # encima de la barra de tareas
        return QRectF((self.width() - ancho) / 2, y, ancho, 40)

    def _pintar_aviso(self, p):
        """Píldora arriba: qué está pasando y cómo salir."""
        e = self.escena
        texto = e.texto_aviso()
        p.setFont(QFont("Segoe UI Variable Text", 11, QFont.DemiBold))
        caja = self.rect_pildora()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))  # sombra suave
        p.drawRoundedRect(caja.translated(0, 3), 20, 20)
        fondo = QLinearGradient(caja.topLeft(), caja.bottomLeft())
        fondo.setColorAt(0, QColor(255, 255, 255, 240))
        fondo.setColorAt(1, QColor(246, 247, 250, 225))
        p.setBrush(fondo)
        p.setPen(QPen(QColor(0, 0, 0, 25), 1))
        p.drawRoundedRect(caja, 20, 20)
        acento = e.color().name()
        colores = {"pulsado": acento, "arrastrando": acento, "pausa": "#8e8e93", "scroll": "#5e5ce6",
                   "apuntando": "#ff9f0a"}
        punto = acento if (e.calibracion or e.calib_pellizco or e.mensaje) else (
            colores.get(e.estado, "#34c759") if e.hay_mano else "#ff3b30")
        if e.calidad_mano and e.hay_mano and not e.calidad_mano["fiable"]:
            punto = "#ff9f0a"
        p.setBrush(QColor(punto))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(caja.left() + 22, caja.center().y()), 5, 5)
        p.setPen(QColor("#1d1d1f"))
        p.drawText(caja.adjusted(18, 0, 0, 0), Qt.AlignCenter, texto)


def dibujar_mano(p, pts, esqueleto, op, color, cache, fondo_claro=False):
    """La mano en el estilo elegido (pts en píxeles reales). Los estilos están en
    interfaz/mano_estilos.py (cristal, contorno, silueta) y interfaz/esqueleto_estilos.py."""
    from interfaz.mano_proyectada import pintar_mano
    pintar_mano(p, pts, op["estilo"], op, color, TEMA.reducida, cache, esqueleto["mano"], time.monotonic(),
                fondo_claro)


def fondo_es_claro():
    """¿El fondo de escritorio es claro? (por su color medio; sin imagen, según el tema)."""
    from interfaz.tema.fondo_pantalla import color_fondo
    from nucleo.tema_cristal import luminancia
    color = color_fondo()
    if color:
        return luminancia(color) > 0.35
    return TEMA.modo == "claro"
