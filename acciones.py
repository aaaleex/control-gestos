"""Acciones que se pueden ejecutar en el PC.

Para añadir una acción nueva:
  1. Escribe una función sin argumentos que devuelva un texto corto de lo que hizo
     (o None si no hizo nada).
  2. Añádela al diccionario ACCIONES con el nombre que usarás en config.json.
"""
import win32com.client

# Recordamos si fuimos nosotros quienes minimizamos, para que restaurar
# solo actúe en ese caso
_ventanas_minimizadas = False


def _shell():
    return win32com.client.Dispatch("Shell.Application")


def minimizar_ventanas():
    global _ventanas_minimizadas
    _shell().MinimizeAll()
    _ventanas_minimizadas = True
    return "Ventanas minimizadas"


def restaurar_ventanas():
    global _ventanas_minimizadas
    if not _ventanas_minimizadas:
        return None  # no habíamos minimizado nada: no tocamos las ventanas
    _shell().UndoMinimizeALL()
    _ventanas_minimizadas = False
    return "Ventanas restauradas"


ACCIONES = {
    "minimizar_ventanas": minimizar_ventanas,
    "restaurar_ventanas": restaurar_ventanas,
}


def ejecutar(nombre):
    """Ejecuta la acción por su nombre. Devuelve el texto de resultado o None."""
    funcion = ACCIONES.get(nombre)
    if funcion is None:
        print(f"Acción desconocida en config.json: {nombre}")
        return None
    return funcion()
