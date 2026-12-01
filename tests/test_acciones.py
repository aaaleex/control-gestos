"""Pruebas del catálogo de acciones (sin ejecutar nada que toque el sistema)."""
import utilidades  # noqa: F401  (añade la carpeta del proyecto al path)

import pytest
from pynput.keyboard import Key, KeyCode

import acciones


def test_las_acciones_delicadas():
    assert acciones.DELICADAS == {"cerrar_ventana", "bloquear_equipo", "suspender_equipo",
                                  "ejecutar_comando"}


def test_las_que_abren_cosas_o_pulsan_teclas_se_revisan_al_importar():
    revisar = {t for t, a in acciones.ACCIONES.items() if a["revisar_al_importar"]}
    assert revisar == {"abrir_programa", "abrir_carpeta", "abrir_web", "pulsar_atajo",
                       "escribir_texto", "ejecutar_comando"}


def test_hay_muchas_acciones_y_todas_estan_bien_definidas():
    assert len(acciones.ACCIONES) >= 50
    for tipo, datos in acciones.ACCIONES.items():
        assert datos["nombre"] and datos["grupo"] in acciones.GRUPOS and callable(datos["funcion"])
        if datos["parametro"]:
            assert datos["parametro"]["tipo"] in ("teclas", "texto", "programa", "carpeta",
                                                  "web", "comando", "numero")


def test_accion_sin_configurar_no_se_ejecuta():
    assert acciones.ejecutar({"tipo": "abrir_web"}).startswith("Falta configurar")
    assert acciones.ejecutar({"tipo": "pulsar_atajo", "valor": "  "}).startswith("Falta configurar")


def test_accion_desconocida_no_falla():
    assert "desconocida" in acciones.ejecutar({"tipo": "no_existe"})


def test_un_error_en_la_accion_no_tumba_el_programa():
    texto = acciones.ejecutar({"tipo": "pulsar_atajo", "valor": "<ctrl>+<tecla_inventada>"})
    assert texto.startswith("Error")


def test_abrir_algo_que_no_existe_avisa():
    assert acciones.ejecutar({"tipo": "abrir_programa", "valor": r"C:\no\existe.exe"}).startswith("No encuentro")


def test_restaurar_no_hace_nada_si_no_se_minimizo():
    acciones._ventanas_minimizadas = False
    assert acciones.ejecutar({"tipo": "restaurar_ventanas"}) is None


def test_nombre_de_la_accion_incluye_su_valor():
    assert acciones.nombre_accion({"tipo": "abrir_web", "valor": "github.com"}) == "Abrir una web: github.com"
    juego = {"tipo": "abrir_programa", "valor": "steam://rungameid/1", "nombre": "Portal"}
    assert acciones.nombre_accion(juego) == "Abrir un programa o juego: Portal"
    teclas = {"tipo": "pulsar_atajo", "valor": "<ctrl>+<shift>+t"}
    assert acciones.nombre_accion(teclas) == "Pulsar una combinación de teclas: Ctrl + Mayús + T"


# ---------- Teclas ----------

def test_interpretar_teclas():
    assert acciones.interpretar_teclas("<ctrl>+<shift>+t") == [Key.ctrl, Key.shift, KeyCode.from_vk(ord("T"))]
    assert acciones.interpretar_teclas("<win>+<left>") == [Key.cmd, Key.left]
    assert acciones.interpretar_teclas("<f5>") == [Key.f5]
    assert acciones.interpretar_teclas("<media_play_pause>") == [Key.media_play_pause]
    assert acciones.interpretar_teclas("<ctrl>++") == [Key.ctrl, KeyCode.from_char("+")]
    assert acciones.interpretar_teclas("<ctrl>+-") == [Key.ctrl, KeyCode.from_char("-")]


def test_teclas_invalidas():
    with pytest.raises(ValueError):
        acciones.interpretar_teclas("")
    with pytest.raises(ValueError):
        acciones.interpretar_teclas("<ctrl>+<nada>")


def test_teclas_legibles():
    assert acciones.legible_teclas("<ctrl>+<shift>+t") == "Ctrl + Mayús + T"
    assert acciones.legible_teclas("<cmd>+<left>") == "Win + ←"
    assert acciones.legible_teclas("<ctrl>++") == "Ctrl + +"
    assert acciones.legible_teclas("<f11>") == "F11"


def test_todas_las_combinaciones_fijas_son_validas():
    # Si alguna estuviera mal escrita, fallaría al crear el catálogo; aquí se comprueba su texto
    for tipo, datos in acciones.ACCIONES.items():
        if datos["descripcion"].startswith("Pulsa "):
            assert "<" not in datos["descripcion"], tipo
