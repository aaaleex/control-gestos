"""Cámara + MediaPipe Gesture Recognizer (API Tasks).

Todo se procesa en memoria: los fotogramas no se guardan ni se envían a ningún sitio.

MediaPipe tarda más de un segundo en cargarse, así que este módulo solo se importa al
encender la cámara (motor/camara_hilo.py), no al abrir el programa.
"""
import os
import threading
import time

# Silencia los mensajes internos de MediaPipe (hay que hacerlo antes de importarlo)
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision
from mediapipe.tasks.python.components.processors import ClassifierOptions

from motor.manos import asignar_manos, lateralidad
from nucleo.config import RUTA_MODELO  # models/gesture_recognizer.task

# El fotograma se voltea (espejo) antes de analizarlo: la lateralidad de MediaPipe, que
# supone una imagen en espejo, es entonces la real (ver motor/manos.py)
VOLTEADA = True


class Reconocedor:
    """Carga el modelo una vez y abre/cierra la cámara cuando se le pide.

    La cámara se lee en un hilo aparte: mientras el modelo analiza un fotograma,
    el hilo ya está capturando el siguiente. Así siempre se analiza la imagen
    más reciente y el reconocimiento va más fluido.
    """

    def __init__(self, indice_camara=0, confianza_minima=0.6, fps=30, max_manos=2):
        self.indice_camara = indice_camara
        self.fps = fps
        self.confianza_minima = confianza_minima
        self.inicio = time.monotonic()
        self.ultima_marca_ms = -1

        opciones = vision.GestureRecognizerOptions(
            base_options=BaseOptions(model_asset_path=str(RUTA_MODELO)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_manos,
            min_hand_detection_confidence=confianza_minima,
            min_hand_presence_confidence=confianza_minima,
            # El seguimiento de una mano ya encontrada puede ser algo más permisivo:
            # así no se "pierde" la mano en mitad de un gesto
            min_tracking_confidence=max(0.3, confianza_minima - 0.2),
            # Todas las puntuaciones, no solo la mejor: si el modelo duda entre
            # "sin gesto" y "palma", la palma sigue contando
            canned_gesture_classifier_options=ClassifierOptions(max_results=8, score_threshold=0.0),
        )
        self.modelo = vision.GestureRecognizer.create_from_options(opciones)

        self.camara = None
        self.hilo = None
        self.ultimo_fotograma = None
        self.hay_nuevo = threading.Event()
        self.capturando = False

    # ---------- Cámara ----------

    def abrir_camara(self):
        # CAP_DSHOW abre la webcam mucho más rápido que el backend por defecto en Windows
        self.camara = cv2.VideoCapture(self.indice_camara, cv2.CAP_DSHOW)
        if not self.camara.isOpened():
            self.camara = None
            raise RuntimeError(f"No se pudo abrir la cámara {self.indice_camara}")
        self.camara.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # no acumular fotogramas viejos
        self.camara.set(cv2.CAP_PROP_FPS, self.fps)

        self.capturando = True
        self.hilo = threading.Thread(target=self._bucle_captura, daemon=True)
        self.hilo.start()

    def _bucle_captura(self):
        while self.capturando:
            ok, fotograma = self.camara.read()
            if not ok:
                time.sleep(0.01)
                continue
            self.ultimo_fotograma = fotograma
            self.hay_nuevo.set()

    def cerrar_camara(self):
        """Libera la cámara (se apaga la luz)."""
        self.capturando = False
        if self.hilo is not None:
            self.hilo.join(timeout=2)
            self.hilo = None
        if self.camara is not None:
            self.camara.release()
            self.camara = None
        self.ultimo_fotograma = None
        self.hay_nuevo.clear()

    # ---------- Reconocimiento ----------

    def leer(self):
        """Espera al siguiente fotograma y devuelve (fotograma, lecturas).

        fotograma es None si la cámara ha dejado de enviar imagen.
        lecturas es {"izquierda": lectura, "derecha": lectura} con las manos que se ven
        (vacío si no hay ninguna). La mano se sabe por su lateralidad, no por el orden en que
        MediaPipe las encuentra. Cada lectura es un diccionario con:
          - etiqueta, confianza: gesto del modelo ("Open_Palm", "None"...) y su puntuación
          - puntos: 21 puntos (x, y) normalizados entre 0 y 1, para dibujar y para el movimiento
          - mundo: 21 puntos (x, y, z) en metros centrados en la mano; no dependen
                   de dónde esté la mano en la imagen ni de lo lejos que esté
          - mano: "izquierda" o "derecha"
          - aspecto: ancho / alto de la imagen
        """
        if not self.hay_nuevo.wait(timeout=2):
            return None, {}
        self.hay_nuevo.clear()
        fotograma = cv2.flip(self.ultimo_fotograma, 1)  # efecto espejo, más natural

        rgb = cv2.cvtColor(fotograma, cv2.COLOR_BGR2RGB)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        # El modo VIDEO necesita marcas de tiempo estrictamente crecientes (ms)
        marca_ms = max(int((time.monotonic() - self.inicio) * 1000), self.ultima_marca_ms + 1)
        self.ultima_marca_ms = marca_ms
        resultado = self.modelo.recognize_for_video(imagen, marca_ms)

        alto, ancho = fotograma.shape[:2]
        detecciones = []
        for i, puntos in enumerate(resultado.hand_landmarks):
            categorias = resultado.gestures[i]
            mejor = categorias[0]
            lado = resultado.handedness[i][0]
            lectura = {
                "etiqueta": mejor.category_name,
                "confianza": mejor.score,
                "gestos": {c.category_name: c.score for c in categorias},  # todas las puntuaciones
                "puntos": [(p.x, p.y) for p in puntos],
                "mundo": [(p.x, p.y, p.z) for p in resultado.hand_world_landmarks[i]],
                "aspecto": ancho / alto,
            }
            detecciones.append((lateralidad(lado.category_name, VOLTEADA), lado.score, lectura))
        return fotograma, asignar_manos(detecciones)

    def cerrar(self):
        self.cerrar_camara()
        self.modelo.close()
