"""Modo pantalla: dónde y cómo se proyecta la mano sobre el escritorio.

Sin Qt ni cámara (se prueba en tests/test_proyeccion.py):
- zona_activa (de motor/modo_pantalla.py): qué parte de la imagen de la cámara corresponde a
  la pantalla (la calibrada, o la zona útil automática según el margen).
- proyectar: los 21 puntos de la cámara -> puntos de la pantalla. La mano va en el mismo
  sitio que el puntero (su nudillo del índice, el punto 5, se lleva igual que el puntero) y
  conserva su forma: se escala igual en horizontal y en vertical aunque la zona de la cámara
  no tenga la misma forma que la pantalla. `tamano` la agranda o la achica alrededor de ese
  nudillo y `espejo` decide si se ve como en un espejo (lo natural) o al revés.
- Calibrador: calibrar la zona señalando dos esquinas con la mano.
- Estela: el recorrido reciente de la punta del índice.
"""
import math
from collections import deque

from motor.modo_pantalla import ANCLA, ZONA_MINIMA, zona_activa  # noqa: F401 (zona_activa se usa desde aquí)


def a_zona(x, y, zona, ancho, alto, limitar=True):
    """Un punto de la cámara (0-1) -> píxeles de una pantalla de ancho x alto."""
    x0, y0, x1, y1 = zona
    u, v = (x - x0) / (x1 - x0), (y - y0) / (y1 - y0)
    if limitar:
        u, v = min(1.0, max(0.0, u)), min(1.0, max(0.0, v))
    return u * ancho, v * alto


def escala_uniforme(zona, ancho, alto, aspecto):
    """Píxeles de pantalla por cada "alto de imagen" de la cámara, iguales en las dos
    direcciones (media geométrica de las dos escalas: la mano no se aplasta)."""
    x0, y0, x1, y1 = zona
    por_x = ancho / ((x1 - x0) * aspecto)   # una unidad x de la cámara mide `aspecto` altos
    por_y = alto / (y1 - y0)
    return math.sqrt(por_x * por_y)


def proyectar(puntos, zona, ancho, alto, aspecto=16 / 9, tamano=1.0, espejo=True):
    """Puntos de la cámara [(x, y, z)] -> [(X, Y, z)] en píxeles de la pantalla."""
    ax, ay = puntos[ANCLA][0], puntos[ANCLA][1]
    cx, cy = a_zona(ax, ay, zona, ancho, alto)
    escala = escala_uniforme(zona, ancho, alto, aspecto) * tamano
    signo = 1.0 if espejo else -1.0
    resultado = []
    for x, y, *resto in puntos:
        z = resto[0] if resto else 0.0
        resultado.append((cx + signo * (x - ax) * aspecto * escala, cy + (y - ay) * escala, z))
    return resultado


def caja(puntos, margen=0.0):
    """(x0, y0, x1, y1) que contiene los puntos, ampliada `margen` píxeles."""
    xs = [p[0] for p in puntos]
    ys = [p[1] for p in puntos]
    return min(xs) - margen, min(ys) - margen, max(xs) + margen, max(ys) + margen


class Calibrador:
    """Calibrar la zona: llevar la mano a las cuatro esquinas que te resulten cómodas
    (arriba a la izquierda, arriba a la derecha, abajo a la derecha y abajo a la izquierda),
    quieta un momento en cada una. La zona es el rectángulo que las abarca: esa parte de la
    imagen de la cámara pasa a ser todo el escritorio, sin tener que llegar a los bordes.

    Se le pasa en cada fotograma la posición del nudillo del índice (la que mueve el puntero)
    y devuelve el estado para dibujarlo."""

    ESQUINAS = ("arriba_izquierda", "arriba_derecha", "abajo_derecha", "abajo_izquierda")
    QUIETO = 0.8          # segundos que hay que mantener la mano quieta en cada esquina
    TOLERANCIA = 0.02     # cuánto puede moverse mientras tanto (fracción de la imagen)
    SEPARACION = 0.15     # cada esquina tiene que estar al menos así de lejos de las anteriores
    LIMITE = 60.0         # segundos para terminar; después se cancela

    def __init__(self, ahora=0.0):
        self.inicio = ahora
        self.esquinas = []
        self.muestras = deque()   # (t, x, y) de la esquina que se está marcando
        self.estado = "marcando"  # "marcando", "terminado" o "cancelado"
        self.zona = None

    @property
    def paso(self):
        return len(self.esquinas)

    def _progreso(self, ahora):
        if len(self.muestras) < 2:
            return 0.0
        return min(1.0, (ahora - self.muestras[0][0]) / self.QUIETO)

    def actualizar(self, punto, ahora):
        """punto: (x, y) del nudillo del índice en la cámara, o None si no se ve la mano.
        Devuelve {"esquina", "paso", "progreso", "estado", "zona"}."""
        if self.estado == "marcando":
            if ahora - self.inicio > self.LIMITE:
                self.estado = "cancelado"
            elif punto is None:
                self.muestras.clear()
            else:
                self._anadir(punto, ahora)
        return {"esquina": self.ESQUINAS[min(self.paso, len(self.ESQUINAS) - 1)], "paso": self.paso,
                "total": len(self.ESQUINAS), "esquinas": list(self.esquinas),
                "progreso": self._progreso(ahora) if self.estado == "marcando" else 1.0,
                "estado": self.estado, "zona": self.zona}

    def _anadir(self, punto, ahora):
        x, y = punto
        if any(math.dist(punto, e) < self.SEPARACION for e in self.esquinas):
            self.muestras.clear()   # todavía en una esquina ya marcada
            return
        # Si se ha movido demasiado respecto a la primera muestra, se empieza a contar de nuevo
        if self.muestras and math.dist(punto, self.muestras[0][1:]) > self.TOLERANCIA:
            self.muestras.clear()
        self.muestras.append((ahora, x, y))
        if self._progreso(ahora) >= 1.0:
            xs = sorted(m[1] for m in self.muestras)
            ys = sorted(m[2] for m in self.muestras)
            self.esquinas.append((xs[len(xs) // 2], ys[len(ys) // 2]))
            self.muestras.clear()
            if len(self.esquinas) == len(self.ESQUINAS):
                self._terminar()

    def _terminar(self):
        xs = [x for x, _ in self.esquinas]
        ys = [y for _, y in self.esquinas]
        zona = (min(xs), min(ys), max(xs), max(ys))
        if zona[2] - zona[0] < ZONA_MINIMA or zona[3] - zona[1] < ZONA_MINIMA:
            # Esquinas demasiado juntas: se vuelve a empezar
            self.esquinas = []
            return
        self.zona = tuple(round(v, 4) for v in zona)
        self.estado = "terminado"


class Estela:
    """Recorrido reciente de un punto (la punta del índice), para dibujar una estela."""

    def __init__(self, duracion=0.35):
        self.duracion = duracion
        self.puntos = deque()   # (t, x, y)

    def anadir(self, ahora, x, y):
        self.puntos.append((ahora, x, y))
        self._olvidar(ahora)

    def _olvidar(self, ahora):
        while self.puntos and ahora - self.puntos[0][0] > self.duracion:
            self.puntos.popleft()

    def vaciar(self):
        self.puntos.clear()

    def recorrido(self, ahora):
        """[(x, y, vida)] del más viejo al más nuevo; vida: 1 = ahora, 0 = a punto de borrarse."""
        self._olvidar(ahora)
        return [(x, y, 1.0 - (ahora - t) / self.duracion) for t, x, y in self.puntos]
