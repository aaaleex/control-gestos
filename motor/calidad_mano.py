"""¿Se puede fiar uno de esta lectura de la mano? Distancia a la cámara, mano cortada por
los bordes y confianza (sin Qt; se prueba en tests/test_calidad.py).

Una mano muy cerca de la cámara sale grande y a veces cortada por los bordes: MediaPipe
inventa los puntos que no ve y saltan. Esas lecturas no deben mover el puntero ni hacer
clic: el modo pantalla las ignora (como si la mano se hubiera ido un instante).
"""
from motor.escritorio import palma

# Palma (muñeca -> base del corazón) en altos de imagen
MUY_CERCA = 0.42      # por encima: demasiado cerca (la mano no cabe bien)
MUY_LEJOS = 0.085     # por debajo: demasiado lejos (pocos píxeles, tiembla)
CONFIANZA_MINIMA = 0.55
BORDE = 0.01          # un punto a menos de esto del borde de la imagen cuenta como cortado
CORTADOS_MAX = 2      # más puntos cortados que esto: la lectura no vale


def puntos_cortados(puntos):
    """Cuántos puntos están en el borde o fuera de la imagen."""
    return sum(1 for p in puntos if not (BORDE < p[0] < 1 - BORDE and BORDE < p[1] < 1 - BORDE))


def evaluar(lectura):
    """{"distancia": "cerca"/"bien"/"lejos", "cortada": bool, "fiable": bool, "palma": float,
    "motivo": texto corto o ""}."""
    puntos = lectura["puntos"]
    tamano = palma(puntos, lectura.get("aspecto", 16 / 9))
    distancia = "cerca" if tamano > MUY_CERCA else "lejos" if tamano < MUY_LEJOS else "bien"
    cortados = puntos_cortados(puntos)
    cortada = cortados > CORTADOS_MAX
    confianza = lectura.get("confianza", 1.0)
    motivo = ""
    if cortada:
        motivo = "cortada"
    elif confianza < CONFIANZA_MINIMA:
        motivo = "confianza"
    return {"distancia": distancia, "cortada": cortada, "fiable": not motivo, "palma": tamano,
            "motivo": motivo, "cortados": cortados}


def rango_recomendado():
    """(cerca, lejos) de la palma en altos de imagen: para dibujar el medidor."""
    return MUY_LEJOS, MUY_CERCA
