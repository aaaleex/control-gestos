"""Distribución de pantallas: dónde abrir la ventana y qué ajustes van con cada distribución.

Sin Qt (se prueba con pantallas simuladas en tests/test_distribucion.py). Una pantalla es un
diccionario con "nombre", "x", "y", "ancho", "alto" (píxeles lógicos de Qt, como
QScreen.geometry()), "util" (x, y, ancho, alto sin la barra de tareas), "escala"
(devicePixelRatio) y "principal".

- firma(): una etiqueta de la distribución (cuántas pantallas, su tamaño y posición). Si
  cambia (de 2 a 3 monitores, se desconecta uno...), la geometría guardada ya no vale.
- colocar(): dónde y cómo abrir la ventana: siempre en una pantalla que existe y dentro de
  ella, nunca a medias fuera.
"""


def firma(pantallas):
    """"3|0,0,1920x1080@1|1920,0,2560x1440@1.5|..." (ordenada: no depende del orden de Qt)."""
    partes = sorted(f'{p["x"]},{p["y"]},{p["ancho"]}x{p["alto"]}@{round(p["escala"], 2):g}' for p in pantallas)
    return f"{len(pantallas)}|" + "|".join(partes)


def principal(pantallas):
    return next((p for p in pantallas if p.get("principal")), pantallas[0])


def por_nombre(pantallas, nombre):
    return next((p for p in pantallas if p["nombre"] == nombre), None)


def interseccion(a, b):
    """Área en común de dos rectángulos (x, y, ancho, alto)."""
    ancho = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    alto = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0, ancho) * max(0, alto)


def pantalla_de(rect, pantallas):
    """La pantalla donde está la mayor parte del rectángulo (None si no toca ninguna)."""
    mejor, area = None, 0
    for p in pantallas:
        comun = interseccion(rect, (p["x"], p["y"], p["ancho"], p["alto"]))
        if comun > area:
            mejor, area = p, comun
    return mejor


def geometria_valida(rect, pantallas, minimo=(480, 360)):
    """¿Se puede restaurar este rectángulo? Tiene que caber entero en una pantalla (zona útil)
    y no ser diminuto. Si no, se abre maximizada en una pantalla válida."""
    if not rect or len(rect) != 4 or rect[2] < minimo[0] or rect[3] < minimo[1]:
        return False
    for p in pantallas:
        ux, uy, uw, uh = p["util"]
        if rect[0] >= ux - 8 and rect[1] >= uy - 8 and rect[0] + rect[2] <= ux + uw + 8 \
                and rect[1] + rect[3] <= uy + uh + 8:
            return True
    return False


def centrado(pantalla, ancho, alto):
    """Rectángulo de ancho x alto centrado en la zona útil de la pantalla (sin pasarse)."""
    ux, uy, uw, uh = pantalla["util"]
    ancho, alto = min(ancho, uw), min(alto, uh)
    return ux + (uw - ancho) // 2, uy + (uh - alto) // 2, ancho, alto


def colocar(pantallas, modo, guardado=None, tamano=(1280, 820)):
    """Cómo abrir la ventana.

    pantallas: las de ahora. modo: "maximizada", "completa" o "recordar".
    guardado: lo guardado para ESTA distribución ({"pantalla", "geometria", "maximizada"}) o None.
    Devuelve {"pantalla": nombre, "estado": "maximizada"/"completa"/"normal",
              "geometria": (x, y, ancho, alto)} con la geometría normal (la de "restaurar").
    """
    guardado = guardado or {}
    pantalla = por_nombre(pantallas, guardado.get("pantalla")) or principal(pantallas)
    geometria = tuple(guardado["geometria"]) if guardado.get("geometria") else None
    if modo == "recordar" and geometria_valida(geometria, pantallas):
        pantalla = pantalla_de(geometria, pantallas) or pantalla
        estado = "maximizada" if guardado.get("maximizada") else "normal"
        return {"pantalla": pantalla["nombre"], "estado": estado, "geometria": geometria}
    # Si no, en la pantalla de la última vez (si sigue conectada) o en la principal
    estado = "completa" if modo == "completa" else "maximizada"
    return {"pantalla": pantalla["nombre"], "estado": estado,
            "geometria": centrado(pantalla, int(tamano[0]), int(tamano[1]))}


def tamano_minimo(pantalla, deseado=(960, 640)):
    """Tamaño mínimo de la ventana: el de diseño, pero nunca más que el 90 % de la pantalla
    (portátiles de 1366 x 768 con escalado al 125 %)."""
    _, _, uw, uh = pantalla["util"]
    return min(deseado[0], int(uw * 0.9)), min(deseado[1], int(uh * 0.9))


def desde_qt(screens, primaria):
    """Lista de pantallas (diccionarios) a partir de las QScreen de Qt."""
    resultado = []
    for s in screens:
        g, u = s.geometry(), s.availableGeometry()
        resultado.append({"nombre": s.name(), "x": g.x(), "y": g.y(), "ancho": g.width(), "alto": g.height(),
                          "util": (u.x(), u.y(), u.width(), u.height()), "escala": s.devicePixelRatio(),
                          "principal": s == primaria})
    return resultado
