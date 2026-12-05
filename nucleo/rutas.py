"""Dónde están los recursos del programa y dónde se guardan los datos del usuario.

Hay dos formas de ejecutar control-gestos:

- Desde el código (python main.py): todo vive en la carpeta del proyecto, como siempre.
  Los datos del usuario, en datos/; el modelo, en models/.
- Empaquetado con PyInstaller (instalador o ZIP portable; sys.frozen = True):
    - Los recursos (iconos, idiomas, QML, modelo...) se leen de sys._MEIPASS, la carpeta
      _internal junto al ejecutable. Son de solo lectura: se sustituyen al actualizar.
    - Los datos del usuario (configuración, gestos, estadísticas, copias, registro) van a
      %APPDATA%\\control-gestos, NUNCA junto al ejecutable: así sobreviven a las
      actualizaciones y a la desinstalación, y no hacen falta permisos de escritura en la
      carpeta del programa.
"""
import os
import sys
from pathlib import Path

NOMBRE = "control-gestos"
CONGELADO = bool(getattr(sys, "frozen", False))


def _carpeta_appdata():
    appdata = os.environ.get("APPDATA")
    return Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"


if CONGELADO:
    # Carpeta del .exe (donde lo ha puesto el instalador o se ha descomprimido el ZIP)
    CARPETA_PROGRAMA = Path(sys.executable).resolve().parent
    RECURSOS = Path(getattr(sys, "_MEIPASS", CARPETA_PROGRAMA))
    DATOS = _carpeta_appdata() / NOMBRE
else:
    CARPETA_PROGRAMA = RECURSOS = Path(__file__).resolve().parent.parent   # carpeta del proyecto
    DATOS = CARPETA_PROGRAMA / "datos"


def orden_abrir(*argumentos):
    """(programa, argumentos) para volver a abrir control-gestos con esos argumentos.

    Empaquetado: el propio control-gestos.exe. Desde el código: el Python actual con main.py.
    """
    if CONGELADO:
        return sys.executable, list(argumentos)
    return sys.executable, [str(CARPETA_PROGRAMA / "main.py"), *argumentos]
