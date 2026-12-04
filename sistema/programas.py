"""Busca en el PC lo que se puede abrir con un gesto: juegos de Steam y Epic, y los
programas del menú Inicio. Solo lee archivos y el registro; no cambia nada.

Cada elemento es un diccionario {"nombre", "destino", "origen"}, donde "destino" es lo
que se le pasa a la acción "Abrir un programa o juego": una ruta (.exe/.lnk) o un
enlace (steam://rungameid/..., com.epicgames.launcher://...).
"""
import json
import os
import re
import winreg
from pathlib import Path

# Apps de Steam que no son juegos
NO_JUEGOS_STEAM = {"228980"}  # Steamworks Common Redistributables
PALABRAS_NO_PROGRAMA = ("uninstall", "desinstalar", "readme", "léame", "help", "ayuda", "website",
                        "control-gestos")


# ---------- Steam ----------

def _carpeta_steam():
    for raiz, clave in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
        try:
            with winreg.OpenKey(raiz, clave) as k:
                for nombre in ("SteamPath", "InstallPath"):
                    try:
                        return Path(winreg.QueryValueEx(k, nombre)[0])
                    except OSError:
                        pass
        except OSError:
            pass
    return None


def bibliotecas_steam(carpeta_steam):
    """Carpetas de bibliotecas de Steam (la principal y las de otros discos)."""
    carpetas = [carpeta_steam]
    vdf = carpeta_steam / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        texto = vdf.read_text(encoding="utf-8", errors="ignore")
        for ruta in re.findall(r'"path"\s+"([^"]+)"', texto):
            carpetas.append(Path(ruta.replace("\\\\", "\\")))
    return list(dict.fromkeys(carpetas))


def juegos_steam(carpeta_steam=None):
    carpeta_steam = carpeta_steam or _carpeta_steam()
    if not carpeta_steam:
        return []
    juegos = []
    for biblioteca in bibliotecas_steam(carpeta_steam):
        for manifiesto in (biblioteca / "steamapps").glob("appmanifest_*.acf"):
            texto = manifiesto.read_text(encoding="utf-8", errors="ignore")
            appid = re.search(r'"appid"\s+"(\d+)"', texto)
            nombre = re.search(r'"name"\s+"([^"]+)"', texto)
            if appid and nombre and appid.group(1) not in NO_JUEGOS_STEAM:
                juegos.append({"nombre": nombre.group(1), "origen": "Steam",
                               "destino": f"steam://rungameid/{appid.group(1)}"})
    return juegos


# ---------- Epic Games ----------

def juegos_epic(carpeta_manifiestos=None):
    carpeta = carpeta_manifiestos or (Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
                                      / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests")
    juegos = []
    for archivo in Path(carpeta).glob("*.item"):
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8", errors="ignore"))
        except ValueError:
            continue
        nombre, app = datos.get("DisplayName"), datos.get("AppName")
        if nombre and app and "games" in [c.lower() for c in datos.get("AppCategories", ["games"])]:
            juegos.append({"nombre": nombre, "origen": "Epic Games",
                           "destino": f"com.epicgames.launcher://apps/{app}?action=launch&silent=true"})
    return juegos


# ---------- Programas del menú Inicio ----------

def carpetas_menu_inicio():
    return [Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
            Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft" / "Windows"
            / "Start Menu" / "Programs"]


def programas_menu_inicio(carpetas=None):
    vistos, programas = set(), []
    for carpeta in carpetas or carpetas_menu_inicio():
        for acceso in Path(carpeta).rglob("*.lnk"):
            nombre = acceso.stem
            if nombre.lower() in vistos or any(p in nombre.lower() for p in PALABRAS_NO_PROGRAMA):
                continue
            vistos.add(nombre.lower())
            programas.append({"nombre": nombre, "origen": "Menú Inicio", "destino": str(acceso)})
    return programas


def todo():
    """Juegos primero (ordenados), luego programas (ordenados)."""
    juegos = []
    for buscar in (juegos_steam, juegos_epic):
        try:
            juegos += buscar()
        except OSError:
            pass  # si no está instalado o no se puede leer, se ignora
    programas = programas_menu_inicio()
    ordenar = lambda lista: sorted(lista, key=lambda e: e["nombre"].lower())
    return ordenar(juegos) + ordenar(programas)
