"""Anillo de progreso de Inicio: cuánto falta para que se dispare un gesto mantenido."""
from servicios.progreso import SeguidorProgreso


def config(*gestos, extra=1.0):
    return {"gestos": list(gestos), "deteccion": {"extra_delicadas": extra}}


def pose(id, pose, tiempo=1.0, activo=True, mano="cualquiera", accion="silenciar"):
    return {"id": id, "tipo": "pose", "pose": pose, "activo": activo, "mano": mano,
            "tiempo_mantenido": tiempo, "accion": {"tipo": accion}}


def test_progreso_crece_con_el_tiempo():
    s = SeguidorProgreso(config(pose("pulgar", "Thumb_Up", 2.0)))
    assert s.actualizar("Thumb_Up", "derecha", 10.0)[1] == 0
    gesto, progreso = s.actualizar("Thumb_Up", "derecha", 11.0)
    assert gesto["id"] == "pulgar" and progreso == 0.5
    assert s.actualizar("Thumb_Up", "derecha", 13.0)[1] == 1.0


def test_cambiar_de_pose_reinicia():
    s = SeguidorProgreso(config(pose("pulgar", "Thumb_Up"), pose("puno", "Closed_Fist")))
    s.actualizar("Thumb_Up", "derecha", 0.0)
    s.actualizar("Thumb_Up", "derecha", 0.5)
    gesto, progreso = s.actualizar("Closed_Fist", "derecha", 0.6)
    assert gesto["id"] == "puno" and progreso == 0


def test_gestos_inactivos_o_de_otra_mano_no_cuentan():
    s = SeguidorProgreso(config(pose("a", "Victory", activo=False), pose("b", "OK", mano="izquierda")))
    assert s.actualizar("Victory", "derecha", 0.0) == (None, 0.0)
    assert s.actualizar("OK", "derecha", 1.0) == (None, 0.0)
    assert s.actualizar("OK", "izquierda", 2.0)[0]["id"] == "b"


def test_acciones_delicadas_piden_mas_tiempo():
    s = SeguidorProgreso(config(pose("bloq", "ILoveYou", 1.0, accion="bloquear_equipo"), extra=1.0),
                         es_delicada=lambda a: a["tipo"] == "bloquear_equipo")
    s.actualizar("ILoveYou", None, 0.0)
    assert s.actualizar("ILoveYou", None, 1.0)[1] == 0.5


def test_un_parpadeo_sin_mano_no_reinicia():
    s = SeguidorProgreso(config(pose("p", "Thumb_Up", 1.0)))
    s.actualizar("Thumb_Up", None, 0.0)
    s.actualizar(None, None, 0.1)           # el reconocimiento duda un instante
    assert s.actualizar("Thumb_Up", None, 0.5)[1] == 0.5


def test_tras_dispararse_vuelve_a_empezar():
    s = SeguidorProgreso(config(pose("p", "Thumb_Up", 1.0)))
    s.actualizar("Thumb_Up", None, 0.0)
    s.disparado(1.0)
    assert s.actualizar("Thumb_Up", None, 1.5)[1] == 0.5
