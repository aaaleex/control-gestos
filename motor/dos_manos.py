"""Gestos personalizados de las DOS manos a la vez (modo de mano "ambas").

Mismas reglas que los de una mano (motor/personalizados.py): tienen que coincidir la FORMA
y el MOVIMIENTO, cada uno con su umbral. Lo que cambia es qué se guarda:

Pose de dos manos
    {"izquierda": forma, "derecha": forma}: la forma media de cada mano. Las dos tienen que
    parecerse (manda la peor) y en las dos se comprueba el estado de los dedos.

Movimiento de dos manos
    {"recorrido": [[xi, yi, xd, yd] * 32],      el centro de la palma de cada mano a la vez
     "formas":    [[forma_izq, forma_der] * 12],
     "relacion":  [[distancia, inclinacion, entre] * 12]}

    - recorrido: las dos palmas juntas, en tamaños de mano, con el punto medio inicial como
      origen y escaladas a un cuadrado de lado 1 (cuenta cómo se mueve cada mano y dónde
      está respecto de la otra, no el tamaño total ni la velocidad).
    - relacion: en cada instante, distancia entre las muñecas (en tamaños de mano: SIN
      escalar, así "se acercan" y "se separan" se distinguen), inclinación de la línea que las
      une y ángulo entre las dos manos (hacia dónde apunta cada una), en grados.
    - El "recorrido" que se compara con su umbral es el peor de recorrido y relación.

Las manos se identifican por su lateralidad (izquierda/derecha según MediaPipe), nunca por
el orden en que se detectan.
"""
import math
from collections import deque

import numpy as np

from motor import personalizados as pers
from motor.caracteristicas import estado_dedos

PALMA = (0, 5, 9, 13, 17)
REL_MAX = 1.0          # distancia media de la relación a la que el parecido llega a 0
ESCALA_DISTANCIA = 1.0  # una diferencia de 1 tamaño de mano entre muñecas cuenta 1
ESCALA_ANGULO = 45.0    # una diferencia de 45° cuenta 1


def es_doble(muestra):
    """¿Es una muestra de dos manos? (pose o movimiento)"""
    return isinstance(muestra, dict) and ("izquierda" in muestra or "relacion" in muestra)


def _palma(lectura):
    """(x, y) del centro de la palma en la imagen (x corregida por el aspecto) y tamaño de la mano."""
    puntos, aspecto = lectura["puntos"], lectura["aspecto"]
    x = sum(puntos[i][0] for i in PALMA) / 5 * aspecto
    y = sum(puntos[i][1] for i in PALMA) / 5
    tamano = math.dist((puntos[0][0] * aspecto, puntos[0][1]), (puntos[9][0] * aspecto, puntos[9][1])) or 1e-6
    return x, y, tamano


def _angulo(dx, dy):
    return math.degrees(math.atan2(dy, dx))


def _diferencia_angulo(a, b):
    """Diferencia entre dos ángulos en grados, entre -180 y 180."""
    return (a - b + 180) % 360 - 180


def relacion(izq, der):
    """[distancia entre muñecas (tamaños de mano), inclinación de la línea izq->der (°),
    ángulo entre las dos manos (°)] a partir de dos lecturas."""
    ai, ad = izq["aspecto"], der["aspecto"]
    mi = (izq["puntos"][0][0] * ai, izq["puntos"][0][1])
    md = (der["puntos"][0][0] * ad, der["puntos"][0][1])
    tamano = (_palma(izq)[2] + _palma(der)[2]) / 2
    # Dirección de cada mano: de la muñeca a la base del corazón
    di = _angulo(izq["puntos"][9][0] * ai - mi[0], izq["puntos"][9][1] - mi[1])
    dd = _angulo(der["puntos"][9][0] * ad - md[0], der["puntos"][9][1] - md[1])
    return [math.dist(mi, md) / tamano, _angulo(md[0] - mi[0], md[1] - mi[1]), _diferencia_angulo(dd, di)]


def _distancias_relacion(a, b):
    """Matriz de distancias entre dos secuencias de relación."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    dd = (a[:, None, 0] - b[None, :, 0]) / ESCALA_DISTANCIA
    angulos = (a[:, None, 1:] - b[None, :, 1:] + 180) % 360 - 180
    return np.sqrt(dd ** 2 + ((angulos / ESCALA_ANGULO) ** 2).sum(axis=2))


# ---------- Seguir las dos manos ----------

class SeguidorDos:
    """Últimos segundos de los fotogramas en que se ven LAS DOS manos."""

    def __init__(self, segundos=3.0):
        self.segundos = segundos
        self.puntos = deque()  # (tiempo, palma izq, palma der, tamaño medio, lectura izq, lectura der)
        self.cache = {}

    def vaciar(self):
        self.puntos.clear()
        self.cache.clear()

    def anadir(self, ahora, izq, der):
        xi, yi, ti = _palma(izq)
        xd, yd, td = _palma(der)
        self.puntos.append((ahora, (xi, yi), (xd, yd), (ti + td) / 2, izq, der))
        while self.puntos and ahora - self.puntos[0][0] > self.segundos:
            self.puntos.popleft()

    def ultimos(self, segundos, ahora):
        """(puntos [(xi, yi, xd, yd)] en tamaños de mano, tiempos, [(lectura izq, lectura der)])"""
        tramo = [p for p in self.puntos if ahora - p[0] <= segundos]
        if not tramo:
            return [], [], []
        tamano = sum(p[3] for p in tramo) / len(tramo)
        puntos = [(p[1][0] / tamano, p[1][1] / tamano, p[2][0] / tamano, p[2][1] / tamano) for p in tramo]
        return puntos, [p[0] for p in tramo], [(p[4], p[5]) for p in tramo]

    def quieto(self, ahora, segundos=0.2, margen=0.25):
        """True si las dos manos llevan `segundos` casi sin moverse."""
        if not self.puntos or ahora - self.puntos[0][0] < segundos:
            return False
        puntos = self.ultimos(segundos, ahora)[0]
        ultimo = puntos[-1] if puntos else None
        return len(puntos) >= 3 and all(math.dist(p[:2], ultimo[:2]) < margen and math.dist(p[2:], ultimo[2:]) < margen
                                        for p in puntos)

    def se_ha_movido(self, ahora, segundos):
        """True si alguna de las dos manos se ha alejado claramente de donde estaba."""
        puntos = self.ultimos(segundos, ahora)[0]
        if not puntos:
            return False
        lejos = max(max(math.dist(p[:2], puntos[0][:2]), math.dist(p[2:], puntos[0][2:])) for p in puntos)
        return lejos >= pers.RECORRIDO_MINIMO * 0.7


# ---------- Muestras ----------

def _remuestrear(puntos, n=pers.PUNTOS_TRAYECTORIA):
    """n puntos repartidos a la misma distancia a lo largo de un recorrido de cualquier dimensión."""
    puntos = np.asarray(puntos, dtype=float)
    pasos = np.linalg.norm(np.diff(puntos, axis=0), axis=1)
    acumulado = np.concatenate([[0.0], np.cumsum(pasos)])
    if acumulado[-1] == 0:
        return np.repeat(puntos[:1], n, axis=0)
    objetivo = np.linspace(0, acumulado[-1], n)
    return np.stack([np.interp(objetivo, acumulado, puntos[:, k]) for k in range(puntos.shape[1])], axis=1)


def normalizar_recorrido(puntos):
    """Recorrido de las dos palmas (en tamaños de mano, ya sin los ratos quietos) -> forma
    normalizada, o None si casi no hay movimiento."""
    if len(puntos) < 2 or pers._longitud(puntos) < pers.RECORRIDO_MINIMO:
        return None
    r = _remuestrear(puntos)
    medio = ((r[0, 0] + r[0, 2]) / 2, (r[0, 1] + r[0, 3]) / 2)
    xs, ys = r[:, [0, 2]], r[:, [1, 3]]
    lado = max(xs.max() - xs.min(), ys.max() - ys.min()) or 1e-6
    r[:, [0, 2]] = (xs - medio[0]) / lado
    r[:, [1, 3]] = (ys - medio[1]) / lado
    return r.tolist()


def tramo(seguidor, segundos, ahora):
    """Del seguidor: (muestra en vivo con el formato de las muestras, duración) o None."""
    puntos, tiempos, lecturas = seguidor.ultimos(segundos, ahora)
    inicio, fin = pers.tramo_en_movimiento(puntos)
    recorrido = normalizar_recorrido(puntos[inicio:fin])
    if recorrido is None:
        return None
    pares = pers._repartir(lecturas[inicio:fin], pers.PASOS_FORMA)
    viva = {"recorrido": recorrido,
            "formas": [[pers.normalizar_pose(i["mundo"], "izquierda"), pers.normalizar_pose(d["mundo"], "derecha")]
                       for i, d in pares],
            "relacion": [relacion(i, d) for i, d in pares]}
    return viva, tiempos[fin - 1] - tiempos[inicio]


def muestra_movimiento(seguidor, ahora, segundos):
    """Muestra de un movimiento de dos manos: (muestra, duración) o None."""
    resultado = tramo(seguidor, segundos, ahora)
    if resultado is None:
        return None
    viva, duracion = resultado
    return {clave: pers._redondear(valor) for clave, valor in viva.items()}, duracion


def pose_doble(izq, der):
    """Forma de las dos manos de un fotograma (para grabar o comparar una pose de dos manos)."""
    return {"izquierda": pers.normalizar_pose(izq["mundo"], "izquierda"),
            "derecha": pers.normalizar_pose(der["mundo"], "derecha")}


def media_poses_dobles(poses):
    return {mano: pers.media_poses([p[mano] for p in poses]) for mano in ("izquierda", "derecha")}


# ---------- Comparar ----------

def parecido_pose(viva, muestras, detalle=None):
    """0-1: pose de dos manos. Cuenta la peor de las dos manos, con la muestra más parecida."""
    mejor, al_reves = 0.0, []
    for m in muestras:
        d_izq, d_der = {}, {}
        p = min(pers.parecido_pose(viva["izquierda"], [m["izquierda"]], d_izq),
                pers.parecido_pose(viva["derecha"], [m["derecha"]], d_der))
        if p > mejor:
            mejor = p
        if p == 0 and not al_reves:
            al_reves = [["izquierda", d] for d in d_izq.get("dedos", [])] + \
                       [["derecha", d] for d in d_der.get("dedos", [])]
    if detalle is not None:
        detalle["dedos"] = [] if mejor > 0 else al_reves
    return mejor


_ESTADOS = {}


def _estados(muestras):
    """Estado de los dedos de cada mano en cada instante de cada muestra (con caché)."""
    guardado = _ESTADOS.get(id(muestras))
    if guardado is None or guardado[0] is not muestras:
        if len(_ESTADOS) > 100:
            _ESTADOS.clear()
        estados = [{mano: [estado_dedos(par[k]) for par in m["formas"]] for k, mano in enumerate(("izquierda", "derecha"))}
                   for m in muestras]
        guardado = _ESTADOS[id(muestras)] = (muestras, estados)
    return guardado[1]


def comparar_movimiento(viva, muestras):
    """{"forma", "recorrido" (el peor de recorrido y relación), "relacion", "dedos"}.

    dedos: [[mano, dedo], ...] que están al revés que en la grabación."""
    estados_vivo = {mano: [estado_dedos(par[k]) for par in viva["formas"]]
                    for k, mano in enumerate(("izquierda", "derecha"))}
    forma, al_reves = 0.0, []
    for m, estados in zip(muestras, _estados(muestras)):
        grabadas, vivas = pers.como_matriz(m["formas"]), np.asarray(viva["formas"], dtype=float)
        matriz = (pers.distancias_formas(grabadas[:, 0], vivas[:, 0])
                  + pers.distancias_formas(grabadas[:, 1], vivas[:, 1])) / 2
        coste, camino = pers.alinear(matriz.tolist())
        dedos = [[mano, d] for mano in ("izquierda", "derecha")
                 for d in pers._dedos_al_reves(estados[mano], estados_vivo[mano], camino)]
        if dedos:
            al_reves = al_reves or dedos
            continue
        forma = max(forma, 1.0 - (coste / len(camino)) / pers.DIST_MAX_POSE)
    recorrido = max(0.0, 1.0 - min(pers.dtw(viva["recorrido"], m["recorrido"]) for m in muestras) / pers.DTW_MAX)
    rel = 0.0
    for m in muestras:
        coste, camino = pers.alinear(_distancias_relacion(m["relacion"], viva["relacion"]).tolist())
        rel = max(rel, 1.0 - (coste / len(camino)) / REL_MAX)
    return {"forma": max(0.0, forma), "recorrido": min(recorrido, rel), "solo_recorrido": recorrido,
            "relacion": rel, "dedos": [] if forma > 0 else al_reves}


# ---------- En directo ----------

def evaluar_movimiento(gesto, seguidor, ahora):
    """Como personalizados.evaluar_movimiento, para un movimiento de dos manos."""
    if not seguidor.quieto(ahora):
        return None
    ventana = gesto.get("duracion", 1.0) * 1.3 + 0.5
    puntos, tiempos, _ = seguidor.ultimos(ventana, ahora)
    inicio, fin = pers.tramo_en_movimiento(puntos)
    if fin - inicio < 2:
        return None
    clave_cache = (gesto["id"], id(gesto["muestras"]), tiempos[inicio], tiempos[fin - 1], gesto.get("sensibilidad"))
    if clave_cache in seguidor.cache:
        return seguidor.cache[clave_cache]
    resultado = tramo(seguidor, ventana, ahora)
    if resultado is None:
        evaluacion = {"forma": 0.0, "recorrido": 0.0, "relacion": 0.0, "solo_recorrido": 0.0, "dedos": []}
    else:
        evaluacion = comparar_movimiento(resultado[0], gesto["muestras"])
    uf, ur = pers.umbrales(gesto)
    evaluacion.update(umbral_forma=uf, umbral_recorrido=ur, valor=pers.puntuacion_conjunta(evaluacion, uf, ur))
    seguidor.cache[clave_cache] = evaluacion
    return evaluacion


def puntuar(izq, der, gestos, seguidor, ahora, detalles=None):
    """{clave(id): puntuación} de los gestos personalizados de dos manos (como personalizados.puntuar)."""
    resultado = {}
    if izq is None or der is None:
        return resultado
    pose = None
    for g in gestos:
        if g.get("mano") != "ambas" or not g.get("muestras") or not all(es_doble(m) for m in g["muestras"]):
            continue
        clave = pers.clave(g["id"])
        if g["tipo"] == "pose":
            pose = pose or pose_doble(izq, der)
            detalle = {}
            resultado[clave] = parecido_pose(pose, g["muestras"], detalle)
            if detalles is not None:
                detalles[clave] = {"forma": resultado[clave], **detalle}
        elif g["tipo"] == "movimiento":
            evaluacion = evaluar_movimiento(g, seguidor, ahora)
            resultado[clave] = evaluacion["valor"] if evaluacion else 0.0
            if detalles is not None and evaluacion:
                detalles[clave] = evaluacion
    return resultado
