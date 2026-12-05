"""Cierra control-gestos pase lo que pase (lo usan lanzadores/cerrar.bat y el acceso directo
"Cerrar control-gestos" del menú Inicio).

Con el programa instalado no hay .py sueltos: el acceso directo abre control-gestos.exe
--cerrar, que llega aquí desde main.py. El instalador usa --cerrar --silencioso para cerrar
la copia abierta antes de actualizar (sin ventanita de aviso).
"""
import ctypes
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # se lanza como script


def cerrar(silencioso=False):
    """Cierra la copia abierta y avisa de lo que ha pasado (en la consola o con una ventanita)."""
    from sistema import instancia
    texto = instancia.cerrar_todo()
    if sys.stdout is not None:
        print(texto)
    elif not silencioso:  # lanzado sin consola (acceso directo): se avisa con una ventanita
        ctypes.windll.user32.MessageBoxW(None, texto, "control-gestos", 0x40)
    return texto


if __name__ == "__main__":
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication(sys.argv)  # necesario para hablar con la copia abierta
    cerrar()
