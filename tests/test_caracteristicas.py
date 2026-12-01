"""Pruebas de las poses calculadas con los puntos de la mano (manos sintéticas)."""
from utilidades import lectura, mano_sintetica

from motor.caracteristicas import analizar, dedos_estirados, estado_dedos, etiqueta_principal, num_dedos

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


def con_imagen(mundo, girar_180=False):
    """Lectura cuyos puntos de imagen son la proyección de la mano (y hacia abajo en la imagen)."""
    signo = -1 if girar_180 else 1
    mundo = [(x * signo, y * signo, z) for x, y, z in mundo]
    lec = lectura(mundo=mundo)
    lec["puntos"] = [(0.5 + x * 2, 0.5 - y * 2) for x, y, _ in mundo]
    return lec


def test_pulgar_arriba_y_abajo_por_geometria():
    mano = mano_sintetica(("pulgar",))
    assert analizar(con_imagen(mano)).get("Thumb_Up", 0) >= 0.75
    abajo = analizar(con_imagen(mano, girar_180=True))
    assert abajo.get("Thumb_Down", 0) >= 0.75 and "Thumb_Up" not in abajo


def test_victoria_indice_arriba_e_i_love_you_por_geometria():
    assert analizar(con_imagen(mano_sintetica(("indice", "corazon"))))["Victory"] >= 0.75
    assert analizar(con_imagen(mano_sintetica(("indice",))))["Pointing_Up"] >= 0.75
    assert analizar(con_imagen(mano_sintetica(("pulgar", "indice", "menique"))))["ILoveYou"] >= 0.75


def test_un_puno_no_es_un_pellizco():
    mundo = mano_sintetica()
    mundo[4] = mundo[8]  # aunque la punta del pulgar toque la del índice doblado
    poses = analizar(lectura(mundo=mundo))
    assert "Pellizco" not in poses and "OK" not in poses
    assert etiqueta_principal(poses) == "Closed_Fist"


def test_dedo_a_medias_no_cuenta_ni_como_estirado_ni_como_cerrado():
    mundo = mano_sintetica(("pulgar", "indice", "corazon", "anular", "menique"))
    # El meñique, a medio doblar: ya no es una palma clara, pero tampoco "4 dedos" seguros de puño
    mundo[18], mundo[19], mundo[20] = (0.04, 0.105, -0.01), (0.04, 0.115, -0.03), (0.04, 0.11, -0.05)
    estados = estado_dedos(mundo)
    assert estados["menique"] == "medio"
    poses = analizar(lectura(mundo=mundo))
    assert poses.get("Open_Palm", 0) < 0.75 and "Closed_Fist" not in poses


def test_la_geometria_no_baja_lo_que_dice_el_modelo():
    poses = analizar(con_imagen(mano_sintetica(("indice", "corazon")), False) | {"etiqueta": "Victory", "confianza": 0.97})
    assert poses["Victory"] == 0.97


def test_etiqueta_principal_ignora_los_dedos_y_lo_dudoso():
    assert etiqueta_principal({"Dedos_5": 1.0, "Victory": 0.4}) == "None"
    assert etiqueta_principal({"Dedos_2": 1.0, "Victory": 0.8}) == "Victory"
