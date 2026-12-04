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
    assert modo.superposicion.visible() and modo.pedidos[-1] is False   # cristal: sin recorte
    modo.config["modo_pantalla"]["estilo"] = "real"
    modo.opciones_cambiadas()
    assert modo.pedidos[-1] is True
    modo.desactivar()
    assert not modo.superposicion.visible() and modo.pedidos[-1] is False


def test_ocultar_la_mano_no_gasta(modo, monkeypatch):
    from motor import segmentacion
    monkeypatch.setattr(segmentacion, "modelo_listo", lambda: True)
    modo.config["modo_pantalla"]["estilo"] = "real"
    modo.activar()
    assert modo.alternar_mano() is False
    s = modo.superposicion
    assert not s.visible() and not s._temporizador.isActive() and modo.pedidos[-1] is False
    modo.al_esqueletos([{"mano": "derecha", "puntos": [(0.5, 0.5, 0.0)] * 21, "opacidad": 1.0}])
    assert not s.interpolador.animando(10**9)   # oculta: ni siquiera guarda los datos
    assert modo.alternar_mano() is True and s.visible()


def test_calibrar_guarda_la_zona(modo):
    modo.calibrar()
    assert modo.activo and modo.calibrador is not None
    estados = []
    modo.calibracion_cambiada.connect(estados.append)
    # Terminar de calibrar como si la mano hubiera marcado las cuatro esquinas
    modo.calibrador.zona = (0.2, 0.25, 0.8, 0.75)
    modo._fin_calibracion("terminado")
    assert modo.config["modo_pantalla"]["zona"] == [0.2, 0.25, 0.8, 0.75]
    assert estados == ["terminado"] and modo.superposicion.calibracion is None


def test_cancelar_calibracion_deja_la_zona(modo):
    modo.calibrar()
    modo.cancelar_calibracion()
    assert modo.config["modo_pantalla"]["zona"] is None and modo.calibrador is None


def test_pinta_el_puntero_y_la_calibracion_del_pellizco(modo):
    """Pintar el puntero (los tres estados) y la calibración del pellizco no falla."""
    modo.activar()
    s = modo.superposicion
    s.hay_mano, s.cursor = True, (300.0, 200.0)
    for estado, cercania in (("moviendo", 0.0), ("apuntando", 0.7), ("pulsado", 1.0)):
        s.estado, s.cercania = estado, cercania
        if estado == "pulsado":
            s.pellizco()
        s._paso()
        assert all(not v.grab().isNull() for v in s.superposiciones.values())
    modo.calibrar_pellizco()
    assert s.calib_pellizco is not None
    s._paso()
    assert all(not v.grab().isNull() for v in s.superposiciones.values())
    modo.cancelar_calibracion_pellizco()
    assert s.calib_pellizco is None and modo.calibrador_pellizco is None


def test_el_tic_es_corto_y_no_satura():
    from interfaz.sonido import muestras_tic
    muestras = muestras_tic()
    assert 1000 < len(muestras) < 4000
    assert max(abs(m) for m in muestras) <= 32767
