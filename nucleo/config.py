"""Configuración: valores por defecto, carga, guardado y migración desde la versión 1.

La configuración del usuario vive en datos/config.json (no se sube a git) o, con el programa
instalado, en %APPDATA%/control-gestos/config.json (ver nucleo/rutas.py).
Si falta alguna clave (por ejemplo, tras actualizar el programa), se rellena
con los valores por defecto, así nunca se pierde lo que ya estaba guardado.
"""
import copy
import json
import shutil
from pathlib import Path

from nucleo import rutas, tema_cristal

CARPETA = rutas.RECURSOS   # carpeta del proyecto (o los recursos del programa instalado)
RUTA_MODELO = CARPETA / "models" / "gesture_recognizer.task"
CARPETA_DATOS = rutas.DATOS   # datos/ desde el código; %APPDATA%\control-gestos instalado
RUTA_CONFIG = CARPETA_DATOS / "config.json"
RUTA_CONFIG_V1 = CARPETA / "config.json"  # donde estaba en la versión 1
RUTA_COPIA_V1 = CARPETA_DATOS / "config_v1_copia_seguridad.json"
RUTA_COPIA_V4 = CARPETA_DATOS / "config_v4_copia_seguridad.json"  # antes del rediseño (v5)
RUTA_ESTADISTICAS = CARPETA_DATOS / "estadisticas.json"   # solo en local
VERSION = 10
# Muestras de los gestos personalizados (solo coordenadas de la mano, nunca imágenes)
RUTA_PERSONALIZADOS = CARPETA_DATOS / "gestos_personalizados.json"
CAMPOS_MUESTRAS = ("muestras", "duracion")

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


# Nombres de las poses personalizadas ("custom:<id>" -> nombre), se rellenan al cargar
_NOMBRES_PERSONALIZADOS = {}


def nombre_gesto(gesto):
    return NOMBRES_GESTOS.get(gesto) or _NOMBRES_PERSONALIZADOS.get(gesto, gesto)


def registrar_nombres(config):
    """Apunta los nombres de las poses personalizadas (llamar tras crear o renombrar una)."""
    _NOMBRES_PERSONALIZADOS.clear()
    for g in config["gestos"]:
        if g.get("personalizado") and g["tipo"] == "pose":
            _NOMBRES_PERSONALIZADOS[f"custom:{g['id']}"] = g["nombre"]


def poses_disponibles(config):
    """Poses que se pueden usar en una secuencia: las predefinidas y las personalizadas."""
    registrar_nombres(config)
    # (las poses grabadas con las dos manos no: las secuencias son de una mano)
    de_dos = {f"custom:{g['id']}" for g in config["gestos"] if g.get("mano") == "ambas"}
    return POSES + [p for p in _NOMBRES_PERSONALIZADOS if p not in de_dos]


# Valores que se rellenan en cada gesto si le faltan
GESTO_POR_DEFECTO = {
    "mano": "cualquiera",   # "cualquiera", "izquierda" o "derecha"
    "activo": False,         # los gestos nuevos vienen desactivados
    "accion": {"tipo": "ninguna"},
    "sensibilidad": 0.5,     # 0-1: más alto = acepta gestos menos claros
    "pausa": 1.0,            # segundos sin disparos después de este gesto
    "repetir": False,        # (pose) repetir la acción mientras se mantiene
    "predefinido": False,    # los predefinidos no se pueden borrar
    "personalizado": False,  # creado con el asistente (tiene muestras grabadas)
    "revisar": False,        # acción importada pendiente de revisar
    "metodo_antiguo": False,  # movimiento grabado antes de reconocer la forma de la mano: regrabar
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
    "version": VERSION,
    "atajos": {
        "activar_desactivar": "<ctrl>+<alt>+g",
        "salir": "<ctrl>+<alt>+q",
        "modo_pantalla": "<ctrl>+<alt>+m",   # entrar/salir del modo pantalla (experimental)
        "deshacer": "<ctrl>+<alt>+z",        # deshacer la última acción reversible
        "chuleta": "<ctrl>+<alt>+h",         # ver todos tus gestos activos
        "mostrar_mano": "<ctrl>+<alt>+o",    # mostrar u ocultar la mano proyectada del modo pantalla
        "pantalla_siguiente": "<ctrl>+<alt>+n",   # modo pantalla «seguir»: pasar al siguiente monitor
    },
    # Acciones creadas por el usuario: varios pasos seguidos (página Acciones)
    "acciones_propias": [],
    # Buscar actualizaciones (Ajustes). APAGADO por defecto: sin esto, el programa no se
    # conecta nunca a internet por su cuenta (ver servicios/actualizaciones.py)
    "actualizaciones": {
        "avisar": False,              # comprobar al abrir el programa (como mucho una vez al día)
        "ultima_comprobacion": "",    # fecha (AAAA-MM-DD) de la última comprobación automática
        "avisada": "",                # última versión de la que ya se ha avisado (para no repetir)
    },
    # Modo pantalla (experimental): la mano mueve el ratón y pellizcar hace clic
    "modo_pantalla": {
        "suavizado": 0.5,        # 0 = puntero muy rápido pero tembloroso; 1 = muy suave
        "margen": 0.18,          # parte del borde de la cámara que no se usa (llegar a las esquinas)
        "zona": None,            # zona de la cámara calibrada [x0, y0, x1, y1] (None = según el margen)
        "monitor": "",           # pantalla elegida (modos «una» y «seguir»; "" = la principal)
        # Varios monitores: "escritorio" (todos), "una" (solo `monitor`) o "seguir" (uno cada vez)
        "mapeo": "escritorio",
        "monitores_apagados": [],   # monitores donde no va la mano (casillas del mapa)
        "distribuciones": {},       # ajustes de arriba guardados por distribución de monitores
        # Tamaño de la mano dibujada: fracción del alto del monitor (muñeca a punta del corazón).
        # Fijo: no cambia al acercar o alejar la mano de la cámara (salvo con escalar_distancia)
        "tamano_mano": 0.09,
        "escalar_distancia": False,
        "refraccion": False,     # mano de cristal con refracción del escritorio (GPU; opcional)
        "perfiles_camara": {},   # zona, espejo y pellizco guardados por cámara
        "clic_derecho": True,    # pulgar + corazón = clic derecho
        "scroll": True,          # índice y corazón estirados = scroll
        # La mano proyectada sobre el escritorio (Apariencia → Mano en el modo pantalla)
        "estilo": "cristal",     # "cristal", "real" (recortada), "esqueleto" o "puntero"
        "mano_visible": True,    # se muestra (atajo para mostrarla u ocultarla)
        "opacidad": 0.9,         # de la mano proyectada (0-1)
        "tamano": 1.0,           # escala de la mano
        "tinte": "",             # color ("" = el principal)
        "brillo": 0.6,           # resplandor alrededor de la mano (0-1)
        "estela": True,          # estela de la punta del índice al moverla
        "espejo": True,          # la mano como en un espejo (lo natural)
        # Pellizco pulgar + índice (motor/pellizco.py). Distancia entre las yemas, en "tamaños
        # de mano" (muñeca a base del corazón), con los dedos abiertos y con el pellizco: la
        # fuerza va de 0 a 1 entre las dos. Clic al pasar de "entrar" durante "confirmar"
        # segundos; se suelta por debajo de "salir" (menor: histéresis, no rebota).
        # Modo pantalla → Calibrar el pellizco (se guarda por cámara)
        "pellizco_abierto": 0.95,
        "pellizco_cerrado": 0.18,
        "pellizco_entrar": 0.72,
        "pellizco_salir": 0.45,
        "pellizco_confirmar": 0.05,
        # Puntero entre las puntas del pulgar y el índice (Apariencia → Puntero)
        "puntero": {
            "forma": "anillo",   # "anillo", "punto" o "cruz"
            "tamano": 1.0,
            "color": "",         # "" = el de la mano
            "brillo": 0.6,
            "hilo": True,        # hilo de cristal entre las dos puntas
            "sonido": False,     # un "tic" suave al pellizcar
        },
    },
    # Resolución: 1280x720 (más precisión con la mano lejos) o 640x480 (menos CPU)
    "camara": {"indice": 0, "fps": 30, "ancho": 1280, "alto": 720},
    "deteccion": {
        # Umbrales de MediaPipe (ver motor/reconocedor.py): mano nueva, mano presente, seguirla
        "confianza_deteccion": 0.6,
        "confianza_presencia": 0.5,
        "confianza_seguimiento": 0.5,
        "max_manos": 2,             # manos que se buscan a la vez (1 gasta menos si el PC va justo)
        "tiempo_estable": 0.1,      # una pose "cuenta" (p. ej. para romper una secuencia) tras esto
        "tiempo_max_cambio": 1.0,   # segundos máximos para pasar de una pose a otra
        "tiempo_sin_mano": 0.3,     # si la mano desaparece más que esto, se reinicia
        "extra_delicadas": 1.0,     # segundos más que hay que mantener las acciones delicadas
    },
    # Esqueleto estable (motor/seguimiento.py): suavizado One Euro, retención y saltos imposibles
    "seguimiento": {
        "corte_minimo": 1.0,      # Hz: más bajo = menos temblor con la mano quieta
        "beta": 10.0,             # más alto = menos retraso al moverla deprisa
        "retener": 0.3,           # segundos que se mantiene la mano al perderla (con fundido)
        "rechazar_saltos": True,  # descartar fotogramas con huesos de longitud imposible
    },
    # Tema «Liquid Glass» de la mano de cristal, el puntero y el color de la interfaz
    # (valores en nucleo/tema_cristal.py)
    "cristal": tema_cristal.CONFIG_POR_DEFECTO,
    "interfaz": {
        # Apariencia (versión 5, Liquid Glass). Ver interfaz/tema/estado.py
        "modo": "auto",                 # "auto" (como Windows), "claro" u "oscuro"
        # Aspecto general: "grafito" (sobrio, por defecto), "cristal" (Liquid Glass) o
        # "editorial" (claro y minimalista). Ver interfaz/tema/tokens.py (DIRECCIONES)
        "direccion": "grafito",
        "paleta": "Grafito",            # paletas de interfaz/tema/tokens.py
        "color_propio": "",             # color principal elegido a mano ("" = el de la paleta)
        "transparencia_reducida": False,
        "animaciones": True,
        "fondo_animado": True,
        "efectos_avanzados": False,
        "fondo_sistema": "acrilico",    # "acrilico" o "mica" (Windows 11)
        # Color principal en uso: lo mantiene la interfaz (lo usan el esqueleto y la bandeja)
        "color": "#0a84ff",
        "mostrar_camara": True,         # imagen de la cámara en Inicio
        "esqueleto": True,              # dibujar los puntos y líneas de la mano
        # Cómo se dibuja el esqueleto (nucleo/esqueleto_temas.py): estilo, colores...,
        # el preset elegido y los guardados por ti
        "esqueleto_estilo": {"preset": "Huesos", "opciones": {}, "propios": {}},
        "vista_flotante": False,        # mini vista de la cámara siempre encima
        "tamano_vista": 320,
        "posicion_vista": "abajo_derecha",
        "aviso": True,                  # aviso flotante al ejecutar una acción
        "posicion_aviso": "arriba_derecha",
        "duracion_aviso": 1.5,
        "iniciar_minimizado": False,
        # Al abrir: "maximizada", "completa" (pantalla completa) o "recordar" (tamaño y sitio)
        "inicio_ventana": "maximizada",
        # Sitio de la ventana por distribución de pantallas (firma -> pantalla, geometría...)
        "ventanas": {},
        "al_cerrar": "preguntar",       # la ✕: "preguntar", "bandeja" o "salir"
        "accesos_creados": False,       # accesos directos creados la primera vez
        "tutorial_visto": False,        # el tutorial de primera vez ya se ha visto (o saltado)
        # Por dónde va el tutorial, para seguir donde se dejó (servicios/tutorial.py)
        "tutorial_progreso": {"paso": "", "perfil": "", "aprendidos": []},
        # Lista de «Primeros pasos» de Inicio: aparece tras el tutorial y se va marcando sola
        "primeros_pasos": {"visible": False, "cerrada": False, "hechos": []},
        "idioma": "auto",               # "auto" (el de Windows), "es", "ca" o "en"
        # Estado de la interfaz: el bloque «Ajustes expertos de seguimiento» abierto
        "expertos_abiertos": False,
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
    # Versión 3: Liquid Glass pasa a ser el tema principal (se aplica una vez al actualizar)
    if config["version"] < 3:
        config["interfaz"]["tema"] = "cristal"
        config["version"] = 3
    # Versión 4: Liquid Glass claro, al estilo de iOS; el verde de antes pasa al azul de iOS
    if config["version"] < 4:
        if config["interfaz"]["color"].lower() == "#3ddc84":
            config["interfaz"]["color"] = "#0a84ff"
        config["version"] = 4
    # Versión 5: rediseño Liquid Glass. El "tema" pasa a modo + transparencia, y el color
    # deja de ser obligatorio: o una paleta, o un color propio
    if config["version"] < 5:
        migrar_interfaz_v5(config["interfaz"])
        config["version"] = 5
    # Versión 6: la confianza única se separa en los tres umbrales de MediaPipe. La de
    # detección conserva la que tenías; presencia y seguimiento, los valores recomendados
    if config["version"] < 6:
        antigua = config["deteccion"].pop("confianza_minima", None)
        if antigua is not None:
            config["deteccion"]["confianza_deteccion"] = antigua
        config["version"] = 6
    # Versión 7: el modo pantalla ya no enseña tu imagen, solo la mano. "opacidad" pasa a ser
    # la de la mano (antes, la de toda la imagen: un 28 %) y "esqueleto" pasa a ser un estilo
    if config["version"] < 7:
        modo = config["modo_pantalla"]
        modo["opacidad"] = POR_DEFECTO["modo_pantalla"]["opacidad"]
        modo.pop("esqueleto", None)
        config["version"] = 7
    # Versión 8: la mano del modo pantalla pasa a tener un tamaño fijo y pequeño (el 9 % del
    # alto de la pantalla) en vez de depender de la distancia a la cámara; la zona automática
    # vuelve a calcularse (las calibradas de 2 esquinas siguen valiendo)
    if config["version"] < 8:
        config["modo_pantalla"]["tamano_mano"] = 0.09
        config["version"] = 8
    # Versión 9: el pellizco pasa a medirse entre las yemas, con fuerza continua (los
    # umbrales antiguos, entre las puntas, no valen: se vuelve a los recomendados)
    if config["version"] < 9:
        modo = config["modo_pantalla"]
        for clave in ("pellizco_pulsar", "pellizco_soltar"):
            modo.pop(clave, None)
        for perfil in modo.get("perfiles_camara", {}).values():
            for clave in ("pellizco_pulsar", "pellizco_soltar"):
                perfil.pop(clave, None)
        config["version"] = 9
    # Versión 10: rediseño. El aspecto pasa a «Grafito» (sobrio, sólido, un solo acento);
    # el cristal sigue disponible en Apariencia. Si no habías tocado el color, se pone el
    # de Grafito
    if config["version"] < 10:
        interfaz = config["interfaz"]
        interfaz["direccion"] = "grafito"
        if interfaz.get("paleta", "Océano") == "Océano" and not interfaz.get("color_propio"):
            interfaz["paleta"] = "Grafito"
        config["version"] = 10
    # Añadir los gestos predefinidos que falten (p. ej. tras actualizar el programa)
    ids = {g["id"] for g in config["gestos"]}
    for predefinido in GESTOS_PREDEFINIDOS:
        if predefinido["id"] not in ids:
            config["gestos"].append(copy.deepcopy(predefinido))
        else:
            buscar_gesto(config, predefinido["id"])["predefinido"] = True
    for gesto in config["gestos"]:
        completar_gesto(gesto)
    registrar_nombres(config)
    return config


# Colores principales de las paletas (copia de interfaz/tema/tokens.py, para no importar la
# interfaz desde aquí): un color antiguo igual a uno de estos pasa a ser esa paleta
ACENTOS_PALETAS = {"#0a84ff": "Océano", "#f2542d": "Atardecer", "#248a3d": "Bosque",
                   "#8e5cf7": "Lavanda", "#5e6ad2": "Grafito", "#e8345a": "Coral"}
# Tema antiguo -> (modo, transparencia reducida). "claro"/"oscuro" eran temas sólidos
TEMAS_V4 = {"cristal": ("claro", False), "cristal_oscuro": ("oscuro", False),
            "claro": ("claro", True), "oscuro": ("oscuro", True)}


def migrar_interfaz_v5(interfaz):
    """Convierte la apariencia de la v4 (tema + color) a la v5 sin perder lo elegido."""
    modo, reducida = TEMAS_V4.get(interfaz.pop("tema", "cristal"), ("claro", False))
    interfaz["modo"] = modo
    interfaz["transparencia_reducida"] = reducida
    color = (interfaz.get("color") or "").lower()
    if color in ACENTOS_PALETAS:
        interfaz["paleta"], interfaz["color_propio"] = ACENTOS_PALETAS[color], ""
    elif color:
        interfaz["color_propio"] = color   # un color elegido a mano: se conserva
    return interfaz


def migrar_v1(v1):
    """Convierte el config.json de la versión 1 al formato nuevo."""
    tiempos = v1.get("tiempos", {})
    config = {
        "version": 2,
        "atajos": dict(v1.get("atajos", {})),
        "camara": {"indice": v1.get("camara", 0)},
        "deteccion": {"confianza_deteccion": v1.get("confianza_minima", 0.6), **tiempos},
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


def _escribir_json(ruta, datos, indentar=2):
    # Se escribe en un archivo temporal y luego se sustituye, para no dejar
    # nunca un archivo a medias si algo falla
    temporal = ruta.with_suffix(".tmp")
    with open(temporal, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=indentar)
    temporal.replace(ruta)


def guardar(config):
    """Guarda config.json y, aparte, las muestras de los gestos personalizados."""
    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    limpia = dict(config)
    limpia["gestos"] = [{k: v for k, v in g.items() if k not in CAMPOS_MUESTRAS}
                        for g in config["gestos"]]
    muestras = {g["id"]: {k: g[k] for k in CAMPOS_MUESTRAS if k in g}
                for g in config["gestos"] if g.get("personalizado")}
    _escribir_json(RUTA_CONFIG, limpia)
    _escribir_json(RUTA_PERSONALIZADOS, muestras, indentar=None)


def _cargar_muestras(config):
    if RUTA_PERSONALIZADOS.exists():
        with open(RUTA_PERSONALIZADOS, encoding="utf-8") as f:
            muestras = json.load(f)
        for g in config["gestos"]:
            g.update(muestras.get(g["id"], {}))
    for g in config["gestos"]:
        if g.get("personalizado"):
            g.setdefault("muestras", [])
    # Los movimientos grabados con el método antiguo (solo la trayectoria, sin la forma de la
    # mano) se marcan y se desactivan hasta regrabarlos. Sus muestras NO se borran.
    from motor.personalizados import marcar_antiguos
    marcar_antiguos(config["gestos"])
    registrar_nombres(config)
    return config


def cargar():
    """Carga la configuración; migra la de la v1 si es lo que hay."""
    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)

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
        datos = json.load(f)
    version_anterior = datos.get("version")
    if (version_anterior or 0) < 5 and not RUTA_COPIA_V4.exists():
        shutil.copy2(RUTA_CONFIG, RUTA_COPIA_V4)  # copia intacta antes de migrar al rediseño
    config = _cargar_muestras(completar(datos))
    if version_anterior != config["version"]:
        guardar(config)  # actualizada a la versión nueva: se guarda ya
    return config


def restablecer(config):
    """Vuelve a los valores por defecto conservando los gestos propios (desactivados).

    Se cambia `config` en su sitio (sin crear otro diccionario) porque el detector y el
    hilo de cámara guardan referencias a sus partes.
    """
    defecto = completar(copy.deepcopy(POR_DEFECTO))
    propios = [g for g in config["gestos"] if not g["predefinido"]]
    for g in propios:
        g["activo"] = False
    for clave, valor in defecto.items():
        if clave in ("gestos", "acciones_propias", "version"):
            continue  # tus gestos y tus acciones propias se conservan
        if isinstance(valor, dict) and isinstance(config.get(clave), dict):
            config[clave].clear()
            config[clave].update(valor)
        else:
            config[clave] = valor
    config["gestos"][:] = defecto["gestos"] + propios
    registrar_nombres(config)
    return config


def nuevo_id(config, nombre):
    """Identificador único a partir del nombre: "Mi saludo" -> "mi_saludo" (o "mi_saludo_2")."""
    base = "".join(c if c.isalnum() else "_" for c in nombre.lower()).strip("_") or "gesto"
    ids = {g["id"] for g in config["gestos"]}
    candidato, n = base, 2
    while candidato in ids:
        candidato, n = f"{base}_{n}", n + 1
    return candidato


def nuevo_id_accion(config, nombre):
    """Identificador único para una acción propia."""
    base = "".join(c if c.isalnum() else "_" for c in nombre.lower()).strip("_") or "accion"
    ids = {a["id"] for a in config["acciones_propias"]}
    candidato, n = base, 2
    while candidato in ids:
        candidato, n = f"{base}_{n}", n + 1
    return candidato


def buscar_gesto(config, gesto_id):
    for gesto in config["gestos"]:
        if gesto["id"] == gesto_id:
            return gesto
    return None
