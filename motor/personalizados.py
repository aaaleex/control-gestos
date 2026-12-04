"""Gestos personalizados: se reconocen comparando con las muestras que grabó el usuario.

Solo se guardan coordenadas de los puntos de la mano, nunca imágenes.

FORMA de la mano
    Los 21 puntos 3D de la mano "normalizados": con la muñeca en el origen y divididos
    por el tamaño de la mano. Así no importa dónde esté la mano en la imagen ni lo lejos
    que esté de la cámara. La mano izquierda se refleja (x -> -x) para que una forma
    grabada con una mano también valga con la otra.
    Al comparar dos formas se perdona un pequeño giro de la mano (hasta ROTACION_MAX
    grados en el plano de la imagen); un giro mayor cuenta como diferencia. El parecido
    es la distancia media (cuadrática) entre los puntos.
    Además, el estado de cada dedo (estirado / cerrado) tiene que coincidir: si un dedo
    está claramente al revés que en la grabación, no vale aunque el resto se parezca.

RECORRIDO
    La trayectoria del centro de la palma en la imagen (en pantalla, sin reflejar:
    "a la derecha" es a la derecha con cualquier mano), sin los ratos quieta del principio
    y del final, repartida en 32 puntos y escalada para que ocupe un cuadrado de lado 1.
    Así importa la forma del recorrido, no su tamaño ni su velocidad.

Tipos de gesto
    pose:        solo la FORMA, media de los fotogramas mantenidos.
    movimiento:  la secuencia de FORMAS (PASOS_FORMA instantes) y el RECORRIDO, por separado.
                 Las dos cosas tienen que superar su umbral. Ambas se comparan con DTW
                 (alineamiento dinámico), que tolera que una parte se haga más rápida que
                 otra. La forma se compara en cada instante: si la mano se abre a mitad de
                 la grabación, también tiene que abrirse al hacer el gesto.

Formato de las muestras de movimiento (desde la versión con forma):
    {"recorrido": [[x, y] * 32], "formas": [[[x, y, z] * 21] * PASOS_FORMA]}
    Los gestos grabados antes solo tienen la trayectoria (una lista de puntos): se marcan
    como "metodo_antiguo", quedan desactivados y hay que regrabarlos.
"""
import math
from collections import deque

import numpy as np

from motor.caracteristicas import estado_dedos, tamano_mano
from motor.movimiento import clasificar

# Forma
DIST_MAX_POSE = 0.4      # distancia (en tamaños de mano) a la que el parecido llega a 0
ROTACION_MAX = math.radians(30)  # giro de la mano que se perdona al comparar formas
PASOS_FORMA = 12         # instantes de la forma que se guardan de cada movimiento
# Recorrido
DTW_MAX = 0.35           # distancia DTW media a la que el parecido llega a 0
PUNTOS_TRAYECTORIA = 32
QUIETO = 0.3             # movimientos menores (en tamaños de mano) se consideran "quieto"
RECORRIDO_MINIMO = 1.0   # un movimiento tiene que recorrer al menos esto (tamaños de mano)
# Umbrales de los movimientos (se calculan con las muestras al grabar; estos, si faltan)
UMBRAL_FORMA = 0.5
UMBRAL_RECORRIDO = 0.5
AJUSTE_SENSIBILIDAD = 0.5  # la sensibilidad (0,1-0,9) mueve los umbrales ±0,2
PARECIDO_AVISO = 0.6     # a partir de este parecido se avisa de que dos gestos se parecen
MUESTRA_RARA = 0.5       # una muestra que se parece menos que esto a las demás es "rara"
DECIMALES = 4            # al guardar (los archivos ocupan menos)


def clave(gesto_id):
    """Nombre de la pose de un gesto personalizado dentro del diccionario de poses."""
    return f"custom:{gesto_id}"


# ---------- Forma de la mano ----------

def normalizar_pose(mundo, mano):
    """Puntos 3D de la mano -> forma normalizada (muñeca en el origen, tamaño 1, la
    izquierda reflejada como si fuera una derecha)."""
    ox, oy, oz = mundo[0]
    escala = tamano_mano(mundo)
    signo = -1.0 if mano == "izquierda" else 1.0
    return [[signo * (x - ox) / escala, (y - oy) / escala, (z - oz) / escala] for x, y, z in mundo]


def media_poses(poses):
    """Pose media de varias poses normalizadas (una muestra a partir de varios fotogramas)."""
    n = len(poses)
    return [[sum(p[i][k] for p in poses) / n for k in range(3)] for i in range(21)]


_MATRICES = {}  # id de una lista guardada -> (lista, la misma lista como matriz de NumPy)


def como_matriz(lista):
    """La lista como matriz de NumPy. Las de las muestras grabadas se convierten una sola vez
    (convertir listas anidadas en cada fotograma costaba más que la comparación)."""
    if isinstance(lista, np.ndarray):
        return lista
    guardado = _MATRICES.get(id(lista))
    if guardado is not None and guardado[0] is lista:
        return guardado[1]
    matriz = np.asarray(lista, dtype=float)
    if len(_MATRICES) > 2000:
        _MATRICES.clear()
    _MATRICES[id(lista)] = (lista, matriz)
    return matriz


def distancias_formas(a, b):
    """Matriz (len(a) x len(b)) de distancias entre formas, en tamaños de mano.

    A cada par se le quita antes el giro (en el plano de la imagen) que mejor los alinea,
    con un máximo de ROTACION_MAX: un giro pequeño no cuenta, uno grande sí.
    """
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    ax, ay, az = a[..., 0], a[..., 1], a[..., 2]
    bx, by, bz = b[..., 0], b[..., 1], b[..., 2]
    # Producto escalar y "cruzado" de cada par en x-y: dan el mejor ángulo de giro
    punto = ax @ bx.T + ay @ by.T
    cruz = ax @ by.T - ay @ bx.T
    angulo = np.clip(np.arctan2(cruz, punto), -ROTACION_MAX, ROTACION_MAX)
    normas_a = (a ** 2).sum(axis=(1, 2))
    normas_b = (b ** 2).sum(axis=(1, 2))
    cuadrado = (normas_a[:, None] + normas_b[None, :]
                - 2 * (np.cos(angulo) * punto + np.sin(angulo) * cruz + az @ bz.T))
    return np.sqrt(np.maximum(cuadrado, 0) / a.shape[1])


def distancia_pose(a, b):
    return float(distancias_formas([a], [b])[0, 0])


def contradicen(estados_a, estados_b):
    """Dedos que están claramente al revés: estirado en una y cerrado en la otra."""
    return [d for d in estados_a
            if {estados_a[d], estados_b.get(d)} == {"estirado", "cerrado"}]


_ESTADOS_POSE = {}  # id de una forma grabada -> (forma, estado de sus dedos)


def estados_forma(forma):
    """Estado de los dedos de una forma grabada. Se calcula una vez: hacerlo en cada
    fotograma para cada muestra era lo que más tiempo gastaba."""
    guardado = _ESTADOS_POSE.get(id(forma))
    if guardado is None or guardado[0] is not forma:
        if len(_ESTADOS_POSE) > 2000:
            _ESTADOS_POSE.clear()
        guardado = _ESTADOS_POSE[id(forma)] = (forma, estado_dedos(forma))
    return guardado[1]


def parecido_pose(pose, muestras, detalle=None, estados=None):
    """0-1: lo que se parece la pose a la muestra más cercana cuyos dedos coinciden.

    detalle (dict opcional): se rellena con "dedos" (los que están al revés) si se descarta.
    estados: estado de los dedos de `pose`, si ya se ha calculado.
    """
    if not muestras:
        return 0.0
    distancias = distancias_formas([pose], como_matriz(muestras))[0]
    estados = estados or estado_dedos(pose)
    mejor, al_reves = 0.0, None
    for d, muestra in sorted(zip(distancias, muestras), key=lambda x: x[0]):
        dedos = contradicen(estados_forma(muestra), estados)
        if not dedos:
            mejor = max(0.0, 1.0 - float(d) / DIST_MAX_POSE)
            break
        al_reves = al_reves or dedos
    if detalle is not None:
        detalle["dedos"] = [] if mejor > 0 else (al_reves or [])
    return mejor


# ---------- Recorrido ----------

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


def normalizar_trayectoria(puntos, recortar=True):
    """Trayectoria (en tamaños de mano) -> forma normalizada, o None si apenas hay movimiento."""
    puntos = recortar_quietos(list(puntos)) if recortar else list(puntos)
    if len(puntos) < 2 or _longitud(puntos) < RECORRIDO_MINIMO:
        return None
    puntos = remuestrear(puntos)
    x0, y0 = puntos[0]
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    lado = max(max(xs) - min(xs), max(ys) - min(ys)) or 1e-6
    return [[(x - x0) / lado, (y - y0) / lado] for x, y in puntos]


def alinear(matriz):
    """DTW sobre una matriz de distancias (n x m): (coste total, camino [(i, j), ...])."""
    n, m = len(matriz), len(matriz[0])
    infinito = float("inf")
    coste = [[infinito] * (m + 1) for _ in range(n + 1)]
    coste[0][0] = 0.0
    for i in range(1, n + 1):
        fila, anterior, distancias = coste[i], coste[i - 1], matriz[i - 1]
        for j in range(1, m + 1):
            fila[j] = distancias[j - 1] + min(anterior[j], fila[j - 1], anterior[j - 1])
    # El camino, de atrás hacia delante
    camino, i, j = [], n, m
    while i > 0 and j > 0:
        camino.append((i - 1, j - 1))
        _, i, j = min((coste[i - 1][j - 1], i - 1, j - 1), (coste[i - 1][j], i - 1, j),
                      (coste[i][j - 1], i, j - 1))
    return coste[n][m], camino[::-1]


def dtw(a, b):
    """Distancia DTW media entre dos trayectorias."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    matriz = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2).tolist()
    return alinear(matriz)[0] / (len(a) + len(b))


def parecido_trayectoria(trayectoria, muestras):
    """0-1: lo que se parece el recorrido al de la muestra más cercana. Acepta muestras del
    formato nuevo (diccionarios) o trayectorias sueltas."""
    if trayectoria is None or not muestras:
        return 0.0
    d = min(dtw(trayectoria, recorrido_de(m)) for m in muestras)
    return max(0.0, 1.0 - d / DTW_MAX)


def recorrido_de(muestra):
    return muestra["recorrido"] if isinstance(muestra, dict) else muestra


# ---------- Movimiento = secuencia de formas + recorrido ----------

def es_antiguo(gesto):
    """Movimiento personalizado grabado con el método antiguo (solo trayectoria)."""
    return (gesto.get("personalizado") and gesto["tipo"] == "movimiento"
            and not (gesto.get("muestras") and all(isinstance(m, dict) for m in gesto["muestras"])))


def marcar_antiguos(gestos):
    """Marca (y desactiva) los movimientos grabados con el método antiguo. No borra nada.
    Devuelve los que se han marcado ahora."""
    marcados = []
    for g in gestos:
        if es_antiguo(g):
            if not g.get("metodo_antiguo"):
                marcados.append(g)
            g["metodo_antiguo"] = True
            g["activo"] = False
        elif g.get("metodo_antiguo"):
            g["metodo_antiguo"] = False  # ya regrabado
    return marcados


def _redondear(valores):
    if isinstance(valores, (list, tuple)):
        return [_redondear(v) for v in valores]
    return round(float(valores), DECIMALES)


def _repartir(lista, n):
    """n elementos repartidos a lo largo de la lista (los más cercanos, sin mezclar)."""
    if len(lista) == 1:
        return [lista[0]] * n
    return [lista[round(i * (len(lista) - 1) / (n - 1))] for i in range(n)]


def _tramo(seguidor, segundos, ahora):
    """Del seguidor: (trayectoria normalizada, formas en PASOS_FORMA instantes, duración)
    del último movimiento, o None si apenas hay movimiento."""
    puntos, tiempos, manos = seguidor.ultimos(segundos, ahora, con_tiempos=True, con_manos=True)
    inicio, fin = tramo_en_movimiento(puntos)
    trayectoria = normalizar_trayectoria(puntos[inicio:fin], recortar=False)
    if trayectoria is None:
        return None
    formas = [normalizar_pose(mundo, mano) for mundo, mano in _repartir(manos[inicio:fin], PASOS_FORMA)]
    return trayectoria, formas, tiempos[fin - 1] - tiempos[inicio]


def muestra_movimiento(seguidor, ahora, segundos):
    """Muestra grabada con los últimos `segundos` del seguidor: (muestra, duración) o None."""
    tramo = _tramo(seguidor, segundos, ahora)
    if tramo is None:
        return None
    trayectoria, formas, duracion = tramo
    return {"recorrido": _redondear(trayectoria), "formas": _redondear(formas)}, duracion


def _estados(formas):
    return [estado_dedos(f) for f in formas]


def _dedos_al_reves(estados_muestra, estados_vivo, camino):
    """Comprobación estricta: dedos que en un momento clave de la muestra están claramente
    al revés en el gesto que se está haciendo.

    Un momento clave de un dedo es un instante en que en la muestra está claramente
    estirado o cerrado, igual que en los instantes vecinos (no está cambiando). Se mira
    con qué instantes del gesto lo ha emparejado el DTW: si en todos está al revés, falla.
    """
    emparejados = {}
    for i, j in camino:
        emparejados.setdefault(i, []).append(j)
    al_reves = []
    for dedo in estados_muestra[0]:
        for i, estados in enumerate(estados_muestra):
            estado = estados[dedo]
            vecinos = estados_muestra[max(0, i - 1):i + 2]
            if estado == "medio" or any(v[dedo] != estado for v in vecinos):
                continue
            contrario = "cerrado" if estado == "estirado" else "estirado"
            if all(estados_vivo[j][dedo] == contrario for j in emparejados[i]):
                al_reves.append(dedo)
                break
    return al_reves


def comparar_movimiento(trayectoria, formas, muestras, estados_muestras=None):
    """Parecido de un movimiento con las muestras de un gesto.

    Devuelve {"forma": 0-1, "recorrido": 0-1, "dedos": [dedos al revés]}: la mejor
    puntuación de forma (entre las muestras cuyos dedos coinciden) y la mejor de recorrido.
    """
    estados_vivo = _estados(formas)
    if estados_muestras is None:
        estados_muestras = [_estados(m["formas"]) for m in muestras]
    forma, al_reves = 0.0, []
    for muestra, estados in zip(muestras, estados_muestras):
        coste, camino = alinear(distancias_formas(como_matriz(muestra["formas"]), formas).tolist())
        dedos = _dedos_al_reves(estados, estados_vivo, camino)
        if dedos:
            al_reves = al_reves or dedos
            continue
        forma = max(forma, 1.0 - (coste / len(camino)) / DIST_MAX_POSE)
    recorrido = parecido_trayectoria(trayectoria, muestras)
    return {"forma": max(0.0, forma), "recorrido": recorrido, "dedos": [] if forma > 0 else al_reves}


def umbrales(gesto):
    """(umbral de forma, umbral de recorrido) de un movimiento, con su sensibilidad aplicada:
    más sensible = umbrales más bajos."""
    ajuste = (0.5 - gesto.get("sensibilidad", 0.5)) * AJUSTE_SENSIBILIDAD
    return tuple(min(0.95, max(0.05, round(gesto.get(campo, defecto) + ajuste, 3)))
                 for campo, defecto in (("umbral_forma", UMBRAL_FORMA),
                                        ("umbral_recorrido", UMBRAL_RECORRIDO)))


def puntuacion_conjunta(resultado, umbral_forma, umbral_recorrido):
    """Un solo número para el detector: llega a 0,5 cuando forma Y recorrido superan su
    umbral (la peor de las dos manda). 0 si algún dedo está al revés."""
    if resultado["dedos"]:
        return 0.0
    peor = min(resultado["forma"] / umbral_forma, resultado["recorrido"] / umbral_recorrido)
    return min(1.0, 0.5 * peor)


class Seguidor:
    """Guarda los últimos segundos de la mano: centro de la palma (recorrido) y los puntos
    3D (forma). La forma solo se normaliza cuando hace falta compararla."""

    def __init__(self, segundos=3.0):
        self.segundos = segundos
        self.puntos = deque()  # (tiempo, x, y, tamaño de la mano, puntos 3D, mano)
        self.cache = {}        # resultados ya calculados para el movimiento actual

    def vaciar(self):
        self.puntos.clear()
        self.cache.clear()

    def anadir(self, ahora, lectura):
        puntos, aspecto = lectura["puntos"], lectura["aspecto"]
        palma = [puntos[i] for i in (0, 5, 9, 13, 17)]
        x = sum(p[0] for p in palma) / 5 * aspecto
        y = sum(p[1] for p in palma) / 5
        tamano = math.dist((puntos[0][0] * aspecto, puntos[0][1]),
                           (puntos[9][0] * aspecto, puntos[9][1])) or 1e-6
        self.puntos.append((ahora, x, y, tamano, lectura["mundo"], lectura["mano"]))
        while self.puntos and ahora - self.puntos[0][0] > self.segundos:
            self.puntos.popleft()

    def quieto(self, ahora, segundos=0.2, margen=0.25):
        """True si la mano lleva `segundos` casi sin moverse (el movimiento ha terminado)."""
        if not self.puntos or ahora - self.puntos[0][0] < segundos:
            return False
        tramo = self.ultimos(segundos, ahora)
        return len(tramo) >= 3 and all(math.dist(p, tramo[-1]) < margen for p in tramo)

    def se_ha_movido(self, ahora, segundos):
        """True si en los últimos `segundos` la mano se ha alejado claramente de donde estaba
        (se mira la distancia al primer punto, no lo recorrido: el temblor de una mano
        quieta también suma recorrido)."""
        puntos = self.ultimos(segundos, ahora)
        return bool(puntos) and max(math.dist(p, puntos[0]) for p in puntos) >= RECORRIDO_MINIMO * 0.7

    def ultimos(self, segundos, ahora, con_tiempos=False, con_manos=False):
        """Recorrido de los últimos `segundos`, en tamaños de mano (y, si se piden, sus
        instantes y los (puntos 3D, mano) de cada fotograma)."""
        tramo = [p for p in self.puntos if ahora - p[0] <= segundos]
        if not tramo:
            puntos = []
        else:
            tamano = sum(p[3] for p in tramo) / len(tramo)
            puntos = [(p[1] / tamano, p[2] / tamano) for p in tramo]
        if not (con_tiempos or con_manos):
            return puntos
        resultado = (puntos,)
        if con_tiempos:
            resultado += ([p[0] for p in tramo],)
        if con_manos:
            resultado += ([(p[4], p[5]) for p in tramo],)
        return resultado


# ---------- Puntuar en directo ----------

_ESTADOS = {}  # id de la lista de muestras -> (muestras, estados de sus dedos)


def _estados_muestras(gesto):
    """Estado de los dedos en cada instante de cada muestra (se calcula una vez por gesto,
    y otra vez si se regraba: entonces la lista de muestras es otra)."""
    muestras = gesto["muestras"]
    guardado = _ESTADOS.get(id(muestras))
    if guardado is None or guardado[0] is not muestras:
        if len(_ESTADOS) > 100:
            _ESTADOS.clear()
        guardado = _ESTADOS[id(muestras)] = (muestras, [_estados(m["formas"]) for m in muestras])
    return guardado[1]


def evaluar_movimiento(gesto, seguidor, ahora):
    """Resultado del último movimiento (cuando la mano se ha parado) o None si aún se mueve.

    {"forma", "recorrido", "dedos", "umbral_forma", "umbral_recorrido", "valor"}
    """
    # Solo se compara cuando la mano se ha parado: así cuenta el movimiento entero
    # y no un trozo que por casualidad se parezca
    if not seguidor.quieto(ahora):
        return None
    ventana = gesto.get("duracion", 1.0) * 1.3 + 0.5
    puntos, tiempos = seguidor.ultimos(ventana, ahora, con_tiempos=True)
    inicio, fin = tramo_en_movimiento(puntos)
    if fin - inicio < 2:
        return None
    # Mientras la mano sigue quieta, el movimiento es el mismo: no se recalcula
    clave_cache = (gesto["id"], id(gesto["muestras"]), tiempos[inicio], tiempos[fin - 1],
                   gesto.get("sensibilidad"))
    if clave_cache in seguidor.cache:
        return seguidor.cache[clave_cache]
    tramo = _tramo(seguidor, ventana, ahora)
    if tramo is None:
        resultado = {"forma": 0.0, "recorrido": 0.0, "dedos": []}
    else:
        trayectoria, formas, _ = tramo
        resultado = comparar_movimiento(trayectoria, formas, gesto["muestras"], _estados_muestras(gesto))
    uf, ur = umbrales(gesto)
    resultado.update(umbral_forma=uf, umbral_recorrido=ur, valor=puntuacion_conjunta(resultado, uf, ur))
    seguidor.cache[clave_cache] = resultado
    return resultado


def puntuar(lectura, gestos, seguidor, ahora, detalles=None):
    """{clave(id): parecido} para los gestos personalizados indicados.

    Poses: el parecido de la forma (0-1). Movimientos: la puntuación conjunta, que llega a
    0,5 cuando forma y recorrido superan los dos su umbral.
    detalles (dict opcional): se rellena con el resultado completo de cada gesto (para la
    pantalla de prueba).
    """
    if lectura is None:
        return {}
    resultado = {}
    pose = estados = None
    for g in gestos:
        if not g.get("muestras") or g.get("metodo_antiguo") or es_antiguo(g) or g.get("mano") == "ambas":
            continue  # (los de las dos manos los puntúa motor/dos_manos.py)
        if g["tipo"] == "pose":
            if pose is None:  # una vez por fotograma, no una por gesto
                pose = normalizar_pose(lectura["mundo"], lectura["mano"])
                # (el estado de los dedos no cambia al normalizar: si analizar() ya lo
                # calculó, se reutiliza)
                estados = lectura.get("estados") or estado_dedos(pose)
            detalle = {}
            resultado[clave(g["id"])] = parecido_pose(pose, g["muestras"], detalle, estados)
            if detalles is not None:
                detalles[clave(g["id"])] = {"forma": resultado[clave(g["id"])], **detalle}
        elif g["tipo"] == "movimiento":
            evaluacion = evaluar_movimiento(g, seguidor, ahora)
            resultado[clave(g["id"])] = evaluacion["valor"] if evaluacion else 0.0
            if detalles is not None and evaluacion:
                detalles[clave(g["id"])] = evaluacion
    return resultado


# ---------- Una mano o dos: comparar muestras del mismo tipo ----------

def _comparar(viva, muestras):
    """Compara un movimiento (con el formato de las muestras) con unas muestras, sea de una
    mano o de dos (motor/dos_manos.py)."""
    from motor import dos_manos
    if dos_manos.es_doble(viva):
        return dos_manos.comparar_movimiento(viva, muestras)
    return comparar_movimiento(viva["recorrido"], viva["formas"], muestras)


def _parecido_pose(viva, muestras):
    from motor import dos_manos
    if dos_manos.es_doble(viva):
        return dos_manos.parecido_pose(viva, muestras)
    return parecido_pose(viva, muestras)


def _mismo_tipo(a, b):
    """¿Son muestras comparables? (las dos de una mano o las dos de dos manos)"""
    from motor import dos_manos
    return dos_manos.es_doble(a) == dos_manos.es_doble(b)


# ---------- Calidad de las muestras y umbrales ----------

def consistencia_detallada(muestras, tipo):
    """Para cada muestra, cuánto se parece (0-1) a las demás: {"forma": [...], "recorrido": [...]}
    (las poses solo tienen forma)."""
    n = len(muestras)
    if n < 2:
        return {"forma": [1.0] * n, "recorrido": [1.0] * n if tipo == "movimiento" else []}
    if tipo == "pose":
        return {"forma": [_parecido_pose(m, muestras[:i] + muestras[i + 1:]) for i, m in enumerate(muestras)],
                "recorrido": []}
    formas, recorridos = [], []
    for i, m in enumerate(muestras):
        r = _comparar(m, muestras[:i] + muestras[i + 1:])
        formas.append(r["forma"])
        recorridos.append(r["recorrido"])
    return {"forma": formas, "recorrido": recorridos}


def consistencia(muestras, tipo):
    """Para cada muestra, cuánto se parece (0-1) a las demás (lo peor de forma y recorrido).
    Una muestra con un valor bajo es "rara" (mano mal colocada, otro gesto...)."""
    if tipo == "movimiento" and muestras and not all(isinstance(m, dict) for m in muestras):
        return [parecido_trayectoria(m, muestras[:i] + muestras[i + 1:]) if len(muestras) > 1 else 1.0
                for i, m in enumerate(muestras)]  # formato antiguo (solo para mostrarlas)
    detalle = consistencia_detallada(muestras, tipo)
    if tipo == "pose":
        return detalle["forma"]
    return [min(f, r) for f, r in zip(detalle["forma"], detalle["recorrido"])]


def muestra_rara(muestras, tipo):
    """Índice de la muestra que menos se parece a las demás si es demasiado distinta, o None."""
    if len(muestras) < 3:
        return None
    puntuaciones = consistencia(muestras, tipo)
    peor = min(range(len(puntuaciones)), key=puntuaciones.__getitem__)
    return peor if puntuaciones[peor] < MUESTRA_RARA else None


def resumen_calidad(muestras, tipo):
    """{"buenas", "total", "forma", "recorrido"}: cuántas muestras se parecen lo bastante a
    las demás y el parecido medio entre ellas (de forma y de recorrido)."""
    detalle = consistencia_detallada(muestras, tipo)
    total = len(muestras)
    peores = consistencia(muestras, tipo) if total else []
    media = lambda valores: sum(valores) / len(valores) if valores else None  # noqa: E731
    return {"buenas": sum(1 for p in peores if p >= MUESTRA_RARA), "total": total,
            "forma": media(detalle["forma"]), "recorrido": media(detalle["recorrido"])}


def sensibilidad_recomendada(puntuaciones, parecido_otros=0.0):
    """Sensibilidad (0,1-0,9) de una pose para que se reconozcan todas tus muestras con
    margen, sin llegar a confundirla con el gesto más parecido."""
    if not puntuaciones:
        return 0.5
    umbral = min(0.85, max(0.35, min(puntuaciones) - 0.10))
    if parecido_otros > umbral - 0.05:
        umbral = min(0.9, parecido_otros + 0.05)  # mejor exigente que confundirlo con otro
    return round(min(0.9, max(0.1, 1 - umbral)), 2)


def umbrales_sugeridos(muestras, otros=(), fondo=()):
    """Umbrales de forma y de recorrido de un movimiento nuevo, a partir de sus muestras.

    - Se parte de lo parecidas que son las muestras entre sí (dejando cada vez una fuera),
      con un margen para la variación de cada día.
    - Se comprueba con las muestras de los otros movimientos personalizados y con los
      "gestos de fondo" (manos en reposo, hablando, tecleando...) si los hay: si alguno
      superaría los dos umbrales, se suben y se avisa.

    otros: gestos (con "nombre" y "muestras"). fondo: muestras sueltas (mismo formato).
    Devuelve {"forma", "recorrido", "confusiones": [(nombre, forma, recorrido)]}.
    """
    detalle = consistencia_detallada(muestras, "movimiento")
    forma = min(0.8, max(0.3, min(detalle["forma"], default=1.0) - 0.15))
    recorrido = min(0.8, max(0.3, min(detalle["recorrido"], default=1.0) - 0.15))
    candidatos = [(g["nombre"], g["muestras"]) for g in otros
                  if g.get("personalizado") and g["tipo"] == "movimiento" and not es_antiguo(g)
                  and g["muestras"] and _mismo_tipo(g["muestras"][0], muestras[0])]
    if fondo:
        candidatos.append(("Gestos de fondo", list(fondo)))
    confusiones = []
    for nombre, otras in candidatos:
        peor = None
        for m in otras:
            r = _comparar(m, muestras)
            if r["dedos"]:
                continue
            if r["forma"] >= forma - 0.05 and r["recorrido"] >= recorrido - 0.05:
                peor = r if peor is None or min(r["forma"], r["recorrido"]) > min(peor["forma"], peor["recorrido"]) else peor
        if peor is not None:
            confusiones.append((nombre, peor["forma"], peor["recorrido"]))
            # Se sube el umbral en el que hay más margen hasta dejarlo fuera
            if 1 - peor["forma"] >= 1 - peor["recorrido"]:
                forma = min(0.9, max(forma, peor["forma"] + 0.05))
            else:
                recorrido = min(0.9, max(recorrido, peor["recorrido"] + 0.05))
    return {"forma": round(forma, 2), "recorrido": round(recorrido, 2), "confusiones": confusiones}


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
        if (g["id"] == nuevo["id"] or not g.get("muestras") or g["tipo"] != nuevo["tipo"] or es_antiguo(g)
                or not _mismo_tipo(g["muestras"][0], muestras[0])):
            continue
        if nuevo["tipo"] == "pose":
            p = max(_parecido_pose(m, g["muestras"]) for m in muestras)
        else:
            # Un movimiento solo se confunde con otro si se parecen la forma Y el recorrido
            p = 0.0
            for m in muestras:
                r = _comparar(m, g["muestras"])
                p = max(p, min(r["forma"], r["recorrido"]))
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

    if nuevo["tipo"] == "movimiento" and nuevo.get("mano") != "ambas":
        # Predefinidos (no miran la forma de la mano): ¿es básicamente un deslizamiento recto?
        for m in muestras:
            m = recorrido_de(m)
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
