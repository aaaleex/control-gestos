"""Editor «Liquid Glass» de Ajustes: un único tema que llega a la mano, el puntero y la
interfaz (Qt sin ventanas: plataforma «offscreen»; la vista previa no usa la GPU)."""
import copy
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from nucleo import config as configuracion  # noqa: E402
from nucleo import tema_cristal as tc  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def editor(app):
    from interfaz.pantallas.editor_cristal import EditorCristal
    from interfaz.tema.estado import TEMA
    cfg = copy.deepcopy(configuracion.POR_DEFECTO)
    TEMA.configurar(cfg["interfaz"])
    e = EditorCristal(cfg)
    e.senales = []
    for nombre in ("cambiado", "aplicar", "mano_cambiada"):
        getattr(e, nombre).connect(lambda n=nombre: e.senales.append(n))
    return e


def test_elegir_un_preset_cambia_el_material_y_guarda_los_colores_propios(editor):
    editor.material["color_puntero"] = "#123456"
    editor._elegir_preset(editor.presets.findText("Ámbar"))
    assert editor.material["tinte"] == tc.PRESETS["Ámbar"]["tinte"]
    assert editor.material["color_puntero"] == "#123456"           # se conserva
    assert editor.config["modo_pantalla"]["puntero"]["color"] == "#123456"
    assert {"cambiado", "mano_cambiada"} <= set(editor.senales)


def test_un_deslizador_cambia_el_tema_al_momento(editor):
    editor.deslizadores["desenfoque"].cambiado.emit(0.9)
    assert editor.material["desenfoque"] == 0.9
    assert editor.config["cristal"]["preset"] == ""                # ya es «Personalizado»
    assert editor.presets.currentText() == "Personalizado"


def test_el_color_de_la_interfaz_aplica_el_tema(editor):
    editor._poner_color("color_interfaz", "#ff00aa")
    assert editor.config["interfaz"]["color_propio"] == "#ff00aa"
    assert "aplicar" in editor.senales


def test_transparencia_reducida_desde_el_editor(editor):
    editor.reducida.setChecked(True)
    assert editor.config["interfaz"]["transparencia_reducida"] is True
    assert "aplicar" in editor.senales


def test_restablecer_vuelve_al_preset_por_defecto(editor):
    editor._poner("especular", 0.0)
    editor._restablecer()
    assert editor.material == tc.con_preset(tc.PRESET_POR_DEFECTO)


def test_sin_gpu_la_vista_previa_lo_explica(editor):
    assert editor.vista.efecto is None
    assert editor.vista.findChild(QLabel) is not None


def test_columnas_no_cortan_paneles_anchos(app):
    from PySide6.QtWidgets import QWidget
    from interfaz.componentes.formulario import Columnas
    columnas = Columnas()
    ancho = QWidget()
    ancho.setMinimumWidth(700)
    columnas.addWidget(ancho)
    columnas.addWidget(QWidget())
    columnas.resize(1000, 600)
    columnas._colocar(forzar=True)
    assert columnas.dos is False                                    # 2 × 700 no cabe en 1000
    columnas.resize(1600, 600)
    columnas._colocar(forzar=True)
    assert columnas.dos is True


# ---------- Barra de estado ----------

def test_barra_de_estado(app):
    from interfaz.componentes.barra_estado import BarraEstado, estado_camara
    assert estado_camara("apagada")[0] == "camera-off"
    assert estado_camara("activa", 29.6)[1] == "En vivo · 30 fps"
    assert estado_camara("activa", 29.6)[3] == "chip_vivo"
    assert estado_camara("pausada")[:2] == ("camera-off", "Pausado")
    assert estado_camara("error")[0] == "triangle-alert"
    barra = BarraEstado()
    barra.poner_camara("iniciando")
    assert "…" in barra.chip_camara.text()
    barra.poner_fps(30)                       # aún no está activa: no cambia
    assert "…" in barra.chip_camara.text()
    barra.poner_camara("activa")
    barra.poner_fps(24.2)
    assert barra.chip_camara.text().strip() == "En vivo · 24 fps"   # (el botón añade un espacio junto al icono)
    assert barra.chip_camara.objectName() == "chip_vivo"
    barra.poner_camara("pausada")
    assert barra.chip_camara.text().strip() == "Pausado" and barra.chip_camara.objectName() == "chip_estado"
    barra.poner_captura(True)
    assert not barra.chip_captura.isHidden()
    destinos = []
    barra.ir_a.connect(destinos.append)
    barra.chip_captura.click()
    assert destinos == ["ajustes"]
