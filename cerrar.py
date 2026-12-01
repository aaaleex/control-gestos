"""Cierra control-gestos pase lo que pase (lo usan cerrar.bat y el acceso directo
"Cerrar control-gestos" del menú Inicio)."""
import ctypes
import sys

from PySide6.QtCore import QCoreApplication

import instancia

if __name__ == "__main__":
    app = QCoreApplication(sys.argv)  # necesario para hablar con la copia abierta
    texto = instancia.cerrar_todo()
    if sys.stdout is not None:
        print(texto)
    else:  # lanzado sin consola (acceso directo): se avisa con una ventanita
        ctypes.windll.user32.MessageBoxW(None, texto, "control-gestos", 0x40)
