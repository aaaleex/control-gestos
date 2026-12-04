"""Herramienta: mide el seguimiento de la mano con la cámara de verdad, en 640x480 y 1280x720.

    .venv\\Scripts\\python -m herramientas.medir_seguimiento              (8 s por resolución)
    .venv\\Scripts\\python -m herramientas.medir_seguimiento --segundos 15

Cierra antes control-gestos (la cámara solo la puede usar un programa a la vez). Pon UNA
mano delante de la cámara, abierta y lo más QUIETA posible, durante toda la prueba.

Para cada resolución dice:
  - fps: fotogramas analizados por segundo (cámara + MediaPipe + estabilizador)
  - modelo: ms que tarda MediaPipe por fotograma
  - latencia: ms desde que la cámara captura un fotograma hasta que está analizado
  - temblor: cuánto se mueven los puntos de un fotograma a otro con la mano quieta, en %
    del tamaño de la mano (mediana), SIN suavizar (como antes) y CON el suavizado One Euro
  - con mano, pérdidas y fotogramas imposibles descartados
"""
import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from nucleo import config as configuracion
from motor.reconocedor import Reconocedor
from motor.seguimiento import Diagnostico, Estabilizador


def temblor(series):
    """Mediana del movimiento entre fotogramas seguidos, relativo al tamaño de la mano."""
    saltos = []
    for anterior, actual in zip(series, series[1:]):
        tamano = np.linalg.norm(actual[9, :2] - actual[0, :2]) or 1.0
        saltos.append(float(np.median(np.linalg.norm(actual[:, :2] - anterior[:, :2], axis=1))) / tamano)
    return 100 * statistics.median(saltos) if saltos else float("nan")


def medir(config, resolucion, segundos):
    camara, d = config["camara"], config["deteccion"]
    umbrales = (d["confianza_deteccion"], d["confianza_presencia"], d["confianza_seguimiento"])
    reconocedor = Reconocedor(camara["indice"], camara["fps"], 1, umbrales, resolucion)
    modelo_ms = []
    original = reconocedor.modelo.recognize_for_video

    def cronometrado(imagen, marca):
        inicio = time.perf_counter()
        resultado = original(imagen, marca)
        modelo_ms.append((time.perf_counter() - inicio) * 1000)
        return resultado

    reconocedor.modelo.recognize_for_video = cronometrado
    reconocedor.abrir_camara()
    estabilizador, diagnostico = Estabilizador(config["seguimiento"]), Diagnostico()
    crudos, suaves, latencias, fotogramas = [], [], [], 0
    try:
        for _ in range(15):          # la cámara tarda un poco en estabilizarse
            reconocedor.leer()
        modelo_ms.clear()
        inicio = time.monotonic()
        while time.monotonic() - inicio < segundos:
            imagen, lecturas, capturado = reconocedor.leer()
            if imagen is None:
                continue
            ahora = time.monotonic()
            buenas, esqueletos, eventos = estabilizador.procesar(lecturas, ahora)
            latencias.append(time.monotonic() - capturado)
            diagnostico.fotograma(ahora, latencias[-1], buenas, eventos)
            fotogramas += 1
            if lecturas and esqueletos and not esqueletos[0]["retenida"]:
                lectura = next(iter(lecturas.values()))
                crudos.append(np.array([(x, y) for x, y in lectura["puntos"]]))
                suaves.append(np.array(esqueletos[0]["puntos"])[:, :2])
        transcurrido = time.monotonic() - inicio
    finally:
        reconocedor.cerrar()
    return {
        "real": reconocedor.resolucion_real,
        "fps": fotogramas / transcurrido,
        "modelo_ms": statistics.median(modelo_ms) if modelo_ms else float("nan"),
        "latencia_ms": 1000 * statistics.median(latencias) if latencias else float("nan"),
        "temblor_antes": temblor(crudos),
        "temblor_despues": temblor(suaves),
        "con_mano": len(crudos) / max(1, fotogramas),
        "perdidas": diagnostico.perdidas,
        "rechazados": diagnostico.rechazados,
    }


def main():
    argumentos = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos.add_argument("--segundos", type=float, default=8)
    opciones = argumentos.parse_args()
    config = configuracion.cargar()
    for resolucion in ((640, 480), (1280, 720)):
        r = medir(config, resolucion, opciones.segundos)
        print(f"{resolucion[0]}x{resolucion[1]} (real {r['real'][0]}x{r['real'][1]}): "
              f"{r['fps']:.1f} fps · modelo {r['modelo_ms']:.1f} ms · latencia {r['latencia_ms']:.0f} ms · "
              f"temblor {r['temblor_antes']:.2f} % -> {r['temblor_despues']:.2f} % · "
              f"con mano {r['con_mano']:.0%} · pérdidas {r['perdidas']} · descartados {r['rechazados']}")


if __name__ == "__main__":
    main()
