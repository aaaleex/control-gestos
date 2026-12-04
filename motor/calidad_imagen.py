"""Calidad de la imagen de la cámara: poca luz, contraluz y desenfoque (sin Qt).

Se analiza una versión pequeña del fotograma en gris una vez por segundo (barato). Si algo
va mal se avisa con un consejo, y si el controlador de la cámara lo permite se puede ajustar
la exposición, el brillo o el zoom (motor/reconocedor.py → ajustar_camara).
"""
import numpy as np

OSCURA = 55          # brillo medio (0-255) por debajo: poca luz
MUY_CLARA = 215      # por encima: imagen quemada
CONTRALUZ = 70       # diferencia entre el fondo (bordes) y el centro: luz detrás de ti
NITIDEZ_MINIMA = 18  # varianza del laplaciano en la imagen pequeña: por debajo, borrosa


def gris_pequeno(fotograma_rgb, lado=160):
    """Fotograma RGB -> gris de unos `lado` píxeles de ancho (float32)."""
    paso = max(1, fotograma_rgb.shape[1] // lado)
    pequeno = fotograma_rgb[::paso, ::paso].astype(np.float32)
    return pequeno[..., 0] * 0.299 + pequeno[..., 1] * 0.587 + pequeno[..., 2] * 0.114


def nitidez(gris):
    """Varianza del laplaciano (más alta = más nítida)."""
    lap = (-4 * gris[1:-1, 1:-1] + gris[:-2, 1:-1] + gris[2:, 1:-1] + gris[1:-1, :-2] + gris[1:-1, 2:])
    return float(lap.var())


def analizar(gris):
    """{"brillo", "contraluz", "nitidez", "avisos": [claves]} de una imagen en gris."""
    alto, ancho = gris.shape
    brillo = float(gris.mean())
    centro = gris[alto // 4: alto * 3 // 4, ancho // 4: ancho * 3 // 4]
    bordes = np.concatenate([gris[: alto // 6].ravel(), gris[:, : ancho // 8].ravel(), gris[:, -ancho // 8:].ravel()])
    contraluz = float(bordes.mean() - centro.mean())
    nitido = nitidez(gris)
    avisos = []
    if brillo < OSCURA:
        avisos.append("oscura")
    elif brillo > MUY_CLARA:
        avisos.append("quemada")
    if contraluz > CONTRALUZ:
        avisos.append("contraluz")
    if nitido < NITIDEZ_MINIMA and brillo >= OSCURA:
        avisos.append("borrosa")
    return {"brillo": brillo, "contraluz": contraluz, "nitidez": nitido, "avisos": avisos}


CONSEJOS = {
    "oscura": "Poca luz: enciende una luz delante de ti (no detrás).",
    "quemada": "Demasiada luz: la imagen sale quemada. Aparta la luz directa de la cámara.",
    "contraluz": "Contraluz: hay más luz detrás de ti que delante. Gira la cámara o tapa la ventana.",
    "borrosa": "Imagen borrosa: limpia la lente de la cámara o aléjate un poco.",
}


def ajustes_propuestos(analisis):
    """Cambios de cámara que pueden ayudar: {"exposicion": +1/-1, "brillo": +1/-1}."""
    cambios = {}
    if "oscura" in analisis["avisos"] or "contraluz" in analisis["avisos"]:
        cambios["exposicion"] = +1
        cambios["brillo"] = +1
    elif "quemada" in analisis["avisos"]:
        cambios["exposicion"] = -1
        cambios["brillo"] = -1
    return cambios
