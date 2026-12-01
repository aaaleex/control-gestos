"""Pruebas del catálogo de acciones (sin ejecutar nada que toque el sistema)."""
import utilidades  # noqa: F401  (añade la carpeta del proyecto al path)

import acciones


def test_las_acciones_delicadas_son_cerrar_y_bloquear():
    assert acciones.DELICADAS == {"cerrar_ventana", "bloquear_equipo"}


def test_las_que_abren_cosas_o_pulsan_teclas_se_revisan_al_importar():
    revisar = {t for t, a in acciones.ACCIONES.items() if a["revisar_al_importar"]}
    assert revisar == {"abrir_programa", "abrir_carpeta", "abrir_web", "pulsar_atajo"}


def test_accion_sin_configurar_no_se_ejecuta():
    assert acciones.ejecutar({"tipo": "abrir_web"}).startswith("Falta configurar")
    assert acciones.ejecutar({"tipo": "abrir_programa", "valor": ""}).startswith("Falta configurar")


def test_accion_desconocida_no_falla():
    assert "desconocida" in acciones.ejecutar({"tipo": "no_existe"})


def test_un_error_en_la_accion_no_tumba_el_programa():
    texto = acciones.ejecutar({"tipo": "pulsar_atajo", "valor": "<ctrl>+<alt>"})  # atajo inválido
    assert texto.startswith("Error")


def test_restaurar_no_hace_nada_si_no_se_minimizo():
    acciones._ventanas_minimizadas = False
    assert acciones.ejecutar({"tipo": "restaurar_ventanas"}) is None


def test_nombre_de_la_accion_incluye_su_valor():
    assert acciones.nombre_accion({"tipo": "abrir_web", "valor": "github.com"}) == "Abrir una web: github.com"
