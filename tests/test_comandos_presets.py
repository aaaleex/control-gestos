"""Paleta de comandos y perfiles predefinidos."""
import copy

from nucleo import acciones
from nucleo import config as configuracion
from servicios import comandos, presets


def config():
    return configuracion.completar(copy.deepcopy(configuracion.POR_DEFECTO))


def test_buscar_sin_tildes_ni_mayusculas():
    lista = comandos.construir(config())
    assert comandos.buscar(lista, "APARIENCIA")[0].destino == ("pantalla", "apariencia")
    assert comandos.buscar(lista, "estadisticas")[0].destino == ("pantalla", "estadisticas")
    assert comandos.buscar(lista, "practica")[0].destino == ("pantalla", "practica")


def test_buscar_por_palabras_iniciales_y_gestos():
    lista = comandos.construir(config())
    assert comandos.buscar(lista, "mp")[0].destino == ("pantalla", "pantalla")
    assert ("pantalla", "apariencia") in [c.destino for c in comandos.buscar(lista, "oscuro")]
    assert comandos.buscar(lista, "pulgar arr")[0].destino == ("gesto", "pulgar_arriba")
    assert comandos.buscar(lista, "zzzzqqq") == []
    assert len(comandos.buscar(lista, "")) == 12


def test_pantallas_ocultas_no_aparecen():
    lista = comandos.construir(config(), pantallas_visibles={"inicio"})
    assert [c.destino for c in lista if c.grupo == "Pantallas"] == [("pantalla", "inicio")]


def test_presets_validos():
    c = config()
    ids = {g["id"] for g in c["gestos"]}
    for clave, preset in presets.PRESETS.items():
        assert set(preset["gestos"]) <= ids, clave
        for accion in preset["gestos"].values():
            if accion:
                assert accion["tipo"] in acciones.ACCIONES
                acciones.interpretar_teclas(accion["valor"])   # no lanza


def test_aplicar_preset_no_toca_gestos_propios():
    c = config()
    c["gestos"].append(configuracion.completar_gesto(
        {"id": "mio", "nombre": "Mío", "tipo": "pose", "pose": "OK", "activo": True}))
    activados = presets.aplicar(c, "presentaciones")
    assert "Deslizar a la derecha" in activados
    assert configuracion.buscar_gesto(c, "deslizar_derecha")["accion"]["valor"] == "<right>"
    assert configuracion.buscar_gesto(c, "pulgar_arriba")["activo"] is False
    assert configuracion.buscar_gesto(c, "mio")["activo"] is True


def test_lo_que_se_ve_gana_a_las_claves_ocultas():
    # «vol»: los gestos de volumen (subtítulo visible) antes que «Deshacer» (clave «volver»)
    lista = comandos.construir(config())
    resultado = [c.destino for c in comandos.buscar(lista, "vol")]
    volumen = [d for d in resultado if d in (("gesto", "pulgar_arriba"), ("gesto", "pulgar_abajo"))]
    assert len(volumen) == 2
    assert resultado.index(("orden", "deshacer")) > max(resultado.index(d) for d in volumen)
    assert resultado[:2] == volumen


def test_prefijo_de_palabra_antes_que_trozo_interno():
    titulo = comandos.Comando("Bajar volumen", ("orden", "a"), "", "", "", [])
    interno = comandos.Comando("Revolver", ("orden", "b"), "", "", "", [])
    assert comandos.puntuacion(titulo, "vol") > comandos.puntuacion(interno, "vol") > 0
