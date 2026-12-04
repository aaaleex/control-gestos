"""Color del fondo de pantalla de Windows (para el tinte «adaptativo» del cristal).

Se lee la ruta del fondo con SystemParametersInfo, se reduce la imagen a 24×24 y se elige
su color representativo (nucleo/tema_cristal.color_dominante). Se calcula una vez y se
guarda en memoria; `olvidar()` lo vuelve a leer (por ejemplo, al pulsar «Adaptativo»).
"""
import ctypes
import sys

from PySide6.QtGui import QImage

from nucleo.tema_cristal import color_dominante

SPI_GETDESKWALLPAPER = 0x0073
_cache = {}


def ruta_fondo():
    if sys.platform != "win32":
        return ""
    buffer = ctypes.create_unicode_buffer(520)
    try:
        ctypes.windll.user32.SystemParametersInfoW(SPI_GETDESKWALLPAPER, len(buffer), buffer, 0)
    except Exception:
        return ""
    return buffer.value


def color_fondo():
    """Color (#rrggbb) del fondo de pantalla, o "" si no hay imagen (fondo liso o sin Windows)."""
    if "color" in _cache:
        return _cache["color"]
    color = ""
    ruta = ruta_fondo()
    if ruta:
        imagen = QImage(ruta)
        if not imagen.isNull():
            pequena = imagen.scaled(24, 24).convertToFormat(QImage.Format_RGB32)
            pixeles = []
            for y in range(pequena.height()):
                for x in range(pequena.width()):
                    c = pequena.pixelColor(x, y)
                    pixeles.append((c.red(), c.green(), c.blue()))
            color = color_dominante(pixeles)
    _cache["color"] = color
    return color


def olvidar():
    _cache.clear()
