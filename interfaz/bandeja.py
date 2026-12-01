"""Icono en la bandeja del sistema: color según el estado y menú rápido."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

GRIS = "#7a808a"


def crear_icono(color):
    return QIcon(crear_imagen(color))


def crear_imagen(color, lado=64):
    """Círculo de color con una G blanca, dibujado al vuelo (no hace falta archivo)."""
    imagen = QPixmap(lado, lado)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    margen = max(2, lado // 32)
    p.drawEllipse(margen, margen, lado - 2 * margen, lado - 2 * margen)
    p.setPen(QColor("white"))
    fuente = QFont("Segoe UI", weight=QFont.Bold)
    fuente.setPixelSize(int(lado * 0.62))
    p.setFont(fuente)
    p.drawText(imagen.rect(), Qt.AlignCenter, "G")
    p.end()
    return imagen


class Bandeja(QSystemTrayIcon):
    pedir_alternar = Signal()
    pedir_mostrar = Signal()
    pedir_salir = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        menu = QMenu()
        self.accion_alternar = QAction("Activar")
        self.accion_alternar.triggered.connect(self.pedir_alternar)
        abrir = QAction("Abrir control-gestos")
        abrir.triggered.connect(self.pedir_mostrar)
        salir = QAction("Salir")
        salir.triggered.connect(self.pedir_salir)
        menu.addAction(self.accion_alternar)
        menu.addAction(abrir)
        menu.addSeparator()
        menu.addAction(salir)
        self._menu, self._acciones = menu, (abrir, salir)  # que Python no las borre
        self.setContextMenu(menu)

        self.activated.connect(self._al_pulsar)
        self.mostrar_activo(False)

    def _al_pulsar(self, motivo):
        if motivo == QSystemTrayIcon.Trigger:  # clic izquierdo
            self.pedir_mostrar.emit()

    def mostrar_activo(self, activo):
        color = self.config["interfaz"]["color"] if activo else GRIS
        self.setIcon(crear_icono(color))
        self.setToolTip(f"control-gestos · {'activo' if activo else 'inactivo'}")
        self.accion_alternar.setText("Desactivar" if activo else "Activar")
