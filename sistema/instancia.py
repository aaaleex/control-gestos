"""Una sola copia del programa abierta: entrar, salir y cerrar copias antiguas o colgadas.

Al arrancar, el programa pregunta a la copia que ya esté abierta (si la hay):
- Si es del mismo código, le pide que muestre su ventana y no arranca otra.
- Si es de una versión anterior (has actualizado el código), le pide que se cierre
  y arranca la nueva.
- Si no contesta (colgada o muy antigua), la cierra a la fuerza.

- Si hay otra copia ARRANCANDO (p. ej. doble clic en el acceso directo), espera a que esté
  lista y le pide que muestre su ventana, en vez de cerrarla y empezar de cero.

"Copia del programa" = proceso de Python lanzado desde el .venv de ESTA carpeta con
main.py o, con el programa instalado, el control-gestos.exe de ESTA carpeta. Así nunca se
toca ningún otro programa.
"""
import ctypes
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

import win32com.client
from PySide6.QtNetwork import QLocalSocket

from nucleo import rutas

CARPETA = rutas.CARPETA_PROGRAMA   # carpeta del proyecto (o la del .exe instalado)
CARPETA_VENV = CARPETA / ".venv"
NOMBRE = "control-gestos-instancia-unica"
# Carpetas que no son código del programa (no cuentan para la huella)
NO_CODIGO = {".venv", ".git", "tests", "datos", "models", "docs", "__pycache__", ".pytest_cache"}


def huella_codigo():
    """Identifica la versión del código: cambia cada vez que se modifica un .py.

    Con el programa empaquetado no hay .py sueltos: cuentan la versión y la fecha del .exe,
    que cambian al instalar una actualización."""
    if rutas.CONGELADO:
        from version import __version__
        exe = Path(sys.executable)
        return hashlib.md5(usedforsecurity=False, data=f"{__version__}:{exe.stat().st_mtime_ns}".encode()).hexdigest()[:12]
    archivos_py = []
    for carpeta, subcarpetas, archivos in os.walk(CARPETA):
        subcarpetas[:] = [c for c in subcarpetas if c not in NO_CODIGO]   # sin entrar en el .venv
        archivos_py += [Path(carpeta) / a for a in archivos if a.endswith(".py")]
    resumen = hashlib.md5(usedforsecurity=False)   # solo para saber si cambió el código
    for ruta in sorted(archivos_py):
        resumen.update(f"{ruta.relative_to(CARPETA)}:{ruta.stat().st_mtime_ns};".encode())
    return resumen.hexdigest()[:12]


def enviar(mensaje, espera=1.5):
    """Envía un mensaje a la copia abierta. Devuelve su respuesta ("" si no contesta)
    o None si no hay ninguna copia escuchando."""
    socket = QLocalSocket()
    socket.connectToServer(NOMBRE)
    if not socket.waitForConnected(300):
        return None
    # Permite que la otra copia ponga su ventana al frente (Windows lo impide si no)
    ctypes.windll.user32.AllowSetForegroundWindow(-1)
    socket.write(mensaje.encode())
    socket.waitForBytesWritten(500)
    respuesta = ""
    if socket.waitForReadyRead(int(espera * 1000)):
        respuesta = bytes(socket.readAll()).decode(errors="ignore")
    socket.disconnectFromServer()
    return respuesta


def procesos_del_programa():
    """PIDs de las copias del programa abiertas (sin contar este proceso)."""
    wmi = win32com.client.GetObject("winmgmts:")
    if rutas.CONGELADO:
        return _procesos_del_exe(wmi)
    todos = list(wmi.ExecQuery("SELECT ProcessId, ParentProcessId, ExecutablePath, CommandLine "
                               "FROM Win32_Process WHERE Name LIKE 'python%'"))

    def es_main(p):
        return "main.py" in (p.CommandLine or "")

    def del_venv(p):
        try:
            return Path(p.ExecutablePath).resolve().is_relative_to(CARPETA_VENV)
        except (TypeError, OSError):
            return False

    # El lanzador del .venv arranca un proceso hijo con el Python real: se cuentan ambos
    lanzadores = {p.ProcessId for p in todos if es_main(p) and del_venv(p)}
    hijos = {p.ProcessId for p in todos if es_main(p) and p.ParentProcessId in lanzadores}
    return (lanzadores | hijos) - {os.getpid(), os.getppid()}


def _procesos_del_exe(wmi):
    """Programa instalado: los control-gestos.exe de esta misma carpeta (sin este proceso)."""
    exe = Path(sys.executable).resolve()
    nombre = exe.name.replace("'", "")
    pids = set()
    # El nombre sale de sys.executable (no de fuera) y sin comillas: no se puede inyectar nada
    for p in wmi.ExecQuery("SELECT ProcessId, ExecutablePath FROM Win32_Process "  # noqa: S608
                           f"WHERE Name = '{nombre}'"):
        try:
            if Path(p.ExecutablePath).resolve() == exe:
                pids.add(p.ProcessId)
        except (TypeError, OSError):
            pass
    return pids - {os.getpid()}


def cerrar_procesos(pids):
    for pid in pids:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


def esperar_cierre(segundos=8):
    """Espera a que no quede ninguna copia. True si se han cerrado todas."""
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if enviar("ping", espera=0.1) is None and not procesos_del_programa():
            return True
        time.sleep(0.3)
    return False


def preparar_arranque(huella):
    """Decide qué hacer al arrancar. Devuelve True si esta copia debe seguir arrancando."""
    respuesta = enviar(f"hola {huella}")
    if respuesta == "ok":
        return False  # ya estaba abierta (y es la misma versión): se ha mostrado su ventana
    if respuesta == "me cierro":
        esperar_cierre()  # era una versión anterior y se está cerrando sola
    restos = procesos_del_programa()
    if restos and respuesta is None:
        # Hay una copia pero aún no escucha: seguramente está arrancando. Se le da tiempo
        limite = time.monotonic() + 15
        while time.monotonic() < limite and procesos_del_programa():
            time.sleep(0.3)
            respuesta = enviar(f"hola {huella}")
            if respuesta == "ok":
                return False
            if respuesta is not None:
                break
        if respuesta == "me cierro":
            esperar_cierre()
        restos = procesos_del_programa()
    if restos:
        cerrar_procesos(restos)  # colgadas o tan antiguas que no entienden el aviso
        esperar_cierre(3)
    return True


def cerrar_todo():
    """Cierra el programa: primero pidiéndoselo, y si no responde, a la fuerza.
    Devuelve un texto con lo que ha pasado."""
    respuesta = enviar("salir", espera=3)
    if respuesta is not None and esperar_cierre(8):
        return "control-gestos se ha cerrado."
    restos = procesos_del_programa()
    if not restos:
        return "control-gestos no estaba abierto."
    cerrar_procesos(restos)
    return "control-gestos no respondía y se ha cerrado a la fuerza."
