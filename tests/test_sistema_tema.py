"""Elección del efecto de cristal según la versión de Windows y las preferencias."""
from interfaz.tema import sistema


def test_windows11_moderno_usa_fondo_nativo():
    assert sistema.tipo_fondo(26200) == "nativo"
    assert sistema.tipo_fondo(22621) == "nativo"


def test_windows10_y_11_antiguo_usan_acrilico_clasico():
    assert sistema.tipo_fondo(19045) == "clasico"
    assert sistema.tipo_fondo(22000) == "clasico"


def test_sin_cristal():
    assert sistema.tipo_fondo(26200, reducida=True) == "opaco"
    assert sistema.tipo_fondo(26200, transparencia_windows=False) == "opaco"
    assert sistema.tipo_fondo(7601) == "opaco"   # Windows 7
    assert sistema.tipo_fondo(0) == "opaco"


def test_nombre_windows():
    assert sistema.nombre_windows(26200).startswith("Windows 11")
    assert sistema.nombre_windows(19045).startswith("Windows 10")
