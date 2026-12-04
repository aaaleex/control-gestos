"""Modo pantalla solo con la mano: qué se muestra, qué se pide al hilo de la cámara y la
calibración (con Qt sin ventanas de verdad: plataforma «offscreen»)."""
import copy
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from interfaz.modo_pantalla import ModoPantalla  # noqa: E402
from nucleo import config as configuracion  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def modo(app):
    m = ModoPantalla(copy.deepcopy(configuracion.POR_DEFECTO))
    m.pedidos = []
    m.recorte_pedido.connect(m.pedidos.append)
    yield m
    m.desactivar()


def test_sin_recorte_salvo_con_la_mano_real(modo, monkeypatch):
    from motor import segmentacion
    monkeypatch.setattr(segmentacion, "modelo_listo", lambda: False)
    modo.config["modo_pantalla"]["estilo"] = "real"
    modo.activar()
    assert modo.pedidos[-1] is False          # sin el modelo, nada de recortar
    monkeypatch.setattr(segmentacion, "modelo_listo", lambda: True)
    modo.config["modo_pantalla"]["estilo"] = "cristal"
    modo.opciones_cambiadas()
    assert modo.superposicion.isVisible() and modo.pedidos[-1] is False   # cristal: sin recorte
    modo.config["modo_pantalla"]["estilo"] = "real"
    modo.opciones_cambiadas()
    assert modo.pedidos[-1] is True
    modo.desactivar()
    assert not modo.superposicion.isVisible() and modo.pedidos[-1] is False


def test_ocultar_la_mano_no_gasta(modo, monkeypatch):
    from motor import segmentacion
    monkeypatch.setattr(segmentacion, "modelo_listo", lambda: True)
    modo.config["modo_pantalla"]["estilo"] = "real"
    modo.activar()
    assert modo.alternar_mano() is False
    s = modo.superposicion
    assert not s.isVisible() and not s._temporizador.isActive() and modo.pedidos[-1] is False
    modo.al_esqueletos([{"mano": "derecha", "puntos": [(0.5, 0.5, 0.0)] * 21, "opacidad": 1.0}])
    assert not s.interpolador.animando(10**9)   # oculta: ni siquiera guarda los datos
    assert modo.alternar_mano() is True and s.isVisible()


def test_calibrar_guarda_la_zona(modo):
    modo.calibrar()
    assert modo.activo and modo.calibrador is not None
    estados = []
    modo.calibracion_cambiada.connect(estados.append)
    # Terminar de calibrar como si la mano hubiera marcado las dos esquinas
    modo.calibrador.zona = (0.2, 0.25, 0.8, 0.75)
    modo._fin_calibracion("terminado")
    assert modo.config["modo_pantalla"]["zona"] == [0.2, 0.25, 0.8, 0.75]
    assert estados == ["terminado"] and modo.superposicion.calibracion is None


def test_cancelar_calibracion_deja_la_zona(modo):
    modo.calibrar()
    modo.cancelar_calibracion()
    assert modo.config["modo_pantalla"]["zona"] is None and modo.calibrador is None
