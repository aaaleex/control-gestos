"""Mide la CPU y la GPU de la interfaz en varias situaciones (herramienta de desarrollo).

    .venv\\Scripts\\python -m herramientas.medir_consumo
    .venv\\Scripts\\python -m herramientas.medir_consumo --segundos 15

Abre la aplicación real con la configuración POR DEFECTO en una carpeta temporal (no toca la
tuya), sin cámara real ni atajos globales: la cámara se simula enviando una imagen a 30 fps.
Las acciones son falsas (no se pulsa nada en tu PC).

CPU: psutil (todo el proceso, todos los hilos). GPU: contadores de Windows
"GPU Engine(pid_<pid>*)\\Utilization Percentage" (lo que DWM compone para la ventana va
aparte, en el proceso dwm.exe).
"""
import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))


def gpu_del_proceso(pid, segundos):
    """Media de uso de GPU (%) del proceso durante unos segundos, o None si no se puede medir."""
    orden = (f"$m = Get-Counter -Counter '\\GPU Engine(pid_{pid}_*)\\Utilization Percentage' "
             f"-SampleInterval 1 -MaxSamples {max(1, int(segundos))} -ErrorAction SilentlyContinue; "
             "if ($m) { ($m | ForEach-Object { ($_.CounterSamples | Measure-Object CookedValue -Sum).Sum } "
             "| Measure-Object -Average).Average } else { -1 }")
    try:
        salida = subprocess.run(["powershell", "-NoProfile", "-Command", orden], capture_output=True, text=True,
                                timeout=segundos + 20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        valor = float(salida.stdout.strip().replace(",", ".") or -1)
        return None if valor < 0 else valor
    except (subprocess.SubprocessError, ValueError, OSError):
        return None


def main():
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--segundos", type=float, default=10)
    opciones = argumentos.parse_args()

    from nucleo import config as configuracion
    tmp = Path(tempfile.mkdtemp(prefix="control-gestos-medida-"))
    for nombre, ruta in (("CARPETA_DATOS", tmp), ("RUTA_CONFIG", tmp / "config.json"),
                         ("RUTA_PERSONALIZADOS", tmp / "p.json"), ("RUTA_COPIA_V4", tmp / "c.json"),
                         ("RUTA_CONFIG_V1", tmp / "no.json"), ("RUTA_ESTADISTICAS", tmp / "e.json")):
        setattr(configuracion, nombre, ruta)
    from nucleo import acciones
    acciones.ejecutar = lambda accion: None   # nunca pulsar nada de verdad
    import psutil
    from PySide6.QtCore import QObject, QPointF, QThread, QTimer, Signal
    from PySide6.QtGui import QColor, QImage, QPainter, QRadialGradient
    from PySide6.QtWidgets import QApplication

    from nucleo import aplicacion as programa
    from sistema import inicio_windows
    inicio_windows.crear_accesos = lambda: []   # no tocar el escritorio ni el menú Inicio de verdad

    class SinServidor(QObject):   # no tocar la copia del programa que puedas tener abierta
        newConnection = Signal()

        @staticmethod
        def removeServer(nombre):
            pass

        def listen(self, nombre):
            return True

        UserAccessOption = 0

        def setSocketOptions(self, opciones):
            pass
    programa.QLocalServer = SinServidor
    app = QApplication(sys.argv)
    aplicacion = programa.Aplicacion(app, "medida")
    aplicacion.config["interfaz"]["tutorial_visto"] = True
    aplicacion.hilo.activar = lambda activo: None
    ventana = aplicacion.ventana
    ventana.pausar_si_inactiva = False
    ventana.show()
    ventana.aplicar_tema()

    imagen = QImage(640, 480, QImage.Format_RGB888)
    imagen.fill(QColor("#5a4a40"))
    p = QPainter(imagen)
    degradado = QRadialGradient(QPointF(330, 250), 170)
    degradado.setColorAt(0, QColor("#d9a888"))
    degradado.setColorAt(1, QColor(0, 0, 0, 0))
    p.fillRect(imagen.rect(), degradado)
    p.end()
    base = (0.52, 0.80)
    puntos = [base] + [(base[0] + math.cos(math.radians(a - 90)) * l * k / 4 * 0.9, base[1] + math.sin(math.radians(a - 90)) * l * k / 4)
                       for a, l in [(-60, 0.2), (-25, 0.32), (-5, 0.35), (15, 0.33), (35, 0.27)] for k in range(1, 5)]
    mano = {"lectura": {"puntos": puntos, "mano": "derecha"}, "poses": {}}

    def fotograma():
        aplicacion.hilo.fotograma.emit(imagen)
        aplicacion.hilo.mano.emit(mano)
        aplicacion.hilo.deteccion.emit({"etiqueta": "Thumb_Up", "confianza": 0.9, "mano": "derecha", "dedos": 1, "fps": 30})
    camara = QTimer(interval=33)
    camara.timeout.connect(fotograma)
    proceso = psutil.Process()
    resultados = []

    class Medidor(QThread):
        """La GPU se mide en otro hilo (Get-Counter tarda lo que dura la medida)."""
        listo = Signal(object)

        def __init__(self, segundos):
            super().__init__()
            self.segundos = segundos

        def run(self):
            self.listo.emit(gpu_del_proceso(proceso.pid, self.segundos))

    escenarios = [
        ("Ventana a la vista, en uso (fondo animado)", lambda: (camara.stop(), ventana.showNormal(), ventana.ir_a("gestos"))),
        ("Sin fondo animado", lambda: (aplicacion.config["interfaz"].update(fondo_animado=False),
                                       aplicacion.aplicar_apariencia())),
        ("Inicio con la cámara (30 fps simulados)", lambda: (aplicacion.config["interfaz"].update(fondo_animado=True),
                                                            aplicacion.aplicar_apariencia(), ventana.ir_a("inicio"),
                                                            ventana.inicio.mostrar_activo(True), camara.start())),
        ("Tutorial: bienvenida (mano animada)", lambda: (camara.stop(), ventana.inicio.mostrar_activo(False),
                                                          ventana.tutorial.abrir())),
        ("Tutorial: lección con la cámara (30 fps)", lambda: (camara.start(), ventana.tutorial._ir(4))),
        ("Tutorial cerrado, en reposo", lambda: (ventana.tutorial.terminar(saltado=True), camara.stop(),
                                                 ventana.ir_a("gestos"))),
        ("Inicio con la cámara, otra vez (30 fps)", lambda: (ventana.ir_a("inicio"), ventana.inicio.mostrar_activo(True),
                                                             camara.start())),
        ("Minimizada (cámara activa)", lambda: ventana.showMinimized()),
    ]

    def siguiente(i=0):
        if i >= len(escenarios):
            print("\nResultados (CPU: % de UN núcleo; GPU: % del motor gráfico usado por este proceso)")
            for nombre, cpu, gpu in resultados:
                print(f"  {nombre:48} CPU {cpu:5.1f} %   GPU {'0 (sin contador)' if gpu is None else f'{gpu:4.1f} %'}")
            print("\n  GPU «sin contador»: Windows no tiene contador de GPU para el proceso porque Qt dibuja\n"
                  "  en la CPU; el cristal lo compone Windows (dwm.exe), igual que en cualquier ventana.")
            ventana.saliendo = True
            aplicacion.temporizador_guardar.stop()
            app.quit()
            return
        nombre, preparar = escenarios[i]
        preparar()

        def medir():
            proceso.cpu_percent(None)
            medidor = Medidor(opciones.segundos)
            medidor.listo.connect(lambda gpu: (resultados.append((nombre, proceso.cpu_percent(None), gpu)),
                                               print(f"medido: {nombre}", flush=True), siguiente(i + 1)))
            medidor.start()
            siguiente.medidor = medidor   # que no se borre mientras mide
        QTimer.singleShot(1500, medir)   # dejar que se asiente (animaciones de entrada)

    QTimer.singleShot(1000, siguiente)
    app.exec()


if __name__ == "__main__":
    main()
