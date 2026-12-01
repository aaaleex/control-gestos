"""control-gestos: reconoce gestos de la mano con la webcam y ejecuta acciones en el PC.

Funcionamiento:
- Arranca DESACTIVADO, en segundo plano, sin usar la cámara.
- Atajo de activar/desactivar (por defecto Ctrl+Alt+G): enciende o apaga el reconocimiento.
- Atajo de salir (por defecto Ctrl+Alt+Q): cierra el programa.
- Con la vista previa abierta, Esc o cerrar la ventana también desactivan.
"""
import ctypes
import json
import logging
import sys
import threading
import time
import winsound
from pathlib import Path

import win32api
import win32event
import winerror
import acciones
import reconocedor
import vista_previa
from atajos import Atajos
from secuencias import DetectorSecuencias

CARPETA = Path(__file__).parent
RUTA_CONFIG = CARPETA / "config.json"
RUTA_LOG = CARPETA / "control-gestos.log"
TECLA_ESC = 27
SEGUNDOS_AVISO = 1.5  # tiempo que se muestra en pantalla la acción disparada

log = logging.getLogger("control-gestos")

# Estado compartido entre el hilo de los atajos (pynput) y el hilo principal
estado = {"activo": False, "salir": False}
hay_cambio = threading.Event()  # el hilo principal duerme esperando esto


# ---------- Utilidades ----------

def configurar_log():
    manejadores = [logging.FileHandler(RUTA_LOG, mode="w", encoding="utf-8")]
    if sys.stderr is not None:  # con pythonw.exe no hay consola
        manejadores.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, handlers=manejadores,
                        format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")


def cargar_config():
    with open(RUTA_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def crear_detector(config):
    # Convierte la lista de config.json en {(desde, hasta): accion}
    secuencias = {(s["desde"], s["hasta"]): s["accion"] for s in config["secuencias"]}
    return DetectorSecuencias(secuencias, **config["tiempos"])


def atajo_legible(atajo):
    """'<ctrl>+<alt>+g' -> 'Ctrl+Alt+G'"""
    return "+".join(parte.strip("<>").capitalize() for parte in atajo.split("+"))


def pitido(frecuencia, config):
    if config.get("sonidos", True):
        winsound.Beep(frecuencia, 120)


def mostrar_mensaje(texto):
    """Ventana de aviso de Windows (sirve aunque no haya consola)."""
    ctypes.windll.user32.MessageBoxW(None, texto, "control-gestos", 0x40)


# ---------- Atajos globales (se ejecutan en el hilo de pynput) ----------

def alternar_activo():
    estado["activo"] = not estado["activo"]
    hay_cambio.set()


def pedir_salida():
    estado["salir"] = True
    hay_cambio.set()


def seguir_reconociendo():
    return estado["activo"] and not estado["salir"]


# ---------- Reconocimiento ----------

def sesion_de_reconocimiento(rec, detector, config):
    """Abre la cámara y reconoce gestos hasta que se desactive o se salga."""
    try:
        rec.abrir_camara()
    except RuntimeError as error:
        log.error(error)
        estado["activo"] = False
        pitido(300, config)
        return

    log.info("Reconocimiento ACTIVADO")
    pitido(880, config)
    detector.reiniciar()
    atajos = config["atajos"]
    pie = (f"{atajo_legible(atajos['activar_desactivar'])} o Esc: desactivar   ·   "
           f"{atajo_legible(atajos['salir'])}: salir")
    aviso, aviso_hasta = None, 0.0

    try:
        while seguir_reconociendo():
            fotograma, gesto, confianza, puntos = rec.leer()
            if fotograma is None:
                log.error("La cámara ha dejado de enviar imagen")
                break

            ahora = time.monotonic()
            accion = detector.actualizar(gesto, ahora)
            if accion:
                resultado = acciones.ejecutar(accion)
                aviso = resultado or f"{accion} (sin efecto)"
                aviso_hasta = ahora + SEGUNDOS_AVISO
                log.info("Acción: %s", aviso)

            if config["vista_previa"]:
                vista_previa.dibujar(fotograma, gesto, confianza, puntos,
                                     detector.pose_anterior,
                                     aviso if ahora < aviso_hasta else None, pie)
                if vista_previa.tecla_pulsada() == TECLA_ESC or vista_previa.ventana_cerrada():
                    break
    finally:
        rec.cerrar_camara()
        vista_previa.cerrar()
        estado["activo"] = False
        log.info("Reconocimiento DESACTIVADO (cámara liberada)")
        pitido(440, config)


# ---------- Programa principal ----------

def main():
    # Evita tener dos copias abiertas a la vez (se pelearían por los atajos y la cámara).
    # Se comprueba antes de abrir el log para no borrar el de la copia que ya funciona.
    candado = win32event.CreateMutex(None, False, "control-gestos-instancia-unica")
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        mostrar_mensaje("control-gestos ya se está ejecutando.")
        return

    configurar_log()

    config = cargar_config()
    detector = crear_detector(config)
    rec = reconocedor.Reconocedor(config["camara"], config["confianza_minima"])

    atajos = config["atajos"]
    escuchador = Atajos({
        atajos["activar_desactivar"]: alternar_activo,
        atajos["salir"]: pedir_salida,
    })
    escuchador.iniciar()
    log.info("control-gestos en segundo plano. %s: activar/desactivar · %s: salir",
             atajo_legible(atajos["activar_desactivar"]), atajo_legible(atajos["salir"]))

    try:
        while not estado["salir"]:
            # Sin cámara y bloqueado aquí: el consumo de CPU es prácticamente nulo
            hay_cambio.wait()
            hay_cambio.clear()
            if seguir_reconociendo():
                sesion_de_reconocimiento(rec, detector, config)
    except KeyboardInterrupt:
        pass  # Ctrl+C en la consola
    finally:
        escuchador.detener()
        rec.cerrar()
        del candado
        log.info("control-gestos cerrado")


if __name__ == "__main__":
    main()
