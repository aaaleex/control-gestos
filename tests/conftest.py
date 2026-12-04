"""Configuración común de las pruebas.

Ninguna prueba debe tocar los datos reales del usuario (datos/). Antes, dos pruebas de
config redirigían config.json a una carpeta temporal pero no el archivo de muestras, y
guardar() dejaba datos/gestos_personalizados.json vacío ("{}"). Aquí se redirigen TODAS
las rutas de datos a una carpeta temporal en cada prueba (las pruebas pueden cambiarlas
después a su gusto).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from nucleo import config as configuracion
@pytest.fixture(autouse=True)
def datos_aislados(tmp_path, monkeypatch):
    datos = tmp_path / "datos_aislados"
    datos.mkdir()
    for nombre, ruta in (("CARPETA_DATOS", datos), ("RUTA_CONFIG", datos / "config.json"),
                         ("RUTA_CONFIG_V1", tmp_path / "config_v1_no_existe.json"),
                         ("RUTA_COPIA_V1", datos / "config_v1_copia_seguridad.json"),
                         ("RUTA_COPIA_V4", datos / "config_v4_copia_seguridad.json"),
                         ("RUTA_ESTADISTICAS", datos / "estadisticas.json"),
                         ("RUTA_PERSONALIZADOS", datos / "gestos_personalizados.json")):
        monkeypatch.setattr(configuracion, nombre, ruta)
    return datos
