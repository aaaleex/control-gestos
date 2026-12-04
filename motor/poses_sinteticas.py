"""Manos sintéticas: los 21 puntos de MediaPipe para poses conocidas, sin cámara.

Sirve para la galería de poses (herramientas/galeria_poses.py) y para las pruebas
automáticas del pellizco y del dibujo. Es una mano derecha de tamaño medio, vista de frente
(la palma hacia la cámara), construida con huesos de longitud fija y ángulos en cada
articulación (cinemática directa), así que las poses son creíbles y repetibles.

Devuelve las dos versiones que da MediaPipe:
- "mundo": metros, con el origen en la mano (como hand_world_landmarks).
- "puntos": imagen normalizada (x, y entre 0 y 1; z relativa a la muñeca, en la misma
  escala que x), como hand_landmarks.
"""
import math

import numpy as np

# Bases de los dedos respecto a la muñeca (metros; x a la derecha de la imagen, y hacia
# abajo, z hacia la cámara negativo). Mano derecha vista de frente: el pulgar a la izquierda.
BASES = {
    "pulgar": (-0.024, -0.024, -0.004),
    "indice": (-0.026, -0.088, 0.0),
    "corazon": (-0.004, -0.094, 0.0),
    "anular": (0.017, -0.088, 0.002),
    "menique": (0.035, -0.074, 0.004),
}
# Longitud de cada falange (de la base a la punta)
HUESOS = {
    "pulgar": (0.040, 0.032, 0.027),
    "indice": (0.041, 0.025, 0.021),
    "corazon": (0.046, 0.029, 0.022),
    "anular": (0.043, 0.027, 0.021),
    "menique": (0.034, 0.020, 0.019),
}
# Hacia dónde apunta cada dedo estirado (grados desde la vertical, + hacia la derecha)
ABIERTO = {"pulgar": -48.0, "indice": -9.0, "corazon": 0.0, "anular": 8.0, "menique": 18.0}
ORDEN = ("pulgar", "indice", "corazon", "anular", "menique")


def _dedo(base, apertura, flexiones, huesos):
    """Puntos de un dedo: parte de `base` apuntando con el ángulo `apertura` y se dobla
    hacia la palma (hacia la cámara) lo que digan `flexiones` en cada articulación."""
    puntos = [np.array(base, dtype=float)]
    a = math.radians(apertura)
    arriba = np.array([math.sin(a), -math.cos(a), 0.0])
    hacia_camara = np.array([0.0, 0.0, -1.0])
    acumulado = 0.0
    for largo, flexion in zip(huesos, flexiones):
        acumulado += math.radians(flexion)
        direccion = arriba * math.cos(acumulado) + hacia_camara * math.sin(acumulado)
        puntos.append(puntos[-1] + direccion * largo)
    return puntos


def _pulgar_hacia(base, objetivo, huesos, polo):
    """Pulgar con la punta en `objetivo` (cinemática inversa de dos huesos para las dos
    últimas falanges, con la primera apuntando hacia el objetivo)."""
    base = np.array(base, dtype=float)
    objetivo = np.array(objetivo, dtype=float)
    hacia = objetivo - base
    distancia = np.linalg.norm(hacia)
    a, b, c = huesos
    # Primera falange: hacia el objetivo, un poco desviada hacia el polo
    direccion = hacia / distancia
    lateral = np.array(polo, dtype=float)
    lateral -= direccion * float(np.dot(lateral, direccion))
    lateral /= np.linalg.norm(lateral) or 1.0
    mcp = base + (direccion * 0.85 + lateral * 0.5) / np.linalg.norm(direccion * 0.85 + lateral * 0.5) * a
    # Las otras dos: triángulo con lados b, c y la distancia que falte
    resto = objetivo - mcp
    d = min(np.linalg.norm(resto), b + c - 1e-6)
    eje = resto / (np.linalg.norm(resto) or 1.0)
    coseno = (b * b + d * d - c * c) / (2 * b * d)
    angulo = math.acos(max(-1.0, min(1.0, coseno)))
    perpendicular = lateral - eje * float(np.dot(lateral, eje))
    perpendicular /= np.linalg.norm(perpendicular) or 1.0
    ip = mcp + (eje * math.cos(angulo) + perpendicular * math.sin(angulo)) * b
    punta = mcp + eje * d
    return [base, mcp, ip, punta]


def _girar(puntos, guinada=0.0, alabeo=0.0, cabeceo=0.0):
    """Gira la mano alrededor de la muñeca (grados): guiñada = eje vertical (ponerla de canto),
    alabeo = eje de la cámara (inclinarla), cabeceo = eje horizontal."""
    def matriz(eje, grados):
        c, s = math.cos(math.radians(grados)), math.sin(math.radians(grados))
        if eje == "y":
            return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        if eje == "z":
            return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    r = matriz("z", alabeo) @ matriz("y", guinada) @ matriz("x", cabeceo)
    return [r @ p for p in puntos]


def _montar(dedos):
    """dedos: {nombre: [base, ..., punta]} -> 21 puntos en el orden de MediaPipe."""
    puntos = [np.zeros(3)]
    for nombre in ORDEN:
        puntos.extend(dedos[nombre][0:4] if nombre == "pulgar" else dedos[nombre][0:4])
    return puntos


def _mano(flexiones, aperturas=None, pulgar=None, giro=(0.0, 0.0, 0.0)):
    aperturas = dict(ABIERTO, **(aperturas or {}))
    dedos = {}
    for nombre in ORDEN[1:]:
        dedos[nombre] = _dedo(BASES[nombre], aperturas[nombre], flexiones[nombre], HUESOS[nombre])
    if pulgar is None:
        dedos["pulgar"] = _dedo(BASES["pulgar"], aperturas["pulgar"], flexiones["pulgar"], HUESOS["pulgar"])
    else:
        dedos["pulgar"] = pulgar(dedos)
    return _girar(_montar(dedos), *giro)


RECTO = (0.0, 0.0, 0.0)
CERRADO = (85.0, 100.0, 65.0)


def _pulgar_sobre(dedos, nombre, articulacion, separacion=0.012):
    """Pulgar recogido con la punta sobre una articulación de otro dedo (puño, victoria)."""
    objetivo = dedos[nombre][articulacion] + np.array([0.0, 0.0, -separacion])
    return _pulgar_hacia(BASES["pulgar"], objetivo, HUESOS["pulgar"], polo=(-1.0, 0.3, -0.4))


def pose(nombre):
    """Los 21 puntos "mundo" (metros) de una pose de la galería."""
    if nombre == "abierta":
        return _mano({d: RECTO for d in ORDEN}, aperturas={"indice": -12, "anular": 11, "menique": 24})
    if nombre == "puno":
        return _mano({d: CERRADO for d in ORDEN},
                     pulgar=lambda dedos: _pulgar_sobre(dedos, "corazon", 2))
    if nombre == "indice":
        flex = {d: CERRADO for d in ORDEN}
        flex["indice"] = RECTO
        return _mano(flex, pulgar=lambda dedos: _pulgar_sobre(dedos, "corazon", 2))
    if nombre == "victoria":
        flex = {d: CERRADO for d in ORDEN}
        flex["indice"] = flex["corazon"] = RECTO
        return _mano(flex, aperturas={"indice": -14, "corazon": 9},
                     pulgar=lambda dedos: _pulgar_sobre(dedos, "anular", 2))
    if nombre == "pellizco":
        flex = {"indice": (52.0, 58.0, 22.0), "corazon": (20.0, 25.0, 10.0), "anular": (25.0, 30.0, 12.0),
                "menique": (30.0, 32.0, 14.0), "pulgar": RECTO}

        def pulgar(dedos):
            # Yemas juntas: la del pulgar justo delante de la del índice
            objetivo = dedos["indice"][3] + np.array([-0.004, 0.006, -0.004])
            return _pulgar_hacia(BASES["pulgar"], objetivo, HUESOS["pulgar"], polo=(-1.0, 0.2, -0.3))
        return _mano(flex, pulgar=pulgar)
    if nombre == "pulgar_arriba":
        flex = {d: CERRADO for d in ORDEN[1:]}
        flex["pulgar"] = RECTO
        # Puño de lado con el pulgar estirado hacia arriba
        return _mano(flex, aperturas={"pulgar": -8}, giro=(-70.0, 0.0, 0.0))
    raise ValueError(f"pose desconocida: {nombre}")


POSES = ("abierta", "puno", "indice", "pellizco", "victoria", "pulgar_arriba")
NOMBRES = {"abierta": "Palma abierta", "puno": "Puño", "indice": "Índice", "pellizco": "Pellizco",
           "victoria": "Victoria", "pulgar_arriba": "Pulgar arriba"}


def en_pixeles(nombre_o_mundo, cx, cy, tamano, espejo=False):
    """Los 21 puntos de la pose en píxeles, centrada en (cx, cy) y con la mano de `tamano`
    píxeles (muñeca a la punta del corazón, abierta). z también en píxeles (como da
    Proyector.proyectar). Para vistas previas y la galería, sin cámara."""
    mundo = pose(nombre_o_mundo) if isinstance(nombre_o_mundo, str) else nombre_o_mundo
    m = np.asarray(mundo, dtype=float)
    # Escala por la palma (muñeca -> base del corazón), que no cambia al cerrar los dedos:
    # una mano abierta mide unas 2,1 palmas de la muñeca a la punta del corazón
    palma = float(np.linalg.norm(m[9] - m[0])) or 0.094
    k = tamano / (2.1 * palma)
    mx = (m[:, 0].min() + m[:, 0].max()) / 2
    my = (m[:, 1].min() + m[:, 1].max()) / 2
    signo = -1 if espejo else 1
    return [(cx + signo * (x - mx) * k, cy + (y - my) * k, z * k) for x, y, z in m]


def con_apertura(apertura):
    """Mano intermedia entre abierta (apertura 1) y pellizco (0), para probar el pellizco."""
    a, b = np.array(pose("abierta")), np.array(pose("pellizco"))
    return [tuple(p) for p in b + (a - b) * apertura]


def a_imagen(mundo, centro=(0.5, 0.55), alto_mano=0.4, aspecto=16 / 9):
    """Mundo (metros) -> puntos de imagen como los de MediaPipe. `alto_mano`: lo que mide la
    mano (muñeca a la base del corazón x 2,1, aprox. hasta la punta) en altos de imagen."""
    m = np.asarray(mundo, dtype=float)
    k = alto_mano / 0.19   # altos de imagen por metro
    cx, cy = centro
    # La muñeca va un poco por debajo del centro para que la mano quede centrada
    return [(cx + p[0] * k / aspecto, cy + 0.5 * alto_mano + p[1] * k, p[2] * k / aspecto) for p in m]


def lectura(nombre_o_mundo, centro=(0.5, 0.55), alto_mano=0.4, aspecto=16 / 9, confianza=0.95):
    """Una lectura completa como la que da el reconocedor (puntos, mundo, confianza)."""
    mundo = pose(nombre_o_mundo) if isinstance(nombre_o_mundo, str) else nombre_o_mundo
    mundo = [tuple(float(v) for v in p) for p in mundo]
    return {"puntos": a_imagen(mundo, centro, alto_mano, aspecto), "mundo": mundo, "confianza": confianza,
            "mano": "derecha", "aspecto": aspecto}
