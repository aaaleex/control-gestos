"""Sistema de diseño: que los valores sean coherentes y que el texto se lea sobre el cristal."""
import re

import pytest

from interfaz.tema import tokens

MODOS = ("claro", "oscuro")


@pytest.mark.parametrize("modo", MODOS)
def test_texto_legible_sobre_cristal(modo):
    """Texto principal y secundario con contraste AA (4.5) incluso con lo peor detrás."""
    c = tokens.colores(modo)
    fondo = tokens.superficie_panel(modo)
    assert tokens.contraste(c["texto"], fondo) >= 7
    assert tokens.contraste(c["secundario"], fondo) >= 4.5
    # El tenue también va en textos pequeños (subtítulos de las tarjetas): AA también
    for superficie in (fondo,) + tokens.SUPERFICIES_MEDIDAS[modo]:
        assert tokens.contraste(c["secundario"], superficie) >= 4.5
        assert tokens.contraste(c["tenue"], superficie) >= 4.5


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("nombre", tokens.PALETAS)
def test_color_principal_como_texto_se_lee(modo, nombre):
    """Enlaces, etiquetas y lo activo en el color principal: 4.5 con cualquier paleta."""
    color = tokens.legible(tokens.paleta(nombre)["acento"], modo)
    for superficie in (tokens.superficie_panel(modo),) + tokens.SUPERFICIES_MEDIDAS[modo]:
        assert tokens.contraste(color, superficie) >= 4.5


@pytest.mark.parametrize("modo", MODOS)
def test_texto_legible_en_superficies_opacas(modo):
    c = tokens.colores(modo)
    for superficie in ("opaco_panel", "opaco_fondo", "solido"):
        assert tokens.contraste(c["texto"], c[superficie]) >= 7
        assert tokens.contraste(c["secundario"], c[superficie]) >= 4.5


@pytest.mark.parametrize("nombre", tokens.PALETAS)
def test_paletas(nombre):
    p = tokens.paleta(nombre)
    assert re.fullmatch(r"#[0-9a-f]{6}", p["acento"])
    assert len(p["fondo"]) == 3
    # El texto de un botón principal (sobre el color de acento) se lee
    assert tokens.contraste(tokens.texto_sobre(p["acento"]), p["acento"]) >= 3.5


@pytest.mark.parametrize("modo", MODOS)
def test_mismas_claves_en_los_dos_modos(modo):
    assert tokens.colores(modo).keys() == tokens.colores("claro").keys()


def test_radios_concentricos():
    """En cada dirección, lo de dentro de un panel tiene un radio positivo y no mayor que el
    del panel."""
    try:
        for nombre in tokens.DIRECCIONES:
            tokens.aplicar_direccion(nombre)
            for clase in ("panel", "tarjeta"):
                assert 0 < tokens.radio_interior(clase) <= tokens.RADIO[clase]
    finally:
        tokens.aplicar_direccion(tokens.DIRECCION_POR_DEFECTO)


def test_direcciones_completas_y_legibles():
    """Cada dirección tiene sus colores y el texto se lee (AA) sobre sus superficies."""
    for nombre, d in tokens.DIRECCIONES.items():
        for modo, cambios in d["colores"].items():
            c = tokens.colores(modo, nombre)
            for superficie in (c["opaco_panel"], c["opaco_fondo"], c.get("lateral", c["opaco_fondo"])):
                assert tokens.contraste(c["texto"], superficie) >= 7, (nombre, modo)
                assert tokens.contraste(c["secundario"], superficie) >= 4.5, (nombre, modo)
                assert tokens.contraste(c["tenue"], superficie) >= 4.5, (nombre, modo)
            # Los bordes deben verse (aunque sean finos): un poco distintos del panel
            assert tokens.contraste(c["opaco_borde"], c["opaco_panel"]) > 1.15, (nombre, modo)


def test_acento_legible_sobre_superficies_solidas():
    for nombre, d in tokens.DIRECCIONES.items():
        for modo in d["colores"]:
            c = tokens.colores(modo, nombre)
            fondos = [c["opaco_panel"], c["opaco_fondo"]]
            for paleta in tokens.PALETAS.values():
                texto = tokens.legible_sobre(paleta["acento"], fondos, modo)
                assert min(tokens.contraste(texto, f) for f in fondos) >= 4.5, (nombre, modo, paleta)


def test_curvas_y_duraciones():
    for nombre, curva in tokens.CURVA.items():
        assert curva[0].isupper(), nombre
    assert all(isinstance(ms, int) and ms > 0 for ms in tokens.DURACION.values())
    assert tokens.FPS_FONDO <= 10   # el fondo no debe gastar


def test_utilidades_de_color():
    assert tokens.rgba("#0a84ff", 0.5) == "rgba(10, 132, 255, 0.5)"
    assert tokens.aclarar("#000000", 1) == "#ffffff"
    assert tokens.oscurecer("#ffffff", 1) == "#000000"
    assert tokens.componer((255, 255, 255, 0), "#123456") == "#123456"
    assert tokens.componer((255, 255, 255, 255), "#123456") == "#ffffff"
    assert round(tokens.contraste("#000000", "#ffffff")) == 21
    assert tokens.texto_sobre("#ffffff") != "#ffffff"
    assert tokens.paleta("no existe") == tokens.paleta(tokens.PALETA_POR_DEFECTO)
