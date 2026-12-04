"""Dónde se abre la ventana con distintas distribuciones de pantallas (simuladas)."""
import pytest

from sistema import distribucion as d
from tests.pantallas_simuladas import DOS_APILADAS, TODAS, TRES_HORIZONTAL, UNA


def dentro(rect, pantalla):
    ux, uy, uw, uh = pantalla["util"]
    return rect[0] >= ux and rect[1] >= uy and rect[0] + rect[2] <= ux + uw and rect[1] + rect[3] <= uy + uh


@pytest.mark.parametrize("nombre", list(TODAS))
@pytest.mark.parametrize("modo", ["maximizada", "completa", "recordar"])
def test_sin_nada_guardado_se_abre_en_la_principal_y_dentro(nombre, modo):
    pantallas = TODAS[nombre]
    plan = d.colocar(pantallas, modo, None, (1280, 820))
    principal = d.principal(pantallas)
    assert plan["pantalla"] == principal["nombre"]
    assert dentro(plan["geometria"], principal)
    assert plan["estado"] == ("completa" if modo == "completa" else "maximizada")


def test_la_firma_no_depende_del_orden_y_cambia_con_la_distribucion():
    assert d.firma(TRES_HORIZONTAL) == d.firma(list(reversed(TRES_HORIZONTAL)))
    assert d.firma(DOS_APILADAS) != d.firma(TRES_HORIZONTAL)
    assert d.firma(UNA) != d.firma(UNA[:0] + [dict(UNA[0], escala=1.25)])


def test_recuerda_la_pantalla_de_la_ultima_vez():
    guardado = {"pantalla": "S22D300", "geometria": [100, -1000, 1200, 800], "maximizada": True}
    plan = d.colocar(DOS_APILADAS, "maximizada", guardado)
    assert plan["pantalla"] == "S22D300" and plan["estado"] == "maximizada"
    assert dentro(plan["geometria"], DOS_APILADAS[1])


def test_recordar_tamano_restaura_si_es_valido():
    guardado = {"pantalla": "S22D300", "geometria": [100, -1000, 1200, 800], "maximizada": False}
    plan = d.colocar(DOS_APILADAS, "recordar", guardado)
    assert plan == {"pantalla": "S22D300", "estado": "normal", "geometria": (100, -1000, 1200, 800)}


def test_geometria_de_una_pantalla_que_ya_no_esta_no_se_restaura():
    # Guardada en el monitor de la derecha de las tres; ahora solo hay una pantalla
    guardado = {"pantalla": "DER", "geometria": [2700, 100, 1500, 900], "maximizada": False}
    plan = d.colocar(UNA, "recordar", guardado)
    assert plan["pantalla"] == UNA[0]["nombre"]
    assert plan["estado"] == "maximizada"
    assert dentro(plan["geometria"], UNA[0])


def test_geometria_a_medias_fuera_no_vale():
    # El caso del arranque torcido: 1180 x 780 en (448, 192) de una pantalla de 1536 x 864
    assert not d.geometria_valida((448, 192, 1180, 780), DOS_APILADAS)
    assert d.geometria_valida((100, 20, 1180, 780), DOS_APILADAS)
    assert not d.geometria_valida((0, 0, 200, 100), DOS_APILADAS)   # diminuta


def test_pantalla_de_un_rectangulo():
    assert d.pantalla_de((-1500, 100, 800, 600), TRES_HORIZONTAL)["nombre"] == "IZQ"
    assert d.pantalla_de((2400, 100, 800, 600), TRES_HORIZONTAL)["nombre"] == "DER"   # más en la derecha
    assert d.pantalla_de((9000, 9000, 10, 10), TRES_HORIZONTAL) is None


def test_tamano_minimo_cabe_en_pantallas_pequenas():
    pequena = {"util": (0, 0, 1093, 574)}   # 1366 x 768 al 125 % sin la barra
    ancho, alto = d.tamano_minimo(pequena, (960, 640))
    assert ancho <= 1093 * 0.9 and alto <= 574 * 0.9
    assert d.tamano_minimo({"util": (0, 0, 2560, 1400)}, (960, 640)) == (960, 640)


@pytest.mark.parametrize("nombre", list(TODAS))
def test_cualquier_guardado_acaba_dentro_de_alguna_pantalla(nombre):
    pantallas = TODAS[nombre]
    raros = [None, {}, {"pantalla": "NO_EXISTE"}, {"pantalla": "IZQ", "geometria": [-5000, -5000, 900, 700]},
             {"geometria": [0, 0, 99999, 99999]}, {"geometria": [1, 2]}]
    for guardado in raros:
        for modo in ("maximizada", "completa", "recordar"):
            plan = d.colocar(pantallas, modo, guardado)
            pantalla = d.por_nombre(pantallas, plan["pantalla"])
            assert pantalla is not None and dentro(plan["geometria"], pantalla)
