"""Icono en la bandeja del sistema con tres estados y un menú de cristal.

Estados del icono (el logo, interfaz/tema/logo.py, en tres colores):
  - activo:  verde («detectando»). La cámara está encendida y los gestos ejecutan acciones.
  - pausado: gris. La cámara está encendida pero no se ejecutan acciones (creando un gesto,
             practicando o en el modo pantalla).
  - apagado: el color de la marca («inactivo»). La cámara está apagada.

El menú es una ventana emergente con el acrílico de Windows 11 detrás (si lo hay) y un tinte
encima para que se lea; si no, es opaco.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.logo import icono_logo
from interfaz.tema.iconos import icono
from interfaz.tema.ventana_cristal import (DWMWA_SYSTEMBACKDROP_TYPE, DWMWA_USE_IMMERSIVE_DARK_MODE,
                                           DWMWA_WINDOW_CORNER_PREFERENCE, ESQUINAS_REDONDAS, FONDO_ACRILICO,
                                           atributo_dwm)
from interfaz.idioma import tr

# Variante del logo (tokens.LOGO) de cada estado
VARIANTES = {"activo": "detectando", "pausado": "pausado", "apagado": "inactivo"}
TEXTOS_ESTADO = {"activo": "activo", "pausado": "en pausa (no ejecuta acciones)", "apagado": "apagado"}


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
        self.setIcon(icono_logo(VARIANTES[estado]))
        self.setToolTip(f"control-gestos · {tr(TEXTOS_ESTADO[estado])}")
        self.titulo.setText(f"control-gestos · {tr(TEXTOS_ESTADO[estado])}")
        encendido = estado != "apagado"
        self.accion_alternar.setText(tr("Desactivar") if encendido else tr("Activar"))
        self.accion_alternar.setIcon(icono("pause" if encendido else "play", TEMA.acento, 16))

    def mostrar_activo(self, activo):
        """(Compatibilidad) Activo o apagado; main.py decide si está en pausa."""
        self.poner_estado("activo" if activo else "apagado")
