"""Paleta de comandos (Ctrl+K): buscar cualquier pantalla, gesto, ajuste u orden.

Cada comando dice qué hacer con una tupla `destino`:
  ("pantalla", clave)      ir a esa pantalla
  ("gesto", id)            abrir ese gesto en Gestos
  ("orden", nombre)        una orden de la aplicación (activar, chuleta, deshacer...)
La búsqueda no distingue mayúsculas ni tildes y entiende iniciales ("mp" -> Modo pantalla).
"""
import unicodedata
from dataclasses import dataclass, field

from nucleo import acciones
@dataclass
class Comando:
    titulo: str
    destino: tuple
    grupo: str = ""
    subtitulo: str = ""
    icono: str = "chevron-right"
    palabras: list = field(default_factory=list)


PANTALLAS = [
    ("inicio", "Inicio", "house", ["camara", "estado", "historial"]),
    ("gestos", "Gestos", "list", ["lista", "buscar", "ordenar"]),
    ("crear", "Crear gesto", "plus", ["grabar", "nuevo", "asistente", "personalizado"]),
    ("acciones", "Acciones", "zap", ["mis acciones", "pasos", "macro"]),
    ("practica", "Práctica", "target", ["aprender", "entrenar", "puntos", "racha"]),
    ("estadisticas", "Estadísticas", "chart-column", ["uso", "graficos", "horas", "aciertos"]),
    ("pantalla", "Modo pantalla", "maximize-2", ["raton", "puntero", "clic"]),
    ("apariencia", "Apariencia", "palette", ["tema", "color", "oscuro", "claro", "cristal", "transparencia",
                                             "animaciones", "aviso", "vista flotante", "mica", "acrilico"]),
    ("ajustes", "Ajustes", "settings", ["atajos", "camara", "fps", "deteccion", "confianza", "inicio con windows",
                                         "restablecer", "copias de seguridad", "idioma", "bandeja"]),
    ("acerca", "Acerca de", "info", ["version", "licencias", "registro", "errores", "log"]),
]
ORDENES = [
    ("alternar", "Activar o desactivar el reconocimiento", "power", ["encender", "apagar", "camara"]),
    ("modo_pantalla", "Entrar o salir del modo pantalla", "mouse-pointer-2", ["raton"]),
    ("chuleta", "Ver la chuleta de mis gestos", "book-open", ["ayuda", "resumen", "gestos activos"]),
    ("deshacer", "Deshacer la última acción", "undo-2", ["volver", "atras"]),
    ("tutorial", "Ver el tutorial", "circle-help", ["ayuda", "empezar", "primeros pasos"]),
    ("practicar_gestos", "Practicar gestos", "hand", ["aprender", "lecciones", "tutorial", "probar"]),
    ("probar_aviso", "Probar el aviso flotante", "bell", ["notificacion"]),
]


def normalizar(texto):
    sin_tildes = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sin_tildes if not unicodedata.combining(c))


def construir(config, pantallas_visibles=None, tr=lambda texto: texto):
    """Todos los comandos disponibles con la configuración actual. `tr` traduce los títulos
    (se busca en el idioma de la interfaz; las palabras clave en castellano también valen)."""
    comandos = []
    for clave, titulo, icono, palabras in PANTALLAS:
        if pantallas_visibles is None or clave in pantallas_visibles:
            comandos.append(Comando(tr(titulo), ("pantalla", clave), "Pantallas", tr("Ir a la pantalla"), icono,
                                    palabras + [titulo]))
    for clave, titulo, icono, palabras in ORDENES:
        comandos.append(Comando(tr(titulo), ("orden", clave), "Órdenes", "", icono, palabras + [titulo]))
    for g in config["gestos"]:
        accion = tr(acciones.nombre_accion(g["accion"]))
        estado = tr("activo") if g["activo"] else tr("desactivado")
        nombre = tr(g["nombre"]) if g.get("predefinido") else g["nombre"]
        comandos.append(Comando(nombre, ("gesto", g["id"]), "Gestos", f"{accion} · {estado}", "hand",
                                [accion, g["tipo"], g["nombre"]]))
    return comandos


def _iniciales(texto):
    return "".join(p[0] for p in texto.split() if p)


def _empieza_palabra(texto, q):
    return any(palabra.startswith(q) for palabra in texto.split())


def puntuacion(comando, consulta):
    """0 si no coincide; más alto cuanto mejor coincide. Lo que se ve (título y subtítulo)
    cuenta más que las palabras clave ocultas, y el principio de una palabra más que un trozo
    de en medio: «vol» da antes «Subir volumen» que «Deshacer» (clave oculta «volver»)."""
    q = normalizar(consulta).strip()
    if not q:
        return 1
    titulo = normalizar(comando.titulo)
    if titulo.startswith(q):
        return 100
    if _empieza_palabra(titulo, q):
        return 85
    if q in titulo:
        return 70
    if len(q) >= 2 and _iniciales(titulo).startswith(q):
        return 65
    subtitulo = normalizar(comando.subtitulo)
    if _empieza_palabra(subtitulo, q):
        return 55
    claves = " ".join(normalizar(p) for p in comando.palabras)
    if q in subtitulo:
        return 45
    if _empieza_palabra(claves, q):
        return 40
    if q in claves:
        return 30
    # Letras en orden (búsqueda "difusa"): "apr" -> "apariencia"
    i = 0
    for c in titulo:
        if i < len(q) and c == q[i]:
            i += 1
    return 20 if i == len(q) and len(q) >= 3 else 0


def buscar(comandos, consulta, limite=12):
    puntuados = [(puntuacion(c, consulta), i, c) for i, c in enumerate(comandos)]
    return [c for p, i, c in sorted((x for x in puntuados if x[0] > 0), key=lambda x: (-x[0], x[1]))][:limite]
