"""Gestos de movimiento: deslizar la mano a izquierda, derecha, arriba o abajo.

Se sigue el centro de la palma en la imagen y se mide cuánto se ha desplazado en
el último medio segundo, en "tamaños de mano". Así no importa lo lejos que estés
de la cámara: una mano pequeña (lejos) tiene que moverse menos píxeles.
"""
import math
from collections import deque

VENTANA = 0.5  # segundos: el deslizamiento tiene que hacerse en este tiempo
PALMA = (0, 5, 9, 13, 17)  # muñeca y bases de los dedos

DIRECCIONES = {"izquierda": "Deslizar ←", "derecha": "Deslizar →",
               "arriba": "Deslizar ↑", "abajo": "Deslizar ↓"}


def umbral_movimiento(sensibilidad):
    """Desplazamiento necesario (en tamaños de mano): más sensible = menos recorrido."""
    return 3.0 - 2.0 * sensibilidad  # sensibilidad 0,5 -> 2 manos


def clasificar(dx, dy, umbral):
    """Dirección del deslizamiento o None. Debe ser claramente horizontal o vertical."""
    if abs(dx) >= umbral and abs(dx) > 2 * abs(dy):
        return "derecha" if dx > 0 else "izquierda"
    if abs(dy) >= umbral and abs(dy) > 2 * abs(dx):
        return "abajo" if dy > 0 else "arriba"  # en la imagen, y crece hacia abajo
    return None


class Trayectoria:
    def __init__(self):
        self.puntos = deque()  # (tiempo, x, y, tamaño de la mano)

    def vaciar(self):
        self.puntos.clear()

    def anadir(self, ahora, puntos, aspecto):
        # Coordenadas en "alturas de imagen" para que x e y usen la misma unidad
        xs = [puntos[i][0] * aspecto for i in PALMA]
        ys = [puntos[i][1] for i in PALMA]
        muneca, base_corazon = puntos[0], puntos[9]
        tamano = math.dist((muneca[0] * aspecto, muneca[1]),
                           (base_corazon[0] * aspecto, base_corazon[1])) or 1e-6
        self.puntos.append((ahora, sum(xs) / len(xs), sum(ys) / len(ys), tamano))
        while self.puntos and ahora - self.puntos[0][0] > VENTANA:
            self.puntos.popleft()

    def desplazamiento(self):
        """(dx, dy) en tamaños de mano entre el punto más antiguo y el más reciente."""
        if len(self.puntos) < 2:
            return 0.0, 0.0
        _, x0, y0, _ = self.puntos[0]
        _, x1, y1, _ = self.puntos[-1]
        tamano = sum(p[3] for p in self.puntos) / len(self.puntos)
        return (x1 - x0) / tamano, (y1 - y0) / tamano
