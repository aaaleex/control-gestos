"""Plurales (trn) y la píldora de estado de la barra de título. Sin ventana."""
import pytest

from interfaz import idioma
from interfaz.componentes.barra_estado import estado_camara


@pytest.fixture
def en_idioma():
    def poner(codigo):
        idioma.cargar(codigo)
    yield poner
    idioma.cargar("es")


@pytest.mark.parametrize("codigo, uno, varios", [("es", "1 dedo", "3 dedos"), ("ca", "1 dit", "3 dits"),
                                                  ("en", "1 finger", "3 fingers")])
def test_plurales_en_los_tres_idiomas(en_idioma, codigo, uno, varios):
    en_idioma(codigo)
    assert idioma.trn("1 dedo", "{n} dedos", 1) == uno
    assert idioma.trn("1 dedo", "{n} dedos", 3) == varios
    assert idioma.trn("1 dedo", "{n} dedos", 0).startswith("0 ")


def test_pildora_en_vivo_con_fps():
    icono, texto, _, estilo = estado_camara("activa", 29.6)
    assert (icono, texto, estilo) == ("punto", "En vivo · 30 fps", "chip_vivo")
    assert estado_camara("activa", None)[1] == "En vivo"


@pytest.mark.parametrize("estado, texto", [("pausada", "Pausado"), ("apagada", "Cámara apagada")])
def test_pildora_pausada_o_apagada(estado, texto):
    icono, escrito, _, estilo = estado_camara(estado, 30)
    assert (icono, escrito, estilo) == ("camera-off", texto, "chip_estado")
