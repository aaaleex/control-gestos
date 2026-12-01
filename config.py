"""Configuración: valores por defecto, carga, guardado y migración desde la versión 1.

La configuración del usuario vive en datos/config.json (no se sube a git).
Si falta alguna clave (por ejemplo, tras actualizar el programa), se rellena
con los valores por defecto, así nunca se pierde lo que ya estaba guardado.
"""
import copy
import json
import shutil
from pathlib import Path

CARPETA = Path(__file__).parent
CARPETA_DATOS = CARPETA / "datos"
RUTA_CONFIG = CARPETA_DATOS / "config.json"
RUTA_CONFIG_V1 = CARPETA / "config.json"  # donde estaba en la versión 1
RUTA_COPIA_V1 = CARPETA_DATOS / "config_v1_copia_seguridad.json"

# Nombres en castellano de los gestos del modelo de MediaPipe
NOMBRES_GESTOS = {
    "None": "Sin gesto claro",
    "Open_Palm": "Palma abierta",
    "Closed_Fist": "Puño",
    "Pointing_Up": "Índice arriba",
    "Thumb_Up": "Pulgar arriba",
    "Thumb_Down": "Pulgar abajo",
    "Victory": "Victoria",
    "ILoveYou": "I love you",
    # Calculados con los puntos de la mano (motor/caracteristicas.py)
    "Pellizco": "Pellizco",
    "OK": "OK",
    **{f"Dedos_{n}": f"{n} dedo{'s' if n != 1 else ''}" for n in range(6)},
}
# Poses que se pueden elegir en una secuencia o una pose mantenida
POSES = [p for p in NOMBRES_GESTOS if p != "None" and p != "Dedos_0"]


def nombre_gesto(gesto):
    return NOMBRES_GESTOS.get(gesto, gesto)


# Valores que se rellenan en cada gesto si le faltan
GESTO_POR_DEFECTO = {
    "mano": "cualquiera",   # "cualquiera", "izquierda" o "derecha"
    "activo": False,         # los gestos nuevos vienen desactivados
    "accion": {"tipo": "ninguna"},
    "sensibilidad": 0.5,     # 0-1: más alto = acepta gestos menos claros
    "pausa": 1.0,            # segundos sin disparos después de este gesto
    "repetir": False,        # (pose) repetir la acción mientras se mantiene
    "predefinido": False,    # los predefinidos no se pueden borrar
    "revisar": False,        # acción importada pendiente de revisar
}
# Tiempo mantenido por defecto según el tipo de gesto
TIEMPO_POR_TIPO = {"pose": 0.5, "secuencia": 0.1, "movimiento": 0.0}


def _pose(id, nombre, pose, accion, **extra):
    return {"id": id, "nombre": nombre, "tipo": "pose", "pose": pose,
            "accion": {"tipo": accion}, "predefinido": True, **extra}


def _deslizar(direccion, nombre, accion):
    return {"id": f"deslizar_{direccion}", "nombre": nombre, "tipo": "movimiento",
            "movimiento": direccion, "accion": {"tipo": accion}, "predefinido": True}


# Gestos que vienen con el programa (todos desactivados salvo palma <-> puño)
GESTOS_PREDEFINIDOS = [
    {"id": "open_palm__closed_fist", "nombre": "Palma abierta → Puño", "tipo": "secuencia",
     "desde": "Open_Palm", "hasta": "Closed_Fist", "activo": True,
     "accion": {"tipo": "minimizar_ventanas"}, "predefinido": True},
    {"id": "closed_fist__open_palm", "nombre": "Puño → Palma abierta", "tipo": "secuencia",
     "desde": "Closed_Fist", "hasta": "Open_Palm", "activo": True,
     "accion": {"tipo": "restaurar_ventanas"}, "predefinido": True},
    _pose("pulgar_arriba", "Pulgar arriba", "Thumb_Up", "subir_volumen", repetir=True, pausa=0.4),
    _pose("pulgar_abajo", "Pulgar abajo", "Thumb_Down", "bajar_volumen", repetir=True, pausa=0.4),
    _pose("victoria", "Victoria", "Victory", "reproducir_pausar"),
    _pose("indice_arriba", "Índice arriba", "Pointing_Up", "captura_pantalla"),
    _pose("i_love_you", "I love you", "ILoveYou", "bloquear_equipo"),
    _pose("pellizco", "Pellizco", "Pellizco", "silenciar"),
    _pose("ok", "OK", "OK", "cambiar_ventana"),
    *[_pose(f"dedos_{n}", f"{n} dedo{'s' if n > 1 else ''} levantado{'s' if n > 1 else ''}",
            f"Dedos_{n}", "ninguna") for n in range(1, 6)],
    _deslizar("derecha", "Deslizar a la derecha", "siguiente_cancion"),
    _deslizar("izquierda", "Deslizar a la izquierda", "cancion_anterior"),
    _deslizar("arriba", "Deslizar hacia arriba", "scroll_arriba"),
    _deslizar("abajo", "Deslizar hacia abajo", "scroll_abajo"),
]

POR_DEFECTO = {
    "version": 2,
    "atajos": {
        "activar_desactivar": "<ctrl>+<alt>+g",
        "salir": "<ctrl>+<alt>+q",
    },
    "camara": {"indice": 0, "fps": 30},
    "deteccion": {
        "confianza_minima": 0.6,    # para detectar la mano
        "tiempo_estable": 0.1,      # una pose "cuenta" (p. ej. para romper una secuencia) tras esto
        "tiempo_max_cambio": 1.0,   # segundos máximos para pasar de una pose a otra
        "tiempo_sin_mano": 0.3,     # si la mano desaparece más que esto, se reinicia
        "extra_delicadas": 1.0,     # segundos más que hay que mantener las acciones delicadas
    },
    "interfaz": {
        "tema": "oscuro",
        "color": "#3ddc84",
        "mostrar_camara": True,
        "esqueleto": True,
        "iniciar_minimizado": False,
    },
    "gestos": GESTOS_PREDEFINIDOS,
}


def _completar(datos, defecto):
    """Añade a `datos` las claves de `defecto` que le falten (también en sub-diccionarios)."""
    for clave, valor in defecto.items():
        if clave not in datos:
            datos[clave] = copy.deepcopy(valor)
        elif isinstance(valor, dict) and isinstance(datos[clave], dict):
            _completar(datos[clave], valor)
    return datos


def completar_gesto(gesto):
    _completar(gesto, GESTO_POR_DEFECTO)
    gesto.setdefault("tiempo_mantenido", TIEMPO_POR_TIPO[gesto["tipo"]])
    return gesto


def completar(config):
    _completar(config, POR_DEFECTO)
    # Añadir los gestos predefinidos que falten (p. ej. tras actualizar el programa)
    ids = {g["id"] for g in config["gestos"]}
    for predefinido in GESTOS_PREDEFINIDOS:
        if predefinido["id"] not in ids:
            config["gestos"].append(copy.deepcopy(predefinido))
        else:
            buscar_gesto(config, predefinido["id"])["predefinido"] = True
    for gesto in config["gestos"]:
        completar_gesto(gesto)
    return config


def migrar_v1(v1):
    """Convierte el config.json de la versión 1 al formato nuevo."""
    tiempos = v1.get("tiempos", {})
    config = {
        "version": 2,
        "atajos": dict(v1.get("atajos", {})),
        "camara": {"indice": v1.get("camara", 0)},
        "deteccion": {"confianza_minima": v1.get("confianza_minima", 0.6), **tiempos},
        "interfaz": {"mostrar_camara": v1.get("vista_previa", True)},
        "gestos": [],
    }
    for s in v1.get("secuencias", []):
        config["gestos"].append({
            "id": f"{s['desde']}__{s['hasta']}".lower(),
            "nombre": f"{nombre_gesto(s['desde'])} → {nombre_gesto(s['hasta'])}",
            "tipo": "secuencia",
            "desde": s["desde"],
            "hasta": s["hasta"],
            "activo": True,  # en la v1 todas las secuencias estaban en uso
            "accion": {"tipo": s["accion"]},
            "tiempo_mantenido": tiempos.get("tiempo_estable", 0.1),
            "pausa": tiempos.get("pausa_tras_accion", 1.0),
        })
    # Los tiempos de la v1 que ahora son de cada gesto ya no van en "deteccion"
    config["deteccion"].pop("pausa_tras_accion", None)
    return completar(config)


def guardar(config):
    CARPETA_DATOS.mkdir(exist_ok=True)
    # Se escribe en un archivo temporal y luego se sustituye, para no dejar
    # nunca un config.json a medias si algo falla
    temporal = RUTA_CONFIG.with_suffix(".tmp")
    with open(temporal, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    temporal.replace(RUTA_CONFIG)


def cargar():
    """Carga la configuración; migra la de la v1 si es lo que hay."""
    CARPETA_DATOS.mkdir(exist_ok=True)

    if not RUTA_CONFIG.exists() and RUTA_CONFIG_V1.exists():
        shutil.copy2(RUTA_CONFIG_V1, RUTA_COPIA_V1)  # copia de seguridad intacta
        with open(RUTA_CONFIG_V1, encoding="utf-8") as f:
            config = migrar_v1(json.load(f))
        guardar(config)
        RUTA_CONFIG_V1.unlink()  # ya está migrado (y hay copia en datos/)
        return config

    if not RUTA_CONFIG.exists():
        config = completar(copy.deepcopy(POR_DEFECTO))
        guardar(config)
        return config

    with open(RUTA_CONFIG, encoding="utf-8") as f:
        return completar(json.load(f))


def buscar_gesto(config, gesto_id):
    for gesto in config["gestos"]:
        if gesto["id"] == gesto_id:
            return gesto
    return None
