"""Modelo anatómico de la mano para dibujarla: longitudes de hueso constantes.

Los 21 puntos que da MediaPipe tiemblan y a veces estiran o encogen un dedo de un
fotograma a otro. Para DIBUJAR la mano no se usan las distancias en bruto: de cada hueso
se toma solo su dirección (en 3D) y se le pone la longitud de una mano estándar,
proporcional al tamaño de la palma. Así un dedo nunca sale más largo que otro de lo que
toca, y al doblarse se acorta en pantalla solo por la perspectiva (como de verdad).

Las proporciones salen de la mano sintética (motor/poses_sinteticas.py), que son las de
una mano media. Todo en «palmas»: P = distancia 3D de la muñeca a la base del corazón.
"""
import numpy as np

# Cadena de cada dedo, de la base a la punta (índices de MediaPipe)
CADENAS = {
    "pulgar": (1, 2, 3, 4),
    "indice": (5, 6, 7, 8),
    "corazon": (9, 10, 11, 12),
    "anular": (13, 14, 15, 16),
    "menique": (17, 18, 19, 20),
}
# Distancia de la muñeca a la base de cada dedo (en palmas)
BASE = {"pulgar": 0.36, "indice": 0.98, "corazon": 1.0, "anular": 0.96, "menique": 0.87}
# Longitud de cada falange (en palmas), de la base a la punta
FALANGES = {
    "pulgar": (0.43, 0.34, 0.29),
    "indice": (0.44, 0.27, 0.22),
    "corazon": (0.49, 0.31, 0.23),
    "anular": (0.46, 0.29, 0.22),
    "menique": (0.36, 0.21, 0.20),
}
# Radio de cada dedo en su base (en palmas) y cuánto se estrecha hasta la punta
RADIO = {"pulgar": 0.125, "indice": 0.105, "corazon": 0.11, "anular": 0.1, "menique": 0.085}
PUNTA = 0.78   # la punta mide un 78 % del radio de la base (no cambia al doblar el dedo)


def _unitario(v, reserva):
    largo = float(np.linalg.norm(v))
    return v / largo if largo > 1e-9 else reserva


def palma(puntos):
    """Tamaño de la palma (P), en las unidades de los puntos (3D)."""
    a = np.asarray(puntos, dtype=float)
    return float(np.linalg.norm(a[9, :3] - a[0, :3])) or 1.0


def normalizar(puntos, p=None):
    """Los 21 puntos (x, y, z en las MISMAS unidades) con los huesos a su longitud estándar.

    Se respeta la dirección medida de cada hueso y la posición de la muñeca; `p` fija el
    tamaño de la palma (si no, el medido)."""
    a = np.asarray(puntos, dtype=float)[:, :3]
    p = p or palma(a)
    salida = a.copy()
    arriba = _unitario(a[9] - a[0], np.array([0.0, -1.0, 0.0]))
    for dedo, cadena in CADENAS.items():
        base = cadena[0]
        salida[base] = a[0] + _unitario(a[base] - a[0], arriba) * BASE[dedo] * p
        anterior_dir = _unitario(a[base] - a[0], arriba)
        for falange, (i, j) in enumerate(zip(cadena, cadena[1:])):
            direccion = _unitario(a[j] - a[i], anterior_dir)
            salida[j] = salida[i] + direccion * FALANGES[dedo][falange] * p
            anterior_dir = direccion
    return salida


def radios(p):
    """{dedo: (radio en la base, radio en la punta)} para una palma de tamaño p."""
    return {d: (r * p, r * p * PUNTA) for d, r in RADIO.items()}


def largos(puntos):
    """Longitud 3D de cada falange (para comprobar que el modelo las deja fijas)."""
    a = np.asarray(puntos, dtype=float)[:, :3]
    return {d: tuple(float(np.linalg.norm(a[j] - a[i])) for i, j in zip(c, c[1:])) for d, c in CADENAS.items()}
