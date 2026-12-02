"""Ventanitas flotantes, siempre encima y sin robar el foco a la aplicación que uses:

- AvisoFlotante (aviso.py): cápsula de cristal que aparece un momento al ejecutar una acción.
- VistaFlotante (vista_flotante.py): mini imagen de la cámara mientras el reconocimiento está activo.
"""
from interfaz.flotantes.aviso import AvisoFlotante  # noqa: F401
from interfaz.flotantes.comun import POSICIONES  # noqa: F401
from interfaz.flotantes.vista_flotante import VistaFlotante  # noqa: F401
