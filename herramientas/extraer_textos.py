"""Herramienta de desarrollo: lista todos los textos traducibles de la interfaz.

Son los tr("...") del código y los textos de datos que se traducen al mostrarlos
(acciones, gestos, secciones, perfiles...). La usan tests/test_idiomas.py (para comprobar
que no falta ninguna traducción) y quien añada textos nuevos:

    .venv\\Scripts\\python -m herramientas.extraer_textos           (lista lo que falta)
    .venv\\Scripts\\python -m herramientas.extraer_textos --es      (rehace interfaz/idiomas/es.json)
"""
import ast
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
CARPETAS = ["interfaz", "servicios", "nucleo", "sistema"]
ARCHIVOS = ["main.py"]


def _llamadas_tr(ruta):
    """Textos de tr("...") y de trn("singular", "plural", n)."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8-sig"))
    for nodo in ast.walk(arbol):
        if not (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id in ("tr", "trn")):
            continue
        textos = nodo.args[:1] if nodo.func.id == "tr" else nodo.args[:2]
        for arg in textos:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                yield arg.value


def _cadenas_de(ruta, nombres):
    """Textos de las listas/diccionarios de nivel superior con esos nombres en un archivo."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8-sig"))
    for nodo in arbol.body:
        destino = nodo.targets[0] if isinstance(nodo, ast.Assign) else None
        if isinstance(destino, ast.Name) and destino.id in nombres:
            for hijo in ast.walk(nodo.value):
                if isinstance(hijo, ast.Constant) and isinstance(hijo.value, str):
                    yield hijo.value


def _valores_de(ruta, nombres):
    """Solo los valores de los diccionarios con esos nombres (sus claves son ids, no textos)."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8-sig"))
    for nodo in arbol.body:
        destino = nodo.targets[0] if isinstance(nodo, ast.Assign) else None
        if isinstance(destino, ast.Name) and destino.id in nombres and isinstance(nodo.value, ast.Dict):
            for valor in nodo.value.values:
                for hijo in ast.walk(valor):
                    if isinstance(hijo, ast.Constant) and isinstance(hijo.value, str):
                        yield hijo.value


def _devueltos(ruta):
    """return "texto" en las funciones de un archivo (resultados de las acciones)."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8-sig"))
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Return) and isinstance(nodo.value, ast.Constant) and isinstance(nodo.value.value, str):
            yield nodo.value.value


def _parece_texto(t):
    return any(c.isalpha() for c in t) and not t.startswith(("<", "#")) and " " in t.strip() or (
        t[:1].isupper() and t.isalpha() and len(t) > 2)


def textos():
    claves = set()
    for carpeta in CARPETAS:
        for ruta in (RAIZ / carpeta).rglob("*.py"):
            claves.update(_llamadas_tr(ruta))
    for archivo in ARCHIVOS:
        claves.update(_llamadas_tr(RAIZ / archivo))
    # Datos que se traducen al mostrarlos
    from nucleo import acciones
    from nucleo import config
    from motor.movimiento import DIRECCIONES
    for datos in acciones.ACCIONES.values():
        claves.update(t for t in (datos["nombre"], datos["grupo"], datos["descripcion"]) if t)
        if datos["parametro"]:
            claves.add(datos["parametro"]["etiqueta"])
    claves.update(t for t in _devueltos(RAIZ / "nucleo" / "acciones.py") if _parece_texto(t))
    claves.update(config.NOMBRES_GESTOS.values())
    claves.update(g["nombre"] for g in config.GESTOS_PREDEFINIDOS)
    claves.update(DIRECCIONES.values())
    datos_interfaz = {
        "servicios/lista_gestos.py": {"TIPOS", "CATEGORIAS"},
        "servicios/presets.py": {"PRESETS"},
        "servicios/comandos.py": {"PANTALLAS", "ORDENES"},
        "interfaz/ventana.py": {"SECCIONES"},
        "interfaz/pantallas/apariencia.py": {"MODOS", "FONDOS", "POSICIONES", "ESQUINAS", "ESTILOS", "FORMAS",
                                             "DIRECCIONES"},
        "interfaz/modo_pantalla.py": {"AYUDA_USO"},
        "interfaz/esqueleto_estilos.py": {"ESTILOS"},
        "interfaz/componentes/editor_esqueleto.py": {"MODOS_COLOR", "FORMAS"},
        "nucleo/esqueleto_temas.py": {"PRESETS"},
        "interfaz/pantallas/gestos.py": {"MANOS"},
        "interfaz/asistente_gesto.py": {"PASOS", "TIPOS", "DESCRIPCION_TIPOS", "MANOS"},
        "interfaz/superposiciones/tutorial/perfil.py": {"NINGUNO"},
        "interfaz/superposiciones/tutorial/final.py": {"SUGERENCIAS"},
        "interfaz/superposiciones/tutorial/bandeja.py": {"ATAJOS"},
        "servicios/tutorial.py": {"PASOS", "PRIMEROS_PASOS"},
        "interfaz/bandeja.py": {"TEXTOS_ESTADO"},
        "motor/calidad_imagen.py": {"CONSEJOS"},
    }
    for archivo, nombres in datos_interfaz.items():
        claves.update(t for t in _cadenas_de(RAIZ / archivo, nombres) if _parece_texto(t) or t[:1].isupper())
    solo_valores = {
        "servicios/tutorial.py": {"NOMBRES_CORTOS", "COMO_SE_HACE", "PISTAS"},
        "interfaz/superposiciones/tutorial/camara.py": {"CAUSAS"},
        "interfaz/superposiciones/tutorial/luz.py": {"TEXTOS_LUZ", "TEXTOS_DISTANCIA"},
    }
    for archivo, nombres in solo_valores.items():
        claves.update(_valores_de(RAIZ / archivo, nombres))
    from interfaz.tema import tokens
    claves.update(tokens.PALETAS)
    claves.update(EXTRA)
    return sorted(c for c in claves if c.strip() and any(ch.isalpha() for ch in c))


# Textos que llegan por variables (no se ven como tr("...") en el código)
EXTRA = [
    "claro", "oscuro", "izquierda", "derecha", "activo", "desactivado", "Pantallas", "Órdenes", "Gestos",
    "acrílico de Windows 11", "Mica de Windows 11", "acrílico de Windows 10", "opaco (sin transparencia)", "opaco", "—",
    "Mueve un poco la mano (más cerca, más lejos, algo girada)", "Vuelve a la posición de inicio",
    "Enseña la mano a la cámara", "Mueve la mano para mover el puntero · pellizca para hacer clic",
    "Junta los dedos para hacer clic", "Clic · mueve la mano para arrastrar",
    "Arrastrando · abre los dedos para soltar", "Scroll · sube o baja la mano", "En pausa · abre la mano para seguir",
    "o escríbelas: <ctrl>+<shift>+t", "Texto que se escribirá", "Ruta del .exe o acceso directo",
    "Ruta de la carpeta", "p. ej. youtube.com", "p. ej. notepad.exe",
    "Pose grabada con las dos manos", "Movimiento grabado con las dos manos",
    "Está grabado con las dos manos: para usarlo con una, crea otro gesto.",
    "Está grabado con una mano: para las dos a la vez, crea otro gesto grabándolo con las dos.",
    "Las secuencias y los deslizamientos son de una mano.",
    "Pose grabada", "Movimiento grabado", "{n} muestras", "Predefinido", "Personalizado", "Creado por ti",
    "Preguntar", "A la bandeja",
    "✋  Mueve la mano", "Mueve el puntero (sigue al nudillo del índice: no se desvía al pellizcar).",
    "👌  Pulgar + índice", "Clic. El aro se va cerrando al juntar los dedos. Mantén pellizcado y mueve para arrastrar "
    "(p. ej. una ventana por su barra de arriba). Dos pellizcos rápidos = doble clic.",
    "🤏  Pulgar + corazón", "Clic derecho.", "✌  Índice y corazón estirados",
    "Scroll: sube o baja la mano desde donde empezaste (más lejos = más rápido).", "✊  Puño",
    "Pausa: el puntero se queda quieto. Abre la mano para seguir.",
    # Para qué se usa cada librería (Acerca de)
    "Ventanas y controles", "Ventana sin marco con cristal", "Reconocer la mano", "Leer la cámara", "Cálculos",
    "Teclas, ratón y atajos", "Imágenes", "Iconos de línea",
    # Dedos (asistente: comprobación estricta de la forma de la mano)
    "pulgar", "índice", "corazón", "anular", "meñique",
]


def main():
    lista = textos()
    carpeta = RAIZ / "interfaz" / "idiomas"
    if "--es" in sys.argv:
        datos = {"_idioma": "Castellano", "_nota": "Idioma original: las claves ya están en castellano."}
        datos.update({c: c for c in lista})
        (carpeta / "es.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"es.json: {len(lista)} textos")
        return
    for codigo in ("ca", "en"):
        try:
            hechos = json.loads((carpeta / f"{codigo}.json").read_text(encoding="utf-8"))
        except OSError:
            hechos = {}
        faltan = [c for c in lista if c not in hechos]
        print(f"{codigo}: faltan {len(faltan)} de {len(lista)}")
        for c in faltan:
            print("   ", json.dumps(c, ensure_ascii=False))


if __name__ == "__main__":
    main()
