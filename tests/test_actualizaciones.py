"""Buscar actualizaciones: qué versión cuenta como nueva y qué se envía (nada)."""
import io
import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from nucleo import config  # noqa: E402
from servicios import actualizaciones as act  # noqa: E402

DATOS = {"versiones": [
    {"version": "2.2.0-beta.1", "canal": "beta", "fecha": "2026-12-20"},
    {"version": "2.1.0", "canal": "estable", "fecha": "2026-12-10"},
    {"version": "2.0.0", "canal": "estable", "fecha": "2026-12-05"},
    {"version": "basura", "canal": "estable"},
]}


@pytest.mark.parametrize("actual,esperada", [
    ("2.0.0", "2.1.0"),               # estable: solo estables
    ("2.1.0", None),                  # ya es la última estable
    ("2.1.0-beta.3", "2.2.0-beta.1"),  # beta: también betas
    ("2.2.0-beta.1", None),
    ("no-version", None),
])
def test_mas_nueva(actual, esperada):
    nueva = act.mas_nueva(actual, DATOS)
    assert (nueva or {}).get("version") == esperada


def test_vacio_o_raro_no_avisa():
    assert act.mas_nueva("2.0.0", {"versiones": []}) is None
    assert act.mas_nueva("2.0.0", {}) is None


class Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_solo_pide_versiones_json_sin_datos_del_usuario():
    peticiones = []

    def abrir(peticion, timeout):
        peticiones.append(peticion)
        return Respuesta(json.dumps(DATOS).encode())

    assert act.descargar_versiones(abrir) == DATOS
    (p,) = peticiones
    assert p.full_url == "https://control-gestos.vercel.app/versiones.json"   # sin parámetros
    assert p.get_method() == "GET" and p.data is None
    cabeceras = {k.lower(): v for k, v in p.header_items()}
    assert cabeceras["user-agent"] == "control-gestos"   # sin versión ni identificadores
    assert "cookie" not in cabeceras and "authorization" not in cabeceras


def test_formato_incorrecto():
    with pytest.raises(ValueError):
        act.descargar_versiones(lambda p, timeout: Respuesta(b'{"hola": 1}'))


def test_el_hilo_avisa_sin_bloquear():
    app = QApplication.instance() or QApplication([])
    resultados = []
    hilo = act.BuscadorActualizaciones("2.0.0", descargar=lambda: DATOS)
    hilo.encontrada.connect(resultados.append)
    hilo.start()
    assert hilo.wait(5000)
    app.processEvents()
    assert resultados and resultados[0]["version"] == "2.1.0"

    errores = []
    fallo = act.BuscadorActualizaciones("2.0.0", descargar=lambda: (_ for _ in ()).throw(OSError("sin red")))
    fallo.fallo.connect(errores.append)
    fallo.start()
    assert fallo.wait(5000)
    app.processEvents()
    assert errores == ["sin red"]


def test_apagado_por_defecto():
    assert config.POR_DEFECTO["actualizaciones"]["avisar"] is False


def test_ajustes_muestra_version_y_casilla_apagada():
    import copy
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interfaz.pantallas.ajustes import PantallaAjustes
    from version import __version__
    c = config.completar(copy.deepcopy(config.POR_DEFECTO))
    pantalla = PantallaAjustes(c, lambda: False)
    assert pantalla.texto_version.text() == f"Versión {__version__}"
    assert not pantalla.avisar_actualizaciones.isChecked()
    assert pantalla.boton_web.isHidden()
    cambios = []
    pantalla.cambiado.connect(lambda: cambios.append(1))
    pantalla.avisar_actualizaciones.setChecked(True)
    assert c["actualizaciones"]["avisar"] is True and cambios
    pantalla._actualizacion_encontrada({"version": "9.0.0", "fecha": "2027-01-01"})
    assert not pantalla.boton_web.isHidden()
    assert "9.0.0" in pantalla.texto_actualizar.text()
