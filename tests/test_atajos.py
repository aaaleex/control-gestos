"""Pruebas de la lectura de atajos de config.json (no necesitan teclado real)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from pynput.keyboard import Key

from sistema.atajos import interpretar


def test_ctrl_alt_letra():
    assert interpretar("<ctrl>+<alt>+g") == (frozenset({Key.ctrl, Key.alt}), ord("G"))


def test_mayusculas_y_espacios_dan_igual():
    assert interpretar(" <CTRL> + <Alt> + Q ") == (frozenset({Key.ctrl, Key.alt}), ord("Q"))


def test_tecla_de_funcion():
    assert interpretar("<shift>+<f5>") == (frozenset({Key.shift}), Key.f5.value.vk)


def test_solo_modificadores_es_un_error():
    with pytest.raises(ValueError):
        interpretar("<ctrl>+<alt>")
