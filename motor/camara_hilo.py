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

from nucleo import acciones
from motor.caracteristicas import etiqueta_principal, num_dedos
from motor.manos import Procesador

# Pares de puntos de la mano que se unen con líneas (modelo de 21 puntos de MediaPipe)
CONEXIONES = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # pulgar
    (0, 5), (5, 6), (6, 7), (7, 8),          # índice
    (5, 9), (9, 10), (10, 11), (11, 12),     # corazón
    (9, 13), (13, 14), (14, 15), (15, 16),   # anular
    (13, 17), (17, 18), (18, 19), (19, 20),  # meñique
    (0, 17),                                 # base de la palma
]


# Color de la mano izquierda cuando se ven dos (la derecha usa el color principal)
COLOR_IZQUIERDA = "#ff9f0a"


def dibujar_mano(fotograma, puntos, color_bgr, color_lineas=(255, 255, 255)):
    alto, ancho = fotograma.shape[:2]
    pixeles = [(int(x * ancho), int(y * alto)) for x, y in puntos]
    for a, b in CONEXIONES:
        cv2.line(fotograma, pixeles[a], pixeles[b], color_lineas, 2, cv2.LINE_AA)
    for p in pixeles:
        cv2.circle(fotograma, p, 4, color_bgr, -1, cv2.LINE_AA)


def color_hex_a_bgr(color):
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return (b, g, r)


def crear_procesador(config):
    # Guarda referencias a la lista de gestos: los cambios de la interfaz
    # (activar un gesto, cambiar su sensibilidad...) se aplican al momento
    return Procesador(config["gestos"], config["deteccion"], acciones.es_delicada)


class HiloCamara(QThread):
    fotograma = Signal(QImage)
    deteccion = Signal(dict)          # etiqueta, confianza, mano, dedos, fps
    # {"lectura", "poses", "manos": [{"lectura", "poses"}, ...]} o None. "lectura" y "poses" son
    # los de la mano principal (para lo que solo usa una); "manos", todas las que se ven
    mano = Signal(object)
    gesto_disparado = Signal(str)     # id del gesto que se ha completado
    camara_encendida = Signal(bool)   # estado real de la cámara
    error = Signal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self._activo = False
        self._salir = False
        self._reiniciar = False
        self._despertar = threading.Event()
        self.forzar_imagen = False  # el modo pantalla necesita la imagen aunque Inicio no la muestre
        # La interfaz nueva dibuja ella misma el esqueleto (en cristal) con los puntos de la
        # señal `mano`; entonces no se pinta sobre la imagen (salvo en el modo pantalla)
        self.esqueleto_en_imagen = True

    # ---- Llamadas desde la interfaz ----

    def reiniciar_reconocedor(self):
        """Cámara, FPS o confianza cambiados: se vuelve a crear el reconocedor.
        Si estaba activo, sigue activo (con la cámara nueva)."""
        self._reiniciar = True
        self._despertar.set()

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
                if self._reiniciar:
                    self._reiniciar = False
                    if reconocedor is not None:
                        reconocedor.cerrar()
                        reconocedor = None
                if not self._activo:
                    self._despertar.wait()  # dormido: sin cámara y sin gastar CPU
                    self._despertar.clear()
                    continue
                if reconocedor is None:
                    # MediaPipe se carga aquí, al encender la cámara: así el programa abre antes
                    from motor.reconocedor import Reconocedor
                    # El modelo se carga la primera vez que se activa (tarda medio segundo)
                    camara, d = self.config["camara"], self.config["deteccion"]
                    reconocedor = Reconocedor(camara["indice"], d["confianza_minima"], camara["fps"],
                                              d.get("max_manos", 2))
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
        procesador = crear_procesador(self.config)
        interfaz = self.config["interfaz"]
        fotogramas, inicio_fps, fps = 0, time.monotonic(), 0.0
        negro_desde, aviso_negro = None, False

        try:
            while self._activo and not self._salir and not self._reiniciar:
                fotograma, lecturas = reconocedor.leer()
                if fotograma is None:
                    self.error.emit("La cámara ha dejado de enviar imagen")
                    break

                ahora = time.monotonic()
                resultado = procesador.procesar(lecturas, ahora)
                for gesto_id in resultado["disparados"]:
                    self.gesto_disparado.emit(gesto_id)
                principal = resultado["principal"]
                lectura = lecturas.get(principal) if principal else None
                poses = resultado["poses"].get(principal, {}) if principal else {}
                manos = [{"lectura": lecturas[m], "poses": resultado["poses"][m]}
                         for m in ("derecha", "izquierda") if m in lecturas]
                self.mano.emit({"lectura": lectura, "poses": poses, "manos": manos} if lectura else None)

                # Fotogramas por segundo, recalculados cada segundo
                fotogramas += 1
                if ahora - inicio_fps >= 1:
                    fps = fotogramas / (ahora - inicio_fps)
                    fotogramas, inicio_fps = 0, ahora

                # Imagen totalmente negra durante 3 s: cámara tapada o desactivada
                if fotograma[::16, ::16].mean() < 3:
                    negro_desde = negro_desde or ahora
                    if ahora - negro_desde > 3 and not aviso_negro:
                        self.error.emit("La cámara envía imagen negra: ¿está tapada o "
                                        "desactivada con la tecla de cámara del portátil?")
                        aviso_negro = True
                else:
                    negro_desde, aviso_negro = None, False

                etiqueta = etiqueta_principal(poses) if lectura else None
                self.deteccion.emit({
                    "etiqueta": etiqueta,
                    "confianza": poses.get(etiqueta, 0.0) if lectura else 0.0,
                    "mano": lectura["mano"] if lectura else None,
                    "dedos": num_dedos(poses) if lectura else None,
                    "fps": fps,
                })

                if interfaz["mostrar_camara"] or self.forzar_imagen:
                    # En el modo pantalla manda su propio ajuste de esqueleto
                    esqueleto = (self.config["modo_pantalla"]["esqueleto"] if self.forzar_imagen
                                 else interfaz["esqueleto"])
                    if esqueleto and lectura and (self.esqueleto_en_imagen or self.forzar_imagen):
                        # Se lee cada vez: un cambio de color en Apariencia se ve al momento.
                        # Con dos manos, la izquierda va en otro color
                        for mano, lec in lecturas.items():
                            color = COLOR_IZQUIERDA if mano == "izquierda" and len(lecturas) > 1 else interfaz["color"]
                            dibujar_mano(fotograma, lec["puntos"], color_hex_a_bgr(color))
                    rgb = cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB)
                    alto, ancho = rgb.shape[:2]
                    # .copy(): la imagen debe tener sus propios datos al cruzar de hilo
                    imagen = QImage(rgb.data, ancho, alto, 3 * ancho, QImage.Format_RGB888).copy()
                    self.fotograma.emit(imagen)
        finally:
            reconocedor.cerrar_camara()
            if not self._reiniciar or self._salir:
                # (si solo se está reiniciando, sigue activo y se vuelve a abrir enseguida)
                self._activo = False
                self.camara_encendida.emit(False)
