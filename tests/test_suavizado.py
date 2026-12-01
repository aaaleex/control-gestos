"""Pruebas de las mejoras de detección: suavizado, histéresis y dedos con la mano girada."""
import math

from utilidades import Simulador, gesto, mano_sintetica

from motor.caracteristicas import dedos_estirados
from motor.suavizado import Suavizador


def test_un_fotograma_malo_suelto_no_rompe_la_pose():
    s = Suavizador()
    valores = [s.actualizar({"Open_Palm": v}).get("Open_Palm", 0) for v in (0.9, 0.9, 0.9, 0.2, 0.9)]
    assert min(valores[1:]) > 0.5


def test_si_la_pose_desaparece_se_olvida_enseguida():
    s = Suavizador()
    s.actualizar({"Open_Palm": 0.9})
    for _ in range(6):
        poses = s.actualizar({})
    assert "Open_Palm" not in poses


def test_el_numero_de_dedos_no_se_suaviza():
    s = Suavizador()
    s.actualizar({"Dedos_5": 1.0})
    assert s.actualizar({"Dedos_2": 1.0}) == {"Dedos_2": 1.0}


def test_histeresis_una_pose_mantenida_aguanta_algo_por_debajo_del_umbral():
    g = gesto("pulgar", "pose", pose="Thumb_Up", tiempo_mantenido=0.6, sensibilidad=0.5)  # umbral 0,5
    s = Simulador([g]).ver({"Thumb_Up": 0.6}, 0.2).ver({"Thumb_Up": 0.42}, 0.6)
    assert s.disparados == ["pulgar"]  # 0,42 no basta para empezar, pero sí para seguir


def test_sin_histeresis_no_empieza_por_debajo_del_umbral():
    g = gesto("pulgar", "pose", pose="Thumb_Up", tiempo_mantenido=0.3, sensibilidad=0.5)
    assert Simulador([g]).ver({"Thumb_Up": 0.42}, 1.0).disparados == []


def girar(mundo, grados):
    """Gira la mano alrededor del eje que sale de la palma (como inclinarla a un lado)."""
    a = math.radians(grados)
    return [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z) for x, y, z in mundo]


def test_los_dedos_se_cuentan_igual_con_la_mano_girada():
    for dedos in (("indice", "corazon"), ("pulgar", "indice", "corazon", "anular", "menique"), ()):
        mano = mano_sintetica(dedos)
        for grados in (30, 75, 120):
            assert dedos_estirados(girar(mano, grados)) == set(dedos)
