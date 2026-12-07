"""Historial reciente de Inicio: la misma acción seguida se agrupa en una fila con contador."""
from servicios import historial


def test_la_misma_accion_seguida_se_agrupa():
    filas = []
    assert historial.anadir(filas, "10:00", "Pulgar arriba", "Subir volumen", "thumbs-up")
    assert not historial.anadir(filas, "10:01", "Pulgar arriba", "Subir volumen", "thumbs-up")
    assert not historial.anadir(filas, "10:02", "Pulgar arriba", "Subir volumen", "thumbs-up")
    assert len(filas) == 1
    assert filas[0]["veces"] == 3 and filas[0]["hora"] == "10:02"   # la hora de la última vez
    assert historial.contador(filas[0]["veces"]) == "×3"


def test_otra_accion_o_un_fallo_abren_fila_nueva():
    filas = []
    historial.anadir(filas, "10:00", "Pulgar arriba", "Subir volumen", "thumbs-up")
    historial.anadir(filas, "10:00", "Victoria", "Reproducir / pausar", "scissors")
    historial.anadir(filas, "10:01", "Victoria", "Reproducir / pausar", "scissors", correcto=False)
    historial.anadir(filas, "10:02", "Pulgar arriba", "Subir volumen", "thumbs-up")
    assert [f["gesto"] for f in filas] == ["Pulgar arriba", "Victoria", "Victoria", "Pulgar arriba"]
    assert all(f["veces"] == 1 for f in filas)
    assert historial.contador(1) == ""


def test_no_guarda_mas_del_maximo():
    filas = []
    for i in range(10):
        historial.anadir(filas, "10:00", f"Gesto {i}", "Acción", maximo=4)
    assert len(filas) == 4 and filas[0]["gesto"] == "Gesto 9"
