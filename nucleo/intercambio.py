"""Exportar e importar gestos a un archivo .json (para compartirlos o pasarlos a otro PC).

Al importar, el archivo puede venir de cualquier sitio, así que se revisa todo:
- Solo se aceptan tipos de gesto, manos y acciones conocidos; lo demás se descarta.
- Las muestras tienen que ser listas de números con la forma correcta. Los movimientos
  grabados con el método antiguo (solo trayectoria) se aceptan, pero llegan marcados para
  regrabarlos.
- Los gestos importados llegan DESACTIVADOS, y los que abren programas, carpetas o
  webs (o pulsan atajos de teclado) llegan además marcados como "revisar".
"""
import copy
import math

from nucleo import acciones
from nucleo.config import POSES, completar_gesto, nuevo_id, nuevo_id_accion
from motor.personalizados import marcar_antiguos

FORMATO = "control-gestos"
VERSION = 1
MAX_GESTOS = 200
MAX_MUESTRAS = 30
MAX_PUNTOS_TRAYECTORIA = 200
MAX_TEXTO = 500
MAX_PASOS = 50

TIPOS = ("pose", "secuencia", "movimiento")
MANOS = ("cualquiera", "izquierda", "derecha", "ambas")
DIRECCIONES = ("izquierda", "derecha", "arriba", "abajo")
CAMPOS_NUMERICOS = {  # campo: (mínimo, máximo)
    "sensibilidad": (0.05, 0.95),
    "tiempo_mantenido": (0.0, 10.0),
    "pausa": (0.0, 30.0),
    "duracion": (0.1, 10.0),
    "umbral_forma": (0.05, 0.95),
    "umbral_recorrido": (0.05, 0.95),
}


class ErrorImportar(Exception):
    pass


def exportar(gestos, acciones_propias=()):
    """Datos para guardar en un .json con los gestos indicados (con sus muestras) y las
    acciones propias que usan."""
    campos = ("id", "nombre", "tipo", "pose", "desde", "hasta", "movimiento", "mano", "accion",
              "sensibilidad", "tiempo_mantenido", "pausa", "repetir", "personalizado",
              "muestras", "duracion", "umbral_forma", "umbral_recorrido")
    usadas = {g["accion"].get("valor") for g in gestos if g["accion"]["tipo"] == "mi_accion"}
    return {"formato": FORMATO, "version": VERSION,
            "gestos": [{c: copy.deepcopy(g[c]) for c in campos if c in g} for g in gestos],
            "acciones_propias": [copy.deepcopy(a) for a in acciones_propias if a["id"] in usadas]}


# ---------- Validación ----------

def _numero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def _lista_de_puntos(valor, dimension, minimo, maximo):
    """¿Es una lista de entre `minimo` y `maximo` puntos de `dimension` números?"""
    return (isinstance(valor, list) and minimo <= len(valor) <= maximo
            and all(isinstance(p, list) and len(p) == dimension and all(map(_numero, p)) for p in valor))


def _muestra_valida(tipo, m):
    if tipo == "pose" and isinstance(m, dict):   # pose de dos manos
        return set(m) == {"izquierda", "derecha"} and all(_lista_de_puntos(m[k], 3, 21, 21) for k in m)
    if tipo == "pose":
        return _lista_de_puntos(m, 3, 21, 21)
    if isinstance(m, dict) and "relacion" in m:   # movimiento de dos manos
        formas = m.get("formas")
        return (set(m) == {"recorrido", "formas", "relacion"}
                and _lista_de_puntos(m["recorrido"], 4, 2, MAX_PUNTOS_TRAYECTORIA)
                and _lista_de_puntos(m["relacion"], 3, 1, MAX_PUNTOS_TRAYECTORIA)
                and isinstance(formas, list) and len(formas) == len(m["relacion"])
                and all(isinstance(par, list) and len(par) == 2 and all(_lista_de_puntos(f, 3, 21, 21) for f in par)
                        for par in formas))
    if isinstance(m, dict):  # movimiento con forma de la mano: recorrido + formas
        formas = m.get("formas")
        return (set(m) == {"recorrido", "formas"}
                and _lista_de_puntos(m["recorrido"], 2, 2, MAX_PUNTOS_TRAYECTORIA)
                and isinstance(formas, list) and 1 <= len(formas) <= MAX_PUNTOS_TRAYECTORIA
                and all(_lista_de_puntos(f, 3, 21, 21) for f in formas))
    return _lista_de_puntos(m, 2, 2, MAX_PUNTOS_TRAYECTORIA)  # movimiento del método antiguo


def _muestras_validas(tipo, muestras):
    if not isinstance(muestras, list) or not 1 <= len(muestras) <= MAX_MUESTRAS:
        return False
    if not all(_muestra_valida(tipo, m) for m in muestras):
        return False
    return len({isinstance(m, dict) and ("izquierda" in m or "relacion" in m) for m in muestras}) == 1  # no mezcladas


def _copiar_muestra(m):
    """Copia con números de verdad (float), sin nada más que lo esperado."""
    def numeros(valor):
        return [numeros(v) for v in valor] if isinstance(valor, list) else float(valor)
    if isinstance(m, dict) and ("izquierda" in m or "relacion" in m):
        return {k: numeros(v) for k, v in m.items()}
    if isinstance(m, dict):
        return {"recorrido": [[float(x) for x in p] for p in m["recorrido"]],
                "formas": [[[float(x) for x in p] for p in f] for f in m["formas"]]}
    return [[float(x) for x in p] for p in m]


def _texto(valor, por_defecto=""):
    return valor[:MAX_TEXTO].strip() if isinstance(valor, str) else por_defecto


def _limpiar_accion(accion, permitidas_especiales=()):
    """Acción del archivo -> acción segura: solo tipos del catálogo, el valor como texto."""
    accion = accion if isinstance(accion, dict) else {}
    tipo = accion.get("tipo")
    valido = tipo in acciones.ACCIONES and (tipo not in acciones.ESPECIALES or tipo in permitidas_especiales)
    tipo = tipo if valido else "ninguna"
    limpia = {"tipo": tipo}
    if acciones.ACCIONES[tipo]["parametro"] and _texto(str(accion.get("valor", ""))):
        limpia["valor"] = _texto(str(accion.get("valor")))
        if _texto(accion.get("nombre")):
            limpia["nombre"] = _texto(accion.get("nombre"))[:80]
    return limpia


def _limpiar_propia(propia):
    """Acción propia del archivo -> segura (o None). Sus pasos no pueden ser otras acciones propias."""
    if not isinstance(propia, dict) or not isinstance(propia.get("pasos"), list):
        return None
    nombre = _texto(propia.get("nombre"))[:40]
    if not nombre or len(propia["pasos"]) > MAX_PASOS:
        return None
    pasos = [_limpiar_accion(p, permitidas_especiales={"esperar"}) for p in propia["pasos"]]
    return {"id_original": _texto(propia.get("id")), "nombre": nombre, "pasos": pasos}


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

    limpio["accion"] = _limpiar_accion(g.get("accion"), permitidas_especiales={"mi_accion"})
    if g["tipo"] == "movimiento" and limpio["accion"]["tipo"] in acciones.DELICADAS:
        limpio["accion"] = {"tipo": "ninguna"}  # un movimiento no admite acciones delicadas

    if g.get("personalizado") is True and g["tipo"] in ("pose", "movimiento"):
        if not _muestras_validas(g["tipo"], g.get("muestras")):
            return None
        limpio["personalizado"] = True
        limpio["muestras"] = [_copiar_muestra(m) for m in g["muestras"]]
        if isinstance(limpio["muestras"][0], dict) and ("izquierda" in limpio["muestras"][0]
                                                         or "relacion" in limpio["muestras"][0]):
            limpio["mano"] = "ambas"   # grabado con las dos manos: no puede ser de otra forma
        elif limpio["mano"] == "ambas":
            limpio["mano"] = "cualquiera"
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
    if limpio["mano"] == "ambas" and g["tipo"] != "pose" and not limpio.get("personalizado"):
        limpio["mano"] = "cualquiera"   # las secuencias y los deslizamientos son de una mano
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

    # Primero las acciones propias que usan los gestos (con ids nuevos)
    propias_nuevas = {}  # id del archivo -> acción propia añadida
    propias = datos.get("acciones_propias", [])
    for propia in (_limpiar_propia(p) for p in (propias if isinstance(propias, list) else [])[:MAX_GESTOS]):
        if propia is None:
            continue
        original = propia.pop("id_original")
        propia["id"] = nuevo_id_accion(config, propia["nombre"])
        config.setdefault("acciones_propias", []).append(propia)
        propias_nuevas[original] = propia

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
        if g["accion"]["tipo"] == "mi_accion":
            propia = propias_nuevas.get(g["accion"].get("valor"))
            if propia is None:
                g["accion"] = {"tipo": "ninguna"}  # usa una acción propia que no venía en el archivo
                g["revisar"] = False
            else:
                g["accion"] = {"tipo": "mi_accion", "valor": propia["id"]}
                g["revisar"] = any(acciones.ACCIONES[p["tipo"]]["revisar_al_importar"] for p in propia["pasos"])
        else:
            g["revisar"] = acciones.ACCIONES[g["accion"]["tipo"]]["revisar_al_importar"]
        completar_gesto(g)
        config["gestos"].append(g)
        importados.append(g)
    marcar_antiguos(importados)  # movimientos sin la forma de la mano: hay que regrabarlos
    return importados, descartados
