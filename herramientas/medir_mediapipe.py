"""Herramienta: mide con la cámara de verdad cuánto tarda MediaPipe buscando 1 mano y 2 manos.

    .venv\\Scripts\\python -m herramientas.medir_mediapipe            (cámara de config.json)
    .venv\\Scripts\\python -m herramientas.medir_mediapipe --segundos 15

Cierra antes control-gestos (la cámara solo la puede usar un programa a la vez). En cada
prueba pon delante de la cámara LAS DOS MANOS: con "1 mano" MediaPipe solo buscará una.
Al final dice los fotogramas por segundo y los ms del modelo en cada caso. Si con dos
manos bajan mucho, en Ajustes → Detección se puede desactivar «Detectar dos manos».
"""
import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nucleo import config as configuracion
from motor.reconocedor import Reconocedor


def medir(max_manos, segundos, camara, fps, umbrales, resolucion):
    reconocedor = Reconocedor(camara, fps, max_manos, umbrales, resolucion)
    modelo_ms = []
    original = reconocedor.modelo.recognize_for_video

    def cronometrado(imagen, marca):
        inicio = time.perf_counter()
        resultado = original(imagen, marca)
        modelo_ms.append((time.perf_counter() - inicio) * 1000)
        return resultado

    reconocedor.modelo.recognize_for_video = cronometrado
    reconocedor.abrir_camara()
    try:
        for _ in range(15):          # la cámara tarda un poco en estabilizarse
            reconocedor.leer()
        modelo_ms.clear()
        fotogramas, manos_vistas = 0, []
        inicio = time.monotonic()
        while time.monotonic() - inicio < segundos:
            fotograma, lecturas, _ = reconocedor.leer()
            if fotograma is None:
                continue
            fotogramas += 1
            manos_vistas.append(len(lecturas))
        transcurrido = time.monotonic() - inicio
    finally:
        reconocedor.cerrar()
    modelo_ms.sort()
    return {"fps": fotogramas / transcurrido,
            "modelo_ms": statistics.mean(modelo_ms) if modelo_ms else 0.0,
            "modelo_p95_ms": modelo_ms[int(len(modelo_ms) * 0.95)] if modelo_ms else 0.0,
            "con_dos_manos": manos_vistas.count(2) / max(1, len(manos_vistas))}


def main():
    argumentos = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos.add_argument("--segundos", type=float, default=10)
    opciones = argumentos.parse_args()
    config = configuracion.cargar()
    camara, deteccion = config["camara"], config["deteccion"]

    resultados = {}
    for manos in (1, 2):
        input(f"\nPrueba con {manos} mano{'s' if manos > 1 else ''}: pon las DOS manos delante de la cámara "
              f"y pulsa Intro ({opciones.segundos:.0f} s)… ")
        umbrales = (deteccion["confianza_deteccion"], deteccion["confianza_presencia"],
                    deteccion["confianza_seguimiento"])
        resultados[manos] = medir(manos, opciones.segundos, camara["indice"], camara["fps"], umbrales,
                                  (camara["ancho"], camara["alto"]))
        r = resultados[manos]
        print(f"  {r['fps']:.1f} fps · modelo {r['modelo_ms']:.1f} ms (p95 {r['modelo_p95_ms']:.1f} ms)"
              f" · fotogramas con dos manos: {r['con_dos_manos']:.0%}")

    uno, dos = resultados[1], resultados[2]
    print(f"\nResumen: 1 mano {uno['fps']:.1f} fps / {uno['modelo_ms']:.1f} ms · "
          f"2 manos {dos['fps']:.1f} fps / {dos['modelo_ms']:.1f} ms")
    if dos["fps"] < 0.8 * uno["fps"]:
        print("Con dos manos los fps bajan más de un 20 %: si los gestos van a tirones, desactiva "
              "«Detectar dos manos» en Ajustes → Detección (o baja los FPS de la cámara).")
    else:
        print("La diferencia es pequeña: puedes dejar «Detectar dos manos» activado.")


if __name__ == "__main__":
    main()
