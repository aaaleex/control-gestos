"""Efecto cristal de Windows 11 (acrílico): la ventana deja ver, desenfocado, lo que hay detrás.

Se pide al gestor de ventanas de Windows (DWM). Si el sistema no lo admite (p. ej.
Windows 10), las funciones devuelven False y la interfaz usa un fondo degradado.
"""
import ctypes
from ctypes import byref, c_int, Structure

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38
FONDO_NINGUNO, FONDO_ACRILICO = 1, 3
ESQUINAS_REDONDAS = 2


class _Margenes(Structure):
    _fields_ = [("izquierda", c_int), ("derecha", c_int), ("arriba", c_int), ("abajo", c_int)]


def _atributo(hwnd, atributo, valor):
    try:
        return ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, atributo, byref(c_int(valor)), 4) == 0
    except (AttributeError, OSError):
        return False


def aplicar(ventana, cristal, oscuro=True):
    """Activa o quita el cristal en una ventana de Qt. Devuelve True si el cristal funciona."""
    hwnd = int(ventana.winId())
    _atributo(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if oscuro else 0)  # barra de título oscura
    ok = _atributo(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, FONDO_ACRILICO if cristal else FONDO_NINGUNO)
    margen = -1 if cristal else 0  # -1: el cristal ocupa toda la ventana
    try:
        ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea(hwnd, byref(_Margenes(margen, margen, margen, margen)))
    except (AttributeError, OSError):
        return False
    return ok and cristal


def redondear(ventana):
    """Esquinas redondeadas (Windows 11) para las ventanitas flotantes."""
    return _atributo(int(ventana.winId()), DWMWA_WINDOW_CORNER_PREFERENCE, ESQUINAS_REDONDAS)
