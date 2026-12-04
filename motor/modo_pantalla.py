"""Modo pantalla (experimental): la mano mueve el puntero y pellizcar hace clic.

- El puntero está en el punto de contacto entre las YEMAS del pulgar y el índice: justo
  donde pellizcas. Se proyecta igual que la mano de la superposición (desde el nudillo del
  índice, con la misma escala), así que coincide con la mano dibujada.
- Solo se usa una zona de la cámara (calibrable), repartida entre los monitores
  (motor/escritorio.py): no hace falta llegar a los bordes de la imagen.
- Filtro 1€ en coordenadas de la cámara: muy suave con la mano casi quieta (precisión) y
  sin retraso al moverla rápido.
- El pellizco lo decide motor/pellizco.py: medido en 3D entre las yemas, con fuerza
  continua, estados con histéresis y descartes (puño, mano de canto, poca confianza,
  temblor). Al ir juntando los dedos el puntero va cada vez más despacio, y al confirmar
  el pellizco se congela hasta que la mano se mueve de verdad (así un clic no se convierte
  en un pequeño arrastre). Tras soltar sigue quieto un momento (doble clic).
- Pulgar + corazón: clic derecho.
- Índice y corazón estirados (los demás cerrados): scroll tipo "joystick": cuanto más
  subes o bajas la mano desde donde empezaste, más rápido.
- Puño mantenido: pausa (el puntero se queda quieto; abre la mano para seguir).
- Si la mano se pierde un instante (< 0,3 s) no pasa nada: no se suelta un arrastre y el
  puntero sigue un poco con la velocidad que llevaba.

No sabe nada de Qt ni del ratón: recibe lecturas de la mano y devuelve "eventos"
que la interfaz convierte en movimientos y clics. Así se puede probar sin cámara.
"""
import math

from motor.pellizco import CalibradorPellizco, Estabilizador, Pellizco, distancia_yemas, punto_contacto  # noqa: F401
from motor.caracteristicas import estado_dedos, tamano_mano

APERTURA_MAXIMA = 1.1    # dedos bien separados (para dibujar el anillo)
ZONA_MUERTA_ARRASTRE = 14   # píxeles que hay que mover la mano pulsada para empezar a arrastrar
QUIETO_TRAS_SOLTAR = 0.25   # segundos con el puntero quieto tras un clic (permite doble clic)
ESPERA_CLIC_DERECHO = 0.6
GRACIA_SIN_MANO = 0.3       # segundos sin mano que se toleran
TIEMPO_POSE = 0.12          # el gesto de scroll / pausa tiene que mantenerse esto
TIEMPO_PAUSA = 0.35
ZONA_MUERTA_SCROLL = 0.03   # (fracción de la imagen) movimiento que no hace scroll
VELOCIDAD_SCROLL = 70       # muescas por segundo por cada unidad (imagen) de desplazamiento

ANCLA = 5  # nudillo (base) del índice


class FiltroUnEuro:
    """Filtro "One Euro": suaviza mucho cuando la mano va despacio (precisión) y poco
    cuando va rápido (sin retraso). Casiez, Roussel y Vogel, CHI 2012."""

    def __init__(self, corte_minimo=1.0, beta=0.01, corte_derivada=1.0):
        self.corte_minimo, self.beta, self.corte_derivada = corte_minimo, beta, corte_derivada
        self.valor = None
        self.derivada = 0.0
        self.tiempo = None

    @staticmethod
    def _alfa(corte, dt):
        tau = 1.0 / (2 * math.pi * corte)
        return 1.0 / (1.0 + tau / dt)

    def reiniciar(self):
        self.valor, self.derivada, self.tiempo = None, 0.0, None

    def filtrar(self, x, ahora):
        if self.valor is None:
            self.valor, self.tiempo = x, ahora
            return x
        dt = max(1e-3, ahora - self.tiempo)
        self.tiempo = ahora
        derivada = (x - self.valor) / dt
        a_d = self._alfa(self.corte_derivada, dt)
        self.derivada = a_d * derivada + (1 - a_d) * self.derivada
        corte = self.corte_minimo + self.beta * abs(self.derivada)
        a = self._alfa(corte, dt)
        self.valor = a * x + (1 - a) * self.valor
        return self.valor


def filtros_para(suavizado):
    """suavizado 0 (rápido, tembloroso) - 1 (muy suave). Coordenadas de la cámara (0-1).

    Ajuste según el procedimiento de Casiez: el corte mínimo quita el temblor con la mano
    quieta y beta quita el retraso al moverla rápido."""
    corte = 0.3 + 1.8 * (1 - suavizado)   # Hz (suavizado 0,5 -> 1,2 Hz)
    beta = 2.0 + 6.0 * (1 - suavizado)    # suavizado 0,5 -> 5
    return FiltroUnEuro(corte, beta), FiltroUnEuro(corte, beta)


def zona_util(margen):
    """Rectángulo (x0, y0, x1, y1) de la cámara que se estira a toda la pantalla. Un poco
    desplazado hacia arriba: abajo hace falta sitio para la muñeca y el brazo."""
    x0, x1 = margen, 1 - margen
    y0 = margen * 0.6
    y1 = max(y0 + 0.25, 1 - margen * 1.7)
    return x0, y0, x1, y1


ZONA_MINIMA = 0.15   # una zona calibrada más estrecha que esto (fracción de la imagen) no vale


def zona_activa(opciones):
    """(x0, y0, x1, y1) de la cámara que se estira a toda la pantalla: la calibrada (Modo
    pantalla → Calibrar) o, si no hay, la zona útil automática según el margen."""
    zona = opciones.get("zona")
    if zona and len(zona) == 4 and zona[2] - zona[0] >= ZONA_MINIMA and zona[3] - zona[1] >= ZONA_MINIMA:
        return tuple(zona)
    return zona_util(opciones["margen"])


def a_pantalla(x, y, ancho, alto, margen):
    """Coordenadas de la cámara (0-1, ya en espejo) -> píxeles de pantalla. `margen`: el
    margen de la zona útil automática, o directamente la zona (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = margen if isinstance(margen, tuple) else zona_util(margen)
    u = min(1.0, max(0.0, (x - x0) / (x1 - x0)))
    v = min(1.0, max(0.0, (y - y0) / (y1 - y0)))
    return u * (ancho - 1), v * (alto - 1)


def distancia_puntas(mundo, a, b):
    """Distancia entre dos puntos de la mano dividida por el tamaño de la mano (muñeca a
    base del corazón): no cambia aunque acerques o alejes la mano de la cámara."""
    return math.dist(mundo[a], mundo[b]) / tamano_mano(mundo)


class ControlPuntero:
    def __init__(self, proyector, alto=None, opciones=None):
        """`proyector`: motor/escritorio.Proyector (todos los monitores; coordenadas reales del
        escritorio). Por comodidad (pruebas), también ControlPuntero(ancho, alto, opciones):
        un solo monitor de ancho x alto en (0, 0)."""
        from motor.escritorio import Proyector
        if not isinstance(proyector, Proyector):
            ancho = proyector
            proyector = Proyector([{"nombre": "pantalla", "x": 0, "y": 0, "ancho": ancho, "alto": alto,
                                    "escala": 1.0, "principal": True}], opciones)
        self.proyector = proyector
        opciones = proyector.opciones if opciones is None else opciones
        self.opciones = opciones  # config["modo_pantalla"] (se lee cada vez: cambios al momento)
        monitor = proyector.elegido()
        ancho, alto = monitor["ancho"], monitor["alto"]
        self.suavizado_actual = opciones["suavizado"]
        self.filtro_x, self.filtro_y = filtros_para(self.suavizado_actual)
        self.filtro_px, self.filtro_py = filtros_para(self.suavizado_actual)   # punto del pellizco
        self.posicion = (monitor["x"] + ancho / 2, monitor["y"] + alto / 2)
        self.calidad = None        # motor/calidad_mano.evaluar() de la última lectura
        self.estado = "sin_mano"   # para la interfaz: moviendo, apuntando, pulsado, arrastrando, scroll, pausa
        self.cercania = 0.0        # 0-1: fuerza del pellizco (para dibujar el aro)
        self.apertura = APERTURA_MAXIMA   # distancia normalizada entre las yemas
        self.eventos_pellizco = []  # los del último fotograma (página «Probar pellizco»)
        self._reiniciar_estado()
        self.ultima_mano = None

    def _reiniciar_estado(self):
        self.pulsado = False
        self.arrastrando = False
        self.pellizco = Pellizco("indice", self.opciones)
        self.pellizco_corazon = Pellizco("corazon", self.opciones)   # clic derecho
        self.estabilizador = Estabilizador(ZONA_MUERTA_ARRASTRE)
        self.quieto_hasta = 0.0
        self.ultimo_clic_derecho = -10.0
        self.desde_pose = {}         # pose -> desde cuándo se mantiene
        self.scroll_origen = None
        self.scroll_resto = 0.0
        self.ultimo_tiempo = None
        self.velocidad = (0.0, 0.0)  # del puntero, para predecir un instante si se pierde la mano

    def reiniciar(self):
        """Fuera del modo o sin mano demasiado tiempo: soltar lo pulsado y empezar de cero."""
        eventos = [("soltar",)] if self.pulsado else []
        self._reiniciar_estado()
        for filtro in (self.filtro_x, self.filtro_y, self.filtro_px, self.filtro_py):
            filtro.reiniciar()
        self.estado = "sin_mano"
        self.cercania = 0.0
        return eventos

    # ---------- Utilidades ----------

    def _mantenida(self, pose, activa, ahora, tiempo):
        """¿La pose lleva al menos `tiempo` segundos seguidos?"""
        if not activa:
            self.desde_pose.pop(pose, None)
            return False
        self.desde_pose.setdefault(pose, ahora)
        return ahora - self.desde_pose[pose] >= tiempo

    def _soltar(self, ahora):
        self.pulsado = self.arrastrando = False
        self.quieto_hasta = ahora + QUIETO_TRAS_SOLTAR
        return ("soltar",)

    # ---------- Cada fotograma ----------

    def actualizar(self, lectura, ahora):
        """Devuelve una lista de eventos: ("mover", x, y), ("pulsar",), ("soltar",),
        ("clic_derecho",), ("scroll", muescas)."""
        # Lecturas en las que no se puede confiar (mano cortada por el borde, poca confianza):
        # como si la mano se hubiera ido un instante, para que no haya saltos ni clics
        if lectura is not None:
            from motor.calidad_mano import evaluar
            self.calidad = evaluar(lectura)
            if not self.calidad["fiable"]:
                lectura = None
        if lectura is None:
            return self._sin_mano(ahora)
        self.ultima_mano = ahora
        dt = ahora - self.ultimo_tiempo if self.ultimo_tiempo is not None else 0.033
        self.ultimo_tiempo = ahora
        if self.opciones["suavizado"] != self.suavizado_actual:  # cambiado en la interfaz
            self.suavizado_actual = self.opciones["suavizado"]
            self.filtro_x, self.filtro_y = filtros_para(self.suavizado_actual)
            self.filtro_px, self.filtro_py = filtros_para(self.suavizado_actual)

        puntos, mundo = lectura["puntos"], lectura["mundo"]
        dedos = estado_dedos(mundo)
        eventos = []

        # Posición del puntero (filtrada): el punto de contacto entre las YEMAS del pulgar y
        # el índice, colocado como en la mano proyectada (a partir del nudillo, también
        # filtrado; el nudillo filtrado sirve además para el scroll)
        fx = self.filtro_x.filtrar(puntos[ANCLA][0], ahora)
        fy = self.filtro_y.filtrar(puntos[ANCLA][1], ahora)
        cx, cy = punto_contacto(puntos)
        mx = self.filtro_px.filtrar(cx, ahora)
        my = self.filtro_py.filtrar(cy, ahora)
        destino = self.proyector.punto(puntos, (mx, my), lectura.get("aspecto", 16 / 9),
                                       lectura.get("mano", "derecha"), ancla=(fx, fy), ahora=ahora)

        # ¿Con qué dedo pellizca el pulgar? El más cercano (las puntas del índice y el corazón
        # están juntas: al tocar una con el pulgar, la otra también queda cerca)
        cercano = "indice" if distancia_puntas(mundo, 4, 8) <= distancia_puntas(mundo, 4, 12) else "corazon"
        d_indice = distancia_yemas(lectura, "indice")[0]
        self.eventos_pellizco = self.pellizco.actualizar(lectura, ahora, permitido=cercano == "indice")
        self.apertura = d_indice
        self.cercania = self.pellizco.fuerza if cercano == "indice" or self.pulsado else 0.0

        # --- Pausa: puño mantenido ---
        puno = all(dedos[d] == "cerrado" for d in ("indice", "corazon", "anular", "menique")) \
            and dedos["pulgar"] != "estirado"
        if not self.pulsado and self._mantenida("puno", puno, ahora, TIEMPO_PAUSA):
            self.estado = "pausa"
            self.scroll_origen = None
            return eventos
        if puno and not self.pulsado:
            return eventos  # cerrando la mano: no mover mientras tanto

        # --- Scroll: índice y corazón estirados, anular y meñique cerrados ---
        pose_scroll = (self.opciones.get("scroll", True) and not self.pulsado
                       and dedos["indice"] == "estirado" and dedos["corazon"] == "estirado"
                       and dedos["anular"] == "cerrado" and dedos["menique"] == "cerrado")
        if self._mantenida("scroll", pose_scroll, ahora, TIEMPO_POSE):
            self.estado = "scroll"
            if self.scroll_origen is None:
                self.scroll_origen, self.scroll_resto = fy, 0.0
            desplazamiento = self.scroll_origen - fy  # mano hacia arriba = scroll hacia arriba
            if abs(desplazamiento) > ZONA_MUERTA_SCROLL:
                velocidad = (abs(desplazamiento) - ZONA_MUERTA_SCROLL) * VELOCIDAD_SCROLL
                self.scroll_resto += math.copysign(velocidad * dt, desplazamiento)
                muescas = int(self.scroll_resto)
                if muescas:
                    eventos.append(("scroll", muescas))
                    self.scroll_resto -= muescas
            return eventos  # el puntero no se mueve mientras haces scroll
        self.scroll_origen = None

        # --- Clic derecho: pulgar + corazón (toque) ---
        derecho = self.pellizco_corazon.actualizar(lectura, ahora, permitido=cercano == "corazon")
        if self.opciones.get("clic_derecho", True) and not self.pulsado:
            if any(e[0] == "pellizco_inicio" for e in derecho) \
                    and ahora - self.ultimo_clic_derecho > ESPERA_CLIC_DERECHO:
                eventos.append(("clic_derecho",))
                self.ultimo_clic_derecho = ahora
                self.quieto_hasta = ahora + QUIETO_TRAS_SOLTAR

        # --- Clic izquierdo y arrastre: pulgar + índice ---
        tipos = [e[0] for e in self.eventos_pellizco]
        posicion = self.estabilizador.actualizar(destino, self.pellizco.fuerza, self.pellizco.pellizcando)
        if "pellizco_inicio" in tipos and not self.pulsado:
            self.pulsado, self.arrastrando = True, False
            eventos.append(("pulsar",))
        elif "pellizco_fin" in tipos and self.pulsado:
            eventos.append(self._soltar(ahora))

        # --- ¿Se mueve el puntero? ---
        if self.pulsado:
            self.arrastrando = self.estabilizador.arrastrando
            mover = self.arrastrando
            self.estado = "arrastrando" if self.arrastrando else "pulsado"
        else:
            mover = ahora >= self.quieto_hasta
            self.estado = "apuntando" if self.pellizco.estado == "acercando" else "moviendo"
        if mover and (round(posicion[0]), round(posicion[1])) != (round(self.posicion[0]), round(self.posicion[1])):
            self.velocidad = ((posicion[0] - self.posicion[0]) / max(dt, 1e-3),
                              (posicion[1] - self.posicion[1]) / max(dt, 1e-3))
            self.posicion = posicion
            eventos.insert(0, ("mover", round(posicion[0]), round(posicion[1])))
        elif not mover:
            self.velocidad = (0.0, 0.0)
        return eventos

    def _sin_mano(self, ahora):
        """Sin mano (o lectura no fiable). Un instante se tolera: un arrastre no se suelta por
        un fotograma malo, y el puntero sigue un poco con la velocidad que llevaba."""
        eventos = []
        self.eventos_pellizco = self.pellizco.actualizar(None, ahora)
        if self.ultima_mano is None or ahora - self.ultima_mano > GRACIA_SIN_MANO:
            return self.reiniciar() if self.estado != "sin_mano" or self.pulsado else []
        if any(e[0] == "pellizco_fin" for e in self.eventos_pellizco) and self.pulsado:
            eventos.append(self._soltar(ahora))
        if self.arrastrando and self.ultimo_tiempo is not None:
            # Predicción: la velocidad se va frenando (no se inventa un recorrido largo)
            dt = ahora - self.ultimo_tiempo
            freno = max(0.0, 1.0 - (ahora - self.ultima_mano) / GRACIA_SIN_MANO)
            x = self.posicion[0] + self.velocidad[0] * dt * freno
            y = self.posicion[1] + self.velocidad[1] * dt * freno
            self.ultimo_tiempo = ahora
            if (round(x), round(y)) != (round(self.posicion[0]), round(self.posicion[1])):
                self.posicion = (x, y)
                eventos.insert(0, ("mover", round(x), round(y)))
        return eventos
