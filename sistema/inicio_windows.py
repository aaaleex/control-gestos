"""Accesos directos de Windows: escritorio, menú Inicio e iniciar con Windows.

- Escritorio y menú Inicio: "control-gestos" (abrir) y, en el menú Inicio, también
  "Cerrar control-gestos". Abrir estando ya abierto solo muestra la ventana.
- Iniciar con Windows: un acceso directo en la carpeta "Inicio" del usuario (lo mismo que
  Win+R -> shell:startup). No toca el registro y se puede quitar borrando el acceso directo.

Desde el código, los accesos abren pythonw.exe con main.py. Con el programa instalado, abren
control-gestos.exe (y "Cerrar control-gestos" lo abre con --cerrar). Los nombres y sitios son
los mismos que usa el instalador, así que la casilla de Ajustes ve también el acceso directo
de "Iniciar con Windows" que haya creado el instalador.
"""
import os
import sys
from pathlib import Path

import win32com.client

from nucleo import rutas

CARPETA_PROYECTO = rutas.CARPETA_PROGRAMA
RUTA_ICONO = rutas.DATOS / "icono.ico"
# Programa instalado: qué argumentos del .exe equivalen a cada script
ARGUMENTOS_EXE = {"main.py": "", "sistema/cerrar.py": "--cerrar"}
NOMBRE = "control-gestos.lnk"
NOMBRE_CERRAR = "Cerrar control-gestos.lnk"
# El mismo que main.py (SetCurrentProcessExplicitAppUserModelID) y el instalador: así la ventana
# abierta se agrupa con el acceso anclado en la barra de tareas en vez de salir duplicada
ID_APLICACION = "control-gestos"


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
    """Copia a datos/icono.ico el icono de la app (todos los tamaños) para los accesos directos."""
    import shutil
    RUTA_ICONO.parent.mkdir(exist_ok=True)
    # (por la ruta, sin importar la interfaz: sistema/ no depende de interfaz/)
    shutil.copyfile(rutas.RECURSOS / "interfaz" / "tema" / "logo" / "icono.ico", RUTA_ICONO)


def _crear(ruta, script, descripcion):
    acceso = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(ruta))
    if rutas.CONGELADO:   # el .exe ya lleva su icono
        acceso.TargetPath = sys.executable
        acceso.Arguments = ARGUMENTOS_EXE[script]
        acceso.IconLocation = f"{sys.executable},0"
    else:
        acceso.TargetPath = str(_pythonw())
        acceso.Arguments = f'"{CARPETA_PROYECTO / script}"'
        if RUTA_ICONO.exists():
            acceso.IconLocation = str(RUTA_ICONO)
    acceso.WorkingDirectory = str(CARPETA_PROYECTO)
    acceso.Description = descripcion
    acceso.Save()
    if script == "main.py":
        poner_id_aplicacion(ruta)


def poner_id_aplicacion(ruta, ident=ID_APLICACION):
    """Escribe System.AppUserModel.ID en el acceso directo (WScript.Shell no sabe hacerlo).
    Si falla, el acceso sigue funcionando; solo se agruparía peor en la barra de tareas."""
    try:
        import pythoncom
        from win32com.propsys import propsys, pscon
        from win32com.shell import shellcon
        almacen = propsys.SHGetPropertyStoreFromParsingName(str(ruta), None, shellcon.GPS_READWRITE,
                                                            propsys.IID_IPropertyStore)
        almacen.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(ident, pythoncom.VT_LPWSTR))
        almacen.Commit()
        return True
    except Exception:
        return False


def leer_id_aplicacion(ruta):
    try:
        from win32com.propsys import propsys, pscon
        from win32com.shell import shellcon
        almacen = propsys.SHGetPropertyStoreFromParsingName(str(ruta), None, shellcon.GPS_DEFAULT,
                                                            propsys.IID_IPropertyStore)
        return almacen.GetValue(pscon.PKEY_AppUserModel_ID).GetValue()
    except Exception:
        return None


def crear_accesos():
    """Accesos para abrir (escritorio y menú Inicio) y para cerrar (menú Inicio)."""
    if not rutas.CONGELADO:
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
    if not rutas.CONGELADO and not RUTA_ICONO.exists():
        guardar_icono()
    _crear(ruta_acceso_directo(), "main.py", "control-gestos")


def desactivar():
    ruta_acceso_directo().unlink(missing_ok=True)


def poner(activado):
    activar() if activado else desactivar()
