"""Por qué no funciona la cámara, en Windows, y cómo arreglarlo (lo usa el tutorial).

Todo se lee en local, sin abrir la cámara:
- Privacidad: Configuración → Privacidad → Cámara guarda «Allow»/«Deny» en el registro
  (CapabilityAccessManager\\ConsentStore\\webcam), para todo el equipo, para el usuario y para
  las aplicaciones de escritorio (NonPackaged).
- Qué programa la está usando: cada programa que la usa tiene su clave con LastUsedTimeStart y
  LastUsedTimeStop; si empezó y aún no ha terminado (Stop = 0), la tiene ahora.
- Cuántas cámaras hay: la lista de dispositivos de Windows (en otro hilo: tarda un segundo).
"""
import os
import subprocess

CLAVE = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam"
AJUSTES_PRIVACIDAD = "ms-settings:privacy-webcam"
AJUSTES_BARRA_TAREAS = "ms-settings:taskbar"
CAMARAS_A_PROBAR = 4
# Nombres conocidos de programas que suelen quedarse con la cámara
CONOCIDOS = {"teams": "Microsoft Teams", "ms-teams": "Microsoft Teams", "zoom": "Zoom", "skype": "Skype",
             "obs64": "OBS Studio", "obs": "OBS Studio", "discord": "Discord", "chrome": "Google Chrome",
             "msedge": "Microsoft Edge", "firefox": "Firefox", "webex": "Webex", "slack": "Slack",
             "windowscamera": "Cámara de Windows", "whatsapp": "WhatsApp"}
PROPIOS = {"python", "pythonw", "control-gestos"}


def _registro():
    import winreg
    return winreg


def _leer_valor(raiz, ruta, nombre):
    try:
        winreg = _registro()
        with winreg.OpenKey(raiz, ruta) as clave:
            return winreg.QueryValueEx(clave, nombre)[0]
    except OSError:
        return None


def _subclaves(raiz, ruta):
    try:
        winreg = _registro()
        with winreg.OpenKey(raiz, ruta) as clave:
            i = 0
            while True:
                try:
                    yield winreg.EnumKey(clave, i)
                except OSError:
                    return
                i += 1
    except OSError:
        return


def acceso_bloqueado():
    """¿Windows tiene el acceso a la cámara desactivado (para todos, para ti o para las
    aplicaciones de escritorio)?"""
    try:
        winreg = _registro()
    except ImportError:
        return False
    rutas = ((winreg.HKEY_LOCAL_MACHINE, CLAVE), (winreg.HKEY_CURRENT_USER, CLAVE),
             (winreg.HKEY_CURRENT_USER, CLAVE + r"\NonPackaged"))
    return any(_leer_valor(raiz, ruta, "Value") == "Deny" for raiz, ruta in rutas)


def nombre_programa(clave):
    """'C:#Program Files#Zoom#bin#Zoom.exe' -> 'Zoom'; 'MicrosoftTeams_8wekyb3d8bbwe' -> 'Microsoft Teams'."""
    if "#" in clave:
        base = clave.split("#")[-1]
        base = base[:-4] if base.lower().endswith(".exe") else base
    else:
        base = clave.split("_")[0].split(".")[-1]
    corto = base.lower()
    if corto in CONOCIDOS:
        return CONOCIDOS[corto]
    for conocido, nombre in CONOCIDOS.items():
        if corto.startswith(conocido) or (len(conocido) > 3 and conocido in corto):
            return nombre
    return base


def es_propio(clave):
    base = clave.split("#")[-1].lower()
    return base.endswith(".exe") and base[:-4] in PROPIOS


def en_uso(entradas):
    """Nombres de los programas que tienen la cámara ahora. `entradas`: [(clave, inicio, fin)]."""
    nombres = []
    for clave, inicio, fin in entradas:
        if inicio and not fin and not es_propio(clave):
            nombre = nombre_programa(clave)
            if nombre not in nombres:
                nombres.append(nombre)
    return nombres


def programas_usando_camara():
    try:
        winreg = _registro()
    except ImportError:
        return []
    entradas = []
    for ruta in (CLAVE, CLAVE + r"\NonPackaged"):
        for sub in _subclaves(winreg.HKEY_CURRENT_USER, ruta):
            if sub == "NonPackaged":
                continue
            completa = ruta + "\\" + sub
            entradas.append((sub, _leer_valor(winreg.HKEY_CURRENT_USER, completa, "LastUsedTimeStart"),
                             _leer_valor(winreg.HKEY_CURRENT_USER, completa, "LastUsedTimeStop")))
    return en_uso(entradas)


def contar_camaras():
    """Cámaras que ve Windows (o None si no se sabe). Tarda: llamarlo desde otro hilo."""
    orden = ("(Get-CimInstance Win32_PnPEntity -Filter \"PNPClass='Camera' OR PNPClass='Image'\" "
             "| Where-Object { $_.Status -eq 'OK' } | Measure-Object).Count")
    try:
        salida = subprocess.run(["powershell", "-NoProfile", "-Command", orden], capture_output=True, text=True,
                                timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return int(salida.stdout.strip())
    except (subprocess.SubprocessError, ValueError, OSError):
        return None


def diagnosticar(mensaje, bloqueado, programas, camaras):
    """La causa más probable de un fallo de la cámara:
    "privacidad", "en_uso", "sin_camara", "negra", "sin_imagen" u "otra"."""
    mensaje = mensaje or ""
    if bloqueado:
        return "privacidad"
    if "imagen negra" in mensaje:
        return "negra"
    if camaras == 0:
        return "sin_camara"
    if programas:
        return "en_uso"
    if "dejado de enviar imagen" in mensaje:
        return "sin_imagen"
    return "otra"


def abrir(uri):
    """Abre una página de Configuración de Windows (ms-settings:...)."""
    try:
        os.startfile(uri)
        return True
    except OSError:
        return False
