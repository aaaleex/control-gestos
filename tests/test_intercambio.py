"""Pruebas de exportar/importar gestos (incluida la protección frente a archivos raros)."""
import json

import pytest
from utilidades import gesto

import config as configuracion
from intercambio import ErrorImportar, exportar, importar

POSE = [[0.0, 0.0, 0.0]] * 21


def config_nueva():
    return configuracion.completar({"gestos": []})


def mis_gestos():
    rock = gesto("rock", "pose", nombre="Rock", personalizado=True, pose="custom:rock",
                 muestras=[POSE], accion={"tipo": "abrir_web", "valor": "github.com"})
    secuencia = gesto("rock_puno", "secuencia", nombre="Rock y puño", desde="custom:rock",
                      hasta="Closed_Fist", accion={"tipo": "silenciar"})
    return [rock, secuencia]


def test_exportar_e_importar_en_otro_pc():
    datos = json.loads(json.dumps(exportar(mis_gestos())))  # como si pasara por un archivo
    destino = config_nueva()
    importados, descartados = importar(datos, destino)
    assert descartados == 0
    rock, secuencia = importados
    assert rock["muestras"] == [POSE] and rock["pose"] == f"custom:{rock['id']}"
    assert secuencia["desde"] == rock["pose"]  # la secuencia apunta a la pose importada


def test_lo_importado_llega_desactivado_y_lo_que_abre_cosas_para_revisar():
    importados, _ = importar(exportar(mis_gestos()), config_nueva())
    rock, secuencia = importados
    assert not rock["activo"] and not secuencia["activo"]
    assert rock["revisar"] is True        # abre una web
    assert secuencia["revisar"] is False  # silenciar no es peligroso


def test_importar_dos_veces_no_pisa_los_gestos():
    destino = config_nueva()
    importar(exportar(mis_gestos()), destino)
    importar(exportar(mis_gestos()), destino)
    ids = [g["id"] for g in destino["gestos"]]
    assert len(ids) == len(set(ids))
    assert "rock" in ids and "rock_2" in ids


def test_archivo_que_no_es_de_control_gestos():
    with pytest.raises(ErrorImportar):
        importar({"gestos": []}, config_nueva())
    with pytest.raises(ErrorImportar):
        importar([1, 2, 3], config_nueva())


def test_se_descartan_gestos_invalidos():
    datos = exportar(mis_gestos())
    datos["gestos"] += [
        {"nombre": "Sin tipo"},
        {"nombre": "Tipo raro", "tipo": "hackear"},
        {"nombre": "Muestras rotas", "tipo": "pose", "personalizado": True, "muestras": [[1, 2]]},
        {"nombre": "Muestras con texto", "tipo": "pose", "personalizado": True,
         "muestras": [[["a", 0, 0]] * 21]},
        {"nombre": "Pose desconocida", "tipo": "pose", "pose": "Inventada"},
        {"nombre": "Secuencia rota", "tipo": "secuencia", "desde": "custom:no_existe", "hasta": "Closed_Fist"},
        "no soy un gesto",
    ]
    importados, descartados = importar(datos, config_nueva())
    assert len(importados) == 2 and descartados == 7


def test_accion_desconocida_se_cambia_por_ninguna():
    datos = {"formato": "control-gestos", "gestos": [
        {"nombre": "X", "tipo": "pose", "pose": "Victory", "accion": {"tipo": "borrar_disco"}}]}
    (g,), _ = importar(datos, config_nueva())
    assert g["accion"] == {"tipo": "ninguna"}


def test_valores_fuera_de_rango_se_ajustan():
    datos = {"formato": "control-gestos", "gestos": [
        {"nombre": "X", "tipo": "pose", "pose": "Victory", "sensibilidad": 50, "pausa": -3,
         "tiempo_mantenido": float("nan")}]}
    (g,), _ = importar(datos, config_nueva())
    assert g["sensibilidad"] == 0.95 and g["pausa"] == 0.0
    assert g["tiempo_mantenido"] == configuracion.TIEMPO_POR_TIPO["pose"]


def test_movimiento_importado_no_puede_tener_accion_delicada():
    datos = {"formato": "control-gestos", "gestos": [
        {"nombre": "X", "tipo": "movimiento", "movimiento": "derecha", "accion": {"tipo": "bloquear_equipo"}}]}
    (g,), _ = importar(datos, config_nueva())
    assert g["accion"] == {"tipo": "ninguna"}
