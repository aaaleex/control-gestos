"""Exportar e importar gestos a un archivo .json (para compartirlos o pasarlos a otro PC).

Al importar, el archivo puede venir de cualquier sitio, así que se revisa todo:
- Solo se aceptan tipos de gesto, manos y acciones conocidos; lo demás se descarta.
- Las muestras tienen que ser listas de números con la forma correcta.
- Los gestos importados llegan DESACTIVADOS, y los que abren programas, carpetas o
  webs (o pulsan atajos de teclado) llegan además marcados como "revisar".
"""
import copy
import math

import acciones
from config import POSES, completar_gesto, nuevo_id

FORMATO = "control-gestos"
VERSION = 1
MAX_GESTOS = 200
MAX_MUESTRAS = 30
MAX_PUNTOS_TRAYECTORIA = 200
MAX_TEXTO = 500

TIPOS = ("pose", "secuencia", "movimiento")
MANOS = ("cualquiera", "izquierda", "derecha")
DIRECCIONES = ("izquierda", "derecha", "arriba", "abajo")
CAMPOS_NUMERICOS = {  # campo: (mínimo, máximo)
    "sensibilidad": (0.05, 0.95),
    "tiempo_mantenido": (0.0, 10.0),
    "pausa": (0.0, 30.0),
    "duracion": (0.1, 10.0),
}


class ErrorImportar(Exception):
    pass


def exportar(gestos):
    """Datos para guardar en un .json con los gestos indicados (con sus muestras)."""
    campos = ("id", "nombre", "tipo", "pose", "desde", "hasta", "movimiento", "mano", "accion",
              "sensibilidad", "tiempo_mantenido", "pausa", "repetir", "personalizado",
              "muestras", "duracion")
    return {"formato": FORMATO, "version": VERSION,
            "gestos": [{c: copy.deepcopy(g[c]) for c in campos if c in g} for g in gestos]}


# ---------- Validación ----------

def _numero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def _muestras_validas(tipo, muestras):
    if not isinstance(muestras, list) or not 1 <= len(muestras) <= MAX_MUESTRAS:
        return False
    for m in muestras:
        if tipo == "pose":
            if not (isinstance(m, list) and len(m) == 21
                    and all(isinstance(p, list) and len(p) == 3 and all(map(_numero, p)) for p in m)):
                return False
        else:
            if not (isinstance(m, list) and 2 <= len(m) <= MAX_PUNTOS_TRAYECTORIA
                    and all(isinstance(p, list) and len(p) == 2 and all(map(_numero, p)) for p in m)):
                return False
    return True


def _texto(valor, por_defecto=""):
    return valor[:MAX_TEXTO].strip() if isinstance(valor, str) else por_defecto


def _limpiar(g):
    """Gesto del archivo -> gesto seguro (o None si no se puede usar)."""
    if not isinstance(g, dict) or g.get("tipo") not in TIPOS:
        return None
    nombre = _texto(g.get("nombre"))[:40]
    if not nombre:
        return None
    limpio = {"id_original": _texto(g.get("id")), "nombre": nombre, "tipo": g["tipo"],
              "mano": g.get("mano") if g.get("mano") in MANOS else "cualquiera",
              "repetir": g.get("repetir") is True}
    for campo, (minimo, maximo) in CAMPOS_NUMERICOS.items():
        if _numero(g.get(campo)):
            limpio[campo] = min(maximo, max(minimo, float(g[campo])))

    # Acción: solo las del catálogo; el valor se guarda como texto
    accion = g.get("accion") if isinstance(g.get("accion"), dict) else {}
    tipo_accion = accion.get("tipo") if accion.get("tipo") in acciones.ACCIONES else "ninguna"
    limpio["accion"] = {"tipo": tipo_accion}
    if acciones.ACCIONES[tipo_accion]["parametro"] and _texto(accion.get("valor")):
        limpio["accion"]["valor"] = _texto(accion.get("valor"))
        if _texto(accion.get("nombre")):
            limpio["accion"]["nombre"] = _texto(accion.get("nombre"))[:80]
    if g["tipo"] == "movimiento" and tipo_accion in acciones.DELICADAS:
        limpio["accion"] = {"tipo": "ninguna"}  # un movimiento no admite acciones delicadas

    if g.get("personalizado") is True and g["tipo"] in ("pose", "movimiento"):
        if not _muestras_validas(g["tipo"], g.get("muestras")):
            return None
        limpio["personalizado"] = True
        limpio["muestras"] = [[[float(x) for x in p] for p in m] for m in g["muestras"]]
    elif g["tipo"] == "pose":
        if g.get("pose") not in POSES:
            return None
        limpio["pose"] = g["pose"]
    elif g["tipo"] == "movimiento":
        if g.get("movimiento") not in DIRECCIONES:
            return None
        limpio["movimiento"] = g["movimiento"]
    else:  # secuencia: las poses se comprueban después (pueden ser personalizadas del archivo)
        if not isinstance(g.get("desde"), str) or not isinstance(g.get("hasta"), str):
            return None
        limpio["desde"], limpio["hasta"] = g["desde"], g["hasta"]
    return limpio


def importar(datos, config):
    """Añade a config los gestos del archivo. Devuelve (importados, descartados)."""
    if not isinstance(datos, dict) or datos.get("formato") != FORMATO:
        raise ErrorImportar("El archivo no es una exportación de control-gestos.")
    lista = datos.get("gestos")
    if not isinstance(lista, list):
        raise ErrorImportar("El archivo no contiene gestos.")
    if len(lista) > MAX_GESTOS:
        raise ErrorImportar(f"El archivo tiene demasiados gestos (máximo {MAX_GESTOS}).")

    limpios = [_limpiar(g) for g in lista]
    validos = [g for g in limpios if g is not None]
    descartados = len(lista) - len(validos)

    # Ids nuevos (para no pisar los existentes) y traducción de las poses personalizadas
    traduccion = {}
    for g in validos:
        g["id"] = nuevo_id(config, g["nombre"])
        config["gestos"].append({"id": g["id"], "tipo": "pose"})  # reserva el id
        if g.get("personalizado") and g["tipo"] == "pose":
            traduccion[f"custom:{g['id_original']}"] = f"custom:{g['id']}"
    config["gestos"][:] = [x for x in config["gestos"] if "nombre" in x]  # quita las reservas

    existentes = set(POSES) | {f"custom:{x['id']}" for x in config["gestos"] if x.get("personalizado")}
    importados = []
    for g in validos:
        g.pop("id_original")
        if g.get("personalizado") and g["tipo"] == "pose":
            g["pose"] = f"custom:{g['id']}"
        if g["tipo"] == "secuencia":
            g["desde"] = traduccion.get(g["desde"], g["desde"])
            g["hasta"] = traduccion.get(g["hasta"], g["hasta"])
            disponibles = existentes | set(traduccion.values())
            if g["desde"] not in disponibles or g["hasta"] not in disponibles or g["desde"] == g["hasta"]:
                descartados += 1
                continue
        g["activo"] = False  # todo lo importado llega desactivado
        g["predefinido"] = False
        g["revisar"] = acciones.ACCIONES[g["accion"]["tipo"]]["revisar_al_importar"]
        completar_gesto(g)
        config["gestos"].append(g)
        importados.append(g)
    return importados, descartados
