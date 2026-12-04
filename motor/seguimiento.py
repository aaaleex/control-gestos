"""Seguimiento estable de la mano: lo que se hace con los 21 puntos de MediaPipe ANTES de
reconocer gestos y de dibujar el esqueleto.

Sin cámara ni Qt: recibe lecturas y el instante, así que se prueba con secuencias de puntos
sintéticas (tests/test_seguimiento.py).

Piezas
    FiltroUnEuro     suavizado "One Euro" de muchos valores a la vez (21 puntos x 3 coordenadas).
                     Con la mano quieta suaviza mucho (quita el temblor); al moverla deprisa,
                     poco (sin retraso). Casiez, Roussel y Vogel, CHI 2012. La velocidad se mide
                     por punto, y las tres coordenadas de un punto se suavizan igual: así la
                     forma de la mano no se deforma.
    EstabilizadorMano
                     una mano: rechaza los fotogramas con saltos imposibles (huesos que cambian
                     de longitud de forma absurda), suaviza los puntos para dibujarlos y, si la
                     mano se pierde unos instantes, mantiene la última pose con un fundido en
                     lugar de hacerla desaparecer de golpe.
    Estabilizador    las dos manos ("izquierda" y "derecha"), cada una con el suyo.
    Interpolador     para la interfaz: entre dos detecciones (30 por segundo) calcula poses
                     intermedias, para dibujar fluido a la frecuencia de la pantalla (60 o más).
    Diagnostico      FPS, latencia, confianza y pérdidas de seguimiento.

Qué va a cada sitio
    - El reconocimiento de gestos recibe los puntos SIN suavizar (los gestos ya tienen sus
      propios tiempos y suavizados), pero sin los fotogramas imposibles.
    - El esqueleto se dibuja con los puntos suavizados, con fundido al perder la mano.
"""
import math

import numpy as np

# Pares de puntos que se unen con líneas (modelo de 21 puntos de MediaPipe)
CONEXIONES = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),          # índice
    (5, 9), (9, 10), (10, 11), (11, 12),     # corazón
    (9, 13), (13, 14), (14, 15), (15, 16),   # anular
    (13, 17), (17, 18), (18, 19), (19, 20),  # meñique
    (0, 17),                                 # base de la palma
]
# Puntos de cada dedo (sin la muñeca, 0, que es de la palma)
DEDOS = {
    "pulgar": (1, 2, 3, 4),
    "indice": (5, 6, 7, 8),
    "corazon": (9, 10, 11, 12),
    "anular": (13, 14, 15, 16),
    "menique": (17, 18, 19, 20),
}
_A = np.array([a for a, _ in CONEXIONES])
_B = np.array([b for _, b in CONEXIONES])

# Valores recomendados (config["seguimiento"]; se pueden cambiar en Ajustes → Seguimiento)
POR_DEFECTO = {
    "corte_minimo": 1.0,      # Hz: más bajo = menos temblor con la mano quieta (y algo más de retraso)
    "beta": 10.0,             # más alto = menos retraso al mover la mano deprisa
    "retener": 0.3,           # segundos que se mantiene la última pose si la mano se pierde
    "rechazar_saltos": True,  # descartar fotogramas con huesos de longitud imposible
}
CORTE_DERIVADA = 1.0       # Hz: suavizado de la velocidad (el valor del artículo original)

# Rechazo de saltos imposibles (longitud de cada hueso / la que tenía, en coordenadas del
# "mundo": metros, que no cambian al girar la mano ni al acercarla a la cámara)
RAZON_DUDOSA = 1.5         # un hueso que crece o mengua más que esto es raro...
RAZON_ABSURDA = 2.2        # ...y más que esto, imposible
HUESOS_DUDOSOS = 3         # con tantos huesos raros a la vez, el fotograma es imposible
MAX_RECHAZOS = 3           # tras tantos fotogramas seguidos rechazados, se acepta la nueva forma
ADAPTACION = 0.3           # cuánto se acerca la referencia a cada fotograma aceptado


def alfa(corte, dt):
    """Peso del valor nuevo en un filtro de paso bajo de frecuencia `corte` (Hz)."""
    return 1.0 / (1.0 + 1.0 / (2 * math.pi * corte * dt))


class FiltroUnEuro:
    """One Euro para un array (n puntos x d coordenadas). La velocidad, y por tanto cuánto se
    suaviza, se calcula por punto con sus dos primeras coordenadas (x, y)."""

    def __init__(self, corte_minimo=1.0, beta=10.0, corte_derivada=CORTE_DERIVADA):
        self.corte_minimo, self.beta, self.corte_derivada = corte_minimo, beta, corte_derivada
        self.reiniciar()

    def reiniciar(self):
        self.valor = None
        self.derivada = None
        self.tiempo = None

    def filtrar(self, x, ahora):
        x = np.asarray(x, dtype=float)
        if self.valor is None:
            self.valor, self.derivada, self.tiempo = x.copy(), np.zeros_like(x), ahora
            return self.valor.copy()
        dt = max(1e-3, ahora - self.tiempo)
        self.tiempo = ahora
        a_d = alfa(self.corte_derivada, dt)
        self.derivada = a_d * (x - self.valor) / dt + (1 - a_d) * self.derivada
        velocidad = np.hypot(self.derivada[:, 0], self.derivada[:, 1])[:, None]
        a = alfa(self.corte_minimo + self.beta * velocidad, dt)
        self.valor = a * x + (1 - a) * self.valor
        return self.valor.copy()


def longitudes_huesos(mundo):
    """Longitud de cada conexión (en las unidades de `mundo`)."""
    m = np.asarray(mundo, dtype=float)
    return np.linalg.norm(m[_A] - m[_B], axis=1)


def es_salto_imposible(longitudes, referencia):
    """¿La forma de la mano ha cambiado de manera imposible respecto a la referencia?"""
    razon = longitudes / np.maximum(referencia, 1e-6)
    razon = np.maximum(razon, 1 / np.maximum(razon, 1e-6))   # crecer x2 o menguar a la mitad, igual de raro
    return bool((razon > RAZON_ABSURDA).any() or (razon > RAZON_DUDOSA).sum() >= HUESOS_DUDOSOS)


def puntos_3d(lectura):
    """Los 21 puntos de la imagen con su profundidad: array (21, 3). z: relativa a la muñeca,
    negativa = más cerca de la cámara (más o menos en la misma escala que x)."""
    z = lectura.get("z") or [0.0] * len(lectura["puntos"])
    return np.array([(x, y, zz) for (x, y, *_), zz in zip(lectura["puntos"], z)], dtype=float)


class EstabilizadorMano:
    def __init__(self, opciones=None):
        # Referencia a config["seguimiento"]: un cambio en Ajustes se aplica al momento
        self.opciones = opciones if opciones is not None else dict(POR_DEFECTO)
        self.filtro = FiltroUnEuro()
        self.reiniciar()

    def reiniciar(self):
        self.filtro.reiniciar()
        self.referencia = None   # longitudes de los huesos con las que se compara
        self.ultima = None       # última lectura aceptada
        self.suaves = None       # últimos puntos suavizados (21, 3)
        self.confianza = 0.0
        self.aspecto = 16 / 9    # ancho / alto de la imagen de la cámara
        self.visto = None        # instante de la última lectura aceptada
        self.rechazos = 0        # fotogramas seguidos rechazados

    def _opcion(self, clave):
        return self.opciones.get(clave, POR_DEFECTO[clave])

    def actualizar(self, lectura, ahora):
        """Un fotograma de esta mano (lectura o None si no se ve).

        Devuelve (para_reconocer, esqueleto, evento):
          para_reconocer: la lectura que deben usar los gestos (None si no hay mano). Un
                          fotograma imposible se cambia por el último bueno.
          esqueleto:      {"puntos": [(x, y, z)] suavizados, "opacidad", "confianza",
                          "retenida", "aspecto"} para dibujar, o None.
          evento:         None, "rechazado" (fotograma imposible) o "perdida" (la mano se ha
                          perdido de verdad, tras el tiempo de retención).
        """
        if lectura is not None:
            longitudes = longitudes_huesos(lectura["mundo"]) if lectura.get("mundo") else None
            if (self._opcion("rechazar_saltos") and longitudes is not None and self.referencia is not None
                    and self.rechazos < MAX_RECHAZOS and es_salto_imposible(longitudes, self.referencia)):
                self.rechazos += 1
                return self.ultima, self._esqueleto(1.0, retenida=True), "rechazado"
            # Fotograma aceptado. Si viene tras varios rechazados, la forma nueva es la buena
            if longitudes is not None:
                if self.referencia is None or self.rechazos >= MAX_RECHAZOS:
                    self.referencia = longitudes
                else:
                    self.referencia = ADAPTACION * longitudes + (1 - ADAPTACION) * self.referencia
            self.rechazos = 0
            self.filtro.corte_minimo = self._opcion("corte_minimo")
            self.filtro.beta = self._opcion("beta")
            self.suaves = self.filtro.filtrar(puntos_3d(lectura), ahora)
            self.confianza = lectura.get("seguridad", 1.0)
            self.aspecto = lectura.get("aspecto", self.aspecto)
            self.ultima, self.visto = lectura, ahora
            return lectura, self._esqueleto(1.0), None

        # Sin mano: se mantiene la última pose un momento, desvaneciéndose
        if self.visto is None:
            return None, None, None
        retener = self._opcion("retener")
        perdida = ahora - self.visto
        if perdida < retener:
            return None, self._esqueleto(1.0 - perdida / retener, retenida=True), None
        self.reiniciar()
        return None, None, "perdida"

    def _esqueleto(self, opacidad, retenida=False):
        if self.suaves is None:
            return None
        return {"puntos": [tuple(p) for p in self.suaves.tolist()], "opacidad": max(0.0, min(1.0, opacidad)),
                "confianza": self.confianza, "retenida": retenida, "aspecto": self.aspecto}


class Estabilizador:
    """Las dos manos, cada una con su EstabilizadorMano."""

    MANOS = ("izquierda", "derecha")

    def __init__(self, opciones=None):
        self.manos = {m: EstabilizadorMano(opciones) for m in self.MANOS}

    def procesar(self, lecturas, ahora):
        """lecturas {mano: lectura} -> (lecturas para los gestos, esqueletos para dibujar, eventos).
        esqueletos: [{"mano", "puntos", "opacidad", "confianza", "retenida"}]."""
        para_gestos, esqueletos, eventos = {}, [], []
        for mano, estabilizador in self.manos.items():
            lectura, esqueleto, evento = estabilizador.actualizar(lecturas.get(mano), ahora)
            if lectura is not None:
                para_gestos[mano] = lectura
            if esqueleto is not None:
                esqueletos.append({"mano": mano, **esqueleto})
            if evento:
                eventos.append(evento)
        return para_gestos, esqueletos, eventos

    def reiniciar(self):
        for estabilizador in self.manos.values():
            estabilizador.reiniciar()


HUECO_MAXIMO = 0.25   # segundos sin datos tras los que el interpolador empieza de cero


class Interpolador:
    """Para dibujar más fluido que la cámara: cada pose nueva no se dibuja de golpe, sino que
    se va hacia ella desde lo que se estaba dibujando, durante lo que tarda en llegar la
    siguiente (un fotograma de retraso a cambio de un movimiento continuo)."""

    def __init__(self):
        self.desde = {}       # mano -> esqueleto desde el que se interpola
        self.hasta = {}       # mano -> último esqueleto recibido
        self.llegada = None   # cuándo llegó el último
        self.intervalo = 1 / 30

    def anadir(self, esqueletos, ahora):
        if self.llegada is not None:
            dt = ahora - self.llegada
            if 0.005 < dt < 0.2:   # (huecos largos, como la cámara apagada, no cuentan)
                self.intervalo = 0.8 * self.intervalo + 0.2 * dt
        # Se parte de lo que se ve AHORA: aunque llegue antes de tiempo, no hay saltos. Tras
        # un hueco largo (vista oculta, cámara apagada) se empieza de cero: nada de barridos
        # desde una pose vieja
        reciente = self.llegada is not None and ahora - self.llegada < HUECO_MAXIMO
        self.desde = {e["mano"]: e for e in self.en(ahora)} if reciente else {}
        self.hasta = {e["mano"]: e for e in esqueletos}
        self.llegada = ahora

    def vaciar(self):
        self.desde, self.hasta, self.llegada = {}, {}, None

    def progreso(self, ahora):
        if self.llegada is None:
            return 1.0
        return max(0.0, min(1.0, (ahora - self.llegada) / self.intervalo))

    def animando(self, ahora):
        """¿Cambia todavía lo que se dibuja? (si no, no hace falta repintar)"""
        return bool(self.desde or self.hasta) and self.progreso(ahora) < 1.0

    def en(self, ahora):
        """Esqueletos que hay que dibujar en este instante."""
        a = self.progreso(ahora)
        resultado = []
        for mano, fin in self.hasta.items():
            inicio = self.desde.get(mano)
            if inicio is None:   # mano nueva: aparece con un fundido corto
                resultado.append({**fin, "opacidad": fin["opacidad"] * a})
                continue
            p0, p1 = np.asarray(inicio["puntos"]), np.asarray(fin["puntos"])
            resultado.append({**fin, "puntos": [tuple(p) for p in (p0 + (p1 - p0) * a).tolist()],
                              "opacidad": inicio["opacidad"] + (fin["opacidad"] - inicio["opacidad"]) * a})
        for mano, inicio in self.desde.items():
            if mano not in self.hasta and a < 1.0:   # mano que ya no está: se desvanece
                resultado.append({**inicio, "opacidad": inicio["opacidad"] * (1 - a)})
        return [e for e in resultado if e["opacidad"] > 0.01]


class Diagnostico:
    """Cifras para el panel de diagnóstico, resumidas cada segundo."""

    def __init__(self):
        self.perdidas = 0      # veces que se ha perdido la mano (total de la sesión)
        self.rechazados = 0    # fotogramas imposibles descartados (total)
        self._empezar(None)

    def _empezar(self, ahora):
        self.inicio = ahora
        self.fotogramas = 0
        self.latencias = []
        self.confianzas = []
        self.con_mano = 0

    def fotograma(self, ahora, latencia, lecturas, eventos=()):
        """Anota un fotograma procesado. latencia: segundos desde que la cámara lo capturó."""
        if self.inicio is None:
            self.inicio = ahora
        self.fotogramas += 1
        self.latencias.append(latencia)
        self.confianzas.extend(l.get("seguridad", 1.0) for l in lecturas.values())
        self.con_mano += bool(lecturas)
        self.perdidas += eventos.count("perdida")
        self.rechazados += eventos.count("rechazado")

    def resumen(self, ahora):
        """Cada segundo devuelve {"fps", "latencia_ms", "confianza", "con_mano", "perdidas",
        "rechazados"}; el resto de las veces, None."""
        if self.inicio is None or ahora - self.inicio < 1.0 or not self.fotogramas:
            return None
        duracion = ahora - self.inicio
        resumen = {
            "fps": self.fotogramas / duracion,
            "latencia_ms": 1000 * sorted(self.latencias)[len(self.latencias) // 2],
            "confianza": sum(self.confianzas) / len(self.confianzas) if self.confianzas else None,
            "con_mano": self.con_mano / self.fotogramas,
            "perdidas": self.perdidas,
            "rechazados": self.rechazados,
        }
        self._empezar(ahora)
        return resumen
