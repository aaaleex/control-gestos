"""Modo pantalla (experimental): la mano mueve el puntero y pellizcar hace clic.

Basado en lo que mejor funciona en otros proyectos de "ratón con la mano"
(gesture-mouse, tractus-manus, airmouse, hand-gesture-control...):

- El puntero está ENTRE las puntas del pulgar y el índice (su punto medio): justo donde
  pellizcas. Al juntar los dedos, las dos puntas van hacia ese punto, que apenas se mueve.
  Se proyecta igual que la mano de la superposición (desde el nudillo del índice, con la
  misma escala), así que el puntero coincide con la mano dibujada.
- Solo se usa una zona de la cámara (sin un margen en los bordes y algo desplazada hacia
  arriba, para que la muñeca no se salga al apuntar abajo), estirada a toda la pantalla.
- Filtro 1€ en coordenadas de la cámara: muy suave con la mano casi quieta (precisión) y
  sin retraso al moverla rápido.
- Pellizco pulgar + índice, con histéresis y tiempos: se pulsa si dura ≥ 80 ms por debajo
  de un umbral y se suelta tras ≥ 60 ms por encima de otro mayor.
- Al ir juntando los dedos, el puntero se CONGELA un poco antes del clic (no se desvía), y
  tras pulsar no se arrastra hasta que la mano se mueve más de unos píxeles (los clics no
  se convierten en pequeños arrastres). Tras soltar sigue quieto un momento (doble clic).
- Pulgar + corazón: clic derecho.
- Índice y corazón estirados (los demás cerrados): scroll tipo "joystick": cuanto más
  subes o bajas la mano desde donde empezaste, más rápido.
- Puño mantenido: pausa (el puntero se queda quieto; abre la mano para seguir).
- Si la mano se pierde un instante (< 0,3 s) no pasa nada: no se suelta un arrastre.

No sabe nada de Qt ni del ratón: recibe lecturas de la mano y devuelve "eventos"
que la interfaz convierte en movimientos y clics. Así se puede probar sin cámara.
"""
import math

from motor.caracteristicas import estado_dedos, tamano_mano

# Pellizco (distancia entre puntas, en tamaños de mano). Son los valores por defecto: los
# de verdad salen de la configuración ("pellizco_pulsar" y "pellizco_soltar")
PULSAR = 0.28            # por debajo: pulsar
SOLTAR = 0.42            # por encima: soltar (más grande: histéresis, no parpadea)
CONGELAR = 0.3           # el puntero se congela al pasar este tanto del camino de soltar a pulsar
APERTURA_MAXIMA = 1.1    # dedos bien separados (para dibujar el anillo)
TIEMPO_PULSAR = 0.08     # segundos que tiene que durar el pellizco
TIEMPO_SOLTAR = 0.06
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


def umbrales_pellizco(opciones):
    """(pulsar, soltar) de la configuración, siempre con soltar > pulsar (histéresis)."""
    pulsar = opciones.get("pellizco_pulsar", PULSAR)
    soltar = max(opciones.get("pellizco_soltar", SOLTAR), pulsar + 0.05)
    return pulsar, soltar


def punto_medio_pantalla(puntos, ancla, medio, ancho, alto, opciones, aspecto=16 / 9):
    """El punto `medio` de la cámara en píxeles de pantalla, proyectado como la mano de la
    superposición (motor/proyeccion.py): el nudillo `ancla` va a su sitio de la zona y el
    resto se coloca alrededor con la misma escala, tamaño y espejo. Dentro de la pantalla."""
    zona = zona_activa(opciones)
    ax, ay = ancla
    x0, y0, x1, y1 = zona
    cx = min(1.0, max(0.0, (ax - x0) / (x1 - x0))) * ancho
    cy = min(1.0, max(0.0, (ay - y0) / (y1 - y0))) * alto
    escala = math.sqrt((ancho / ((x1 - x0) * aspecto)) * (alto / (y1 - y0))) * opciones.get("tamano", 1.0)
    signo = 1.0 if opciones.get("espejo", True) else -1.0
    x = cx + signo * (medio[0] - ax) * aspecto * escala
    y = cy + (medio[1] - ay) * escala
    return min(ancho - 1.0, max(0.0, x)), min(alto - 1.0, max(0.0, y))


class CalibradorPellizco:
    """Calibración guiada del pellizco: primero los dedos separados y quietos un segundo,
    luego pellizcando un segundo. Con las dos medidas se colocan los umbrales.

    Se le pasa la distancia normalizada entre las puntas (o None sin mano) en cada
    fotograma; devuelve {"paso": "abrir"/"pellizcar", "progreso", "estado", "umbrales"}."""

    QUIETO = 1.0         # segundos estable en cada paso
    TOLERANCIA = 0.06    # variación permitida mientras se mide
    DIFERENCIA = 0.25    # mínima entre abierto y pellizco para que la medida valga
    LIMITE = 30          # segundos para terminar (si no, se cancela)

    def __init__(self, ahora):
        self.inicio = ahora
        self.paso = "abrir"
        self.muestras = []      # (t, distancia) del paso actual
        self.abierto = None
        self.estado = "midiendo"   # "midiendo", "terminado", "cancelado" o "fallido"
        self.umbrales = None

    def _estable(self, ahora):
        if not self.muestras or ahora - self.muestras[0][0] < self.QUIETO:
            return None
        valores = [d for _, d in self.muestras]
        return sum(valores) / len(valores)

    def actualizar(self, distancia, ahora):
        if self.estado == "midiendo":
            if ahora - self.inicio > self.LIMITE:
                self.estado = "cancelado"
            elif distancia is None:
                self.muestras = []
            else:
                # Solo cuenta si se parece a lo que se pide: abierto lejos, pellizco cerca
                valida = distancia > 0.45 if self.paso == "abrir" else distancia < 0.45
                media = sum(d for _, d in self.muestras) / len(self.muestras) if self.muestras else distancia
                if not valida or abs(distancia - media) > self.TOLERANCIA:
                    self.muestras = []
                if valida:
                    self.muestras.append((ahora, distancia))
                    self.muestras = [m for m in self.muestras if ahora - m[0] <= self.QUIETO + 0.1]
                medida = self._estable(ahora)
                if medida is not None and self.paso == "abrir":
                    self.abierto, self.paso, self.muestras = medida, "pellizcar", []
                elif medida is not None:
                    self._terminar(self.abierto, medida)
        progreso = 0.0
        if self.muestras:
            progreso = min(1.0, (ahora - self.muestras[0][0]) / self.QUIETO)
        return {"paso": self.paso, "progreso": progreso, "estado": self.estado, "umbrales": self.umbrales}

    def _terminar(self, abierto, cerrado):
        if abierto - cerrado < self.DIFERENCIA:
            self.estado = "fallido"   # casi no hay diferencia: mejor no cambiar nada
            return
        recorrido = abierto - cerrado
        pulsar = min(0.45, max(0.12, cerrado + 0.30 * recorrido))
        soltar = min(0.75, max(pulsar + 0.08, cerrado + 0.50 * recorrido))
        self.umbrales = (round(pulsar, 3), round(soltar, 3))
        self.estado = "terminado"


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
        self.cercania = 0.0        # 0-1: cuánto falta para el clic (para dibujar el aro)
        self.apertura = APERTURA_MAXIMA   # distancia normalizada entre pulgar e índice
        self._reiniciar_estado()
        self.ultima_mano = None

    def _reiniciar_estado(self):
        self.pulsado = False
        self.arrastrando = False
        self.desde_pellizco = None   # desde cuándo están los dedos juntos
        self.desde_abierto = None
        self.punto_pulsado = None    # posición de la mano al pulsar (zona muerta de arrastre)
        self.quieto_hasta = 0.0
        self.ultimo_clic_derecho = -10.0
        self.derecho_hecho = False
        self.desde_pose = {}         # pose -> desde cuándo se mantiene
        self.scroll_origen = None
        self.scroll_resto = 0.0
        self.ultimo_tiempo = None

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
            # Un instante sin mano se tolera (no se suelta un arrastre por un fotograma malo)
            if self.ultima_mano is None or ahora - self.ultima_mano > GRACIA_SIN_MANO:
                return self.reiniciar() if self.estado != "sin_mano" or self.pulsado else []
            return []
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

        # Posición del puntero (filtrada): el punto medio entre las puntas del pulgar y el
        # índice, colocado como en la mano proyectada (a partir del nudillo, también filtrado;
        # el nudillo filtrado sirve además para el scroll)
        fx = self.filtro_x.filtrar(puntos[ANCLA][0], ahora)
        fy = self.filtro_y.filtrar(puntos[ANCLA][1], ahora)
        mx = self.filtro_px.filtrar((puntos[4][0] + puntos[8][0]) / 2, ahora)
        my = self.filtro_py.filtrar((puntos[4][1] + puntos[8][1]) / 2, ahora)
        destino = self.proyector.punto(puntos, (mx, my), lectura.get("aspecto", 16 / 9),
                                       lectura.get("mano", "derecha"), ancla=(fx, fy), ahora=ahora)
        pulsar, soltar = umbrales_pellizco(self.opciones)
        congelar = soltar - CONGELAR * (soltar - pulsar)

        # ¿Con qué dedo pellizca el pulgar? El más cercano (las puntas del índice y el corazón
        # están juntas: al tocar una con el pulgar, la otra también queda cerca)
        d_indice = distancia_puntas(mundo, 4, 8)
        d_corazon = distancia_puntas(mundo, 4, 12)
        cercano = "indice" if d_indice <= d_corazon else "corazon"
        self.apertura = d_indice
        self.cercania = max(0.0, min(1.0, (soltar - d_indice) / (soltar - pulsar))) if cercano == "indice" else 0.0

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
        if self.opciones.get("clic_derecho", True) and not self.pulsado:
            if d_corazon < pulsar and cercano == "corazon":
                if not self.derecho_hecho and ahora - self.ultimo_clic_derecho > ESPERA_CLIC_DERECHO:
                    eventos.append(("clic_derecho",))
                    self.ultimo_clic_derecho = ahora
                    self.derecho_hecho = True
                    self.quieto_hasta = ahora + QUIETO_TRAS_SOLTAR
            elif d_corazon > soltar:
                self.derecho_hecho = False

        # --- Clic izquierdo y arrastre: pulgar + índice ---
        if not self.pulsado:
            pellizco = d_indice < pulsar and cercano == "indice"
            self.desde_pellizco = (self.desde_pellizco or ahora) if pellizco else None
            if self.desde_pellizco is not None and ahora - self.desde_pellizco >= TIEMPO_PULSAR:
                self.pulsado, self.arrastrando = True, False
                self.desde_abierto = None
                self.punto_pulsado = destino
                eventos.append(("pulsar",))
        else:
            abierto = d_indice > soltar
            self.desde_abierto = (self.desde_abierto or ahora) if abierto else None
            if self.desde_abierto is not None and ahora - self.desde_abierto >= TIEMPO_SOLTAR:
                self.pulsado = self.arrastrando = False
                self.desde_pellizco = None
                self.quieto_hasta = ahora + QUIETO_TRAS_SOLTAR
                eventos.append(("soltar",))

        # --- ¿Se mueve el puntero? ---
        if self.pulsado:
            if not self.arrastrando:
                px, py = self.punto_pulsado
                if math.hypot(destino[0] - px, destino[1] - py) > ZONA_MUERTA_ARRASTRE:
                    self.arrastrando = True
            mover = self.arrastrando
            self.estado = "arrastrando" if self.arrastrando else "pulsado"
        else:
            a_punto_de_clic = d_indice < congelar and cercano == "indice"
            mover = ahora >= self.quieto_hasta and not a_punto_de_clic
            self.estado = "apuntando" if a_punto_de_clic else "moviendo"
        if mover:
            self.posicion = destino
            eventos.insert(0, ("mover", round(destino[0]), round(destino[1])))
        return eventos
