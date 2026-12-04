"""Accesos directos de Windows: escritorio, menú Inicio e iniciar con Windows.

- Escritorio y menú Inicio: "control-gestos" (abrir) y, en el menú Inicio, también
  "Cerrar control-gestos". Abrir estando ya abierto solo muestra la ventana.
- Iniciar con Windows: un acceso directo en la carpeta "Inicio" del usuario (lo mismo que
  Win+R -> shell:startup). No toca el registro y se puede quitar borrando el acceso directo.
"""
import os
import sys
from pathlib import Path

import win32com.client

CARPETA_PROYECTO = Path(__file__).resolve().parent.parent
RUTA_ICONO = CARPETA_PROYECTO / "datos" / "icono.ico"
NOMBRE = "control-gestos.lnk"
NOMBRE_CERRAR = "Cerrar control-gestos.lnk"


def _menu_programas():
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def carpeta_inicio():
    return _menu_programas() / "Startup"


def carpeta_escritorio():
    """El escritorio del usuario (también si está en OneDrive)."""
    try:
        from win32com.shell import shell, shellcon
        return Path(shell.SHGetKnownFolderPath(shellcon.FOLDERID_Desktop))
    except Exception:
        return Path.home() / "Desktop"


def ruta_acceso_directo():
    return carpeta_inicio() / NOMBRE


def _pythonw():
    """pythonw.exe del entorno virtual (sin consola)."""
    candidato = CARPETA_PROYECTO / ".venv" / "Scripts" / "pythonw.exe"
    if candidato.exists():
        return candidato
    return Path(sys.executable).with_name("pythonw.exe")


def guardar_icono():
    """Crea datos/icono.ico (el mismo icono que la bandeja) para los accesos directos."""
    from interfaz.bandeja import crear_imagen  # necesita que ya exista la QApplication
    RUTA_ICONO.parent.mkdir(exist_ok=True)
    crear_imagen("#0a84ff", 256).save(str(RUTA_ICONO), "ICO")


def _crear(ruta, script, descripcion):
    acceso = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(ruta))
    acceso.TargetPath = str(_pythonw())
    acceso.Arguments = f'"{CARPETA_PROYECTO / script}"'
    acceso.WorkingDirectory = str(CARPETA_PROYECTO)
    acceso.Description = descripcion
    if RUTA_ICONO.exists():
        acceso.IconLocation = str(RUTA_ICONO)
    acceso.Save()


def crear_accesos():
    """Accesos para abrir (escritorio y menú Inicio) y para cerrar (menú Inicio)."""
    guardar_icono()
    _crear(carpeta_escritorio() / NOMBRE, "main.py", "Abrir control-gestos")
    _crear(_menu_programas() / NOMBRE, "main.py", "Abrir control-gestos")
    _crear(_menu_programas() / NOMBRE_CERRAR, "sistema/cerrar.py", "Cerrar control-gestos del todo")
    return [carpeta_escritorio() / NOMBRE, _menu_programas() / NOMBRE, _menu_programas() / NOMBRE_CERRAR]


def hay_accesos():
    return (carpeta_escritorio() / NOMBRE).exists() or (_menu_programas() / NOMBRE).exists()


# ---------- Iniciar con Windows ----------

def esta_activado():
    return ruta_acceso_directo().exists()


def activar():
    if not RUTA_ICONO.exists():
        guardar_icono()
    _crear(ruta_acceso_directo(), "main.py", "control-gestos")


def desactivar():
    ruta_acceso_directo().unlink(missing_ok=True)


def poner(activado):
    activar() if activado else desactivar()
