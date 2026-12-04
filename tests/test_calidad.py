"""Calidad de la lectura de la mano (distancia, cortada) y de la imagen (luz, nitidez)."""
import numpy as np

from motor import calidad_imagen as ci
from motor import calidad_mano as cm
from motor.poses_sinteticas import lectura


def test_distancia_cerca_bien_lejos():
    assert cm.evaluar(lectura("abierta", alto_mano=0.4))["distancia"] == "bien"
    assert cm.evaluar(lectura("abierta", alto_mano=1.0))["distancia"] == "cerca"
    assert cm.evaluar(lectura("abierta", alto_mano=0.15))["distancia"] == "lejos"


def test_mano_cortada_no_es_fiable():
    # Muy cerca y pegada al borde de arriba: los dedos se salen de la imagen
    datos = lectura("abierta", centro=(0.5, 0.2), alto_mano=0.7)
    resultado = cm.evaluar(datos)
    assert resultado["cortada"] and not resultado["fiable"]


def test_un_poco_cortada_aun_vale_y_poca_confianza_no():
    datos = lectura("abierta", centro=(0.5, 0.55), alto_mano=0.5)
    datos["puntos"][12] = (datos["puntos"][12][0], -0.01, 0.0)   # solo la punta del corazón fuera
    assert cm.evaluar(datos)["fiable"]
    datos = lectura("abierta", confianza=0.3)
    assert not cm.evaluar(datos)["fiable"]


def imagen(brillo, ruido=40.0, fondo=None):
    rng = np.random.default_rng(1)
    gris = np.clip(rng.normal(brillo, ruido, (90, 160)), 0, 255).astype(np.float32)
    if fondo is not None:
        gris[:15] = fondo
        gris[:, :20] = fondo
        gris[:, -20:] = fondo
    return gris


def test_poca_luz_contraluz_y_borrosa():
    assert "oscura" in ci.analizar(imagen(30))["avisos"]
    assert ci.analizar(imagen(120))["avisos"] == []
    assert "contraluz" in ci.analizar(imagen(80, fondo=240))["avisos"]
    lisa = np.full((90, 160), 120, dtype=np.float32)   # sin detalle: borrosa
    assert "borrosa" in ci.analizar(lisa)["avisos"]
    assert ci.ajustes_propuestos(ci.analizar(imagen(30)))["exposicion"] == 1


def test_gris_pequeno():
    rgb = np.zeros((720, 1280, 3), dtype=np.uint8)
    assert ci.gris_pequeno(rgb).shape[1] <= 160
