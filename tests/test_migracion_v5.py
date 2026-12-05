"""Migración de la configuración a la versión 5 (rediseño Liquid Glass): no se pierde nada."""
import copy
import json

from nucleo import config as configuracion
def config_v4(**interfaz):
    """Una configuración de la versión 4 tal como se guardaba."""
    c = configuracion.completar(copy.deepcopy(configuracion.POR_DEFECTO))
    c["version"] = 4
    for clave in ("modo", "paleta", "color_propio", "transparencia_reducida", "animaciones",
                  "fondo_animado", "efectos_avanzados", "fondo_sistema"):
        c["interfaz"].pop(clave)
    c["interfaz"].update({"tema": "cristal", "color": "#0a84ff"}, **interfaz)
    return c


def test_tema_cristal_pasa_a_modo_claro_con_paleta():
    c = configuracion.completar(config_v4())
    i = c["interfaz"]
    assert c["version"] == configuracion.VERSION
    assert "tema" not in i
    assert (i["modo"], i["transparencia_reducida"], i["color_propio"]) == ("claro", False, "")
    # Desde la versión 10, el aspecto por defecto es Grafito (con su color)
    assert (i["direccion"], i["paleta"]) == ("grafito", "Grafito")


def test_temas_solidos_pasan_a_transparencia_reducida():
    i = configuracion.completar(config_v4(tema="oscuro"))["interfaz"]
    assert (i["modo"], i["transparencia_reducida"]) == ("oscuro", True)
    i = configuracion.completar(config_v4(tema="cristal_oscuro"))["interfaz"]
    assert (i["modo"], i["transparencia_reducida"]) == ("oscuro", False)


def test_color_elegido_a_mano_se_conserva():
    i = configuracion.completar(config_v4(color="#FF9F43"))["interfaz"]
    assert i["color_propio"] == "#ff9f43"
    assert i["color"] == "#FF9F43"   # el color en uso sigue siendo válido para el esqueleto


def test_color_de_una_paleta_pasa_a_esa_paleta():
    i = configuracion.completar(config_v4(color="#8e5cf7"))["interfaz"]
    assert (i["paleta"], i["color_propio"]) == ("Lavanda", "")


def test_el_resto_de_la_configuracion_no_cambia():
    antes = config_v4(posicion_aviso="abajo_izquierda", mostrar_camara=False)
    antes["atajos"]["salir"] = "<ctrl>+<shift>+x"
    antes["gestos"][0]["activo"] = False
    despues = configuracion.completar(copy.deepcopy(antes))
    assert despues["atajos"] == antes["atajos"]
    assert despues["gestos"] == antes["gestos"]
    assert despues["interfaz"]["posicion_aviso"] == "abajo_izquierda"
    assert despues["interfaz"]["mostrar_camara"] is False


def test_al_cargar_se_guarda_copia_intacta(tmp_path, monkeypatch):
    datos = tmp_path / "datos"
    datos.mkdir()
    for nombre, ruta in (("CARPETA_DATOS", datos), ("RUTA_CONFIG", datos / "config.json"),
                         ("RUTA_PERSONALIZADOS", datos / "p.json"), ("RUTA_COPIA_V4", datos / "copia.json"),
                         ("RUTA_CONFIG_V1", tmp_path / "no_existe.json")):
        monkeypatch.setattr(configuracion, nombre, ruta)
    original = config_v4(color="#ff9f43")
    (datos / "config.json").write_text(json.dumps(original), encoding="utf-8")
    c = configuracion.cargar()
    assert c["version"] == configuracion.VERSION and c["interfaz"]["color_propio"] == "#ff9f43"
    assert json.loads((datos / "copia.json").read_text(encoding="utf-8")) == original
    assert json.loads((datos / "config.json").read_text(encoding="utf-8"))["version"] == configuracion.VERSION
