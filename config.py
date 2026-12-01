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
}


def nombre_gesto(gesto):
    return NOMBRES_GESTOS.get(gesto, gesto)


# Valores que se rellenan en cada gesto si le faltan
GESTO_POR_DEFECTO = {
    "mano": "cualquiera",   # "cualquiera", "izquierda" o "derecha"
    "activo": False,         # los gestos nuevos vienen desactivados
    "accion": {"tipo": "ninguna"},
}

POR_DEFECTO = {
    "version": 2,
    "atajos": {
        "activar_desactivar": "<ctrl>+<alt>+g",
        "salir": "<ctrl>+<alt>+q",
    },
    "camara": {"indice": 0, "fps": 30},
    "deteccion": {
        "confianza_minima": 0.6,
        "tiempo_estable": 0.1,      # segundos que hay que mantener una pose
        "tiempo_max_cambio": 1.0,   # segundos máximos para pasar de una pose a otra
        "pausa_tras_accion": 1.0,   # segundos sin disparos tras una acción
        "tiempo_sin_mano": 0.3,     # si la mano desaparece más que esto, se reinicia
    },
    "interfaz": {
        "tema": "oscuro",
        "color": "#3ddc84",
        "mostrar_camara": True,
        "esqueleto": True,
        "iniciar_minimizado": False,
    },
    "gestos": [
        {
            "id": "palma_puno",
            "nombre": "Palma → Puño",
            "tipo": "secuencia",
            "desde": "Open_Palm",
            "hasta": "Closed_Fist",
            "activo": True,
            "accion": {"tipo": "minimizar_ventanas"},
        },
        {
            "id": "puno_palma",
            "nombre": "Puño → Palma",
            "tipo": "secuencia",
            "desde": "Closed_Fist",
            "hasta": "Open_Palm",
            "activo": True,
            "accion": {"tipo": "restaurar_ventanas"},
        },
    ],
}


def _completar(datos, defecto):
    """Añade a `datos` las claves de `defecto` que le falten (también en sub-diccionarios)."""
    for clave, valor in defecto.items():
        if clave not in datos:
            datos[clave] = copy.deepcopy(valor)
        elif isinstance(valor, dict) and isinstance(datos[clave], dict):
            _completar(datos[clave], valor)
    return datos


def completar(config):
    _completar(config, POR_DEFECTO)
    for gesto in config["gestos"]:
        _completar(gesto, GESTO_POR_DEFECTO)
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
        })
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
        config = copy.deepcopy(POR_DEFECTO)
        guardar(config)
        return config

    with open(RUTA_CONFIG, encoding="utf-8") as f:
        return completar(json.load(f))


def buscar_gesto(config, gesto_id):
    for gesto in config["gestos"]:
        if gesto["id"] == gesto_id:
            return gesto
    return None
