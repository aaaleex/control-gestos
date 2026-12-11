"""El logo es uno solo: los PNG de la app, el .ico y los iconos de la web salen de
packaging/icono/logo.svg (packaging/generar_icono.py) y tienen que estar al día."""
import importlib.util
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from interfaz.tema import logo  # noqa: E402


def _generador():
    spec = importlib.util.spec_from_file_location("generar_icono", RAIZ / "packaging" / "generar_icono.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_svg_maestro_tiene_las_partes_que_ajusta_el_generador():
    raiz = ET.parse(RAIZ / "packaging" / "icono" / "logo.svg").getroot()
    ids = {e.get("id") for e in raiz.iter()}
    assert {"fondo", "contorno", "mano", "dedos", "yemas"} <= ids


def test_hay_png_de_todos_los_tamanos():
    for lado in logo.TAMANOS_ICONO:
        assert (logo.CARPETA / f"logo-{lado}.png").exists()
    for estado in logo.ESTADOS_CON_INSIGNIA:
        for lado in logo.TAMANOS_BANDEJA:
            assert (logo.CARPETA / f"bandeja-{estado}-{lado}.png").exists()
    assert (logo.CARPETA / "icono.ico").exists()


def test_el_favicon_de_la_web_es_el_del_svg_maestro():
    """Si alguien cambia el SVG y no regenera, la web y la app dejarían de coincidir."""
    g = _generador()
    esperado = g.svg_compacto(g.svg_para(32)) + "\n"
    assert (RAIZ / "web" / "favicon.svg").read_text(encoding="utf-8") == esperado


def test_ico_con_todos_los_tamanos():
    from PIL import Image
    tamanos = Image.open(RAIZ / "packaging" / "icono.ico").ico.sizes()
    assert {(t, t) for t in (16, 24, 32, 48, 256)} <= tamanos


def test_iconos_de_qt():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    assert not logo.icono_logo().isNull()
    for estado in ("activo", "pausado", "apagado"):
        assert not logo.icono_bandeja(estado).isNull()
    assert logo.imagen_logo(56).width() == 56
    assert logo.pixmap_logo(20, 1.5).width() == 30


@pytest.mark.skipif(sys.platform != "win32", reason="accesos directos de Windows")
def test_accesos_directos_llevan_el_id_de_la_app(tmp_path):
    import pythoncom
    pythoncom.CoInitialize()   # alguna prueba anterior puede haberlo cerrado en este hilo
    from sistema import inicio_windows
    ruta = tmp_path / "prueba.lnk"
    inicio_windows._crear(ruta, "main.py", "prueba")
    assert inicio_windows.leer_id_aplicacion(ruta) == inicio_windows.ID_APLICACION
