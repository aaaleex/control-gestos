"""Distribuciones de pantallas simuladas para las pruebas (sin Qt ni monitores de verdad).

Cada pantalla: posición y tamaño en píxeles lógicos (como QScreen.geometry()), escala y,
para las pruebas del modo pantalla, el rectángulo en píxeles reales.
"""


def pantalla(nombre, x, y, ancho, alto, escala=1.0, principal=False, barra=48):
    """Pantalla con una barra de tareas de `barra` píxeles abajo."""
    return {"nombre": nombre, "x": x, "y": y, "ancho": ancho, "alto": alto,
            "util": (x, y, ancho, alto - barra), "escala": escala, "principal": principal,
            # píxeles reales (como los da Windows): la esquina igual, el tamaño escalado
            "fisico": (x, y, round(ancho * escala), round(alto * escala))}


UNA = [pantalla("\\\\.\\DISPLAY1", 0, 0, 1920, 1080, principal=True)]

# Caso actual: portátil (1920x1080 al 125 %) abajo y un monitor 1920x1080 encima
DOS_APILADAS = [pantalla("\\\\.\\DISPLAY1", 0, 0, 1536, 864, 1.25, principal=True),
                pantalla("S22D300", 0, -1080, 1920, 1080)]

# Sobremesa: tres en horizontal, la central principal (una a la izquierda: x negativa)
TRES_HORIZONTAL = [pantalla("IZQ", -1920, 0, 1920, 1080),
                   pantalla("CENTRO", 0, 0, 2560, 1440, principal=True),
                   pantalla("DER", 2560, 0, 1920, 1080)]

# Escalados distintos y un monitor en vertical (girado) a la izquierda y más arriba
MEZCLA = [pantalla("PORTATIL", 0, 0, 1280, 800, 1.5, principal=True),
          pantalla("VERTICAL", -1080, -600, 1080, 1920),
          pantalla("4K", 1920, -200, 2560, 1440, 1.5)]

TODAS = {"una": UNA, "dos_apiladas": DOS_APILADAS, "tres_horizontal": TRES_HORIZONTAL, "mezcla": MEZCLA}
