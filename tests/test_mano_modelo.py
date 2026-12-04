"""Modelo anatómico de la mano (motor/mano_modelo.py): huesos de longitud constante."""
import numpy as np
import pytest

from motor import mano_modelo
from motor.poses_sinteticas import POSES, pose


@pytest.mark.parametrize("nombre", POSES)
def test_huesos_con_longitud_estandar(nombre):
    puntos = pose(nombre)
    p = mano_modelo.palma(puntos)
    largos = mano_modelo.largos(mano_modelo.normalizar(puntos))
    for dedo, falanges in mano_modelo.FALANGES.items():
        assert largos[dedo] == pytest.approx(tuple(f * p for f in falanges), rel=1e-6)


def test_un_dedo_estirado_por_ruido_vuelve_a_su_largo():
    """Si MediaPipe estira un dedo de un fotograma a otro, el dibujo no lo nota."""
    puntos = np.array(pose("abierta"), dtype=float)
    normal = mano_modelo.largos(mano_modelo.normalizar(puntos))
    estirado = puntos.copy()
    estirado[8] += (estirado[8] - estirado[7]) * 0.8   # la punta del índice, un 80 % más lejos
    assert mano_modelo.largos(mano_modelo.normalizar(estirado))["indice"] == pytest.approx(normal["indice"])


def test_se_respeta_la_direccion_de_cada_hueso():
    puntos = np.array(pose("indice"), dtype=float)
    salida = mano_modelo.normalizar(puntos)
    for cadena in mano_modelo.CADENAS.values():
        for i, j in zip(cadena, cadena[1:]):
            a = puntos[j] - puntos[i]
            b = salida[j] - salida[i]
            coseno = a @ b / (np.linalg.norm(a) * np.linalg.norm(b))
            assert coseno == pytest.approx(1.0, abs=1e-9)


def test_tamano_fijo_de_palma():
    puntos = pose("abierta")
    salida = mano_modelo.normalizar(puntos, p=2.0)
    assert np.linalg.norm(salida[9] - salida[0]) == pytest.approx(2.0)


def test_radios_estrechan_hacia_la_punta():
    for base, punta in mano_modelo.radios(10.0).values():
        assert 0 < punta < base
