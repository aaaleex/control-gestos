"""Modo pantalla con varios monitores (simulados): lienzo sin huecos, modos de mapeo,
tamaño fijo de la mano y cambio de monitor en el modo «seguir»."""
import pytest

from motor import escritorio as e
from motor.poses_sinteticas import lectura
from tests.pantallas_simuladas import TODAS


def monitores(nombre):
    """Las pantallas simuladas en píxeles reales (como las da sistema/pantallas.monitores)."""
    resultado = []
    for p in TODAS[nombre]:
        x, y, ancho, alto = p["fisico"]
        resultado.append({"nombre": p["nombre"], "x": x, "y": y, "ancho": ancho, "alto": alto,
                          "escala": p["escala"], "principal": p["principal"]})
    return resultado


def opciones(**extra):
    base = {"margen": 0.18, "zona": None, "espejo": True, "mapeo": "escritorio", "monitor": "",
            "monitores_apagados": [], "tamano_mano": e.TAMANO_MANO, "escalar_distancia": False}
    base.update(extra)
    return base


def test_dos_apiladas_arriba_de_la_camara_va_al_monitor_de_arriba():
    p = e.Proyector(monitores("dos_apiladas"), opciones(zona=[0.2, 0.2, 0.8, 0.8]))
    x, y, m = p.ancla(0.5, 0.25)
    assert m["nombre"] == "S22D300" and y < 0
    x, y, m = p.ancla(0.5, 0.75)
    assert m["nombre"] == "\\\\.\\DISPLAY1" and y > 0
    # Toda la altura de la zona recorre las dos pantallas (2160 px reales)
    assert p.lienzo().alto == 2160


def test_tres_en_horizontal_cada_una_proporcional_a_su_tamano():
    p = e.Proyector(monitores("tres_horizontal"), opciones(zona=[0.0, 0.0, 1.0, 1.0]))
    lienzo = p.lienzo()
    assert lienzo.ancho == 1920 + 2560 + 1920
    _, _, m = p.ancla(0.1, 0.5)
    assert m["nombre"] == "IZQ"
    _, _, m = p.ancla(0.5, 0.5)
    assert m["nombre"] == "CENTRO"
    _, _, m = p.ancla(0.95, 0.5)
    assert m["nombre"] == "DER"


def test_el_punto_siempre_cae_dentro_de_un_monitor():
    for nombre in TODAS:
        p = e.Proyector(monitores(nombre), opciones())
        for u in (0.0, 0.1, 0.33, 0.5, 0.77, 1.0):
            for v in (0.0, 0.2, 0.5, 0.9, 1.0):
                x, y, m = p.ancla(u, v)
                assert e.contiene(m, x, y), (nombre, u, v)


def test_huecos_entre_monitores_se_saltan():
    separados = [{"nombre": "A", "x": 0, "y": 0, "ancho": 1000, "alto": 800, "escala": 1, "principal": True},
                 {"nombre": "B", "x": 1500, "y": 0, "ancho": 1000, "alto": 800, "escala": 1, "principal": False}]
    lienzo = e.Lienzo(separados)
    assert lienzo.ancho == 2000            # los 500 px vacíos no cuentan
    x, _, m = lienzo.a_real(0.5001, 0.5)
    assert m["nombre"] == "B" and x >= 1500


def test_una_sola_pantalla_y_monitores_apagados():
    p = e.Proyector(monitores("tres_horizontal"), opciones(mapeo="una", monitor="DER"))
    for u in (0.0, 0.5, 1.0):
        assert p.ancla(u, 0.5)[2]["nombre"] == "DER"
    p = e.Proyector(monitores("tres_horizontal"), opciones(monitores_apagados=["IZQ", "DER"]))
    assert {m["nombre"] for m in p.activos()} == {"CENTRO"}
    # Todos apagados: no se queda sin ninguno
    p = e.Proyector(monitores("una"), opciones(monitores_apagados=["\\\\.\\DISPLAY1"]))
    assert len(p.activos()) == 1


def test_modo_seguir_cambia_de_monitor_al_salir_por_el_borde():
    p = e.Proyector(monitores("tres_horizontal"), opciones(mapeo="seguir", zona=[0.2, 0.2, 0.8, 0.8]))
    assert p.ancla(0.5, 0.5, ahora=0.0)[2]["nombre"] == "CENTRO"
    # A la derecha del todo, mantenido un momento
    p.ancla(0.95, 0.5, ahora=1.0)
    _, _, m = p.ancla(0.95, 0.5, ahora=1.5)
    assert p.actual["nombre"] == "DER"
    assert p.cambio is not None and p.cambio[1]["nombre"] == "DER"
    # Un instante fuera no basta
    p.ancla(0.05, 0.5, ahora=2.0)
    p.ancla(0.5, 0.5, ahora=2.1)
    assert p.actual["nombre"] == "DER"
    # Con el atajo (sin dirección) pasa al siguiente
    p.cambiar(ahora=3.0)
    assert p.actual["nombre"] != "DER"


def test_vecinos_en_apiladas():
    m = monitores("dos_apiladas")
    p = e.Proyector(m, opciones())
    portatil, arriba = m
    assert p.vecino(portatil, "arriba")["nombre"] == "S22D300"
    assert p.vecino(arriba, "abajo")["nombre"] == portatil["nombre"]
    assert p.vecino(portatil, "izquierda") is None


@pytest.mark.parametrize("alto_mano", [0.25, 0.4, 0.6])
def test_tamano_de_la_mano_fijo_sea_cual_sea_la_distancia(alto_mano):
    """La mano mide el 9 % del alto del monitor tanto cerca como lejos de la cámara."""
    p = e.Proyector(monitores("una"), opciones())
    datos = lectura("abierta", alto_mano=alto_mano)
    pts, monitor = p.proyectar(datos["puntos"], datos["aspecto"])
    palma = ((pts[9][0] - pts[0][0]) ** 2 + (pts[9][1] - pts[0][1]) ** 2) ** 0.5
    largo = palma * e.LARGO_EN_PALMAS
    assert largo == pytest.approx(0.09 * monitor["alto"], rel=0.08)


def test_tamano_ajustable_y_limitado():
    p = e.Proyector(monitores("una"), opciones(tamano_mano=0.30))
    datos = lectura("abierta")
    pts, monitor = p.proyectar(datos["puntos"])
    palma = ((pts[9][0] - pts[0][0]) ** 2 + (pts[9][1] - pts[0][1]) ** 2) ** 0.5
    assert palma * e.LARGO_EN_PALMAS == pytest.approx(0.30 * monitor["alto"], rel=0.08)
    p = e.Proyector(monitores("una"), opciones(tamano_mano=5.0))   # se limita al 40 %
    p.proyectar(datos["puntos"])
    assert p._escalas["derecha"] <= 0.40 * 1080 / (e.LARGO_EN_PALMAS * e.palma(datos["puntos"])) * 1.001


def test_con_distancia_crece_un_poco_al_acercarse():
    cerca, lejos = lectura("abierta", alto_mano=0.6), lectura("abierta", alto_mano=0.25)
    a = e.escala_mano(cerca["puntos"], 1080, 0.09, con_distancia=True) * e.palma(cerca["puntos"])
    b = e.escala_mano(lejos["puntos"], 1080, 0.09, con_distancia=True) * e.palma(lejos["puntos"])
    assert a > b and a / b < 2.0


def test_la_escala_no_tiembla():
    p = e.Proyector(monitores("una"), opciones())
    base = lectura("abierta", alto_mano=0.4)["puntos"]
    escalas = []
    for i in range(30):
        ruido = 1 + 0.03 * (1 if i % 2 else -1)   # la palma "mide" ±3 % cada fotograma
        pts = [(base[5][0] + (x - base[5][0]) * ruido, base[5][1] + (y - base[5][1]) * ruido, z) for x, y, z in base]
        escalas.append(p.escala(pts, {"alto": 1080}))
    variacion = (max(escalas[10:]) - min(escalas[10:])) / escalas[-1]
    assert variacion < 0.02
