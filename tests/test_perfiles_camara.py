"""Perfiles por cámara (zona, espejo y pellizco)."""
from nucleo import perfiles_camara as pc


def test_cada_camara_recupera_lo_suyo():
    op = {"zona": [0.2, 0.2, 0.8, 0.7], "espejo": True, "pellizco_abierto": 0.9, "pellizco_cerrado": 0.2}
    assert pc.aplicar(op, pc.clave(0, (1280, 720))) is False   # nueva: se crea con lo de ahora
    op["zona"] = [0.1, 0.1, 0.9, 0.9]
    pc.guardar(op)
    assert pc.aplicar(op, pc.clave(1, (1920, 1080))) is False  # la externa
    op["zona"] = None
    pc.guardar(op)
    assert pc.aplicar(op, "0:1280x720") is True and op["zona"] == [0.1, 0.1, 0.9, 0.9]
    assert pc.aplicar(op, "1:1920x1080") is True and op["zona"] is None


def test_clave_sin_resolucion():
    assert pc.clave(2, None) == "2"
