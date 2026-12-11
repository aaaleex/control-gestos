r"""Rutas de recursos y datos: desde el código (carpeta del proyecto) y empaquetado con
PyInstaller (recursos en sys._MEIPASS, datos del usuario en %APPDATA%\control-gestos)."""
import importlib
import sys
from pathlib import Path

import pytest

from nucleo import rutas

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def empaquetado(tmp_path, monkeypatch):
    """Simula el programa instalado: control-gestos.exe con su carpeta _internal."""
    programa = tmp_path / "Programs" / "control-gestos"
    (programa / "_internal").mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(programa / "_internal"), raising=False)
    monkeypatch.setattr(sys, "executable", str(programa / "control-gestos.exe"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    yield importlib.reload(rutas), programa, tmp_path
    monkeypatch.undo()
    importlib.reload(rutas)


def test_desde_el_codigo_todo_en_la_carpeta_del_proyecto():
    assert not rutas.CONGELADO
    assert rutas.RECURSOS == RAIZ
    assert rutas.DATOS == RAIZ / "datos"
    programa, argumentos = rutas.orden_abrir("--reinicio")
    assert programa == sys.executable
    assert argumentos == [str(RAIZ / "main.py"), "--reinicio"]


def test_empaquetado_datos_en_appdata_y_recursos_en_meipass(empaquetado):
    r, programa, tmp = empaquetado
    assert r.CONGELADO
    assert r.RECURSOS == programa / "_internal"
    assert r.CARPETA_PROGRAMA == programa.resolve()
    assert r.DATOS == tmp / "Roaming" / "control-gestos"
    assert not r.DATOS.is_relative_to(programa)   # nunca junto al ejecutable
    assert r.orden_abrir("--reinicio") == (str(programa / "control-gestos.exe"), ["--reinicio"])


def test_la_configuracion_usa_las_rutas():
    from nucleo import config
    assert config.RUTA_MODELO == rutas.RECURSOS / "models" / "gesture_recognizer.task"
