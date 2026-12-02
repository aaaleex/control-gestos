"""Ventana sin marco con fondo de cristal real, adaptada a cada Windows.

Usa PySideSix-Frameless-Window (zhiyiYo, LGPLv3, mantenida): ventana sin marco que conserva
el arrastre, el doble clic para maximizar, encajar en los bordes y redimensionar.
Encima añadimos:
  - Snap layouts de Windows 11 al pasar el ratón por el botón de maximizar (respondiendo
    HTMAXBUTTON al sistema, como indica Microsoft).
  - Esquinas redondeadas nativas (Windows 11).
  - Fondo según el sistema:
      Windows 11 22H2+  -> acrílico nativo de DWM (no va a tirones al mover)
      Windows 10        -> acrílico clásico, que SÍ va a tirones: se quita mientras mueves o
                           redimensionas la ventana y se vuelve a poner al soltar
      sin soporte o "Transparencia reducida" -> degradado opaco (lo pinta FondoAnimado)
"""
import ctypes
from ctypes.wintypes import MSG

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout
from qframelesswindow import FramelessWindow, TitleBar
from qframelesswindow.titlebar.title_bar_buttons import TitleBarButtonState
from qframelesswindow.utils import toggleMaxState

from interfaz.tema import sistema
from interfaz.tema.estado import TEMA
from interfaz.tema.fondo import FondoAnimado

WM_NCHITTEST, HTMAXBUTTON = 0x0084, 9
WM_NCMOUSEMOVE, WM_NCLBUTTONDOWN, WM_NCLBUTTONUP, WM_NCLBUTTONDBLCLK = 0x00A0, 0x00A1, 0x00A2, 0x00A3
WM_NCMOUSELEAVE = 0x02A2
WM_ENTERSIZEMOVE, WM_EXITSIZEMOVE = 0x0231, 0x0232
ALTO_BARRA = 52


def _atributo_dwm(hwnd, atributo, valor):
    try:
        return ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, atributo, ctypes.byref(ctypes.c_int(valor)), 4) == 0
    except (AttributeError, OSError):
        return False


class BarraTitulo(TitleBar):
    """Barra de título propia: a la izquierda lo que ponga la aplicación; a la derecha los
    botones de minimizar/maximizar/cerrar de la librería (dibujados como los de Windows 11)."""

    def __init__(self, ventana):
        super().__init__(ventana)
        self.setFixedHeight(ALTO_BARRA)
        self.izquierda = QHBoxLayout()
        self.izquierda.setContentsMargins(18, 0, 12, 0)
        self.izquierda.setSpacing(10)
        self.hBoxLayout.insertLayout(0, self.izquierda, 1)
        for boton in (self.minBtn, self.maxBtn, self.closeBtn):
            boton.setFixedSize(46, ALTO_BARRA - 12)

    def aplicar_tema(self):
        texto = QColor(TEMA.c["texto"])
        fondo_hover = QColor(0, 0, 0, 22) if TEMA.modo == "claro" else QColor(255, 255, 255, 26)
        for boton in (self.minBtn, self.maxBtn):
            boton.setNormalColor(texto)
            boton.setHoverColor(texto)
            boton.setPressedColor(texto)
            boton.setHoverBackgroundColor(fondo_hover)
            boton.setPressedBackgroundColor(QColor(fondo_hover.red(), fondo_hover.green(),
                                                  fondo_hover.blue(), fondo_hover.alpha() * 2))
        self.closeBtn.setNormalColor(texto)


class VentanaCristal(FramelessWindow):
    """Ventana base: barra de título + FondoAnimado (con la disposición `self.cuerpo`)."""
    estado_ventana = Signal(bool)  # True si está minimizada (para pausar animaciones)

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setTitleBar(BarraTitulo(self))
        self.fondo = FondoAnimado(self)
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.addWidget(self.fondo)
        self.cuerpo = QVBoxLayout(self.fondo)
        self.cuerpo.setContentsMargins(0, ALTO_BARRA, 0, 0)
        self.cuerpo.setSpacing(0)
        self.titleBar.raise_()
        self.acrilico_clasico = False
        self.cristal_activo = False
        self.modo_fondo = ""  # para depurar/mostrar en "Acerca de"

    # ---------- Fondo ----------

    def aplicar_fondo(self):
        """Elige el fondo según Windows y las preferencias (llamar al cambiar el tema)."""
        hwnd = int(self.winId())
        oscuro = TEMA.modo == "oscuro"
        _atributo_dwm(hwnd, 20, 1 if oscuro else 0)  # DWMWA_USE_IMMERSIVE_DARK_MODE
        _atributo_dwm(hwnd, 33, 2)                    # DWMWA_WINDOW_CORNER_PREFERENCE: redondas
        self.acrilico_clasico = False
        if TEMA.reducida:
            _atributo_dwm(hwnd, 38, 1)                # sin fondo de sistema
            if not sistema.tiene_fondo_de_sistema():
                self.windowEffect.removeBackgroundEffect(hwnd)
            self.cristal_activo, self.modo_fondo = False, "opaco"
        elif sistema.tiene_fondo_de_sistema():
            self.cristal_activo = _atributo_dwm(hwnd, 38, 3)  # DWMWA_SYSTEMBACKDROP_TYPE: acrílico
            self.modo_fondo = "acrílico de Windows 11" if self.cristal_activo else "opaco"
        elif sistema.compilacion() >= 10240:
            tinte = "F3F3F3B0" if not oscuro else "1C1C1EB0"
            self.windowEffect.setAcrylicEffect(hwnd, tinte)
            self.acrilico_clasico = self.cristal_activo = True
            self.modo_fondo = "acrílico de Windows 10"
        else:
            self.cristal_activo, self.modo_fondo = False, "opaco"
        self.fondo.cristal = self.cristal_activo
        self.titleBar.aplicar_tema()
        self.fondo.update()

    # ---------- Mensajes de Windows ----------

    def _sobre_maximizar(self):
        boton = self.titleBar.maxBtn
        return boton.isVisible() and boton.rect().contains(boton.mapFromGlobal(QCursor.pos()))

    def nativeEvent(self, tipo, mensaje):
        msg = MSG.from_address(int(mensaje))
        boton = self.titleBar.maxBtn
        if msg.message == WM_NCHITTEST and self._sobre_maximizar():
            # Windows 11 enseña los "snap layouts" al detectar el botón de maximizar
            if boton._state != TitleBarButtonState.PRESSED:
                boton.setState(TitleBarButtonState.HOVER)
            return True, HTMAXBUTTON
        if msg.message in (WM_NCLBUTTONDOWN, WM_NCLBUTTONDBLCLK) and msg.wParam == HTMAXBUTTON:
            boton.setState(TitleBarButtonState.PRESSED)
            return True, 0
        if msg.message == WM_NCLBUTTONUP and msg.wParam == HTMAXBUTTON:
            boton.setState(TitleBarButtonState.NORMAL)
            toggleMaxState(self)
            return True, 0
        if msg.message in (WM_NCMOUSEMOVE, WM_NCMOUSELEAVE) and not self._sobre_maximizar():
            boton.setState(TitleBarButtonState.NORMAL)
        # Acrílico clásico (Windows 10): fuera mientras se mueve o redimensiona (va a tirones)
        if msg.message == WM_ENTERSIZEMOVE and self.acrilico_clasico:
            self.windowEffect.removeBackgroundEffect(int(self.winId()))
            self.fondo.moviendo = True
            self.fondo.update()
        elif msg.message == WM_EXITSIZEMOVE and self.acrilico_clasico:
            self.fondo.moviendo = False
            self.aplicar_fondo()
        return super().nativeEvent(tipo, mensaje)

    def changeEvent(self, evento):
        if evento.type() == QEvent.WindowStateChange:
            minimizada = bool(self.windowState() & Qt.WindowMinimized)
            self.fondo.pausar(minimizada)
            self.estado_ventana.emit(minimizada)
        super().changeEvent(evento)

    def hideEvent(self, evento):
        self.fondo.pausar(True)   # en la bandeja: nada de animaciones
        super().hideEvent(evento)

    def showEvent(self, evento):
        super().showEvent(evento)
        self.fondo.pausar(False)
