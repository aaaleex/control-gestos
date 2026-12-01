"""Iniciar con Windows: un acceso directo en la carpeta "Inicio" del usuario.

Es lo mismo que hacer Win+R -> shell:startup y poner ahí un acceso directo.
No toca el registro y se puede quitar a mano borrando el acceso directo.
"""
import os
import sys
from pathlib import Path

import win32com.client

CARPETA_PROYECTO = Path(__file__).parent
NOMBRE = "control-gestos.lnk"


def carpeta_inicio():
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def ruta_acceso_directo():
    return carpeta_inicio() / NOMBRE


def esta_activado():
    return ruta_acceso_directo().exists()


def _pythonw():
    """pythonw.exe del entorno virtual (sin consola)."""
    candidato = CARPETA_PROYECTO / ".venv" / "Scripts" / "pythonw.exe"
    if candidato.exists():
        return candidato
    return Path(sys.executable).with_name("pythonw.exe")


def activar():
    acceso = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(ruta_acceso_directo()))
    acceso.TargetPath = str(_pythonw())
    acceso.Arguments = f'"{CARPETA_PROYECTO / "main.py"}"'
    acceso.WorkingDirectory = str(CARPETA_PROYECTO)
    acceso.Description = "control-gestos"
    acceso.Save()


def desactivar():
    ruta_acceso_directo().unlink(missing_ok=True)


def poner(activado):
    activar() if activado else desactivar()
