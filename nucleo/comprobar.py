"""Autocomprobación del programa empaquetado: control-gestos.exe --comprobar [informe.txt]

La usan packaging/construir.py y la release de GitHub Actions para saber, sin cámara ni
pantalla, que al .exe no le falta nada: los recursos (idiomas, iconos, QML, shaders), el
modelo y que MediaPipe lo carga y reconoce una imagen. No abre ninguna ventana, no toca la
cámara y no lee ni escribe los datos del usuario.

El .exe no tiene consola, así que el resultado va al archivo indicado (y al código de salida:
0 si todo va bien, 1 si algo falla).
"""
import sys
import traceback
from pathlib import Path


def _recursos():
    from nucleo import config, rutas
    from interfaz import idioma
    from interfaz.cristal_gpu import QML
    from interfaz.tema import iconos
    from version import __version__
    yield f"versión {__version__} · empaquetado={rutas.CONGELADO}"
    yield f"recursos: {rutas.RECURSOS}"
    yield f"datos del usuario: {rutas.DATOS}"
    for codigo in idioma.IDIOMAS:
        assert idioma.leer(codigo) or codigo == "es", f"falta el idioma {codigo}"
    assert (idioma.CARPETA / "es.json").exists(), "falta interfaz/idiomas/es.json"
    yield "idiomas: ok"
    assert iconos.existe("hand"), "faltan los iconos"
    yield "iconos: ok"
    assert QML.exists(), f"falta {QML}"
    shaders = QML.parent.parent / "shaders"
    assert list(shaders.glob("*.qsb")), f"faltan los shaders en {shaders}"
    yield "QML y shaders: ok"
    assert config.RUTA_MODELO.exists(), f"falta el modelo {config.RUTA_MODELO}"
    yield f"modelo: {config.RUTA_MODELO.stat().st_size} bytes"


def _mediapipe():
    import mediapipe as mp
    import numpy as np
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import GestureRecognizer, GestureRecognizerOptions
    from nucleo import config
    opciones = GestureRecognizerOptions(base_options=BaseOptions(model_asset_path=str(config.RUTA_MODELO)))
    with GestureRecognizer.create_from_options(opciones) as reconocedor:
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.zeros((240, 320, 3), np.uint8))
        resultado = reconocedor.recognize(imagen)
    yield f"MediaPipe {getattr(mp, '__version__', '?')}: modelo cargado, {len(resultado.gestures)} manos en una imagen negra"
    import cv2
    yield f"OpenCV {cv2.__version__}: ok"


def _qt():
    from PySide6 import __version__ as version_qt
    from PySide6.QtGui import QGuiApplication   # noqa: F401  (las DLL de Qt cargan)
    from PySide6.QtQuick import QQuickView      # noqa: F401
    import pynput.keyboard                      # noqa: F401
    import win32com.client                      # noqa: F401
    yield f"PySide6 {version_qt}, pynput y pywin32: ok"


def comprobar(salida=None):
    lineas, ok = [], True
    for paso in (_recursos, _mediapipe, _qt):
        try:
            lineas += list(paso())
        except Exception:
            ok = False
            lineas.append(f"FALLO en {paso.__name__}:\n{traceback.format_exc()}")
    lineas.append("RESULTADO: OK" if ok else "RESULTADO: FALLO")
    texto = "\n".join(lineas) + "\n"
    if salida:
        Path(salida).write_text(texto, encoding="utf-8")
    if sys.stdout is not None:
        print(texto)
    return 0 if ok else 1
