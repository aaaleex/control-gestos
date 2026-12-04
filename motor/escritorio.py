"""Modo pantalla con varios monitores: de la cámara al escritorio entero.

Sin Qt (se prueba con pantallas simuladas en tests/test_escritorio.py). Todo en píxeles
REALES del escritorio virtual de Windows (los del ratón), que pueden ser negativos (un
monitor a la izquierda o encima del principal).

Un monitor es un diccionario {"nombre", "x", "y", "ancho", "alto", "escala", "principal"}.

- Lienzo: los monitores activos juntos, sin los huecos que haya entre ellos. La zona activa
  de la cámara se estira a todo el lienzo; cada monitor ocupa una parte proporcional a su
  tamaño real.
- Proyector: lleva la mano de la cámara al escritorio según el modo de mapeo:
    "escritorio" (por defecto): todos los monitores activos;
    "una": solo el monitor elegido;
    "seguir": un monitor cada vez; al salir por un borde (o con el atajo) pasa al de al lado.
  La mano se dibuja con un tamaño FIJO en la pantalla (una fracción de la altura del monitor
  donde está), sin depender de lo cerca o lejos que esté de la cámara.
"""
import math

from motor.modo_pantalla import ANCLA, zona_activa

LARGO_EN_PALMAS = 2.1   # una mano abierta mide unas 2,1 palmas de la muñeca a la punta del corazón
PALMA_NORMAL = 0.18     # palma (en altos de imagen) a una distancia normal de uso
TAMANO_MANO = 0.09      # por defecto: la mano mide el 9 % del alto de la pantalla
TAMANO_MINIMO, TAMANO_MAXIMO = 0.04, 0.40


# ---------- Lienzo: monitores juntos sin huecos ----------

def _tramos(intervalos):
    """Une intervalos que se tocan o se solapan: [(a, b), ...] ordenados."""
    resultado = []
    for a, b in sorted(intervalos):
        if resultado and a <= resultado[-1][1]:
            resultado[-1] = (resultado[-1][0], max(resultado[-1][1], b))
        else:
            resultado.append((a, b))
    return resultado


def _a_real(t, tramos):
    """Posición t (0 - suma de longitudes) del eje comprimido -> coordenada real."""
    for a, b in tramos:
        if t <= b - a:
            return a + t
        t -= b - a
    return tramos[-1][1]


def _a_comprimido(x, tramos):
    """Coordenada real -> posición en el eje comprimido (lo contrario de _a_real)."""
    acumulado = 0.0
    for a, b in tramos:
        if x <= b:
            return acumulado + max(0.0, x - a)
        acumulado += b - a
    return acumulado


def rect(m):
    return m["x"], m["y"], m["ancho"], m["alto"]


def contiene(m, x, y):
    return m["x"] <= x < m["x"] + m["ancho"] and m["y"] <= y < m["y"] + m["alto"]


def mas_cercano(monitores, x, y):
    """El punto más cercano a (x, y) que está dentro de algún monitor, y ese monitor."""
    mejor = None
    for m in monitores:
        px = min(max(x, m["x"]), m["x"] + m["ancho"] - 1)
        py = min(max(y, m["y"]), m["y"] + m["alto"] - 1)
        d = (px - x) ** 2 + (py - y) ** 2
        if mejor is None or d < mejor[0]:
            mejor = (d, px, py, m)
    return mejor[3], (mejor[1], mejor[2])


class Lienzo:
    """Los monitores como un único rectángulo, quitando las franjas vacías entre ellos (si
    dos monitores no se tocan, el puntero salta de uno a otro sin pasar por el hueco)."""

    def __init__(self, monitores):
        self.monitores = list(monitores)
        self.tramos_x = _tramos([(m["x"], m["x"] + m["ancho"]) for m in self.monitores])
        self.tramos_y = _tramos([(m["y"], m["y"] + m["alto"]) for m in self.monitores])
        self.ancho = sum(b - a for a, b in self.tramos_x)
        self.alto = sum(b - a for a, b in self.tramos_y)

    @property
    def aspecto(self):
        return self.ancho / max(1, self.alto)

    def a_real(self, u, v):
        """(u, v) entre 0 y 1 del lienzo -> (x, y, monitor) dentro de un monitor."""
        x = _a_real(min(1.0, max(0.0, u)) * self.ancho, self.tramos_x)
        y = _a_real(min(1.0, max(0.0, v)) * self.alto, self.tramos_y)
        for m in self.monitores:
            if contiene(m, x, y):
                return x, y, m
        m, (x, y) = mas_cercano(self.monitores, x, y)   # en una esquina sin monitor
        return x, y, m

    def a_uv(self, x, y):
        """Un punto real -> (u, v) del lienzo (para dibujar el mapa de Ajustes)."""
        return (_a_comprimido(x, self.tramos_x) / max(1, self.ancho),
                _a_comprimido(y, self.tramos_y) / max(1, self.alto))


# ---------- Tamaño de la mano ----------

def palma(puntos, aspecto=16 / 9):
    """Largo de la palma (muñeca -> base del corazón) en altos de imagen, contando la
    profundidad: no encoge al inclinar la mano."""
    (x0, y0, *z0), (x9, y9, *z9) = puntos[0], puntos[9]
    dz = ((z9[0] if z9 else 0.0) - (z0[0] if z0 else 0.0)) * aspecto
    return math.sqrt(((x9 - x0) * aspecto) ** 2 + (y9 - y0) ** 2 + dz ** 2) or 1e-6


def escala_mano(puntos, alto_monitor, tamano, aspecto=16 / 9, con_distancia=False):
    """Píxeles de pantalla por alto de imagen para que la mano mida `tamano` x alto del
    monitor, sea cual sea la distancia a la cámara. Con `con_distancia`, crece un poco al
    acercarla y encoge al alejarla (como un objeto de verdad, pero mucho menos)."""
    largo = LARGO_EN_PALMAS * palma(puntos, aspecto)
    escala = tamano * alto_monitor / largo
    if con_distancia:
        escala *= min(1.4, max(0.7, (palma(puntos, aspecto) / PALMA_NORMAL) ** 0.35))
    return escala


# ---------- Proyector ----------

class Proyector:
    """De los puntos de la cámara a píxeles reales del escritorio, para dibujar la mano y
    mover el puntero. `opciones` es config["modo_pantalla"] (se lee cada vez)."""

    SUAVIZADO_ESCALA = 0.15     # la escala cambia despacio: el tamaño no tiembla
    BORDE_SEGUIR = 0.04         # cuánto hay que salirse de la zona para cambiar de monitor
    TIEMPO_SEGUIR = 0.3         # segundos fuera antes de cambiar

    def __init__(self, monitores, opciones):
        self.todos = list(monitores)
        self.opciones = opciones
        self._escalas = {}        # mano -> escala suavizada
        self.actual = None        # monitor actual (modo "seguir")
        self._fuera = None        # (dirección, desde cuándo) fuera del borde
        self.cambio = None        # (monitor anterior, nuevo, instante) para animarlo

    # Monitores
    def activos(self):
        apagados = set(self.opciones.get("monitores_apagados", []))
        activos = [m for m in self.todos if m["nombre"] not in apagados]
        return activos or self.todos

    def elegido(self):
        nombre = self.opciones.get("monitor", "")
        activos = self.activos()
        return next((m for m in activos if m["nombre"] == nombre), None) or \
            next((m for m in activos if m.get("principal")), activos[0])

    def lienzo(self):
        modo = self.opciones.get("mapeo", "escritorio")
        if modo == "una":
            return Lienzo([self.elegido()])
        if modo == "seguir":
            if self.actual is None or self.actual not in self.activos():
                self.actual = self.elegido()
            return Lienzo([self.actual])
        return Lienzo(self.activos())

    def monitor_en(self, x, y):
        for m in self.todos:
            if contiene(m, x, y):
                return m
        return mas_cercano(self.todos, x, y)[0]

    # Dónde va la mano
    def ancla(self, x, y, ahora=None):
        """Nudillo del índice en la cámara -> (X, Y, monitor) reales."""
        x0, y0, x1, y1 = zona_activa(self.opciones)
        u, v = (x - x0) / (x1 - x0), (y - y0) / (y1 - y0)
        if self.opciones.get("mapeo") == "seguir" and ahora is not None:
            self._seguir(u, v, ahora)
        return self.lienzo().a_real(u, v)

    def escala(self, puntos, monitor, aspecto=16 / 9, mano="derecha"):
        tamano = min(TAMANO_MAXIMO, max(TAMANO_MINIMO, self.opciones.get("tamano_mano", TAMANO_MANO)))
        nueva = escala_mano(puntos, monitor["alto"], tamano, aspecto, self.opciones.get("escalar_distancia", False))
        anterior = self._escalas.get(mano)
        if anterior is None or abs(nueva - anterior) / anterior > 0.6:   # primera vez, o cambio de tamaño
            self._escalas[mano] = nueva
        else:
            self._escalas[mano] = anterior + (nueva - anterior) * self.SUAVIZADO_ESCALA
        return self._escalas[mano]

    def olvidar(self, mano=None):
        """La mano se ha ido: la próxima vez la escala empieza de cero."""
        if mano is None:
            self._escalas.clear()
        else:
            self._escalas.pop(mano, None)

    def proyectar(self, puntos, aspecto=16 / 9, mano="derecha", ahora=None, ancla=None):
        """Los 21 puntos -> ([(X, Y, Z)] reales, monitor). `ancla`: el nudillo ya filtrado
        (si no, el de los puntos). Z (profundidad, negativa = hacia la cámara) también en
        píxeles, a la misma escala que X: así el modelo de la mano (motor/mano_modelo.py)
        puede medir los huesos en 3D."""
        ax, ay = ancla if ancla is not None else puntos[ANCLA][:2]
        cx, cy, monitor = self.ancla(ax, ay, ahora)
        k = self.escala(puntos, monitor, aspecto, mano)
        signo = 1.0 if self.opciones.get("espejo", True) else -1.0
        px, py = puntos[ANCLA][0], puntos[ANCLA][1]
        return [(cx + signo * (p[0] - px) * aspecto * k, cy + (p[1] - py) * k,
                 (p[2] if len(p) > 2 else 0.0) * aspecto * k) for p in puntos], monitor

    def punto(self, puntos, medio, aspecto=16 / 9, mano="derecha", ancla=None, ahora=None):
        """Un punto de la cámara (el del pellizco) colocado igual que la mano dibujada. Con
        `ahora`, en el modo «seguir» también decide si toca cambiar de monitor."""
        ax, ay = ancla if ancla is not None else puntos[ANCLA][:2]
        cx, cy, monitor = self.ancla(ax, ay, ahora)
        k = self.escala(puntos, monitor, aspecto, mano)
        signo = 1.0 if self.opciones.get("espejo", True) else -1.0
        x = cx + signo * (medio[0] - puntos[ANCLA][0]) * aspecto * k
        y = cy + (medio[1] - puntos[ANCLA][1]) * k
        return mas_cercano([monitor], x, y)[1]

    # Modo "seguir": cambiar de monitor al salir por un borde
    def vecino(self, monitor, direccion):
        """El monitor activo pegado a `monitor` por ese lado ("izquierda", "derecha", "arriba",
        "abajo"), el más centrado; o None."""
        cx, cy = monitor["x"] + monitor["ancho"] / 2, monitor["y"] + monitor["alto"] / 2
        candidatos = []
        for m in self.activos():
            if m is monitor:
                continue
            mx, my = m["x"] + m["ancho"] / 2, m["y"] + m["alto"] / 2
            dx, dy = mx - cx, my - cy
            if {"izquierda": dx < 0 and abs(dx) >= abs(dy), "derecha": dx > 0 and abs(dx) >= abs(dy),
                "arriba": dy < 0 and abs(dy) > abs(dx), "abajo": dy > 0 and abs(dy) > abs(dx)}[direccion]:
                candidatos.append((dx * dx + dy * dy, m))
        return min(candidatos, key=lambda c: c[0])[1] if candidatos else None

    def cambiar(self, direccion=None, ahora=0.0):
        """Pasa al monitor de al lado (o al siguiente, sin dirección). Devuelve el nuevo."""
        actual = self.actual or self.elegido()
        activos = self.activos()
        if direccion:
            nuevo = self.vecino(actual, direccion)
        else:
            nuevo = activos[(activos.index(actual) + 1) % len(activos)] if actual in activos else activos[0]
        if nuevo is not None and nuevo is not actual:
            self.cambio = (actual, nuevo, ahora)
            self.actual = nuevo
        return self.actual

    def _seguir(self, u, v, ahora):
        b = self.BORDE_SEGUIR
        direccion = "izquierda" if u < -b else "derecha" if u > 1 + b else "arriba" if v < -b else \
            "abajo" if v > 1 + b else None
        if direccion is None:
            self._fuera = None
            return
        if self._fuera is None or self._fuera[0] != direccion:
            self._fuera = (direccion, ahora)
        elif ahora - self._fuera[1] >= self.TIEMPO_SEGUIR:
            self.cambiar(direccion, ahora)
            self._fuera = None


def monitores_desde(pantallas_fisicas):
    """[{"nombre", "x", "y", "ancho", "alto", "escala", "principal"}] a partir de la lista
    de sistema/pantallas.py (ya en píxeles reales)."""
    return [dict(m) for m in pantallas_fisicas]


def firma(monitores):
    """Etiqueta de la distribución (para guardar los ajustes de cada una)."""
    partes = sorted(f'{m["x"]},{m["y"]},{m["ancho"]}x{m["alto"]}' for m in monitores)
    return f"{len(monitores)}|" + "|".join(partes)
