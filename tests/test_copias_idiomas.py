"""Copias de seguridad de la configuración e idiomas de la interfaz."""
import json
import re
import string

import pytest

from interfaz import idioma
from servicios.copias import MAXIMO, Copias


class Reloj:
    def __init__(self):
        self.t = 1_790_000_000.0

    def __call__(self):
        self.t += 61
        return self.t


def preparar(tmp_path, contenido="uno"):
    (tmp_path / "config.json").write_text(json.dumps({"x": contenido}), encoding="utf-8")
    (tmp_path / "gestos_personalizados.json").write_text("{}", encoding="utf-8")
    return Copias(tmp_path, Reloj())


def test_solo_copia_si_cambia(tmp_path):
    c = preparar(tmp_path)
    assert c.crear() is not None
    assert c.crear() is None              # nada ha cambiado
    (tmp_path / "config.json").write_text('{"x": "dos"}', encoding="utf-8")
    assert c.crear() is not None
    assert len(c.listar()) == 2


def test_guarda_como_mucho_las_ultimas(tmp_path):
    c = preparar(tmp_path)
    for i in range(MAXIMO + 4):
        (tmp_path / "config.json").write_text(json.dumps({"x": i}), encoding="utf-8")
        c.crear()
    copias = c.listar()
    assert len(copias) == MAXIMO
    assert json.loads((c.carpeta / copias[0][0] / "config.json").read_text())["x"] == MAXIMO + 3


def test_restaurar_y_poder_volver_atras(tmp_path):
    c = preparar(tmp_path, "viejo")
    vieja = c.crear()
    (tmp_path / "config.json").write_text('{"x": "nuevo"}', encoding="utf-8")
    seguridad = c.restaurar(vieja)
    assert json.loads((tmp_path / "config.json").read_text())["x"] == "viejo"
    assert json.loads((c.carpeta / seguridad / "config.json").read_text())["x"] == "nuevo"
    with pytest.raises(FileNotFoundError):
        c.restaurar("no-existe")


def test_sin_configuracion_no_copia(tmp_path):
    assert Copias(tmp_path).crear() is None and Copias(tmp_path).listar() == []


# ---------- Idiomas ----------

def _campos(texto):
    return {campo for _, campo, _, _ in string.Formatter().parse(texto) if campo}


@pytest.mark.parametrize("codigo", ["ca", "en"])
def test_no_falta_ninguna_traduccion(codigo):
    from herramientas.extraer_textos import textos
    traducciones = idioma.leer(codigo)
    faltan = [t for t in textos() if t not in traducciones]
    assert faltan == [], f"faltan {len(faltan)} en {codigo}.json, p. ej. {faltan[:5]}"


@pytest.mark.parametrize("codigo", ["ca", "en"])
def test_traducciones_con_los_mismos_huecos(codigo):
    for original, traducido in idioma.leer(codigo).items():
        assert _campos(original) == _campos(traducido), original
        assert traducido.strip(), original


def test_tr_y_valores():
    idioma.cargar("en")
    try:
        assert idioma.tr("Ajustes") == "Settings"
        assert idioma.tr("{n} gestos activos", n=3) == "3 active gestures"
        assert idioma.tr("Texto que no existe {n}", n=1) == "Texto que no existe 1"
    finally:
        idioma.cargar("es")
    assert idioma.tr("Ajustes") == "Ajustes"


def test_es_json_esta_al_dia():
    from herramientas.extraer_textos import textos
    es = idioma.leer("es")
    assert set(textos()) <= set(es), "ejecuta: python -m herramientas.extraer_textos --es"
    assert all(k == v for k, v in es.items())


def test_ningun_texto_con_huecos_raros():
    from herramientas.extraer_textos import textos
    for t in textos():
        assert not re.search(r"\{[^a-z}]", t), t   # solo {nombre}, nunca {0} ni {:.1f}
