"""Pruebas de la configuración: migración desde la v1, valores por defecto y copia de seguridad."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from nucleo import config as configuracion
from motor.camara_hilo import crear_procesador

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
    assert c["version"] == configuracion.VERSION
    assert CONFIG_V1["atajos"].items() <= c["atajos"].items()  # los de la v1, sin cambios
    assert c["camara"]["indice"] == 1
    assert c["interfaz"]["mostrar_camara"] is False
    assert c["deteccion"]["confianza_deteccion"] == 0.7


def test_migracion_conserva_las_secuencias_activas():
    c = configuracion.migrar_v1(CONFIG_V1)
    sec = [(g["desde"], g["hasta"], g["accion"]["tipo"], g["activo"])
           for g in c["gestos"] if g["tipo"] == "secuencia"]
    assert sec == [
        ("Open_Palm", "Closed_Fist", "minimizar_ventanas", True),
        ("Closed_Fist", "Open_Palm", "restaurar_ventanas", True),
    ]
    assert c["gestos"][0]["nombre"] == "Palma abierta → Puño"


def test_migracion_rellena_lo_que_no_existia_en_v1():
    c = configuracion.migrar_v1(CONFIG_V1)
    assert c["camara"]["fps"] == 30
    assert c["interfaz"]["modo"] == "claro" and "tema" not in c["interfaz"]
    assert c["gestos"][0]["mano"] == "cualquiera"


def test_completar_no_pisa_lo_guardado():
    mio = {"id": "victoria", "nombre": "Mi victoria", "tipo": "pose", "pose": "Victory",
           "activo": True, "accion": {"tipo": "silenciar"}}
    c = configuracion.completar({"interfaz": {"modo": "oscuro"}, "gestos": [mio]})
    assert c["interfaz"]["modo"] == "oscuro"
    assert c["interfaz"]["esqueleto"] is True
    victoria = configuracion.buscar_gesto(c, "victoria")
    assert victoria["nombre"] == "Mi victoria" and victoria["accion"] == {"tipo": "silenciar"}
    assert len(c["gestos"]) == len(configuracion.GESTOS_PREDEFINIDOS)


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
    activos = [g["id"] for g in c["gestos"] if g["activo"]]
    assert activos == ["open_palm__closed_fist", "closed_fist__open_palm"]


def test_migracion_no_duplica_palma_puno_y_anade_el_resto_desactivado():
    c = configuracion.migrar_v1(CONFIG_V1)
    ids = [g["id"] for g in c["gestos"]]
    assert len(ids) == len(set(ids)) == len(configuracion.GESTOS_PREDEFINIDOS)
    assert [g["id"] for g in c["gestos"] if g["activo"]] == ids[:2]
    assert all(g["predefinido"] for g in c["gestos"])


def test_migracion_pasa_los_tiempos_a_cada_gesto():
    c = configuracion.migrar_v1(CONFIG_V1)
    assert c["gestos"][0]["tiempo_mantenido"] == 0.1
    assert c["gestos"][0]["pausa"] == 1.5
    assert "pausa_tras_accion" not in c["deteccion"]


def test_todos_los_gestos_predefinidos_son_validos():
    from nucleo import acciones
    for g in configuracion.migrar_v1(CONFIG_V1)["gestos"]:
        assert g["accion"]["tipo"] in acciones.ACCIONES
        assert g["tipo"] in ("pose", "secuencia", "movimiento")
        for pose in (g.get("pose"), g.get("desde"), g.get("hasta")):
            assert pose is None or pose in configuracion.POSES
        if g["tipo"] == "movimiento":  # un deslizamiento no puede tener una acción delicada
            assert g["accion"]["tipo"] not in acciones.DELICADAS


def test_restablecer_conserva_los_gestos_propios_y_las_referencias():
    c = configuracion.migrar_v1(CONFIG_V1)
    lista, deteccion = c["gestos"], c["deteccion"]
    c["interfaz"]["modo"] = "oscuro"
    configuracion.buscar_gesto(c, "victoria")["activo"] = True
    c["gestos"].append(configuracion.completar_gesto(
        {"id": "mio", "nombre": "Mío", "tipo": "pose", "pose": "OK", "activo": True}))
    configuracion.restablecer(c)
    assert c["interfaz"]["modo"] == "auto" and c["camara"]["indice"] == 0
    assert configuracion.buscar_gesto(c, "victoria")["activo"] is False
    mio = configuracion.buscar_gesto(c, "mio")
    assert mio is not None and mio["activo"] is False
    assert c["gestos"] is lista and c["deteccion"] is deteccion  # mismas listas/diccionarios


def test_guardar_separa_las_muestras(tmp_path, monkeypatch):
    datos = tmp_path / "datos"
    monkeypatch.setattr(configuracion, "CARPETA_DATOS", datos)
    monkeypatch.setattr(configuracion, "RUTA_CONFIG", datos / "config.json")
    monkeypatch.setattr(configuracion, "RUTA_PERSONALIZADOS", datos / "personalizados.json")
    c = configuracion.migrar_v1(CONFIG_V1)
    c["gestos"].append(configuracion.completar_gesto(
        {"id": "rock", "nombre": "Rock", "tipo": "pose", "pose": "custom:rock",
         "personalizado": True, "muestras": [[[0.0, 0.0, 0.0]] * 21]}))
    configuracion.guardar(c)
    assert "muestras" not in (datos / "config.json").read_text(encoding="utf-8")
    assert configuracion.buscar_gesto(configuracion.cargar(), "rock")["muestras"] == [[[0.0, 0.0, 0.0]] * 21]


def test_detector_lee_los_gestos_de_la_configuracion():
    c = configuracion.migrar_v1(CONFIG_V1)
    procesador = crear_procesador(c)
    assert procesador.gestos is c["gestos"]  # misma lista: los cambios se aplican al momento
    for detector in procesador.detectores.values():
        assert detector.gestos is c["gestos"]


def test_al_cargar_los_movimientos_del_metodo_antiguo_se_marcan_sin_borrar_muestras(datos_aislados):
    """Gestos de movimiento grabados antes de la forma de la mano: quedan desactivados y
    marcados para regrabarlos, con sus muestras intactas en el archivo."""
    import json
    antiguo = {"id": "viejo", "nombre": "viejo", "tipo": "movimiento", "personalizado": True,
               "activo": True, "accion": {"tipo": "ninguna"}}
    config = configuracion.completar(json.loads(json.dumps(configuracion.POR_DEFECTO)))
    config["gestos"].append(antiguo)
    (datos_aislados / "config.json").write_text(json.dumps(config), encoding="utf-8")
    muestras = {"viejo": {"muestras": [[[0, 0], [1, 0]]], "duracion": 0.9}}
    (datos_aislados / "gestos_personalizados.json").write_text(json.dumps(muestras), encoding="utf-8")

    cargada = configuracion.cargar()
    viejo = configuracion.buscar_gesto(cargada, "viejo")
    assert viejo["metodo_antiguo"] is True and viejo["activo"] is False
    assert viejo["muestras"] == [[[0, 0], [1, 0]]]
    configuracion.guardar(cargada)
    guardadas = json.loads((datos_aislados / "gestos_personalizados.json").read_text(encoding="utf-8"))
    assert guardadas["viejo"]["muestras"] == [[[0, 0], [1, 0]]]   # siguen en el archivo


def test_migracion_v6_separa_los_umbrales():
    """La confianza única de antes pasa a ser la de detección; presencia y seguimiento toman
    los valores recomendados, y aparecen la resolución y el seguimiento estable."""
    c = configuracion.completar({"version": 5, "deteccion": {"confianza_minima": 0.75}, "gestos": []})
    d = c["deteccion"]
    assert "confianza_minima" not in d
    assert d["confianza_deteccion"] == 0.75
    assert d["confianza_presencia"] == 0.5 and d["confianza_seguimiento"] == 0.5
    assert (c["camara"]["ancho"], c["camara"]["alto"]) == (1280, 720)
    assert c["seguimiento"]["rechazar_saltos"] is True


def test_migracion_v7_modo_pantalla_solo_con_la_mano():
    c = configuracion.completar({"version": 6, "gestos": [],
                                 "modo_pantalla": {"opacidad": 0.28, "esqueleto": False, "margen": 0.2}})
    m = c["modo_pantalla"]
    assert m["opacidad"] == 0.9 and "esqueleto" not in m
    assert m["estilo"] == "cristal" and m["margen"] == 0.2 and m["zona"] is None
    assert c["atajos"]["mostrar_mano"] == "<ctrl>+<alt>+o"
