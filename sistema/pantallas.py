"""Pantallas (monitores): dónde está cada una en píxeles REALES, los que usa el ratón.

Qt da la posición y el tamaño de cada pantalla en píxeles "lógicos" (ya divididos por el
escalado de Windows, 125 %, 150 %...). Con varios monitores y escalados distintos no se
puede pasar de unos a otros con una simple multiplicación, así que se le pregunta a
Windows directamente (GetMonitorInfo) por el rectángulo de cada monitor, y se casa con la
pantalla de Qt por su nombre de dispositivo (\\\\.\\DISPLAY1...).
"""
import ctypes
import sys
from ctypes import wintypes


class _MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


def rectangulos_windows():
    """{nombre de dispositivo: (x, y, ancho, alto)} en píxeles reales. Vacío fuera de Windows."""
    if sys.platform != "win32":
        return {}
    resultado = {}
    user32 = ctypes.windll.user32
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                              wintypes.LPARAM)

    def anotar(monitor, _dc, _rect, _dato):
        info = _MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            r = info.rcMonitor
            resultado[info.szDevice] = (r.left, r.top, r.right - r.left, r.bottom - r.top)
        return True
    try:
        user32.EnumDisplayMonitors(None, None, PROC(anotar), 0)
    except OSError:
        return {}
    return resultado


def rectangulo_fisico(pantalla):
    """(x, y, ancho, alto) en píxeles reales de una QScreen."""
    rect = rectangulos_windows().get(pantalla.name())
    if rect:
        return rect
    # Sin Windows (o sin casar el nombre): con Qt 6 la esquina de cada pantalla queda en su
    # posición real y solo el tamaño va escalado
    g, escala = pantalla.geometry(), pantalla.devicePixelRatio()
    return g.x(), g.y(), round(g.width() * escala), round(g.height() * escala)


def elegir(nombre):
    """La QScreen con ese nombre, o la principal si no existe (o el nombre está vacío)."""
    from PySide6.QtGui import QGuiApplication
    for pantalla in QGuiApplication.screens():
        if nombre and pantalla.name() == nombre:
            return pantalla
    return QGuiApplication.primaryScreen()


def descripcion(pantalla, numero):
    """Texto para elegirla: «Pantalla 2 · 2560 × 1440 · 150 %»."""
    _, _, ancho, alto = rectangulo_fisico(pantalla)
    return f"{numero} · {ancho} × {alto} · {round(pantalla.devicePixelRatio() * 100)} %"
