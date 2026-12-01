"""Pruebas de las poses calculadas con los puntos de la mano (manos sintéticas)."""
from utilidades import lectura, mano_sintetica

from motor.caracteristicas import analizar, dedos_estirados, etiqueta_principal, num_dedos

TODOS = ("pulgar", "indice", "corazon", "anular", "menique")


def poses_de(mundo, etiqueta="None", confianza=0.9):
    return analizar(lectura(etiqueta, confianza, mundo=mundo))


def test_palma_abierta_tiene_cinco_dedos():
    assert dedos_estirados(mano_sintetica(TODOS)) == set(TODOS)


def test_puno_no_tiene_dedos_estirados():
    assert dedos_estirados(mano_sintetica()) == set()


def test_cuenta_dedos():
    assert num_dedos(poses_de(mano_sintetica(("indice", "corazon")))) == 2
    assert num_dedos(poses_de(mano_sintetica(("pulgar",)))) == 1
    assert num_dedos(poses_de(mano_sintetica(("indice", "corazon", "anular")))) == 3


def test_respaldo_palma_si_el_modelo_duda():
    poses = poses_de(mano_sintetica(TODOS), etiqueta="None")
    assert poses["Open_Palm"] >= 0.7
    assert etiqueta_principal(poses) == "Open_Palm"


def test_respaldo_puno_si_el_modelo_duda():
    poses = poses_de(mano_sintetica(), etiqueta="None")
    assert etiqueta_principal(poses) == "Closed_Fist"


def test_respaldo_no_baja_la_confianza_del_modelo():
    poses = poses_de(mano_sintetica(TODOS), etiqueta="Open_Palm", confianza=0.95)
    assert poses["Open_Palm"] == 0.95


def test_pellizco():
    poses = poses_de(mano_sintetica(pellizco=True))
    assert poses.get("Pellizco", 0) > 0.5
    assert "OK" not in poses


def test_ok_es_pellizco_con_los_otros_dedos_estirados():
    poses = poses_de(mano_sintetica(("corazon", "anular", "menique"), pellizco=True))
    assert poses.get("OK", 0) > 0.5
    assert "Pellizco" not in poses


def test_palma_abierta_no_es_pellizco():
    poses = poses_de(mano_sintetica(TODOS))
    assert "Pellizco" not in poses and "OK" not in poses


def test_no_depende_del_tamano_ni_de_la_posicion():
    mano = mano_sintetica(("indice", "corazon"))
    lejos = [(x * 0.5 + 0.3, y * 0.5 - 0.2, z * 0.5) for x, y, z in mano]  # más pequeña y desplazada
    assert dedos_estirados(lejos) == dedos_estirados(mano) == {"indice", "corazon"}


def test_etiqueta_principal_ignora_los_dedos_y_lo_dudoso():
    assert etiqueta_principal({"Dedos_5": 1.0, "Victory": 0.4}) == "None"
    assert etiqueta_principal({"Dedos_2": 1.0, "Victory": 0.8}) == "Victory"
