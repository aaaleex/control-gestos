"""Ventana sin marco con fondo de cristal real, adaptada a cada Windows.

Usa PySideSix-Frameless-Window (zhiyiYo, LGPLv3, mantenida): ventana sin marco que conserva
el arrastre, el doble clic para maximizar, encajar en los bordes, redimensionar y la sombra
de Windows. Encima añadimos:
  - Snap layouts de Windows 11 al pasar el ratón por el botón de maximizar (respondiendo
    HTMAXBUTTON a WM_NCHITTEST, como indica Microsoft).
  - Esquinas redondeadas nativas (Windows 11).
  - Fondo según el sistema (ver tema/sistema.tipo_fondo):
      "nativo"  (Win 11 22H2+) -> acrílico o Mica de DWM; no va a tirones al mover
      "clasico" (Win 10)       -> acrílico antiguo, que SÍ va a tirones: se quita mientras
                                  mueves o redimensionas la ventana y se pone al soltar
      "opaco"                  -> degradado sin transparencia (lo pinta FondoAnimado)
"""
import ctypes
import ctypes.wintypes
from ctypes.wintypes import MSG

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout
from qframelesswindow import FramelessWindow, TitleBar
from qframelesswindow.titlebar.title_bar_buttons import TitleBarButtonState
from qframelesswindow.utils import toggleMaxState
from qframelesswindow.utils.win32_utils import Taskbar

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.fondo import FondoAnimado

WM_NCHITTEST, HTMAXBUTTON = 0x0084, 9
WM_NCMOUSEMOVE, WM_NCLBUTTONDOWN, WM_NCLBUTTONUP, WM_NCLBUTTONDBLCLK = 0x00A0, 0x00A1, 0x00A2, 0x00A3
WM_NCMOUSELEAVE = 0x02A2
WM_ENTERSIZEMOVE, WM_EXITSIZEMOVE = 0x0231, 0x0232
WM_NCCALCSIZE = 0x0083


class _InfoMonitor(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", ctypes.wintypes.RECT),
                ("rcWork", ctypes.wintypes.RECT), ("dwFlags", ctypes.c_ulong)]


def area_de_trabajo(hwnd):
    """Rectángulo (físico) del área de trabajo del monitor de la ventana (sin la barra de
    tareas), o None si Windows no lo da."""
    try:
        monitor = ctypes.windll.user32.MonitorFromWindow(ctypes.wintypes.HWND(int(hwnd)), 2)  # el más cercano
        info = _InfoMonitor()
        info.cbSize = ctypes.sizeof(_InfoMonitor)
        if ctypes.windll.user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return info.rcWork
    except (AttributeError, OSError):
        pass
    return None


class _DatosBarra(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("hWnd", ctypes.wintypes.HWND), ("uCallbackMessage", ctypes.c_uint),
                ("uEdge", ctypes.c_uint), ("rc", ctypes.wintypes.RECT), ("lParam", ctypes.c_ssize_t)]


def borde_barra_tareas():
    """Borde donde está la barra de tareas: 0 izquierda, 1 arriba, 2 derecha, 3 abajo (por
    defecto abajo si Windows no lo dice)."""
    try:
        datos = _DatosBarra()
        datos.cbSize = ctypes.sizeof(_DatosBarra)
        if ctypes.windll.shell32.SHAppBarMessage(5, ctypes.byref(datos)):   # ABM_GETTASKBARPOS
            return datos.uEdge if datos.uEdge in (0, 1, 2, 3) else 3
    except (AttributeError, OSError):
        pass
    return 3


def olvidar_maximizada(hwnd):
    """A una ventana OCULTA que Windows aún tiene por maximizada le quita esa marca, sin
    mostrarla: así se le puede dar su tamaño normal y volver a maximizarla de verdad (si no,
    showMaximized() no hace nada porque Windows cree que ya lo está)."""
    try:
        u = ctypes.windll.user32
        h = ctypes.wintypes.HWND(int(hwnd))
        if u.IsWindowVisible(h) or not u.IsZoomed(h):
            return
        GWL_STYLE, WS_MAXIMIZE = -16, 0x01000000
        u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.SetWindowLongPtrW.argtypes = [ctypes.wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.GetWindowLongPtrW.argtypes = [ctypes.wintypes.HWND, ctypes.c_int]
        u.SetWindowLongPtrW(h, GWL_STYLE, u.GetWindowLongPtrW(h, GWL_STYLE) & ~WS_MAXIMIZE)
    except (AttributeError, OSError):
        pass


def maximizada_nativa(hwnd):
    try:
        return bool(ctypes.windll.user32.IsZoomed(ctypes.wintypes.HWND(int(hwnd))))
    except (AttributeError, OSError):
        return False
# Atributos de DwmSetWindowAttribute
DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_WINDOW_CORNER_PREFERENCE, DWMWA_SYSTEMBACKDROP_TYPE = 20, 33, 38
ESQUINAS_REDONDAS = 2
FONDO_NINGUNO, FONDO_MICA, FONDO_ACRILICO = 1, 2, 3


def atributo_dwm(hwnd, atributo, valor):
    """Cambia un atributo de la ventana en el gestor de ventanas de Windows. True si funciona."""
    try:
        return ctypes.windll.dwmapi.DwmSetWindowAttribute(
            int(hwnd), atributo, ctypes.byref(ctypes.c_int(valor)), 4) == 0
    except (AttributeError, OSError):
        return False


class BarraTitulo(TitleBar):
    """Barra de título propia: a la izquierda lo que ponga la aplicación (`self.izquierda`);
    a la derecha los botones de minimizar/maximizar/cerrar de la librería (como los de Win 11)."""

    def __init__(self, ventana):
        super().__init__(ventana)
        self.setFixedHeight(tokens.ALTO_BARRA)
        self.izquierda = QHBoxLayout()
        self.izquierda.setContentsMargins(20, 0, 12, 0)
        self.izquierda.setSpacing(10)
        self.hBoxLayout.insertLayout(0, self.izquierda, 1)
        for boton in (self.minBtn, self.maxBtn, self.closeBtn):
            boton.setFixedSize(46, tokens.ALTO_BARRA - 8)
        self.minBtn.setToolTip("Minimizar")
        self.maxBtn.setToolTip("Maximizar")
        self.closeBtn.setToolTip("Cerrar")
        TEMA.registrar(self)

    def aplicar_tema(self):
        texto = QColor(TEMA.c["texto"])
        hover = QColor(0, 0, 0, 22) if TEMA.claro else QColor(255, 255, 255, 26)
        pulsado = QColor(hover.red(), hover.green(), hover.blue(), hover.alpha() * 2)
        for boton in (self.minBtn, self.maxBtn):
            boton.setNormalColor(texto)
            boton.setHoverColor(texto)
            boton.setPressedColor(texto)
            boton.setHoverBackgroundColor(hover)
            boton.setPressedBackgroundColor(pulsado)
        self.closeBtn.setNormalColor(texto)


class VentanaCristal(FramelessWindow):
    """Ventana base: barra de título + FondoAnimado. El contenido va en `self.cuerpo`."""
    minimizada = Signal(bool)  # para pausar animaciones y la vista de la cámara
    # Valores de clase: Windows manda mensajes (nativeEvent) antes de que acabe __init__
    modo_fondo = ""     # texto para "Acerca de" (qué fondo se está usando)
    _aplicado = None    # último fondo puesto (para no repetir llamadas a Windows)
    fondo = None
    pausar_si_inactiva = True   # las medidas de consumo lo apagan para medir el peor caso

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setTitleBar(BarraTitulo(self))
        self.fondo = FondoAnimado(self)
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.addWidget(self.fondo)
        self.cuerpo = QVBoxLayout(self.fondo)
        self.cuerpo.setContentsMargins(0, tokens.ALTO_BARRA, 0, 0)
        self.cuerpo.setSpacing(0)
        self.titleBar.raise_()
        TEMA.registrar(self)

    # ---------- Fondo ----------

    def aplicar_tema(self):
        """Elige el fondo según Windows y las preferencias. Lo llama TEMA.aplicar()."""
        hwnd = int(self.winId())
        oscuro = not TEMA.claro
        atributo_dwm(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, int(oscuro))
        atributo_dwm(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ESQUINAS_REDONDAS)
        tipo = TEMA.tipo_fondo
        clave = (tipo, TEMA.fondo_sistema, oscuro)
        if clave != self._aplicado:
            self._quitar_fondo(hwnd)
            if tipo == "nativo":
                mica = TEMA.fondo_sistema == "mica"
                ok = atributo_dwm(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, FONDO_MICA if mica else FONDO_ACRILICO)
                if not ok:
                    tipo = "opaco"
                self.modo_fondo = ("Mica" if mica else "acrílico") + " de Windows 11" if ok else "opaco"
            elif tipo == "clasico":
                self._poner_acrilico_clasico(hwnd)
                self.modo_fondo = "acrílico de Windows 10"
            else:
                self.modo_fondo = "opaco (sin transparencia)"
            self._aplicado = clave
        self.fondo.cristal = tipo != "opaco"
        self.fondo.update()

    def _quitar_fondo(self, hwnd):
        atributo_dwm(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, FONDO_NINGUNO)
        if self._aplicado and self._aplicado[0] == "clasico":
            self.windowEffect.removeBackgroundEffect(hwnd)

    def _poner_acrilico_clasico(self, hwnd):
        tinte = "F3F3F3B0" if TEMA.claro else "1C1C1EB0"   # RRGGBBAA
        self.windowEffect.setAcrylicEffect(hwnd, tinte)

    # ---------- Mensajes de Windows ----------

    def _sobre_maximizar(self):
        boton = self.titleBar.maxBtn
        return boton.isVisible() and boton.rect().contains(boton.mapFromGlobal(QCursor.pos()))

    def nativeEvent(self, tipo, mensaje):
        msg = MSG.from_address(int(mensaje))
        boton = self.titleBar.maxBtn
        if self.fondo is None:   # todavía construyéndose
            return super().nativeEvent(tipo, mensaje)
        # (La pantalla completa de Qt no es una ventana "zoomed" de Windows: no entra aquí)
        if msg.message == WM_NCCALCSIZE and msg.wParam and maximizada_nativa(msg.hWnd):
            # Maximizada: la zona de la ventana es justo el área de trabajo del monitor.
            # (La librería resta un «borde de redimensionado» suponiendo que Windows saca la
            # ventana por fuera de la pantalla; con la nuestra no lo hace y quedaba un marco
            # gris de ~10 px alrededor por el que se veía lo de detrás)
            trabajo = area_de_trabajo(msg.hWnd)
            if trabajo is not None:
                rect = ctypes.cast(msg.lParam, ctypes.POINTER(ctypes.wintypes.RECT)).contents
                rect.left, rect.top, rect.right, rect.bottom = trabajo.left, trabajo.top, trabajo.right, trabajo.bottom
                # Barra de tareas que se oculta sola: el área de trabajo es el monitor entero.
                # Se dejan 2 px libres en su borde para que pueda asomar al llevar el ratón
                # (y para que Windows no la tome por una ventana a pantalla completa)
                if Taskbar.isAutoHide():
                    borde = Taskbar.getPosition(msg.hWnd)
                    if borde not in (Taskbar.LEFT, Taskbar.TOP, Taskbar.RIGHT, Taskbar.BOTTOM):
                        borde = borde_barra_tareas()   # la librería no siempre la encuentra
                    fino = Taskbar.AUTO_HIDE_THICKNESS
                    if borde == Taskbar.TOP:
                        rect.top += fino
                    elif borde == Taskbar.BOTTOM:
                        rect.bottom -= fino
                    elif borde == Taskbar.LEFT:
                        rect.left += fino
                    elif borde == Taskbar.RIGHT:
                        rect.right -= fino
                return True, 0
        if msg.message == WM_NCHITTEST and self._sobre_maximizar():
            # Windows 11 enseña los "snap layouts" al detectar aquí el botón de maximizar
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
        clasico = self._aplicado and self._aplicado[0] == "clasico"
        if msg.message == WM_ENTERSIZEMOVE and clasico:
            self.windowEffect.removeBackgroundEffect(int(self.winId()))
            self.fondo.moviendo = True
            self.fondo.update()
        elif msg.message == WM_EXITSIZEMOVE and clasico:
            self.fondo.moviendo = False
            self._poner_acrilico_clasico(int(self.winId()))
            self.fondo.update()
        return super().nativeEvent(tipo, mensaje)

    # ---------- Pausar animaciones si no se ve ----------

    def changeEvent(self, evento):
        if evento.type() == QEvent.WindowStateChange:
            minimizada = bool(self.windowState() & Qt.WindowMinimized)
            self.fondo.pausar(minimizada, "minimizada")
            self.minimizada.emit(minimizada)
        elif evento.type() == QEvent.ActivationChange:
            # Usando otra aplicación: el fondo se queda quieto (nadie lo está mirando de cerca)
            self.fondo.pausar(self.pausar_si_inactiva and not self.isActiveWindow(), "inactiva")
        super().changeEvent(evento)

    def hideEvent(self, evento):
        self.fondo.pausar(True, "oculta")   # en la bandeja: nada de animaciones
        super().hideEvent(evento)

    def showEvent(self, evento):
        super().showEvent(evento)
        self.fondo.pausar(False, "oculta")
