"""Puntero entre el pulgar y el índice: distancia normalizada, histéresis con umbrales de la
configuración, posición del puntero y calibración guiada del pellizco (puntos sintéticos)."""
import math

import pytest

from motor.modo_pantalla import (CalibradorPellizco, ControlPuntero, distancia_puntas, punto_medio_pantalla,
                                 umbrales_pellizco)
from motor.proyeccion import proyectar
from utilidades import lectura, mano_sintetica

OPCIONES = {"suavizado": 0.0, "margen": 0.2, "clic_derecho": False, "scroll": False, "zona": None,
            "pellizco_pulsar": 0.28, "pellizco_soltar": 0.42}
ABIERTA = mano_sintetica(("pulgar", "indice", "corazon", "anular", "menique"))


def con_apertura(distancia):
    """Mano abierta con la punta del pulgar a `distancia` (en tamaños de mano) de la del índice."""
    mundo = list(ABIERTA)
    tamano = math.dist(mundo[0], mundo[9])
    x, y, z = mundo[8]
    mundo[4] = (x, y, z - distancia * tamano)   # hacia la cámara: no se acerca al corazón
    return mundo


# ---------- Distancia normalizada ----------

def test_la_distancia_no_depende_de_lo_cerca_que_este_la_mano():
    mundo = con_apertura(0.3)
    lejos = [(x * 0.5, y * 0.5, z * 0.5) for x, y, z in mundo]
    cerca = [(x * 2.0, y * 2.0, z * 2.0) for x, y, z in mundo]
    assert distancia_puntas(mundo, 4, 8) == pytest.approx(0.3)
    assert distancia_puntas(lejos, 4, 8) == pytest.approx(0.3)
    assert distancia_puntas(cerca, 4, 8) == pytest.approx(0.3)


def test_umbrales_siempre_con_histeresis():
    assert umbrales_pellizco({"pellizco_pulsar": 0.3, "pellizco_soltar": 0.5}) == (0.3, 0.5)
    pulsar, soltar = umbrales_pellizco({"pellizco_pulsar": 0.3, "pellizco_soltar": 0.2})   # mal puestos
    assert soltar > pulsar


# ---------- Histéresis ----------

def recorrer(control, distancias, t=0.0, paso=0.033, repetir=4):
    eventos = []
    for d in distancias:
        for _ in range(repetir):
            eventos += control.actualizar(lectura(mundo=con_apertura(d)), t)
            t += paso
    return [e[0] for e in eventos if e[0] != "mover"], t


def test_entre_los_dos_umbrales_no_parpadea():
    control = ControlPuntero(1000, 800, dict(OPCIONES))
    tipos, t = recorrer(control, [0.9, 0.2])           # pellizco claro: pulsa
    assert tipos == ["pulsar"]
    # Ruido entre 0.30 y 0.40 (entre pulsar y soltar): sigue pulsado, sin soltar ni volver a pulsar
    tipos, t = recorrer(control, [0.30, 0.38, 0.33, 0.40, 0.31], t)
    assert tipos == [] and control.pulsado
    tipos, t = recorrer(control, [0.6], t)              # abre de verdad: suelta
    assert tipos == ["soltar"]


def test_los_umbrales_salen_de_la_configuracion():
    estricto = ControlPuntero(1000, 800, {**OPCIONES, "pellizco_pulsar": 0.15, "pellizco_soltar": 0.3})
    tipos, _ = recorrer(estricto, [0.9, 0.2])
    assert tipos == []                                  # 0.2 ya no basta
    tipos, _ = recorrer(estricto, [0.1], t=5.0)
    assert tipos == ["pulsar"]


def test_el_anillo_sabe_cuanto_separas_los_dedos():
    control = ControlPuntero(1000, 800, dict(OPCIONES))
    recorrer(control, [0.8])
    assert control.apertura == pytest.approx(0.8) and control.cercania == 0.0
    recorrer(control, [0.35], t=1.0)
    assert 0.0 < control.cercania < 1.0


# ---------- Posición del puntero ----------

def test_el_puntero_esta_entre_las_puntas_y_coincide_con_la_mano_proyectada():
    zona = (0.2, 0.1, 0.8, 0.7)
    opciones = {**OPCIONES, "zona": list(zona), "tamano": 1.3, "espejo": True}
    puntos = [(0.5 + 0.01 * i, 0.5 - 0.012 * i, 0.0) for i in range(21)]
    medio = ((puntos[4][0] + puntos[8][0]) / 2, (puntos[4][1] + puntos[8][1]) / 2)
    x, y = punto_medio_pantalla(puntos, puntos[5][:2], medio, 1920, 1080, opciones, 16 / 9)
    mano = proyectar(puntos, zona, 1920, 1080, 16 / 9, 1.3, True)
    esperado = ((mano[4][0] + mano[8][0]) / 2, (mano[4][1] + mano[8][1]) / 2)
    assert math.dist((x, y), esperado) < 1e-6


def test_el_puntero_no_se_sale_de_la_pantalla():
    puntos = [(0.99, 0.99, 0.0)] * 21
    x, y = punto_medio_pantalla(puntos, (0.99, 0.99), (1.2, 1.2), 1000, 800, OPCIONES)
    assert 0 <= x <= 999 and 0 <= y <= 799


# ---------- Calibración guiada ----------

def medir(calibrador, valores, t, paso=1 / 30):
    estado = None
    for d in valores:
        estado = calibrador.actualizar(d, t)
        t += paso
    return estado, t


def test_calibrar_el_pellizco():
    c = CalibradorPellizco(0.0)
    estado, t = medir(c, [0.9] * 40, 0.0)                # dedos separados, quietos
    assert estado["paso"] == "pellizcar"
    estado, t = medir(c, [0.12] * 40, t)                 # pellizcando
    assert estado["estado"] == "terminado"
    pulsar, soltar = estado["umbrales"]
    assert 0.12 < pulsar < soltar < 0.9


def test_calibrar_exige_quietud_y_diferencia():
    c = CalibradorPellizco(0.0)
    temblando = [0.6 + 0.15 * (i % 2) for i in range(60)]
    estado, t = medir(c, temblando, 0.0)
    assert estado["paso"] == "abrir"                     # nunca estuvo quieta: no avanza
    c = CalibradorPellizco(0.0)
    estado, t = medir(c, [0.5] * 40, 0.0)
    estado, t = medir(c, [0.4] * 40, t)
    assert estado["estado"] == "fallido" and estado["umbrales"] is None


def test_calibrar_se_cancela_si_tarda():
    c = CalibradorPellizco(0.0)
    assert c.actualizar(0.9, CalibradorPellizco.LIMITE + 1)["estado"] == "cancelado"


def test_hilo_solo_al_acercar_los_dedos():
    from interfaz.puntero_pellizco import opacidad_hilo
    assert opacidad_hilo(0.0) == 0.0          # mano abierta: sin hilo
    assert opacidad_hilo(0.25) == 0.0
    assert 0.0 < opacidad_hilo(0.5) < 1.0     # acercándose: aparece poco a poco
    assert opacidad_hilo(0.7) == pytest.approx(1.0)
    assert opacidad_hilo(1.0) == 1.0
