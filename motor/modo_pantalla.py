"""Modo pantalla (experimental): la mano mueve el puntero y pellizcar hace clic.

- Puntero: el punto medio entre las puntas del pulgar y el índice (no salta al pellizcar,
  porque los dos dedos se acercan a ese punto). La zona central de la cámara (sin un
  margen en los bordes) se estira a toda la pantalla: así se llega a las esquinas sin
  sacar la mano de la imagen.
- Pellizco pulgar + índice: pulsar el botón izquierdo; abrir los dedos: soltarlo.
  Pellizcar y mover = arrastrar (p. ej. una ventana cogida por su barra de título).
- Pellizco pulgar + corazón: clic derecho.
- Pellizco pulgar + anular y mover la mano arriba/abajo: scroll.

No sabe nada de Qt ni del ratón: recibe lecturas de la mano y devuelve "eventos"
que la interfaz convierte en movimientos y clics. Así se puede probar sin cámara.
"""
import math

from motor.caracteristicas import tamano_mano

PELLIZCO_CERRAR = 0.32   # distancia entre puntas (en tamaños de mano) para "pulsar"
PELLIZCO_ABRIR = 0.48    # y para "soltar" (más grande: histéresis, así no parpadea)
FOTOGRAMAS_CONFIRMAR = 2  # el pellizco tiene que verse en 2 fotogramas seguidos
CONGELAR = 0.15          # segundos con el puntero quieto al pellizcar (el clic no se desvía)
ESPERA_CLIC_DERECHO = 0.6
PASO_SCROLL = 0.035      # recorrido de la mano (fracción de la imagen) por cada "muesca" de scroll


class FiltroUnEuro:
    """Filtro "One Euro": suaviza mucho cuando la mano va despacio (precisión) y poco
    cuando va rápido (sin retraso). Casiez et al., 2012."""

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
    """suavizado 0 (rápido, tembloroso) - 1 (muy suave)."""
    corte = 0.4 + (1 - suavizado) * 3.0
    beta = 0.002 + (1 - suavizado) * 0.02
    return FiltroUnEuro(corte, beta), FiltroUnEuro(corte, beta)


def a_pantalla(x, y, ancho, alto, margen):
    """Coordenadas de la cámara (0-1, ya en espejo) -> píxeles de pantalla."""
    util = max(0.05, 1 - 2 * margen)
    u = min(1.0, max(0.0, (x - margen) / util))
    v = min(1.0, max(0.0, (y - margen) / util))
    return u * (ancho - 1), v * (alto - 1)


def distancia_puntas(mundo, a, b):
    return math.dist(mundo[a], mundo[b]) / tamano_mano(mundo)


class ControlPuntero:
    def __init__(self, ancho, alto, opciones):
        self.ancho, self.alto = ancho, alto
        self.opciones = opciones  # config["modo_pantalla"] (se lee cada vez: cambios al momento)
        self.filtro_x, self.filtro_y = filtros_para(opciones["suavizado"])
        self.suavizado_actual = opciones["suavizado"]
        self.pulsado = False
        self.cuenta_pellizco = 0
        self.cuenta_abierto = 0
        self.congelado_hasta = 0.0
        self.ultimo_clic_derecho = -10.0
        self.derecho_hecho = False
        self.scroll_y = None
        self.posicion = (ancho / 2, alto / 2)

    def reiniciar(self):
        """La mano ha desaparecido: soltar lo que estuviera pulsado y empezar de cero."""
        eventos = [("soltar",)] if self.pulsado else []
        self.pulsado = False
        self.cuenta_pellizco = self.cuenta_abierto = 0
        self.scroll_y = None
        self.derecho_hecho = False
        self.filtro_x.reiniciar()
        self.filtro_y.reiniciar()
        return eventos

    def actualizar(self, lectura, ahora):
        """Devuelve una lista de eventos: ("mover", x, y), ("pulsar",), ("soltar",),
        ("clic_derecho",), ("scroll", muescas)."""
        if lectura is None:
            return self.reiniciar()
        if self.opciones["suavizado"] != self.suavizado_actual:  # cambiado en la interfaz
            self.suavizado_actual = self.opciones["suavizado"]
            self.filtro_x, self.filtro_y = filtros_para(self.suavizado_actual)

        puntos, mundo = lectura["puntos"], lectura["mundo"]
        eventos = []

        # ¿Con qué dedo pellizca el pulgar? El más cercano (las puntas del índice y el corazón
        # están juntas: al tocar una con el pulgar, la otra también queda cerca)
        d_indice = distancia_puntas(mundo, 4, 8)
        d_corazon = distancia_puntas(mundo, 4, 12)
        d_anular = distancia_puntas(mundo, 4, 16)
        mas_cercano = min((d_indice, "indice"), (d_corazon, "corazon"), (d_anular, "anular"))[1]

        # --- Pellizco principal (pulgar + índice) con histéresis y confirmación ---
        if not self.pulsado:
            pellizca = d_indice < PELLIZCO_CERRAR and mas_cercano == "indice"
            self.cuenta_pellizco = self.cuenta_pellizco + 1 if pellizca else 0
            if self.cuenta_pellizco >= FOTOGRAMAS_CONFIRMAR:
                self.pulsado = True
                self.cuenta_abierto = 0
                self.congelado_hasta = ahora + CONGELAR
                eventos.append(("pulsar",))
        else:
            self.cuenta_abierto = self.cuenta_abierto + 1 if d_indice > PELLIZCO_ABRIR else 0
            if self.cuenta_abierto >= FOTOGRAMAS_CONFIRMAR:
                self.pulsado = False
                self.cuenta_pellizco = 0
                eventos.append(("soltar",))

        # --- Clic derecho (pulgar + corazón), si el índice no está pellizcando ---
        if self.opciones.get("clic_derecho", True) and not self.pulsado:
            if d_corazon < PELLIZCO_CERRAR and mas_cercano == "corazon":
                if not self.derecho_hecho and ahora - self.ultimo_clic_derecho > ESPERA_CLIC_DERECHO:
                    eventos.append(("clic_derecho",))
                    self.ultimo_clic_derecho = ahora
                    self.derecho_hecho = True
            elif d_corazon > PELLIZCO_ABRIR:
                self.derecho_hecho = False

        # --- Scroll (pulgar + anular y mover la mano) ---
        haciendo_scroll = False
        if self.opciones.get("scroll", True) and not self.pulsado:
            if d_anular < PELLIZCO_CERRAR and mas_cercano == "anular":
                haciendo_scroll = True
                y = puntos[0][1]
                if self.scroll_y is None:
                    self.scroll_y = y
                muescas = int((self.scroll_y - y) / PASO_SCROLL)  # mano hacia arriba = scroll arriba
                if muescas:
                    eventos.append(("scroll", muescas))
                    self.scroll_y -= muescas * PASO_SCROLL
            else:
                self.scroll_y = None

        # --- Puntero ---
        if not haciendo_scroll:
            x = (puntos[4][0] + puntos[8][0]) / 2
            y = (puntos[4][1] + puntos[8][1]) / 2
            px, py = a_pantalla(x, y, self.ancho, self.alto, self.opciones["margen"])
            px, py = self.filtro_x.filtrar(px, ahora), self.filtro_y.filtrar(py, ahora)
            if ahora >= self.congelado_hasta:
                self.posicion = (px, py)
                eventos.insert(0, ("mover", round(px), round(py)))
        return eventos
