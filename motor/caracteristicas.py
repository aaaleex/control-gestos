"""Poses calculadas con los 21 puntos de la mano.

Se usan los puntos "mundo" de MediaPipe (en metros, centrados en la mano), así que los
cálculos no dependen de la posición de la mano en la imagen ni de la distancia a la
cámara. Todas las distancias se comparan con el tamaño de la propia mano.

Estado de cada dedo (como hace Google en su propio reconocedor): se suman los ángulos de
sus tres articulaciones. Recto (poco ángulo) = estirado; muy doblado = cerrado; y entre
medias = "a medias", que no cuenta ni como estirado ni como cerrado. Ese margen evita que
un dedo dudoso convierta una palma en "4 dedos" o un puño en otra cosa.

Numeración de los puntos (MediaPipe):
    0 muñeca · pulgar 1-4 · índice 5-8 · corazón 9-12 · anular 13-16 · meñique 17-20
    (en cada dedo: base, articulación media, articulación superior, punta)
"""
import math

MUNECA = 0
PULGAR_PUNTA, PULGAR_IP = 4, 3
INDICE_BASE, INDICE_PUNTA = 5, 8
CORAZON_BASE = 9
LARGOS = ("indice", "corazon", "anular", "menique")
# (base, punta) de los cuatro dedos largos
DEDOS_LARGOS = {"indice": (5, 8), "corazon": (9, 12), "anular": (13, 16), "menique": (17, 20)}

# Umbrales (grados y proporciones del tamaño de la mano), ajustados a mano
FLEXION_ESTIRADO = 65   # suma de ángulos por debajo de esto: dedo estirado
FLEXION_CERRADO = 120   # por encima: dedo cerrado (entre medias: a medias)
PULGAR_ESTIRADO = 0.55  # punta del pulgar lejos de la base del índice
PULGAR_RECTO = 55       # y el pulgar sin doblar mucho
PELLIZCO_MAX = 0.5      # punta pulgar - punta índice; a esta distancia la puntuación llega a 0
GEOMETRIA = 0.75        # puntuación de las poses deducidas de la geometría
ORIENTACION = 0.6       # cuánto tiene que apuntar arriba/abajo el pulgar o el índice (0-1)


def distancia(a, b):
    return math.dist(a, b)


def tamano_mano(mundo):
    """Distancia de la muñeca a la base del dedo corazón: la "unidad" de la mano."""
    return distancia(mundo[MUNECA], mundo[CORAZON_BASE]) or 1e-6


def angulo(a, b, c):
    """Ángulo (grados) entre los segmentos a->b y b->c: 0 = en línea recta."""
    v1 = [b[i] - a[i] for i in range(len(a))]
    v2 = [c[i] - b[i] for i in range(len(a))]
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        return 0.0
    coseno = sum(x * y for x, y in zip(v1, v2)) / (n1 * n2)
    return math.degrees(math.acos(max(-1.0, min(1.0, coseno))))


def flexion(mundo, base):
    """Suma de los ángulos de las tres articulaciones de un dedo largo (0 = totalmente recto)."""
    m, p, d, t = base, base + 1, base + 2, base + 3
    return (angulo(mundo[MUNECA], mundo[m], mundo[p]) + angulo(mundo[m], mundo[p], mundo[d])
            + angulo(mundo[p], mundo[d], mundo[t]))


def estado_dedos(mundo):
    """{"pulgar": "estirado"/"cerrado", "indice": "estirado"/"medio"/"cerrado", ...}"""
    estados = {}
    for nombre, (base, _) in DEDOS_LARGOS.items():
        f = flexion(mundo, base)
        estados[nombre] = "estirado" if f < FLEXION_ESTIRADO else ("cerrado" if f > FLEXION_CERRADO else "medio")
    # Pulgar: recto y con la punta lejos de la base del índice (y más lejos que su articulación)
    doblez = angulo(mundo[1], mundo[2], mundo[3]) + angulo(mundo[2], mundo[3], mundo[4])
    escala = tamano_mano(mundo)
    lejos = distancia(mundo[PULGAR_PUNTA], mundo[INDICE_BASE]) > PULGAR_ESTIRADO * escala
    hacia_fuera = distancia(mundo[PULGAR_PUNTA], mundo[INDICE_BASE]) > distancia(mundo[PULGAR_IP], mundo[INDICE_BASE])
    estados["pulgar"] = "estirado" if (lejos and hacia_fuera and doblez < PULGAR_RECTO * 2) else "cerrado"
    return estados


def dedos_estirados(mundo):
    """Conjunto de dedos estirados: {"pulgar", "indice", ...}."""
    return {d for d, e in estado_dedos(mundo).items() if e == "estirado"}


def puntuacion_pellizco(mundo):
    """1 cuando las puntas de pulgar e índice se tocan, 0 cuando están lejos."""
    d = distancia(mundo[PULGAR_PUNTA], mundo[INDICE_PUNTA]) / tamano_mano(mundo)
    return max(0.0, 1.0 - d / PELLIZCO_MAX)


def _apunta(puntos, desde, hasta):
    """-1 si el segmento apunta hacia abajo en la imagen, 1 si hacia arriba, 0 si de lado."""
    dx = puntos[hasta][0] - puntos[desde][0]
    dy = puntos[hasta][1] - puntos[desde][1]
    largo = math.hypot(dx, dy) or 1e-6
    if -dy / largo > ORIENTACION:
        return 1
    if dy / largo > ORIENTACION:
        return -1
    return 0


def poses_geometricas(estados, puntos):
    """Poses con nombre deducidas de qué dedos están estirados/cerrados (y hacia dónde
    apuntan). Sirven cuando el modelo de MediaPipe duda o se equivoca."""
    estirados = {d for d, e in estados.items() if e == "estirado"}
    cerrados = {d for d, e in estados.items() if e == "cerrado"}
    largos_estirados = estirados & set(LARGOS)
    poses = {}
    if len(estirados) == 5:
        poses["Open_Palm"] = GEOMETRIA
    if cerrados >= set(LARGOS) and "pulgar" not in estirados:
        poses["Closed_Fist"] = GEOMETRIA
    if estirados == {"pulgar"} and len(cerrados & set(LARGOS)) >= 3 and puntos:
        sentido = _apunta(puntos, 2, 4)
        if sentido == 1:
            poses["Thumb_Up"] = GEOMETRIA
        elif sentido == -1:
            poses["Thumb_Down"] = GEOMETRIA
    if largos_estirados == {"indice", "corazon"} and {"anular", "menique"} <= cerrados:
        poses["Victory"] = GEOMETRIA
    if largos_estirados == {"indice"} and {"corazon", "anular", "menique"} <= cerrados and puntos:
        if _apunta(puntos, 5, 8) == 1:
            poses["Pointing_Up"] = GEOMETRIA
    if {"pulgar", "indice", "menique"} <= estirados and {"corazon", "anular"} <= cerrados:
        poses["ILoveYou"] = GEOMETRIA
    return poses


def analizar(lectura):
    """Convierte la lectura de una mano en {pose: puntuación entre 0 y 1}.

    Junta la opinión del modelo de MediaPipe con la geometría de la mano: el número de
    dedos ("Dedos_3"), pellizco u OK, y las poses con nombre deducidas de los dedos.
    """
    mundo = lectura["mundo"]
    poses = {}
    gestos_modelo = lectura.get("gestos") or {lectura["etiqueta"]: lectura["confianza"]}
    for gesto, puntuacion in gestos_modelo.items():
        if gesto != "None":
            poses[gesto] = puntuacion

    estados = estado_dedos(mundo)
    lectura["estados"] = estados  # los reutilizan los gestos personalizados (no recalcular)
    estirados = {d for d, e in estados.items() if e == "estirado"}
    poses[f"Dedos_{len(estirados)}"] = 1.0

    # Pellizco: solo si el índice no está cerrado del todo (un puño también junta los dedos)
    pellizco = puntuacion_pellizco(mundo) if estados["indice"] != "cerrado" else 0.0
    if pellizco > 0:
        # OK = pellizco con corazón, anular y meñique estirados
        if {"corazon", "anular", "menique"} <= estirados:
            poses["OK"] = pellizco
        else:
            poses["Pellizco"] = pellizco

    # La geometría confirma o corrige al modelo: nunca baja su puntuación
    for pose, puntuacion in poses_geometricas(estados, lectura.get("puntos")).items():
        if pose == "Open_Palm" and pellizco >= 0.5:
            continue  # con un pellizco claro no es una palma
        poses[pose] = max(poses.get(pose, 0.0), puntuacion)
    return poses


def etiqueta_principal(poses, umbral=0.5):
    """La pose "con nombre" más clara de este fotograma (sin contar los dedos), o "None"."""
    candidatas = {p: s for p, s in poses.items() if not p.startswith("Dedos_") and s >= umbral}
    if not candidatas:
        return "None"
    return max(candidatas, key=candidatas.get)


def num_dedos(poses):
    for pose in poses:
        if pose.startswith("Dedos_"):
            return int(pose.split("_")[1])
    return 0
