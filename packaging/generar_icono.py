"""Genera packaging/icono.ico (el icono del .exe y del instalador) y packaging/icono.png.

Es el mismo logo que la ventana y la bandeja (interfaz/tema/logo.py): una mano abierta blanca
sobre un cuadrado redondeado con degradado. Cada tamaño se dibuja a su resolución (no se
reduce el grande), así el de 16 px queda nítido.

    .venv/Scripts/python packaging/generar_icono.py
"""
import io
import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
SALIDA = Path(__file__).resolve().parent / "icono.ico"
TAMANOS = [16, 24, 32, 48, 64, 128, 256]


def a_pil(imagen):
    from PySide6.QtCore import QBuffer, QIODevice
    datos = QBuffer()
    datos.open(QIODevice.WriteOnly)
    imagen.save(datos, "PNG")
    return Image.open(io.BytesIO(bytes(datos.data()))).convert("RGBA")


def main():
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])   # Qt necesita la aplicación para dibujar
    from interfaz.tema.logo import imagen_logo
    imagenes = [a_pil(imagen_logo(t)) for t in TAMANOS]
    imagenes[-1].save(SALIDA, format="ICO", sizes=[(t, t) for t in TAMANOS], append_images=imagenes[:-1])
    imagenes[-1].save(SALIDA.with_suffix(".png"))   # para verlo y para la web/README
    print("Icono en", SALIDA)
    app.quit()


if __name__ == "__main__":
    main()
