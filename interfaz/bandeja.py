"""Icono en la bandeja del sistema con tres estados y un menú de cristal.

Estados del icono (círculo de cristal con una mano):
  - activo:  color principal. La cámara está encendida y los gestos ejecutan acciones.
  - pausado: ámbar. La cámara está encendida pero no se ejecutan acciones (creando un gesto,
             practicando o en el modo pantalla).
  - apagado: gris. La cámara está apagada.

El menú es una ventana emergente con el acrílico de Windows 11 detrás (si lo hay) y un tinte
encima para que se lea; si no, es opaco.
"""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QLinearGradient, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono, pixmap
from interfaz.tema.ventana_cristal import (DWMWA_SYSTEMBACKDROP_TYPE, DWMWA_USE_IMMERSIVE_DARK_MODE,
                                           DWMWA_WINDOW_CORNER_PREFERENCE, ESQUINAS_REDONDAS, FONDO_ACRILICO,
                                           atributo_dwm)
from interfaz.idioma import tr

GRIS = "#8e8e96"
AMBAR = "#ff9f0a"
TEXTOS_ESTADO = {"activo": "activo", "pausado": "en pausa (no ejecuta acciones)", "apagado": "apagado"}


def crear_imagen(color, lado=64):
    """Círculo de cristal del color dado con una mano blanca (dibujado al vuelo)."""
    imagen = QPixmap(lado, lado)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    margen = max(2, lado // 32)
    r = QRectF(margen, margen, lado - 2 * margen, lado - 2 * margen)
    base = QColor(color)
    degradado = QRadialGradient(QPointF(r.center().x(), r.top() + r.height() * 0.3), r.width() * 0.75)
    degradado.setColorAt(0, base.lighter(125))
    degradado.setColorAt(1, base.darker(112))
    p.setPen(Qt.NoPen)
    p.setBrush(degradado)
    p.drawEllipse(r)
    brillo = QLinearGradient(r.topLeft(), r.center())
    brillo.setColorAt(0, QColor(255, 255, 255, 110))
    brillo.setColorAt(1, QColor(255, 255, 255, 0))
    p.setBrush(brillo)
    p.drawEllipse(r.adjusted(lado * 0.08, lado * 0.04, -lado * 0.08, -lado * 0.45))
    mano = pixmap("hand", "#ffffff", int(lado * 0.56), grosor=2.4)
    mano.setDevicePixelRatio(1.0)
    p.drawPixmap(QPointF((lado - mano.width()) / 2, (lado - mano.height()) / 2), mano)
    p.end()
    return imagen


def crear_icono(color):
    return QIcon(crear_imagen(color))


def icono_aplicacion(color):
    """Icono de la ventana y de la barra de tareas, en varios tamaños (nítido con cualquier escalado)."""
    icono = QIcon()
    for lado in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        icono.addPixmap(crear_imagen(color, lado))
    return icono


class MenuCristal(QMenu):
    """Menú emergente con acrílico de Windows detrás y esquinas redondeadas."""

    def __init__(self):
        super().__init__()
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        TEMA.registrar(self)

    def aplicar_tema(self):
        c = TEMA.c
        cristal = TEMA.tipo_fondo == "nativo"
        if cristal:
            r, g, b, a = c["velo"]
            fondo = f"rgba({r}, {g}, {b}, {min(255, a + 40) / 255:.2f})"
        else:
            fondo = c["solido"]
        self.setStyleSheet(f"""
            QMenu {{ background: {fondo}; border: 1px solid {c['borde_solido']}; border-radius: 12px; padding: 6px; }}
            QMenu::item {{ padding: 8px 22px 8px 12px; border-radius: 8px; color: {c['texto']}; }}
            QMenu::item:selected {{ background: {tokens.rgba(TEMA.acento, 0.18)}; }}
            QMenu::item:disabled {{ color: {c['secundario']}; font-weight: 600; }}
            QMenu::separator {{ height: 1px; background: {c['separador']}; margin: 5px 8px; }}
            QMenu::icon {{ padding-left: 8px; }}""")

    def showEvent(self, e):
        super().showEvent(e)
        hwnd = int(self.winId())
        atributo_dwm(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ESQUINAS_REDONDAS)
        atributo_dwm(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, int(not TEMA.claro))
        if TEMA.tipo_fondo == "nativo":
            atributo_dwm(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, FONDO_ACRILICO)


class Bandeja(QSystemTrayIcon):
    pedir_alternar = Signal()
    pedir_mostrar = Signal()
    pedir_salir = Signal()
    pedir_pantalla = Signal(str)   # abrir la ventana en una pantalla ("practica"...)
    pedir_chuleta = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.estado = "apagado"
        menu = MenuCristal()
        self.titulo = QAction(tr("control-gestos"))
        self.titulo.setEnabled(False)
        self.accion_alternar = QAction(tr("Activar"))
        self.accion_alternar.triggered.connect(self.pedir_alternar)
        abrir = QAction(tr("Abrir control-gestos"))
        abrir.triggered.connect(self.pedir_mostrar)
        practicar = QAction(tr("Practicar gestos"))
        practicar.triggered.connect(lambda: self.pedir_pantalla.emit("practica"))
        chuleta = QAction(tr("Ver mis gestos"))
        chuleta.triggered.connect(self.pedir_chuleta)
        salir = QAction(tr("Salir"))
        salir.triggered.connect(self.pedir_salir)
        for accion in (self.titulo, None, self.accion_alternar, abrir, practicar, chuleta, None, salir):
            menu.addSeparator() if accion is None else menu.addAction(accion)
        self.acciones_con_icono = {abrir: "app-window", practicar: "target", chuleta: "book-open", salir: "power"}
        self._menu, self._acciones = menu, (abrir, practicar, chuleta, salir)  # que Python no las borre
        self.setContextMenu(menu)
        TEMA.registrar(self)
        self.activated.connect(self._al_pulsar)
        self.aplicar_tema()

    def update(self):
        """(TEMA.repintar llama a update() de lo registrado)"""

    def _al_pulsar(self, motivo):
        if motivo == QSystemTrayIcon.Trigger:  # clic izquierdo
            self.pedir_mostrar.emit()

    def aplicar_tema(self):
        for accion, nombre in self.acciones_con_icono.items():
            accion.setIcon(icono(nombre, TEMA.c["error"] if nombre == "power" else TEMA.c["texto"], 16))
        self.poner_estado(self.estado)

    def poner_estado(self, estado):
        """"activo", "pausado" o "apagado"."""
        self.estado = estado
        color = {"activo": self.config["interfaz"]["color"], "pausado": AMBAR}.get(estado, GRIS)
        self.setIcon(crear_icono(color))
        self.setToolTip(f"control-gestos · {tr(TEXTOS_ESTADO[estado])}")
        self.titulo.setText(f"control-gestos · {tr(TEXTOS_ESTADO[estado])}")
        encendido = estado != "apagado"
        self.accion_alternar.setText(tr("Desactivar") if encendido else tr("Activar"))
        self.accion_alternar.setIcon(icono("pause" if encendido else "play", TEMA.acento, 16))

    def mostrar_activo(self, activo):
        """(Compatibilidad) Activo o apagado; main.py decide si está en pausa."""
        self.poner_estado("activo" if activo else "apagado")
