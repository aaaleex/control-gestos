"""Pruebas de la configuración: migración desde la v1, valores por defecto y copia de seguridad."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import config as configuracion
from motor.camara_hilo import crear_detector

# El config.json de la versión 1 tal como estaba
CONFIG_V1 = {
    "atajos": {"activar_desactivar": "<ctrl>+<alt>+g", "salir": "<ctrl>+<alt>+q"},
    "camara": 1,
    "vista_previa": False,
    "confianza_minima": 0.7,
    "tiempos": {"tiempo_estable": 0.1, "tiempo_max_cambio": 1.0,
                "pausa_tras_accion": 1.5, "tiempo_sin_mano": 0.3},
    "secuencias": [
        {"desde": "Open_Palm", "hasta": "Closed_Fist", "accion": "minimizar_ventanas"},
        {"desde": "Closed_Fist", "hasta": "Open_Palm", "accion": "restaurar_ventanas"},
    ],
}


def test_migracion_conserva_los_ajustes():
    c = configuracion.migrar_v1(CONFIG_V1)
    assert c["version"] == 2
    assert c["atajos"] == CONFIG_V1["atajos"]
    assert c["camara"]["indice"] == 1
    assert c["interfaz"]["mostrar_camara"] is False
    assert c["deteccion"]["confianza_minima"] == 0.7
    assert c["deteccion"]["pausa_tras_accion"] == 1.5


def test_migracion_conserva_las_secuencias_activas():
    c = configuracion.migrar_v1(CONFIG_V1)
    sec = [(g["desde"], g["hasta"], g["accion"]["tipo"], g["activo"]) for g in c["gestos"]]
    assert sec == [
        ("Open_Palm", "Closed_Fist", "minimizar_ventanas", True),
        ("Closed_Fist", "Open_Palm", "restaurar_ventanas", True),
    ]
    assert c["gestos"][0]["nombre"] == "Palma abierta → Puño"


def test_migracion_rellena_lo_que_no_existia_en_v1():
    c = configuracion.migrar_v1(CONFIG_V1)
    assert c["camara"]["fps"] == 30
    assert c["interfaz"]["tema"] == "oscuro"
    assert c["gestos"][0]["mano"] == "cualquiera"


def test_completar_no_pisa_lo_guardado():
    c = configuracion.completar({"interfaz": {"tema": "claro"}, "gestos": []})
    assert c["interfaz"]["tema"] == "claro"
    assert c["interfaz"]["esqueleto"] is True
    assert c["gestos"] == []


def test_cargar_migra_y_hace_copia_de_seguridad(tmp_path, monkeypatch):
    datos = tmp_path / "datos"
    v1 = tmp_path / "config.json"
    v1.write_text(json.dumps(CONFIG_V1), encoding="utf-8")
    monkeypatch.setattr(configuracion, "CARPETA_DATOS", datos)
    monkeypatch.setattr(configuracion, "RUTA_CONFIG", datos / "config.json")
    monkeypatch.setattr(configuracion, "RUTA_CONFIG_V1", v1)
    monkeypatch.setattr(configuracion, "RUTA_COPIA_V1", datos / "copia.json")

    c = configuracion.cargar()

    assert json.loads((datos / "copia.json").read_text(encoding="utf-8")) == CONFIG_V1
    assert json.loads((datos / "config.json").read_text(encoding="utf-8")) == c
    assert not v1.exists()
    assert configuracion.cargar() == c  # la segunda vez lee el nuevo sin volver a migrar


def test_cargar_sin_nada_crea_los_valores_por_defecto(tmp_path, monkeypatch):
    datos = tmp_path / "datos"
    monkeypatch.setattr(configuracion, "CARPETA_DATOS", datos)
    monkeypatch.setattr(configuracion, "RUTA_CONFIG", datos / "config.json")
    monkeypatch.setattr(configuracion, "RUTA_CONFIG_V1", tmp_path / "no_existe.json")
    c = configuracion.cargar()
    assert [g["id"] for g in c["gestos"]] == ["palma_puno", "puno_palma"]


def test_detector_solo_usa_gestos_activos():
    c = configuracion.migrar_v1(CONFIG_V1)
    c["gestos"][1]["activo"] = False
    detector = crear_detector(c)
    assert list(detector.secuencias) == [("Open_Palm", "Closed_Fist")]
