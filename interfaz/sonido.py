"""Sonido sutil al pellizcar en el modo pantalla (opcional, Apariencia → Puntero).

El "tic" se genera aquí (una nota corta que se apaga enseguida) y se guarda una vez en la
carpeta de datos: no hace falta ningún archivo de sonido en el programa.
"""
import math
import struct
import wave

from PySide6.QtCore import QUrl

FRECUENCIA = 44100


def muestras_tic(duracion=0.045, nota=1760.0, volumen=0.5):
    """Muestras de 16 bits de un tic: seno con un ataque muy corto y caída exponencial."""
    total = int(FRECUENCIA * duracion)
    datos = []
    for i in range(total):
        t = i / FRECUENCIA
        envolvente = min(1.0, t / 0.003) * math.exp(-t / (duracion / 4))
        valor = volumen * envolvente * (math.sin(2 * math.pi * nota * t) + 0.3 * math.sin(2 * math.pi * nota * 2 * t))
        datos.append(int(max(-1.0, min(1.0, valor)) * 32767))
    return datos


def guardar_tic(ruta):
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(FRECUENCIA)
        archivo.writeframes(struct.pack(f"<{len(muestras := muestras_tic())}h", *muestras))
    return ruta


def crear_tic(padre=None):
    """QSoundEffect listo para sonar, o None si este equipo no puede reproducir sonido."""
    try:
        from PySide6.QtMultimedia import QSoundEffect

        from nucleo.config import CARPETA_DATOS
        ruta = CARPETA_DATOS / "tic.wav"
        if not ruta.exists():
            guardar_tic(ruta)
        efecto = QSoundEffect(padre)
        efecto.setSource(QUrl.fromLocalFile(str(ruta)))
        efecto.setVolume(0.25)
        return efecto
    except Exception:   # sin QtMultimedia o sin salida de audio: simplemente no suena
        return None
