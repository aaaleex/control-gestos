"""Poses calculadas con los 21 puntos de la mano.

Se usan los puntos "mundo" de MediaPipe (en metros, centrados en la mano), así que
los cálculos no dependen de la posición de la mano en la imagen ni de la distancia
a la cámara. Todas las distancias se comparan con el tamaño de la propia mano.

Numeración de los puntos (MediaPipe):
    0 muñeca · pulgar 1-4 · índice 5-8 · corazón 9-12 · anular 13-16 · meñique 17-20
    (en cada dedo: base, articulación media, articulación superior, punta)
"""
import math

MUNECA = 0
PULGAR_PUNTA, PULGAR_IP = 4, 3
INDICE_BASE, INDICE_PUNTA = 5, 8
CORAZON_BASE = 9
# (base, punta) de los cuatro dedos largos
DEDOS_LARGOS = {"indice": (5, 8), "corazon": (9, 12), "anular": (13, 16), "menique": (17, 20)}

# Umbrales (proporciones del tamaño de la mano), ajustados a mano
ANGULO_RECTO = 50       # grados: un dedo más doblado que esto en su articulación no está estirado
ESTIRADO = 1.3          # y su punta debe estar a más de 1,3 veces la distancia muñeca-base
PULGAR_ESTIRADO = 0.55  # punta del pulgar lejos de la base del índice => pulgar estirado
PELLIZCO_MAX = 0.5      # punta pulgar - punta índice; a esta distancia la puntuación llega a 0


def distancia(a, b):
    return math.dist(a, b)


def tamano_mano(mundo):
    """Distancia de la muñeca a la base del dedo corazón: la "unidad" de la mano."""
    return distancia(mundo[MUNECA], mundo[CORAZON_BASE]) or 1e-6


def angulo(a, b, c):
    """Ángulo (grados) entre los segmentos a->b y b->c: 0 = en línea recta."""
    v1 = [b[i] - a[i] for i in range(3)]
    v2 = [c[i] - b[i] for i in range(3)]
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        return 0.0
    coseno = sum(x * y for x, y in zip(v1, v2)) / (n1 * n2)
    return math.degrees(math.acos(max(-1.0, min(1.0, coseno))))


def dedos_estirados(mundo):
    """Devuelve el conjunto de dedos estirados: {"pulgar", "indice", ...}.

    Un dedo largo está estirado si está recto (poco ángulo entre la base, la articulación
    media y la punta) y además su punta se aleja de la muñeca. El ángulo no depende de
    cómo esté girada la mano, así que funciona también con la mano inclinada o de lado.
    """
    escala = tamano_mano(mundo)
    estirados = set()
    for nombre, (base, punta) in DEDOS_LARGOS.items():
        recto = angulo(mundo[base], mundo[base + 1], mundo[punta]) < ANGULO_RECTO
        lejos = distancia(mundo[MUNECA], mundo[punta]) > ESTIRADO * distancia(mundo[MUNECA], mundo[base])
        if recto and lejos:
            estirados.add(nombre)
    # Pulgar: su punta lejos de la base del índice y más lejos que su articulación
    punta_lejos = distancia(mundo[PULGAR_PUNTA], mundo[INDICE_BASE]) > PULGAR_ESTIRADO * escala
    hacia_fuera = distancia(mundo[PULGAR_PUNTA], mundo[INDICE_BASE]) > distancia(mundo[PULGAR_IP], mundo[INDICE_BASE])
    if punta_lejos and hacia_fuera:
        estirados.add("pulgar")
    return estirados


def puntuacion_pellizco(mundo):
    """1 cuando las puntas de pulgar e índice se tocan, 0 cuando están lejos."""
    d = distancia(mundo[PULGAR_PUNTA], mundo[INDICE_PUNTA]) / tamano_mano(mundo)
    return max(0.0, 1.0 - d / PELLIZCO_MAX)


def analizar(lectura):
    """Convierte la lectura de una mano en {pose: puntuación entre 0 y 1}.

    Incluye la etiqueta del modelo, el pellizco u OK, el número de dedos ("Dedos_3")
    y, si el modelo duda, palma/puño deducidos de los dedos estirados.
    """
    mundo = lectura["mundo"]
    poses = {}
    gestos_modelo = lectura.get("gestos") or {lectura["etiqueta"]: lectura["confianza"]}
    for gesto, puntuacion in gestos_modelo.items():
        if gesto != "None":
            poses[gesto] = puntuacion

    estirados = dedos_estirados(mundo)
    poses[f"Dedos_{len(estirados)}"] = 1.0

    pellizco = puntuacion_pellizco(mundo)
    if pellizco > 0:
        # OK = pellizco con corazón, anular y meñique estirados
        if {"corazon", "anular", "menique"} <= estirados:
            poses["OK"] = pellizco
        else:
            poses["Pellizco"] = pellizco

    # Respaldo: el modelo a veces no reconoce una palma o un puño evidentes
    if len(estirados) == 5 and pellizco < 0.5:
        poses["Open_Palm"] = max(poses.get("Open_Palm", 0), 0.7)
    if not estirados:
        poses["Closed_Fist"] = max(poses.get("Closed_Fist", 0), 0.7)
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
