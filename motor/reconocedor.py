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
    el hilo ya está capturando el siguiente, y solo se guarda el último. Si el análisis va
    más lento que la cámara, los fotogramas viejos se descartan: siempre se analiza la
    imagen más reciente.

    Modo VIDEO de MediaPipe (no IMAGE): entre fotogramas SIGUE la mano encontrada en vez de
    buscarla otra vez desde cero, que es lo que la hace estable. Necesita marcas de tiempo
    estrictamente crecientes: se usa el instante en que la cámara capturó el fotograma.

    Umbrales (Ajustes → Seguimiento de la mano):
      deteccion    confianza para dar por encontrada una mano nueva (alto = menos manos falsas)
      presencia    confianza para seguir creyendo que la mano está; por debajo se vuelve a
                   buscar desde cero (alto = la mano "se pierde" más)
      seguimiento  cuánto tiene que coincidir la mano con la del fotograma anterior para
                   seguirla en vez de buscarla otra vez (alto = más búsquedas = más saltos)
    """

    def __init__(self, indice_camara=0, fps=30, max_manos=2, umbrales=(0.6, 0.5, 0.5), resolucion=(1280, 720)):
        self.indice_camara = indice_camara
        self.fps = fps
        self.resolucion = resolucion
        self.inicio = time.monotonic()
        self.ultima_marca_ms = -1
        deteccion, presencia, seguimiento = umbrales

        opciones = vision.GestureRecognizerOptions(
            base_options=BaseOptions(model_asset_path=str(RUTA_MODELO)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_manos,
            min_hand_detection_confidence=deteccion,
            min_hand_presence_confidence=presencia,
            min_tracking_confidence=seguimiento,
            # Todas las puntuaciones, no solo la mejor: si el modelo duda entre
            # "sin gesto" y "palma", la palma sigue contando
            canned_gesture_classifier_options=ClassifierOptions(max_results=8, score_threshold=0.0),
        )
        self.modelo = vision.GestureRecognizer.create_from_options(opciones)

        self.camara = None
        self.ajuste_pedido = None   # cambios de exposición/brillo/zoom pendientes
        self.ajuste_hecho = None
        self.hilo = None
        self.ultimo_fotograma = None   # (fotograma, instante de la captura)
        self.hay_nuevo = threading.Event()
        self.capturando = False

    # ---------- Cámara ----------

    def _abrir(self, mjpg):
        # CAP_DSHOW abre la webcam mucho más rápido que el backend por defecto en Windows
        camara = cv2.VideoCapture(self.indice_camara, cv2.CAP_DSHOW)
        if not camara.isOpened():
            return None
        if mjpg:
            # Con MJPG muchas webcams dan 1280x720 a 30 fps; sin comprimir, a veces solo 10
            camara.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        ancho, alto = self.resolucion
        camara.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
        camara.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
        camara.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # no acumular fotogramas viejos
        camara.set(cv2.CAP_PROP_FPS, self.fps)
        if not camara.read()[0]:
            camara.release()
            return None
        return camara

    def abrir_camara(self):
        # Primero con MJPG; si la cámara no lo admite, como venga
        self.camara = self._abrir(mjpg=True) or self._abrir(mjpg=False)
        if self.camara is None:
            raise RuntimeError(f"No se pudo abrir la cámara {self.indice_camara}")
        self.resolucion_real = (int(self.camara.get(cv2.CAP_PROP_FRAME_WIDTH)),
                                int(self.camara.get(cv2.CAP_PROP_FRAME_HEIGHT)))

        self.ajuste_pedido = None
        self.ajuste_hecho = None
        self.capturando = True
        self.hilo = threading.Thread(target=self._bucle_captura, daemon=True)
        self.hilo.start()

    # Propiedades de la cámara que se pueden intentar ajustar (si el controlador lo permite)
    PROPIEDADES = {"exposicion": cv2.CAP_PROP_EXPOSURE, "brillo": cv2.CAP_PROP_BRIGHTNESS,
                   "zoom": cv2.CAP_PROP_ZOOM}

    def ajustar_camara(self, cambios):
        """Pide cambios (p. ej. {"exposicion": +1, "zoom": -1}); se aplican en el hilo de captura
        entre dos fotogramas. El resultado queda en `self.ajuste_hecho`: {propiedad: True/False}."""
        self.ajuste_pedido = dict(cambios)

    def _aplicar_ajuste(self):
        cambios, self.ajuste_pedido = self.ajuste_pedido, None
        hecho = {}
        if cambios.get("exposicion"):
            # Exposición manual en DirectShow: 0,25 = manual, 0,75 = automática
            self.camara.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
        for clave, paso in cambios.items():
            propiedad = self.PROPIEDADES.get(clave)
            if propiedad is None:
                continue
            antes = self.camara.get(propiedad)
            if clave == "exposicion":
                nuevo = antes + paso          # la exposición va en pasos enteros (log2 de segundos)
            elif clave == "zoom":
                nuevo = max(0, antes + paso * 10)
            else:
                nuevo = antes + paso * 16
            hecho[clave] = bool(self.camara.set(propiedad, nuevo)) and self.camara.get(propiedad) != antes
        self.ajuste_hecho = hecho

    def restablecer_camara(self):
        """Vuelve a la exposición automática."""
        self.ajustar_camara({"automatica": 1})

    def _bucle_captura(self):
        while self.capturando:
            if self.ajuste_pedido:
                if self.ajuste_pedido.get("automatica"):
                    self.ajuste_pedido = None
                    self.camara.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
                    self.ajuste_hecho = {"automatica": True}
                else:
                    self._aplicar_ajuste()
            ok, fotograma = self.camara.read()
            if not ok:
                time.sleep(0.01)
                continue
            # Solo se guarda el último: si el análisis va lento, los viejos se pierden
            self.ultimo_fotograma = (fotograma, time.monotonic())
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
        """Espera al siguiente fotograma y devuelve (imagen, lecturas, instante de la captura).

        imagen: el fotograma ya en espejo y en RGB (la misma que analiza MediaPipe: así no
        hay que convertirla otra vez para enseñarla). None si la cámara ha dejado de enviar.
        lecturas es {"izquierda": lectura, "derecha": lectura} con las manos que se ven
        (vacío si no hay ninguna). La mano se sabe por su lateralidad, no por el orden en que
        MediaPipe las encuentra. Cada lectura es un diccionario con:
          - etiqueta, confianza: gesto del modelo ("Open_Palm", "None"...) y su puntuación
          - puntos: 21 puntos (x, y) normalizados entre 0 y 1, para dibujar y para el movimiento
          - z: profundidad de cada punto respecto a la muñeca (negativa = más cerca de la cámara)
          - seguridad: confianza de MediaPipe en esta mano (0-1)
          - mundo: 21 puntos (x, y, z) en metros centrados en la mano; no dependen
                   de dónde esté la mano en la imagen ni de lo lejos que esté
          - mano: "izquierda" o "derecha"
          - aspecto: ancho / alto de la imagen
        """
        if not self.hay_nuevo.wait(timeout=2):
            return None, {}, time.monotonic()
        self.hay_nuevo.clear()
        fotograma, capturado = self.ultimo_fotograma
        # Espejo (se voltea UNA sola vez, aquí) y RGB, que es lo que pide MediaPipe
        rgb = cv2.cvtColor(cv2.flip(fotograma, 1), cv2.COLOR_BGR2RGB)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        # El modo VIDEO necesita marcas de tiempo estrictamente crecientes (ms)
        marca_ms = max(int((capturado - self.inicio) * 1000), self.ultima_marca_ms + 1)
        self.ultima_marca_ms = marca_ms
        resultado = self.modelo.recognize_for_video(imagen, marca_ms)

        alto, ancho = rgb.shape[:2]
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
                "z": [p.z for p in puntos],
                "seguridad": lado.score,
                "mundo": [(p.x, p.y, p.z) for p in resultado.hand_world_landmarks[i]],
                "aspecto": ancho / alto,
            }
            detecciones.append((lateralidad(lado.category_name, VOLTEADA), lado.score, lectura))
        return rgb, asignar_manos(detecciones), capturado

    def cerrar(self):
        self.cerrar_camara()
        self.modelo.close()
