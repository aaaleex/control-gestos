"""Lista de gestos de la pantalla Gestos: textos, búsqueda, categorías y reordenar.

El orden de config["gestos"] es el que ves en la pantalla. Además, dentro de un mismo tipo
(poses, secuencias, movimientos), el detector prueba los gestos en ese orden, así que si
dos pudieran dispararse a la vez gana el que está antes.
"""
from nucleo import acciones
from nucleo.config import nombre_gesto
from motor.movimiento import DIRECCIONES

TIPOS = {"pose": "Pose mantenida", "secuencia": "Secuencia", "movimiento": "Movimiento"}
# (clave, texto) de los filtros, en el orden en que se muestran
CATEGORIAS = [("todos", "Todos"), ("activos", "Activos"), ("pose", "Poses"), ("movimiento", "Movimientos"),
              ("secuencia", "Secuencias"), ("mios", "Míos"), ("revisar", "Por revisar")]


def subtitulo_chuleta(nombre, gesto, tr=lambda texto, **valores: texto.format(**valores)):
    """«Nombre · qué hay que hacer», sin decir lo mismo dos veces: si lo que hay que hacer se
    llama igual que el gesto («Pulgar arriba · Pulgar arriba»), se dice el tipo de gesto."""
    que = descripcion(gesto, tr)
    if que.strip().casefold() == nombre.strip().casefold():
        que = tr(TIPOS[gesto["tipo"]])
    return f"{nombre} · {que}"


def descripcion(gesto, tr=lambda texto, **valores: texto.format(**valores)):
    """Texto corto de qué hay que hacer: "Palma abierta → Puño", "Deslizar →"...
    `tr`: traductor de la interfaz (por defecto, en castellano)."""
    if gesto["tipo"] == "secuencia":
        return f"{tr(nombre_gesto(gesto['desde']))} → {tr(nombre_gesto(gesto['hasta']))}"
    if gesto.get("personalizado"):
        que = "Pose grabada" if gesto["tipo"] == "pose" else "Movimiento grabado"
        if gesto.get("mano") == "ambas":
            que += " con las dos manos"
        return f"{tr(que)} ({tr('{n} muestras', n=len(gesto.get('muestras', [])))})"
    if gesto.get("mano") == "ambas":
        return tr("{pose} con las dos manos", pose=tr(nombre_gesto(gesto["pose"])))
    if gesto["tipo"] == "movimiento":
        return tr(DIRECCIONES[gesto["movimiento"]])
    return tr(nombre_gesto(gesto["pose"]))


def mano_no_permitida(gesto, mano):
    """Por qué un gesto no puede usar esa mano (texto), o None si puede.

    "Las dos a la vez" vale para las poses (predefinidas: la pose en las dos manos) y para
    los gestos grabados con las dos manos. Los grabados con una mano no pueden pasar a dos
    (ni al revés): habría que regrabarlos. Las secuencias y los deslizamientos son de una mano.
    """
    from motor.dos_manos import es_doble
    doble = bool(gesto.get("personalizado") and gesto.get("muestras") and es_doble(gesto["muestras"][0]))
    if doble:
        return None if mano == "ambas" else "Está grabado con las dos manos: para usarlo con una, crea otro gesto."
    if mano != "ambas":
        return None
    if gesto.get("personalizado") and not doble:
        return "Está grabado con una mano: para las dos a la vez, crea otro gesto grabándolo con las dos."
    if gesto["tipo"] != "pose":
        return "Las secuencias y los deslizamientos son de una mano."
    return None


def en_categoria(gesto, categoria):
    return {
        "activos": gesto["activo"],
        "pose": gesto["tipo"] == "pose",
        "movimiento": gesto["tipo"] == "movimiento",
        "secuencia": gesto["tipo"] == "secuencia",
        "mios": not gesto.get("predefinido", False),
        "revisar": gesto.get("revisar", False),
    }.get(categoria, True)


def coincide(gesto, texto):
    """¿Aparece el texto buscado en el nombre, en lo que hay que hacer o en la acción?"""
    if not texto:
        return True
    donde = f"{gesto['nombre']} {descripcion(gesto)} {acciones.nombre_accion(gesto['accion'])}"
    return texto.strip().lower() in donde.lower()


def filtrar(gestos, texto="", categoria="todos"):
    return [g for g in gestos if en_categoria(g, categoria) and coincide(g, texto)]


def categorias_visibles(gestos):
    """"Por revisar" solo aparece si hay algún gesto por revisar."""
    hay_revisar = any(g.get("revisar") for g in gestos)
    return [(c, t) for c, t in CATEGORIAS if c != "revisar" or hay_revisar]


def mover(gestos, gesto_id, antes_de_id=None):
    """Mueve un gesto delante de otro (o al final si antes_de_id es None).

    Cambia la lista en su sitio: el detector guarda una referencia a ella."""
    origen = next((g for g in gestos if g["id"] == gesto_id), None)
    if origen is None or gesto_id == antes_de_id:
        return False
    gestos.remove(origen)
    destino = next((i for i, g in enumerate(gestos) if g["id"] == antes_de_id), len(gestos))
    gestos.insert(destino, origen)
    return True
