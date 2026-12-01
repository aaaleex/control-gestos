"""Acciones que se pueden ejecutar en el PC.

En la configuración, cada gesto tiene una acción como {"tipo": "minimizar_ventanas"}
(en la fase 2 algunas llevarán parámetros, p. ej. {"tipo": "abrir_web", "url": ...}).

Para añadir una acción nueva:
  1. Escribe una función que reciba el diccionario de la acción y devuelva un
     texto corto de lo que hizo (o None si no hizo nada).
  2. Añádela a ACCIONES con su nombre visible.
"""
import win32com.client

# Recordamos si fuimos nosotros quienes minimizamos, para que restaurar
# solo actúe en ese caso
_ventanas_minimizadas = False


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


def ninguna(accion):
    return None


# nombre interno -> (nombre visible, función)
ACCIONES = {
    "ninguna": ("Ninguna", ninguna),
    "minimizar_ventanas": ("Minimizar ventanas", minimizar_ventanas),
    "restaurar_ventanas": ("Restaurar ventanas", restaurar_ventanas),
}


def nombre_accion(accion):
    return ACCIONES.get(accion["tipo"], (accion["tipo"], None))[0]


def ejecutar(accion):
    """Ejecuta la acción. Devuelve el texto de resultado o None si no hizo nada."""
    entrada = ACCIONES.get(accion["tipo"])
    if entrada is None:
        return f"Acción desconocida: {accion['tipo']}"
    return entrada[1](accion)
