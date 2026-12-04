"""Pruebas de exportar/importar gestos (incluida la protección frente a archivos raros)."""
import json

import pytest
from utilidades import gesto

from nucleo import config as configuracion
from nucleo.intercambio import ErrorImportar, exportar, importar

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


def test_exportar_e_importar_un_gesto_con_accion_propia():
    propia = {"id": "musica", "nombre": "Modo música",
              "pasos": [{"tipo": "abrir_web", "valor": "open.spotify.com"}, {"tipo": "esperar", "valor": "3"},
                        {"tipo": "reproducir_pausar"}]}
    g = gesto("v", "pose", nombre="Victoria música", pose="Victory", accion={"tipo": "mi_accion", "valor": "musica"})
    otra = {"id": "sin_usar", "nombre": "No usada", "pasos": []}
    datos = json.loads(json.dumps(exportar([g], [propia, otra])))
    assert [a["id"] for a in datos["acciones_propias"]] == ["musica"]  # solo las que se usan

    destino = config_nueva()
    destino["acciones_propias"] = [{"id": "musica", "nombre": "Ya existía", "pasos": []}]
    (importado,), _ = importar(datos, destino)
    nueva = destino["acciones_propias"][-1]
    assert nueva["nombre"] == "Modo música" and nueva["id"] != "musica"  # no pisa la que ya había
    assert importado["accion"] == {"tipo": "mi_accion", "valor": nueva["id"]}
    assert importado["revisar"] is True  # uno de sus pasos abre una web


def test_pasos_peligrosos_o_raros_de_una_accion_propia_importada():
    datos = {"formato": "control-gestos", "gestos": [], "acciones_propias": [
        {"id": "x", "nombre": "X", "pasos": [{"tipo": "borrar_disco"}, {"tipo": "mi_accion", "valor": "x"},
                                            {"tipo": "esperar", "valor": "1"}]}]}
    destino = config_nueva()
    importar(datos, destino)
    pasos = destino["acciones_propias"][0]["pasos"]
    assert [p["tipo"] for p in pasos] == ["ninguna", "ninguna", "esperar"]


def test_gesto_con_accion_propia_que_no_viene_en_el_archivo():
    datos = {"formato": "control-gestos", "gestos": [
        {"nombre": "X", "tipo": "pose", "pose": "Victory", "accion": {"tipo": "mi_accion", "valor": "no_esta"}}]}
    (g,), _ = importar(datos, config_nueva())
    assert g["accion"] == {"tipo": "ninguna"}


def test_movimiento_importado_no_puede_tener_accion_delicada():
    datos = {"formato": "control-gestos", "gestos": [
        {"nombre": "X", "tipo": "movimiento", "movimiento": "derecha", "accion": {"tipo": "bloquear_equipo"}}]}
    (g,), _ = importar(datos, config_nueva())
    assert g["accion"] == {"tipo": "ninguna"}


# ---------- Movimientos con forma de la mano ----------

MOVIMIENTO_NUEVO = {"recorrido": [[0.0, 0.0], [1.0, 0.0]], "formas": [[[0.0, 0.0, 0.0]] * 21] * 3}


def test_exportar_e_importar_un_movimiento_con_forma():
    g = gesto("barrido", "movimiento", personalizado=True, muestras=[MOVIMIENTO_NUEVO] * 5,
              duracion=0.8, umbral_forma=0.6, umbral_recorrido=0.55)
    (importado,), descartados = importar(exportar([g]), config_nueva())
    assert descartados == 0
    assert importado["muestras"] == [MOVIMIENTO_NUEVO] * 5
    assert importado["umbral_forma"] == 0.6 and importado["umbral_recorrido"] == 0.55
    assert not importado["metodo_antiguo"]


def test_un_movimiento_del_metodo_antiguo_se_importa_marcado():
    g = gesto("viejo", "movimiento", personalizado=True, muestras=[[[0, 0], [1, 0]]], duracion=0.8)
    (importado,), _ = importar(exportar([g]), config_nueva())
    assert importado["metodo_antiguo"] and not importado["activo"]
    assert importado["muestras"] == [[[0.0, 0.0], [1.0, 0.0]]]


def test_muestras_de_movimiento_con_forma_rotas_se_descartan():
    rotas = [{"recorrido": [[0, 0], [1, 0]], "formas": [[[0, 0]] * 21]},          # puntos 2D
             {"recorrido": [[0, 0], [1, 0]], "formas": [[[0, 0, 0]] * 20]},       # 20 puntos
             {"recorrido": [[0, 0], [1, 0]], "formas": [], },                      # sin formas
             {"recorrido": [[0, 0], [1, 0]], "formas": [[[0, 0, 0]] * 21], "x": 1}]  # campo extra
    datos = {"formato": "control-gestos", "version": 1,
             "gestos": [{"nombre": f"r{i}", "tipo": "movimiento", "personalizado": True, "muestras": [m]}
                        for i, m in enumerate(rotas)]}
    importados, descartados = importar(datos, config_nueva())
    assert importados == [] and descartados == len(rotas)
