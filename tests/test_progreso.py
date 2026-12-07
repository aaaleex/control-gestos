"""Anillo de retención de Inicio: el detector dice cuánto falta para disparar un gesto
mantenido (la misma cuenta con la que decide el disparo)."""
import pytest

from utilidades import DETECCION, Simulador, gesto

from motor.manos import Procesador

PULGAR, PUNO = {"Thumb_Up": 0.9}, {"Closed_Fist": 0.9}


def pulgar(tiempo=1.0, **campos):
    return gesto("pulgar", "pose", pose="Thumb_Up", tiempo_mantenido=tiempo, **campos)


def test_el_progreso_crece_mientras_se_mantiene():
    s = Simulador([pulgar(1.0)]).ver(PULGAR, 0.5)
    gesto_id, fraccion = s.detector.progreso(s.t)
    assert gesto_id == "pulgar" and 0.4 <= fraccion <= 0.55


def test_sin_pose_no_hay_progreso():
    s = Simulador([pulgar()]).ver(PUNO, 0.5)
    assert s.detector.progreso(s.t) == (None, 0.0)


def test_tras_disparar_vuelve_a_cero():
    s = Simulador([pulgar(0.3, pausa=1.0)]).ver(PULGAR, 0.5)
    assert s.disparados == ["pulgar"]
    assert s.detector.progreso(s.t) == (None, 0.0)   # pausa y pose ya gastada


def test_gestos_inactivos_o_de_otra_mano_no_cuentan():
    s = Simulador([pulgar(activo=False)]).ver(PULGAR, 0.5)
    assert s.detector.progreso(s.t) == (None, 0.0)
    s = Simulador([pulgar(mano="izquierda")]).ver(PULGAR, 0.5, mano="derecha")
    assert s.detector.progreso(s.t) == (None, 0.0)


def test_acciones_delicadas_piden_mas_tiempo():
    delicado = pulgar(1.0, accion={"tipo": "bloquear_equipo"})
    s = Simulador([delicado], delicadas=lambda a: a["tipo"] == "bloquear_equipo").ver(PULGAR, 1.0)
    assert s.disparados == []
    assert s.detector.progreso(s.t)[1] == pytest.approx(0.5, abs=0.06)   # 1 s de 2 s


def test_el_procesador_sin_manos_no_da_progreso():
    procesador = Procesador([pulgar(1.0)], dict(DETECCION))
    assert procesador.progreso(0.0) == (None, 0.0)
