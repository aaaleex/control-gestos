"""Idioma de la interfaz: castellano, catalán o inglés.

Los textos se escriben en castellano en el código, envueltos en tr("..."). Las
traducciones están en interfaz/idiomas/<código>.json, un archivo por idioma, con el texto
en castellano como clave. Si falta una traducción, se ve el texto en castellano.

Los valores que cambian van con nombre: tr("{n} gestos activos", n=3). Los que dependen
de un número van con trn("1 gesto activo", "{n} gestos activos", n).
"auto" elige el idioma de Windows (catalán, inglés o, si no, castellano).
El idioma se aplica al arrancar: al cambiarlo, la ventana se vuelve a abrir.
"""
import ctypes
import json
from pathlib import Path

CARPETA = Path(__file__).parent / "idiomas"
IDIOMAS = {"es": "Castellano", "ca": "Català", "en": "English"}

_traducciones = {}
_actual = "es"


def idioma_de_windows():
    """'ca', 'en' o 'es' según el idioma de la interfaz de Windows."""
    try:
        lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except (AttributeError, OSError):
        return "es"
    primario = lcid & 0x3FF
    return {0x03: "ca", 0x09: "en"}.get(primario, "es")


def cargar(codigo="auto"):
    """Carga el idioma ("auto", "es", "ca" o "en"). Devuelve el código efectivo."""
    global _traducciones, _actual
    if codigo == "auto" or codigo not in IDIOMAS:
        codigo = idioma_de_windows()
    _actual = codigo
    _traducciones = leer(codigo)
    return codigo


def leer(codigo):
    try:
        datos = json.loads((CARPETA / f"{codigo}.json").read_text(encoding="utf-8"))
        return {k: v for k, v in datos.items() if not k.startswith("_") and isinstance(v, str)}
    except (OSError, ValueError):
        return {}


def actual():
    return _actual


def tr(texto, **valores):
    """Texto traducido al idioma actual (y con los valores puestos)."""
    traducido = _traducciones.get(texto, texto) if texto else texto
    if valores:
        try:
            return traducido.format(**valores)
        except (KeyError, IndexError, ValueError):
            return texto.format(**valores)
    return traducido


def trn(singular, plural, n, **valores):
    """Texto en singular o plural según `n`: trn("1 dedo", "{n} dedos", n). El castellano,
    el catalán y el inglés solo distinguen «uno» de «varios» (el 0 va en plural)."""
    return tr(singular if n == 1 else plural, n=n, **valores)


def nombre_accion(accion):
    """Nombre de una acción en el idioma actual."""
    from nucleo import acciones
    nombre = acciones.nombre_accion(accion)
    if nombre in _traducciones or ": " not in nombre:
        return tr(nombre)
    # "Abrir una web: youtube.com" -> se traduce la parte del nombre, no el valor
    principio, valor = nombre.split(": ", 1)
    return f"{tr(principio)}: {valor}"


def nombre_gesto(gesto):
    """Nombre de un gesto: los predefinidos (sin renombrar) se traducen; los tuyos, no."""
    nombre = gesto.get("nombre", "")
    return tr(nombre) if gesto.get("predefinido") else nombre


def nombre_pose(clave):
    """Nombre de una pose del reconocedor ("Thumb_Up" -> "Pulgar arriba" traducido)."""
    from nucleo.config import nombre_gesto as nombre_castellano
    return tr(nombre_castellano(clave))
