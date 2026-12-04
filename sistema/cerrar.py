"""Cierra control-gestos pase lo que pase (lo usan lanzadores/cerrar.bat y el acceso directo
"Cerrar control-gestos" del menú Inicio)."""
import ctypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # se lanza como script

from PySide6.QtCore import QCoreApplication  # noqa: E402

from sistema import instancia  # noqa: E402
if __name__ == "__main__":
    app = QCoreApplication(sys.argv)  # necesario para hablar con la copia abierta
    texto = instancia.cerrar_todo()
    if sys.stdout is not None:
        print(texto)
    else:  # lanzado sin consola (acceso directo): se avisa con una ventanita
        ctypes.windll.user32.MessageBoxW(None, texto, "control-gestos", 0x40)
