"""Herramienta de desarrollo: mide cuánto tarda el procesado de cada fotograma SIN la cámara
ni el modelo de MediaPipe (que no cambian): análisis de la pose, gestos personalizados,
suavizado y detector. Así se ve si un cambio en el reconocimiento baja los FPS.

    .venv\\Scripts\\python -m herramientas.medir_procesado

Usa manos sintéticas: 4 movimientos personalizados de 5 muestras, 2 poses personalizadas
y los gestos predefinidos, durante 20 s simulados a 30 fotogramas por segundo.
"""
import copy
import math
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))

import config as configuracion
from motor import personalizados as pers
from motor.caracteristicas import analizar
from motor.detector import Detector
from motor.suavizado import Suavizador
from utilidades import lectura, mano_sintetica

FPS = 30
SEGUNDOS = 20


def _recorrido(i, t):
    """Cuatro recorridos distintos (derecha, abajo, círculo, diagonal)."""
    if i == 0:
        return 0.3 + 0.4 * t, 0.5
    if i == 1:
        return 0.5, 0.3 + 0.4 * t
    if i == 2:
        return 0.5 + 0.15 * math.cos(2 * math.pi * t), 0.5 + 0.15 * math.sin(2 * math.pi * t)
    return 0.3 + 0.4 * t, 0.3 + 0.4 * t


def _lecturas(dedos, i, quieto=0.4, segundos=0.8):
    total = quieto * 2 + segundos
    for n in range(round(total * FPS) + 1):
        t = n / FPS
        avance = min(1.0, max(0.0, (t - quieto) / segundos))
        x, y = _recorrido(i, avance)
        yield t, lectura(mundo=mano_sintetica(dedos), x=x, y=y, tamano=0.12)


def _gestos():
    gestos = copy.deepcopy(configuracion.GESTOS_PREDEFINIDOS)
    formas = [("indice",), ("indice", "corazon"), ("pulgar", "indice", "corazon", "anular", "menique"), ()]
    for i, dedos in enumerate(formas):
        muestras = []
        for _ in range(5):
            seguidor = pers.Seguidor(segundos=5)
            ultimo = 0
            for t, lec in _lecturas(dedos, i):
                seguidor.anadir(t, lec)
                ultimo = t
            muestras.append(pers.muestra_movimiento(seguidor, ultimo, 5)[0])
        g = {"id": f"mov{i}", "nombre": f"mov{i}", "tipo": "movimiento", "personalizado": True,
             "activo": True, "muestras": muestras, "duracion": 0.8}
        gestos.append(g)
    for i, dedos in enumerate([("indice", "menique"), ("pulgar", "menique")]):
        normal = pers.normalizar_pose(mano_sintetica(dedos), "derecha")
        gestos.append({"id": f"pose{i}", "nombre": f"pose{i}", "tipo": "pose", "personalizado": True,
                       "activo": True, "pose": f"custom:pose{i}", "muestras": [normal] * 5})
    for g in gestos:
        configuracion.completar_gesto(g)
        if hasattr(pers, "preparar_gesto"):
            pers.preparar_gesto(g)
        g["activo"] = True
    return gestos


def medir():
    gestos = _gestos()
    detector = Detector(gestos, dict(configuracion.POR_DEFECTO["deteccion"]))
    seguidor, suavizador = pers.Seguidor(), Suavizador()
    # Secuencia larga: los cuatro movimientos uno tras otro, repetidos
    lecturas, desplazamiento = [], 0.0
    while desplazamiento < SEGUNDOS:
        for i, dedos in enumerate([("indice",), ("indice", "corazon"), (), ("pulgar",)]):
            for t, lec in _lecturas(dedos, i):
                lecturas.append((desplazamiento + t, lec))
            desplazamiento = lecturas[-1][0] + 1 / FPS
    tiempos = []
    for t, lec in lecturas:
        inicio = time.perf_counter()
        poses = analizar(lec)
        seguidor.anadir(t, lec)
        personales = [g for g in gestos if g.get("personalizado")]
        poses.update(pers.puntuar(lec, personales, seguidor, t))
        poses = suavizador.actualizar(poses)
        detector.actualizar(lec, poses, t)
        if detector.disparo_reciente:
            seguidor.vaciar()
        tiempos.append((time.perf_counter() - inicio) * 1000)
    tiempos.sort()
    return {"fotogramas": len(tiempos), "media_ms": statistics.mean(tiempos),
            "p95_ms": tiempos[int(len(tiempos) * 0.95)], "max_ms": tiempos[-1]}


if __name__ == "__main__":
    r = medir()
    print(f"{r['fotogramas']} fotogramas · media {r['media_ms']:.2f} ms · p95 {r['p95_ms']:.2f} ms"
          f" · máx {r['max_ms']:.2f} ms")
    print(f"(un fotograma a 30 FPS dispone de 33 ms; MediaPipe gasta aparte unos 15-30 ms)")
