"""Estilo «mano real recortada» del modo pantalla: solo los píxeles de tu mano.

La máscara combina dos cosas:
  1. La segmentación de persona de MediaPipe (modelo oficial «selfie segmenter»): qué
     píxeles son tú y cuáles el fondo.
  2. El contorno de los 21 puntos de la mano, ampliado un poco: de "tú", solo la mano.
Los bordes se suavizan y la muñeca se desvanece hacia el brazo.

Solo se trabaja en el recuadro de la mano (no en toda la imagen), y nada sale del equipo.

El modelo se descarga de la web oficial de Google (MediaPipe) la primera vez que eliges
este estilo, y se comprueba su huella SHA-256 antes de usarlo: si no coincide, se borra.
"""
import hashlib
import os
import urllib.request

from nucleo import rutas
from nucleo.config import CARPETA_DATOS, RUTA_MODELO

# Versión fija (no "latest"): así la huella no cambia
URL_MODELO = ("https://storage.googleapis.com/mediapipe-models/image_segmenter/"
              "selfie_segmenter/float16/1/selfie_segmenter.tflite")
SHA256_MODELO = "191ac9529ae506ee0beefa6b2c945a172dab9d07d1e802a290a4e4038226658b"
TAMANO_MODELO = 249537   # bytes (para la barra de progreso)
RUTA_SEGMENTADOR = RUTA_MODELO.parent / "selfie_segmenter.tflite"
if rutas.CONGELADO and not RUTA_SEGMENTADOR.exists():
    # Programa instalado sin el modelo incluido: se descarga a los datos del usuario, nunca
    # a la carpeta del programa (se sustituye al actualizar)
    RUTA_SEGMENTADOR = CARPETA_DATOS / "models" / "selfie_segmenter.tflite"

AMPLIAR = 0.18          # el contorno de los puntos se amplía esto (fracción del tamaño de la mano)
SUAVIZAR = 0.10         # desenfoque del borde (fracción del tamaño de la mano)
MARGEN_RECUADRO = 0.45  # recuadro de la mano alrededor de los puntos
MUNECA_INICIO = -0.10   # desvanecido de la muñeca: de transparente (aquí)...
MUNECA_FIN = 0.30       # ...a opaco (aquí), en fracciones de muñeca -> nudillo del corazón
LADO_RECORTE = 256      # el recorte se hace a este tamaño como mucho (en pantalla se amplía)
ANCHO_SEGMENTAR = 320   # la segmentación se hace sobre la imagen reducida a este ancho
CADA_CUANTOS = 2        # se segmenta uno de cada tantos fotogramas


class ErrorModelo(Exception):
    pass


def huella(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 16), b""):
            h.update(bloque)
    return h.hexdigest()


def modelo_listo(ruta=None):
    """¿Está el modelo descargado y es el bueno?"""
    ruta = ruta or RUTA_SEGMENTADOR
    return ruta.exists() and huella(ruta) == SHA256_MODELO


def descargar_modelo(progreso=None, ruta=None, abrir=urllib.request.urlopen):
    """Descarga el modelo de Google y comprueba su SHA-256. `progreso(0-1)` se llama
    mientras tanto. Lanza ErrorModelo si falla o la huella no coincide (y no deja nada)."""
    ruta = ruta or RUTA_SEGMENTADOR
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".part")
    h = hashlib.sha256()
    try:
        with abrir(URL_MODELO, timeout=30) as respuesta, open(temporal, "wb") as f:
            total = int(respuesta.headers.get("Content-Length") or TAMANO_MODELO)
            leidos = 0
            while True:
                bloque = respuesta.read(1 << 15)
                if not bloque:
                    break
                f.write(bloque)
                h.update(bloque)
                leidos += len(bloque)
                if leidos > TAMANO_MODELO * 4:   # no es el modelo (pesa 244 KB): no seguir
                    raise OSError("el archivo es mucho más grande de lo esperado")
                if progreso:
                    progreso(min(1.0, leidos / max(1, total)))
    except OSError as error:
        temporal.unlink(missing_ok=True)
        raise ErrorModelo(f"No se ha podido descargar: {error}") from error
    if h.hexdigest() != SHA256_MODELO:
        temporal.unlink(missing_ok=True)
        raise ErrorModelo("El archivo descargado no es el esperado (la huella SHA-256 no coincide)")
    os.replace(temporal, ruta)
    return ruta


# ---------- Máscara de la mano (NumPy y OpenCV) ----------

def recuadro_mano(puntos, ancho, alto):
    """Recuadro en píxeles (x0, y0, x1, y1) alrededor de los puntos, con margen."""
    xs = [p[0] * ancho for p in puntos]
    ys = [p[1] * alto for p in puntos]
    tamano = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    m = tamano * MARGEN_RECUADRO
    x0, y0 = max(0, int(min(xs) - m)), max(0, int(min(ys) - m))
    x1, y1 = min(ancho, int(max(xs) + m) + 1), min(alto, int(max(ys) + m) + 1)
    return x0, y0, x1, y1


def mascara_puntos(puntos_px, forma):
    """Máscara (0-1) del contorno de los puntos, ampliado y con el borde suavizado.
    puntos_px: [(x, y)] en píxeles del recuadro; forma: (alto, ancho) del recuadro."""
    import cv2
    import numpy as np
    p = np.asarray(puntos_px, dtype=np.float32)
    tamano = float(np.linalg.norm(p[9] - p[0])) * 2.2 or 1.0
    centro = p.mean(axis=0)
    contorno = cv2.convexHull(p)[:, 0, :]
    # Ampliar alejando cada punto del contorno del centro
    direccion = contorno - centro
    distancia = np.linalg.norm(direccion, axis=1, keepdims=True)
    contorno = contorno + direccion / np.maximum(distancia, 1e-3) * tamano * AMPLIAR
    mascara = np.zeros(forma, np.uint8)
    cv2.fillConvexPoly(mascara, np.round(contorno).astype(np.int32), 255)
    k = max(3, int(tamano * SUAVIZAR) | 1)
    return cv2.GaussianBlur(mascara, (k, k), 0).astype(np.float32) / 255.0


def desvanecer_muneca(puntos_px, forma):
    """Factor (0-1) que va de transparente, por debajo de la muñeca, a opaco hacia la palma."""
    import numpy as np
    muneca, nudillo = np.asarray(puntos_px[0], np.float32), np.asarray(puntos_px[9], np.float32)
    eje = nudillo - muneca
    largo2 = float(eje @ eje) or 1.0
    ys, xs = np.mgrid[0:forma[0], 0:forma[1]].astype(np.float32)
    t = ((xs - muneca[0]) * eje[0] + (ys - muneca[1]) * eje[1]) / largo2
    return np.clip((t - MUNECA_INICIO) / (MUNECA_FIN - MUNECA_INICIO), 0.0, 1.0)


def componer(rgb, persona, puntos):
    """Recorta la mano. rgb: imagen (alto, ancho, 3); persona: confianza de "persona" (0-1)
    de la imagen entera (a cualquier tamaño), o None; puntos: los 21 (x, y) normalizados.
    Devuelve (rgba del recuadro, (x0, y0, x1, y1) normalizado) o None. El recuadro se reduce
    a LADO_RECORTE como mucho: es lo que más gasta, y en pantalla se amplía con suavizado."""
    import cv2
    import numpy as np
    alto, ancho = rgb.shape[:2]
    x0, y0, x1, y1 = recuadro_mano(puntos, ancho, alto)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    factor = min(1.0, LADO_RECORTE / max(x1 - x0, y1 - y0))
    forma = (max(1, round((y1 - y0) * factor)), max(1, round((x1 - x0) * factor)))
    trozo = rgb[y0:y1, x0:x1]
    if factor < 1.0:
        trozo = cv2.resize(trozo, (forma[1], forma[0]), interpolation=cv2.INTER_AREA)
    puntos_px = [((x * ancho - x0) * factor, (y * alto - y0) * factor) for x, y, *_ in puntos]
    alfa = mascara_puntos(puntos_px, forma) * desvanecer_muneca(puntos_px, forma)
    if persona is not None:
        pa, pb = persona.shape[:2]
        zona = persona[int(y0 / alto * pa):max(int(y0 / alto * pa) + 1, int(np.ceil(y1 / alto * pa))),
                       int(x0 / ancho * pb):max(int(x0 / ancho * pb) + 1, int(np.ceil(x1 / ancho * pb)))]
        zona = cv2.resize(np.ascontiguousarray(zona, dtype=np.float32), (forma[1], forma[0]),
                          interpolation=cv2.INTER_LINEAR)
        alfa *= np.clip(zona * 1.4 - 0.2, 0.0, 1.0)   # un poco más nítida
    rgba = np.dstack([trozo, (alfa * 255).astype(np.uint8)])
    return np.ascontiguousarray(rgba), (x0 / ancho, y0 / alto, x1 / ancho, y1 / alto)


class Recortador:
    """Segmentación de persona (MediaPipe, modo VIDEO) + composición de la mano."""

    def __init__(self, ruta=None):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        ruta = ruta or RUTA_SEGMENTADOR
        if not modelo_listo(ruta):
            raise ErrorModelo("Falta el modelo de segmentación (o no es el oficial)")
        self._mp = mp
        opciones = vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=str(ruta)),
            running_mode=vision.RunningMode.VIDEO,
            output_confidence_masks=True, output_category_mask=False)
        self.modelo = vision.ImageSegmenter.create_from_options(opciones)
        self.ultima_marca = -1
        self.persona = None   # última máscara de persona
        self.cuenta = 0

    def recortar(self, rgb, puntos, marca_ms):
        """Recorte de la mano en este fotograma. La segmentación (lo caro, ~14 ms) se hace uno
        de cada CADA_CUANTOS fotogramas; entre medias se reutiliza la última máscara, y el
        contorno de los puntos (que sí es del fotograma actual) la ajusta a la mano."""
        self.cuenta += 1
        if self.persona is None or self.cuenta % CADA_CUANTOS == 0:
            self.persona = self._segmentar(rgb, marca_ms)
        return componer(rgb, self.persona, puntos)

    def _segmentar(self, rgb, marca_ms):
        marca_ms = max(marca_ms, self.ultima_marca + 1)
        self.ultima_marca = marca_ms
        import cv2
        alto, ancho = rgb.shape[:2]
        pequena = cv2.resize(rgb, (ANCHO_SEGMENTAR, max(1, round(alto * ANCHO_SEGMENTAR / ancho))),
                             interpolation=cv2.INTER_AREA)
        imagen = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=pequena)
        resultado = self.modelo.segment_for_video(imagen, marca_ms)
        persona = resultado.confidence_masks[0].numpy_view() if resultado.confidence_masks else None
        if persona is not None and persona.ndim == 3:
            persona = persona[:, :, 0]
        return None if persona is None else persona.copy()

    def cerrar(self):
        self.modelo.close()
