"""Manos sintéticas y simulador de fotogramas para las pruebas (sin cámara)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from nucleo import config as configuracion
from motor.detector import Detector

PASO = 0.05  # 20 fotogramas por segundo

# Bases de los dedos (metros, muñeca en el origen, mano apuntando hacia +y)
BASES = {"indice": (-0.025, 0.085, 0), "corazon": (0, 0.09, 0),
         "anular": (0.02, 0.085, 0), "menique": (0.04, 0.075, 0)}


def mano_sintetica(estirados=(), pellizco=False):
    """21 puntos 3D de una mano. `estirados`: nombres de dedos estirados (incluido "pulgar")."""
    p = [None] * 21
    p[0] = (0, 0, 0)
    p[1] = (-0.025, 0.025, 0)
    p[2] = (-0.045, 0.045, 0)
    if "pulgar" in estirados:
        p[3], p[4] = (-0.07, 0.065, 0), (-0.09, 0.085, 0)
    else:  # pulgar doblado sobre la palma
        p[3], p[4] = (-0.03, 0.055, -0.02), (-0.005, 0.06, -0.03)
    for i, (nombre, (x, y, z)) in enumerate(BASES.items()):
        base = 5 + 4 * i
        p[base] = (x, y, z)
        if nombre in estirados:
            p[base + 1], p[base + 2], p[base + 3] = (x, y + 0.04, z), (x, y + 0.065, z), (x, y + 0.085, z)
        else:  # dedo doblado: la punta vuelve hacia la palma
            p[base + 1], p[base + 2], p[base + 3] = (x, y + 0.03, -0.01), (x, y + 0.02, -0.035), (x, y - 0.005, -0.03)
    if pellizco:  # índice algo doblado y su punta tocando la del pulgar
        p[6], p[7], p[8] = (-0.03, 0.115, -0.01), (-0.035, 0.125, -0.025), (-0.04, 0.13, -0.03)
        p[3], p[4] = (-0.05, 0.09, -0.02), (-0.042, 0.128, -0.03)
    return p


def lectura(etiqueta="None", confianza=0.9, mano="derecha", mundo=None, x=0.5, y=0.5, tamano=0.15):
    """Lectura como la del reconocedor. (x, y) es dónde está la mano en la imagen."""
    puntos = [(x, y)] * 21
    puntos[9] = (x, y - tamano)  # base del corazón: da el tamaño de la mano en la imagen
    return {"etiqueta": etiqueta, "confianza": confianza, "mano": mano,
            "mundo": mundo or mano_sintetica(), "puntos": puntos, "aspecto": 1.0}


def gesto(id, tipo, **campos):
    """Gesto activo con los valores por defecto de config.py."""
    g = {"id": id, "nombre": id, "tipo": tipo, "activo": True, "accion": {"tipo": "ninguna"}, **campos}
    configuracion.completar_gesto(g)
    return g


DETECCION = {"tiempo_estable": 0.15, "tiempo_max_cambio": 1.0, "tiempo_sin_mano": 0.3,
             "extra_delicadas": 1.0}


class Simulador:
    """Alimenta el detector fotograma a fotograma y apunta los gestos disparados."""

    def __init__(self, gestos, delicadas=()):
        self.detector = Detector(gestos, dict(DETECCION), delicadas)
        self.t = 0.0
        self.disparados = []

    def ver(self, poses, segundos, mano="derecha", movimiento=(0, 0)):
        """poses: {pose: puntuación}, None si no hay mano. movimiento: (dx, dy) por segundo."""
        x, y = 0.5, 0.5
        for _ in range(round(segundos / PASO)):
            lec = None if poses is None else lectura(mano=mano, x=x, y=y)
            self.disparados += self.detector.actualizar(lec, poses or {}, self.t)
            self.t += PASO
            x += movimiento[0] * PASO
            y += movimiento[1] * PASO
        return self
