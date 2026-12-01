"""Catálogo de acciones que se pueden ejecutar en el PC.

En la configuración, cada gesto tiene una acción como {"tipo": "subir_volumen"}.
Algunas llevan un parámetro, p. ej. {"tipo": "abrir_web", "valor": "https://..."}.

Para añadir una acción nueva:
  1. Escribe una función que reciba el diccionario de la acción y devuelva un
     texto corto de lo que hizo (o None si no hizo nada).
  2. Añádela a ACCIONES con su nombre visible y sus opciones.
"""
import ctypes
import os
import time
import webbrowser
from pathlib import Path

import win32com.client
from pynput.keyboard import Controller as Teclado
from pynput.keyboard import Key, KeyCode
from pynput.mouse import Controller as Raton

from atajos import interpretar

teclado = Teclado()
raton = Raton()

# La aplicación pone aquí la función que desactiva el reconocimiento
al_desactivar = None

# Recordamos si fuimos nosotros quienes minimizamos, para que restaurar
# solo actúe en ese caso
_ventanas_minimizadas = False


def _pulsar(*teclas):
    """Pulsa una combinación (las teclas en orden) y la suelta en orden inverso."""
    for t in teclas:
        teclado.press(t)
    for t in reversed(teclas):
        teclado.release(t)


# ---------- Ventanas ----------

def _shell():
    return win32com.client.Dispatch("Shell.Application")


def minimizar_ventanas(accion):
    global _ventanas_minimizadas
    _shell().MinimizeAll()
    _ventanas_minimizadas = True
    return "Ventanas minimizadas"


def restaurar_ventanas(accion):
    global _ventanas_minimizadas
    if not _ventanas_minimizadas:
        return None  # no habíamos minimizado nada: no tocamos las ventanas
    _shell().UndoMinimizeALL()
    _ventanas_minimizadas = False
    return "Ventanas restauradas"


def cambiar_ventana(accion):
    _pulsar(Key.alt, Key.tab)
    return "Cambio de ventana"


def cerrar_ventana(accion):
    _pulsar(Key.alt, Key.f4)
    return "Ventana cerrada"


# ---------- Sonido y música (teclas multimedia de Windows) ----------

def subir_volumen(accion):
    _pulsar(Key.media_volume_up)
    return "Volumen +"


def bajar_volumen(accion):
    _pulsar(Key.media_volume_down)
    return "Volumen −"


def silenciar(accion):
    _pulsar(Key.media_volume_mute)
    return "Silencio activado/desactivado"


def reproducir_pausar(accion):
    _pulsar(Key.media_play_pause)
    return "Reproducir / pausar"


def siguiente_cancion(accion):
    _pulsar(Key.media_next)
    return "Siguiente canción"


def cancion_anterior(accion):
    _pulsar(Key.media_previous)
    return "Canción anterior"


# ---------- Pantalla, ratón y teclado ----------

def carpeta_capturas():
    """Imágenes\\control-gestos (respeta si Imágenes está en OneDrive u otro sitio)."""
    try:
        from win32com.shell import shell, shellcon
        imagenes = Path(shell.SHGetKnownFolderPath(shellcon.FOLDERID_Pictures))
    except Exception:
        imagenes = Path.home() / "Pictures"
    return imagenes / "control-gestos"


def captura_pantalla(accion):
    from PIL import ImageGrab  # solo se carga si se usa
    carpeta = carpeta_capturas()
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / time.strftime("captura_%Y-%m-%d_%H-%M-%S.png")
    ImageGrab.grab(all_screens=True).save(ruta)  # la pantalla, nunca la cámara
    return f"Captura guardada en {ruta.name}"


def scroll_arriba(accion):
    raton.scroll(0, int(accion.get("valor") or 3))
    return "Scroll arriba"


def scroll_abajo(accion):
    raton.scroll(0, -int(accion.get("valor") or 3))
    return "Scroll abajo"


def pulsar_atajo(accion):
    texto = accion.get("valor", "")
    modificadores, codigo = interpretar(texto)
    _pulsar(*modificadores, KeyCode.from_vk(codigo))
    return f"Atajo {texto}"


# ---------- Abrir cosas ----------

def abrir_programa(accion):
    ruta = accion.get("valor", "")
    os.startfile(ruta)
    return f"Abierto {Path(ruta).name}"


def abrir_carpeta(accion):
    ruta = accion.get("valor", "")
    if not Path(ruta).is_dir():
        return f"No existe la carpeta {ruta}"
    os.startfile(ruta)
    return f"Abierta la carpeta {Path(ruta).name}"


def abrir_web(accion):
    url = accion.get("valor", "")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Abierta {url}"


# ---------- Sistema ----------

def bloquear_equipo(accion):
    ctypes.windll.user32.LockWorkStation()
    return "Equipo bloqueado"


def desactivar_reconocimiento(accion):
    if al_desactivar:
        al_desactivar()
    return "Reconocimiento desactivado"


def ninguna(accion):
    return None


def _accion(nombre, funcion, grupo, delicada=False, parametro=None, revisar_al_importar=False):
    """
    delicada: exige mantener el gesto más tiempo (y no se puede usar con un movimiento).
    parametro: texto que se pide al usuario (p. ej. "Dirección web"), o None.
    revisar_al_importar: al importar un gesto con esta acción, llega desactivado.
    """
    return {"nombre": nombre, "funcion": funcion, "grupo": grupo, "delicada": delicada,
            "parametro": parametro, "revisar_al_importar": revisar_al_importar}


# nombre interno -> datos de la acción (el orden es el de los desplegables)
ACCIONES = {
    "ninguna": _accion("Ninguna", ninguna, "General"),
    "minimizar_ventanas": _accion("Minimizar ventanas", minimizar_ventanas, "Ventanas"),
    "restaurar_ventanas": _accion("Restaurar ventanas", restaurar_ventanas, "Ventanas"),
    "cambiar_ventana": _accion("Cambiar de ventana (Alt+Tab)", cambiar_ventana, "Ventanas"),
    "cerrar_ventana": _accion("Cerrar ventana (Alt+F4)", cerrar_ventana, "Ventanas", delicada=True),
    "subir_volumen": _accion("Subir volumen", subir_volumen, "Sonido"),
    "bajar_volumen": _accion("Bajar volumen", bajar_volumen, "Sonido"),
    "silenciar": _accion("Silenciar / quitar silencio", silenciar, "Sonido"),
    "reproducir_pausar": _accion("Reproducir / pausar", reproducir_pausar, "Música"),
    "siguiente_cancion": _accion("Siguiente canción", siguiente_cancion, "Música"),
    "cancion_anterior": _accion("Canción anterior", cancion_anterior, "Música"),
    "captura_pantalla": _accion("Captura de pantalla", captura_pantalla, "Pantalla"),
    "scroll_arriba": _accion("Scroll arriba", scroll_arriba, "Pantalla", parametro="Líneas (por defecto 3)"),
    "scroll_abajo": _accion("Scroll abajo", scroll_abajo, "Pantalla", parametro="Líneas (por defecto 3)"),
    "pulsar_atajo": _accion("Pulsar un atajo de teclado", pulsar_atajo, "Teclado",
                            parametro="Atajo, p. ej. <ctrl>+<shift>+t", revisar_al_importar=True),
    "abrir_programa": _accion("Abrir un programa", abrir_programa, "Abrir",
                              parametro="Ruta del programa (.exe)", revisar_al_importar=True),
    "abrir_carpeta": _accion("Abrir una carpeta", abrir_carpeta, "Abrir",
                             parametro="Ruta de la carpeta", revisar_al_importar=True),
    "abrir_web": _accion("Abrir una web", abrir_web, "Abrir",
                         parametro="Dirección web", revisar_al_importar=True),
    "bloquear_equipo": _accion("Bloquear el equipo", bloquear_equipo, "Sistema", delicada=True),
    "desactivar_reconocimiento": _accion("Desactivar el reconocimiento", desactivar_reconocimiento, "Sistema"),
}

DELICADAS = {tipo for tipo, a in ACCIONES.items() if a["delicada"]}


def nombre_accion(accion):
    datos = ACCIONES.get(accion["tipo"])
    nombre = datos["nombre"] if datos else accion["tipo"]
    if accion.get("valor"):
        nombre += f": {accion['valor']}"
    return nombre


def ejecutar(accion):
    """Ejecuta la acción. Devuelve el texto de resultado o None si no hizo nada."""
    datos = ACCIONES.get(accion["tipo"])
    if datos is None:
        return f"Acción desconocida: {accion['tipo']}"
    if datos["parametro"] and not accion.get("valor") and not accion["tipo"].startswith("scroll"):
        return f"Falta configurar: {datos['parametro']}"
    try:
        return datos["funcion"](accion)
    except Exception as error:  # una acción que falla no debe tumbar el programa
        return f"Error en «{datos['nombre']}»: {error}"
