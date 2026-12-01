"""Hilo de cámara y reconocimiento, separado de la interfaz para que no se bloquee.

Envía a la interfaz (con señales de Qt) cada fotograma, lo que detecta y los
gestos que se disparan. Las acciones NO se ejecutan aquí: se ejecutan en el hilo
de la interfaz, que es quien decide si toca hacerlo.

Desactivado, el hilo duerme esperando un aviso: cámara liberada y CPU casi a cero.
"""
import threading
import time

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from motor.reconocedor import Reconocedor
from motor.secuencias import DetectorSecuencias

# Pares de puntos de la mano que se unen con líneas (modelo de 21 puntos de MediaPipe)
CONEXIONES = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),          # índice
    (5, 9), (9, 10), (10, 11), (11, 12),     # corazón
    (9, 13), (13, 14), (14, 15), (15, 16),   # anular
    (13, 17), (17, 18), (18, 19), (19, 20),  # meñique
    (0, 17),                                 # base de la palma
]


def dibujar_mano(fotograma, puntos, color_bgr):
    alto, ancho = fotograma.shape[:2]
    pixeles = [(int(x * ancho), int(y * alto)) for x, y in puntos]
    for a, b in CONEXIONES:
        cv2.line(fotograma, pixeles[a], pixeles[b], (255, 255, 255), 2, cv2.LINE_AA)
    for p in pixeles:
        cv2.circle(fotograma, p, 4, color_bgr, -1, cv2.LINE_AA)


def color_hex_a_bgr(color):
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return (b, g, r)


def crear_detector(config):
    """Detector de secuencias con los gestos activos de tipo secuencia."""
    secuencias = {
        (g["desde"], g["hasta"]): g["id"]
        for g in config["gestos"]
        if g["activo"] and g["tipo"] == "secuencia"
    }
    d = config["deteccion"]
    return DetectorSecuencias(
        secuencias,
        tiempo_estable=d["tiempo_estable"],
        tiempo_max_cambio=d["tiempo_max_cambio"],
        pausa_tras_accion=d["pausa_tras_accion"],
        tiempo_sin_mano=d["tiempo_sin_mano"],
    )


class HiloCamara(QThread):
    fotograma = Signal(QImage)
    deteccion = Signal(dict)          # gesto, confianza, mano, pose confirmada, fps
    gesto_disparado = Signal(str)     # id del gesto que se ha completado
    camara_encendida = Signal(bool)   # estado real de la cámara
    error = Signal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self._activo = False
        self._salir = False
        self._despertar = threading.Event()

    # ---- Llamadas desde la interfaz ----

    def activar(self, activo):
        self._activo = activo
        self._despertar.set()

    def esta_activo(self):
        return self._activo

    def detener(self):
        self._salir = True
        self._despertar.set()
        self.wait(5000)

    # ---- Dentro del hilo ----

    def run(self):
        reconocedor = None
        try:
            while not self._salir:
                if not self._activo:
                    self._despertar.wait()  # dormido: sin cámara y sin gastar CPU
                    self._despertar.clear()
                    continue
                if reconocedor is None:
                    # El modelo se carga la primera vez que se activa (tarda medio segundo)
                    camara, d = self.config["camara"], self.config["deteccion"]
                    reconocedor = Reconocedor(camara["indice"], d["confianza_minima"], camara["fps"])
                self._sesion(reconocedor)
        finally:
            if reconocedor is not None:
                reconocedor.cerrar()

    def _sesion(self, reconocedor):
        try:
            reconocedor.abrir_camara()
        except RuntimeError as e:
            self._activo = False
            self.error.emit(str(e))
            self.camara_encendida.emit(False)
            return

        self.camara_encendida.emit(True)
        detector = crear_detector(self.config)
        interfaz = self.config["interfaz"]
        color = color_hex_a_bgr(interfaz["color"])
        fotogramas, inicio_fps, fps = 0, time.monotonic(), 0.0

        try:
            while self._activo and not self._salir:
                fotograma, gesto, confianza, puntos, mano = reconocedor.leer()
                if fotograma is None:
                    self.error.emit("La cámara ha dejado de enviar imagen")
                    break

                ahora = time.monotonic()
                gesto_id = detector.actualizar(gesto, ahora)
                if gesto_id:
                    self.gesto_disparado.emit(gesto_id)

                # Fotogramas por segundo, recalculados cada segundo
                fotogramas += 1
                if ahora - inicio_fps >= 1:
                    fps = fotogramas / (ahora - inicio_fps)
                    fotogramas, inicio_fps = 0, ahora

                self.deteccion.emit({
                    "gesto": gesto, "confianza": confianza, "mano": mano,
                    "pose_confirmada": detector.pose_anterior, "fps": fps,
                })

                if interfaz["mostrar_camara"]:
                    if interfaz["esqueleto"] and puntos:
                        dibujar_mano(fotograma, puntos, color)
                    rgb = cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB)
                    alto, ancho = rgb.shape[:2]
                    # .copy(): la imagen debe tener sus propios datos al cruzar de hilo
                    imagen = QImage(rgb.data, ancho, alto, 3 * ancho, QImage.Format_RGB888).copy()
                    self.fotograma.emit(imagen)
        finally:
            reconocedor.cerrar_camara()
            self._activo = False
            self.camara_encendida.emit(False)
