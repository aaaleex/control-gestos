"""Opciones, presets, guardar, exportar e importar del esqueleto (nucleo/esqueleto_temas.py)."""
import pytest

from nucleo import esqueleto_temas as t


def test_normalizar_rellena_y_limita():
    op = t.normalizar({"estilo": "neon", "grosor": 99, "opacidad": -1, "color": "rojo", "forma": "cubo",
                       "yemas": "si", "desconocida": 1})
    assert op["estilo"] == "neon"
    assert op["grosor"] == 3.0 and op["opacidad"] == 0.1
    assert op["color"] == t.POR_DEFECTO["color"] and op["forma"] == "circulo" and op["yemas"] is True
    assert "desconocida" not in op


def test_todos_los_presets_son_validos():
    for nombre, valores in t.PRESETS.items():
        op = t.con_preset(nombre)
        for clave, valor in valores.items():
            assert op[clave] == valor, (nombre, clave)
    assert {t.con_preset(n)["estilo"] for n in t.PRESETS} == set(t.ESTILOS)


def test_opciones_de_config():
    assert t.opciones_de_config({}) == t.con_preset(t.PRESET_POR_DEFECTO)
    assert t.opciones_de_config({"preset": "Neón"})["estilo"] == "neon"
    assert t.opciones_de_config({"preset": "Neón", "opciones": {"estilo": "malla"}})["estilo"] == "malla"


def test_guardar_y_duplicar_sin_pisar_nombres():
    config = {}
    a = t.guardar_propio(config, "Mío", {"estilo": "red"})
    b = t.guardar_propio(config, "Neón", {"estilo": "red"})   # nombre de un preset de serie
    assert a == "Mío" and b == "Neón 2"
    t.guardar_propio(config, "Mío", {"estilo": "malla"})    # mismo nombre propio: se actualiza
    assert config["propios"]["Mío"]["estilo"] == "malla"
    copia = t.duplicar(config, "Mío")
    assert copia != "Mío" and config["propios"][copia]["estilo"] == "malla"


def test_exportar_importar_ida_y_vuelta():
    op = t.normalizar({"estilo": "minimo", "color": "#ff0000", "grosor": 1.5})
    nombre, leidas = t.importar(t.exportar("Rojo", op))
    assert nombre == "Rojo" and leidas == op


@pytest.mark.parametrize("texto", ["no es json", "[]", '{"tipo": "otra cosa", "opciones": {}}',
                                   '{"tipo": "control-gestos/esqueleto"}'])
def test_importar_rechaza_lo_que_no_es_un_esqueleto(texto):
    with pytest.raises(ValueError):
        t.importar(texto)
