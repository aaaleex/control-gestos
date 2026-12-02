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

import acciones
from motor.caracteristicas import analizar, etiqueta_principal, num_dedos
from motor import personalizados
from motor.detector import Detector
from motor.reconocedor import Reconocedor
from motor.suavizado import Suavizador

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
    # El detector guarda referencias a la lista de gestos: los cambios de la interfaz
    # (activar un gesto, cambiar su sensibilidad...) se aplican al momento
    return Detector(config["gestos"], config["deteccion"], acciones.es_delicada)


class HiloCamara(QThread):
    fotograma = Signal(QImage)
    deteccion = Signal(dict)          # etiqueta, confianza, mano, dedos, fps
    mano = Signal(object)             # {"lectura", "poses"} o None: para el asistente de gestos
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
        seguidor = personalizados.Seguidor()
        suavizador = Suavizador()
        interfaz = self.config["interfaz"]
        fotogramas, inicio_fps, fps = 0, time.monotonic(), 0.0
        negro_desde, aviso_negro = None, False

        try:
            while self._activo and not self._salir and not self._reiniciar:
                fotograma, lectura = reconocedor.leer()
                if fotograma is None:
                    self.error.emit("La cámara ha dejado de enviar imagen")
                    break

                ahora = time.monotonic()
                poses = analizar(lectura) if lectura else {}
                if lectura:
                    seguidor.anadir(ahora, lectura)
                    # Gestos personalizados: poses (las usan también las secuencias) y
                    # movimientos activos
                    personales = [g for g in list(self.config["gestos"]) if g.get("personalizado")
                                  and (g["tipo"] == "pose" or g["activo"])]
                    poses.update(personalizados.puntuar(lectura, personales, seguidor, ahora))
                    poses = suavizador.actualizar(poses)  # quita el "ruido" de cada fotograma
                else:
                    seguidor.vaciar()
                    suavizador.reiniciar()
                for gesto_id in detector.actualizar(lectura, poses, ahora):
                    self.gesto_disparado.emit(gesto_id)
                if detector.disparo_reciente:
                    seguidor.vaciar()
                self.mano.emit({"lectura": lectura, "poses": poses} if lectura else None)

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
                        # Se lee cada vez: un cambio de color en Apariencia se ve al momento
                        dibujar_mano(fotograma, lectura["puntos"], color_hex_a_bgr(interfaz["color"]))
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
