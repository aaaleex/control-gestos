"""Gestos personalizados: se reconocen comparando con las muestras que grabó el usuario.

Solo se guardan coordenadas de los puntos de la mano, nunca imágenes.

Poses
    Cada muestra son los 21 puntos 3D de la mano "normalizados": con la muñeca en el
    origen y divididos por el tamaño de la mano. Así no importa dónde esté la mano ni
    lo lejos que esté de la cámara. La mano izquierda se refleja para que una pose
    grabada con una mano también valga con la otra.
    El parecido es la distancia media (cuadrática) entre los puntos.

Movimientos
    Cada muestra es la trayectoria del centro de la palma, sin los ratos quieta del
    principio y del final, repartida en 32 puntos y escalada para que ocupe un
    cuadrado de lado 1. Así importa la forma del movimiento, no su tamaño ni su velocidad.
    El parecido se mide con DTW (alineamiento dinámico), que tolera que una parte del
    movimiento se haga más rápida que otra.
"""
import math
from collections import deque

from motor.caracteristicas import tamano_mano
from motor.movimiento import clasificar

DIST_MAX_POSE = 0.4      # distancia (en tamaños de mano) a la que el parecido llega a 0
DTW_MAX = 0.35           # distancia DTW media a la que el parecido llega a 0
PUNTOS_TRAYECTORIA = 32
QUIETO = 0.3             # movimientos menores (en tamaños de mano) se consideran "quieto"
RECORRIDO_MINIMO = 1.0   # un movimiento tiene que recorrer al menos esto (tamaños de mano)
PARECIDO_AVISO = 0.6     # a partir de este parecido se avisa de que dos gestos se parecen


def clave(gesto_id):
    """Nombre de la pose de un gesto personalizado dentro del diccionario de poses."""
    return f"custom:{gesto_id}"


# ---------- Poses ----------

def normalizar_pose(mundo, mano):
    ox, oy, oz = mundo[0]
    escala = tamano_mano(mundo)
    signo = -1.0 if mano == "izquierda" else 1.0
    return [[signo * (x - ox) / escala, (y - oy) / escala, (z - oz) / escala] for x, y, z in mundo]


def media_poses(poses):
    """Pose media de varias poses normalizadas (una muestra a partir de varios fotogramas)."""
    n = len(poses)
    return [[sum(p[i][k] for p in poses) / n for k in range(3)] for i in range(21)]


def distancia_pose(a, b):
    return math.sqrt(sum(math.dist(pa, pb) ** 2 for pa, pb in zip(a, b)) / len(a))


def parecido_pose(pose, muestras):
    """0-1: lo que se parece la pose a la muestra más cercana."""
    if not muestras:
        return 0.0
    d = min(distancia_pose(pose, m) for m in muestras)
    return max(0.0, 1.0 - d / DIST_MAX_POSE)


# ---------- Movimientos ----------

def _longitud(puntos):
    return sum(math.dist(a, b) for a, b in zip(puntos, puntos[1:]))


def tramo_en_movimiento(puntos):
    """(inicio, fin) del tramo en que la mano se mueve, sin los ratos quieta de los extremos."""
    if len(puntos) < 2:
        return 0, len(puntos)
    inicio = next((i for i, p in enumerate(puntos) if math.dist(p, puntos[0]) > QUIETO), len(puntos))
    final = next((i for i in range(len(puntos) - 1, -1, -1)
                  if math.dist(puntos[i], puntos[-1]) > QUIETO), -1)
    return max(0, inicio - 1), min(len(puntos), final + 2)


def recortar_quietos(puntos):
    """Quita el principio y el final en que la mano apenas se mueve."""
    inicio, fin = tramo_en_movimiento(puntos)
    return puntos[inicio:fin]


def remuestrear(puntos, n=PUNTOS_TRAYECTORIA):
    """Reparte n puntos a la misma distancia a lo largo de la trayectoria."""
    total = _longitud(puntos)
    if total == 0:
        return [puntos[0]] * n
    paso = total / (n - 1)
    resultado, acumulado, i = [puntos[0]], 0.0, 1
    previo = puntos[0]
    while len(resultado) < n - 1 and i < len(puntos):
        tramo = math.dist(previo, puntos[i])
        if acumulado + tramo >= paso and tramo > 0:
            t = (paso - acumulado) / tramo
            previo = (previo[0] + t * (puntos[i][0] - previo[0]), previo[1] + t * (puntos[i][1] - previo[1]))
            resultado.append(previo)
            acumulado = 0.0
        else:
            acumulado += tramo
            previo = puntos[i]
            i += 1
    while len(resultado) < n:
        resultado.append(puntos[-1])
    return resultado


def normalizar_trayectoria(puntos):
    """Trayectoria (en tamaños de mano) -> forma normalizada, o None si apenas hay movimiento."""
    puntos = recortar_quietos(list(puntos))
    if len(puntos) < 2 or _longitud(puntos) < RECORRIDO_MINIMO:
        return None
    puntos = remuestrear(puntos)
    x0, y0 = puntos[0]
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    lado = max(max(xs) - min(xs), max(ys) - min(ys)) or 1e-6
    return [[(x - x0) / lado, (y - y0) / lado] for x, y in puntos]


def dtw(a, b):
    """Distancia DTW media entre dos trayectorias de la misma longitud."""
    n, m = len(a), len(b)
    infinito = float("inf")
    coste = [[infinito] * (m + 1) for _ in range(n + 1)]
    coste[0][0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d = math.dist(a[i - 1], b[j - 1])
            coste[i][j] = d + min(coste[i - 1][j], coste[i][j - 1], coste[i - 1][j - 1])
    return coste[n][m] / (n + m)


def parecido_trayectoria(trayectoria, muestras):
    if trayectoria is None or not muestras:
        return 0.0
    d = min(dtw(trayectoria, m) for m in muestras)
    return max(0.0, 1.0 - d / DTW_MAX)


class Seguidor:
    """Guarda los últimos segundos de recorrido del centro de la palma (para movimientos)."""

    def __init__(self, segundos=3.0):
        self.segundos = segundos
        self.puntos = deque()  # (tiempo, x, y, tamaño de la mano)

    def vaciar(self):
        self.puntos.clear()

    def anadir(self, ahora, lectura):
        puntos, aspecto = lectura["puntos"], lectura["aspecto"]
        palma = [puntos[i] for i in (0, 5, 9, 13, 17)]
        x = sum(p[0] for p in palma) / 5 * aspecto
        y = sum(p[1] for p in palma) / 5
        tamano = math.dist((puntos[0][0] * aspecto, puntos[0][1]),
                           (puntos[9][0] * aspecto, puntos[9][1])) or 1e-6
        self.puntos.append((ahora, x, y, tamano))
        while self.puntos and ahora - self.puntos[0][0] > self.segundos:
            self.puntos.popleft()

    def quieto(self, ahora, segundos=0.2, margen=0.25):
        """True si la mano lleva `segundos` casi sin moverse (el movimiento ha terminado)."""
        if not self.puntos or ahora - self.puntos[0][0] < segundos:
            return False
        tramo = self.ultimos(segundos, ahora)
        return len(tramo) >= 3 and all(math.dist(p, tramo[-1]) < margen for p in tramo)

    def ultimos(self, segundos, ahora, con_tiempos=False):
        """Recorrido de los últimos `segundos`, en tamaños de mano (y sus instantes si se piden)."""
        tramo = [p for p in self.puntos if ahora - p[0] <= segundos]
        if not tramo:
            return ([], []) if con_tiempos else []
        tamano = sum(p[3] for p in tramo) / len(tramo)
        puntos = [(p[1] / tamano, p[2] / tamano) for p in tramo]
        return (puntos, [p[0] for p in tramo]) if con_tiempos else puntos


# ---------- Puntuar en directo ----------

def puntuar(lectura, gestos, seguidor, ahora):
    """{clave(id): parecido} para los gestos personalizados indicados."""
    if lectura is None:
        return {}
    resultado = {}
    pose = None
    for g in gestos:
        if not g.get("muestras"):
            continue
        if g["tipo"] == "pose":
            if pose is None:
                pose = normalizar_pose(lectura["mundo"], lectura["mano"])
            resultado[clave(g["id"])] = parecido_pose(pose, g["muestras"])
        elif g["tipo"] == "movimiento":
            # Solo se compara cuando la mano se ha parado: así cuenta el movimiento entero
            # y no un trozo que por casualidad se parezca
            if not seguidor.quieto(ahora):
                resultado[clave(g["id"])] = 0.0
                continue
            ventana = g.get("duracion", 1.0) * 1.3 + 0.5
            trayectoria = normalizar_trayectoria(seguidor.ultimos(ventana, ahora))
            resultado[clave(g["id"])] = parecido_trayectoria(trayectoria, g["muestras"])
    return resultado


# ---------- Calidad de las muestras ----------

def consistencia(muestras, tipo):
    """Para cada muestra, cuánto se parece (0-1) a las demás. Una muestra con un valor
    bajo es "rara" (mano mal colocada, otro gesto...) y conviene regrabarla."""
    if len(muestras) < 2:
        return [1.0] * len(muestras)
    parecido = parecido_pose if tipo == "pose" else parecido_trayectoria
    return [parecido(m, muestras[:i] + muestras[i + 1:]) for i, m in enumerate(muestras)]


def sensibilidad_recomendada(puntuaciones, parecido_otros=0.0):
    """Sensibilidad (0,1-0,9) para que se reconozcan todas tus muestras con margen, sin
    llegar a confundirlo con el gesto más parecido."""
    if not puntuaciones:
        return 0.5
    umbral = min(0.85, max(0.35, min(puntuaciones) - 0.10))
    if parecido_otros > umbral - 0.05:
        umbral = min(0.9, parecido_otros + 0.05)  # mejor exigente que confundirlo con otro
    return round(min(0.9, max(0.1, 1 - umbral)), 2)


# ---------- Avisos de parecido ----------

def parecidos(nuevo, otros, etiquetas_muestras=(), nombres=None):
    """Lista de (nombre, parecido) de gestos que se parecen demasiado al nuevo.

    nuevo: gesto personalizado con sus "muestras".
    otros: el resto de gestos (los personalizados se comparan con sus muestras).
    etiquetas_muestras: poses que se reconocieron mientras se grababa cada muestra de pose
        (p. ej. ["Victory", "Victory", "None"...]): sirve para comparar con los predefinidos.
    """
    nombres = nombres or {}
    avisos = []
    muestras = nuevo["muestras"]
    for g in otros:
        if g["id"] == nuevo["id"] or not g.get("muestras") or g["tipo"] != nuevo["tipo"]:
            continue
        if nuevo["tipo"] == "pose":
            p = max(parecido_pose(m, g["muestras"]) for m in muestras)
        else:
            p = max(parecido_trayectoria(m, g["muestras"]) for m in muestras)
        if p >= PARECIDO_AVISO:
            avisos.append((g["nombre"], p))

    if nuevo["tipo"] == "pose" and etiquetas_muestras:
        # Predefinidos: ¿el reconocedor veía casi siempre la misma pose mientras grababas?
        cuentas = {}
        for etiqueta in etiquetas_muestras:
            if etiqueta and etiqueta != "None":
                cuentas[etiqueta] = cuentas.get(etiqueta, 0) + 1
        for etiqueta, veces in cuentas.items():
            proporcion = veces / len(etiquetas_muestras)
            if proporcion >= PARECIDO_AVISO:
                avisos.append((nombres.get(etiqueta, etiqueta), proporcion))

    if nuevo["tipo"] == "movimiento":
        # Predefinidos: ¿es básicamente un deslizamiento recto?
        for m in muestras:
            dx, dy = m[-1][0] - m[0][0], m[-1][1] - m[0][1]
            recto = math.hypot(dx, dy) / (_longitud(m) or 1e-6)
            direccion = clasificar(dx, dy, 0.5)
            if direccion and recto > 0.85:
                nombre = {"izquierda": "Deslizar a la izquierda", "derecha": "Deslizar a la derecha",
                          "arriba": "Deslizar hacia arriba", "abajo": "Deslizar hacia abajo"}[direccion]
                avisos.append((nombre, recto))
                break

    # Sin repetir nombres, el más parecido primero
    mejores = {}
    for nombre, p in avisos:
        mejores[nombre] = max(p, mejores.get(nombre, 0))
    return sorted(mejores.items(), key=lambda x: -x[1])
