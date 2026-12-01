"""Pruebas del modo pantalla (puntero con la mano), sin cámara ni ratón real."""
from utilidades import lectura, mano_sintetica

from motor.modo_pantalla import ControlPuntero, FiltroUnEuro, a_pantalla

OPCIONES = {"suavizado": 0.0, "margen": 0.2, "clic_derecho": True, "scroll": True}
ABIERTA = mano_sintetica(("pulgar", "indice", "corazon", "anular", "menique"))
PELLIZCO = mano_sintetica(("corazon", "anular", "menique"), pellizco=True)


def con_corazon_pellizcado():
    """Pulgar tocando la punta del corazón (el índice estirado, lejos)."""
    mundo = list(ABIERTA)
    mundo[4] = mundo[12]
    return mundo


def con_anular_pellizcado():
    mundo = list(ABIERTA)
    mundo[4] = mundo[16]
    return mundo


def lectura_en(x, y, mundo):
    lec = lectura(mundo=mundo, x=x, y=y)
    return lec


class Simulador:
    def __init__(self, opciones=None):
        self.control = ControlPuntero(1000, 800, dict(opciones or OPCIONES))
        self.t = 0.0
        self.eventos = []

    def ver(self, mundo, segundos=0.2, x=0.5, y=0.5, hasta=None):
        pasos = round(segundos / 0.033)
        for i in range(pasos):
            if hasta:  # moverse en línea recta hasta (x2, y2)
                xi = x + (hasta[0] - x) * i / max(1, pasos - 1)
                yi = y + (hasta[1] - y) * i / max(1, pasos - 1)
            else:
                xi, yi = x, y
            lec = None if mundo is None else lectura_en(xi, yi, mundo)
            self.eventos += self.control.actualizar(lec, self.t)
            self.t += 0.033
        return self

    def tipos(self):
        return [e[0] for e in self.eventos if e[0] != "mover"]


def test_mapeo_con_margen_llega_a_las_esquinas():
    assert a_pantalla(0.2, 0.2, 1000, 800, 0.2) == (0, 0)
    assert a_pantalla(0.8, 0.8, 1000, 800, 0.2) == (999, 799)
    assert a_pantalla(0.95, 0.05, 1000, 800, 0.2) == (999, 0)  # fuera de la zona: se queda en el borde
    assert a_pantalla(0.5, 0.5, 1000, 800, 0.2) == (499.5, 399.5)


def test_el_puntero_sigue_a_la_mano():
    s = Simulador().ver(ABIERTA, 0.5, x=0.5, y=0.5)
    _, x, y = [e for e in s.eventos if e[0] == "mover"][-1]
    assert abs(x - 500) < 5 and abs(y - 400) < 5


def test_pellizcar_pulsa_y_abrir_suelta():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.3).ver(ABIERTA, 0.3)
    assert s.tipos() == ["pulsar", "soltar"]


def test_un_fotograma_suelto_de_pellizco_no_hace_clic():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.033).ver(ABIERTA, 0.3)
    assert s.tipos() == []


def test_arrastrar_mueve_con_el_boton_pulsado():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.2).ver(PELLIZCO, 0.5, x=0.4, y=0.5, hasta=(0.6, 0.5))
    s.ver(ABIERTA, 0.3, x=0.6)
    tipos = [e[0] for e in s.eventos]
    pulsar, soltar = tipos.index("pulsar"), tipos.index("soltar")
    movimientos = [e for e in s.eventos[pulsar:soltar] if e[0] == "mover"]
    assert movimientos[-1][1] - movimientos[0][1] > 200  # se ha arrastrado hacia la derecha


def test_al_pellizcar_el_puntero_se_congela_un_instante():
    s = Simulador().ver(ABIERTA)
    antes = len(s.eventos)
    s.ver(PELLIZCO, 0.1)  # justo después de pulsar: sin "mover"
    despues_de_pulsar = s.eventos[s.eventos.index(("pulsar",)):] if ("pulsar",) in s.eventos[antes:] else []
    assert despues_de_pulsar and all(e[0] != "mover" for e in despues_de_pulsar[1:])


def test_si_la_mano_desaparece_se_suelta_el_boton():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.3).ver(None, 0.1)
    assert s.tipos() == ["pulsar", "soltar"]


def test_pulgar_y_corazon_hacen_un_solo_clic_derecho():
    s = Simulador().ver(ABIERTA).ver(con_corazon_pellizcado(), 1.0).ver(ABIERTA, 0.3)
    assert s.tipos() == ["clic_derecho"]


def test_clic_derecho_se_puede_desactivar():
    s = Simulador({**OPCIONES, "clic_derecho": False}).ver(ABIERTA).ver(con_corazon_pellizcado(), 1.0)
    assert s.tipos() == []


def test_scroll_con_pulgar_y_anular():
    s = Simulador().ver(ABIERTA).ver(con_anular_pellizcado(), 0.6, x=0.5, y=0.6, hasta=(0.5, 0.4))
    muescas = sum(e[1] for e in s.eventos if e[0] == "scroll")
    assert muescas >= 4  # mano hacia arriba = scroll hacia arriba (positivo)


def test_filtro_suaviza_el_temblor():
    filtro = FiltroUnEuro(1.0, 0.0)
    valores = [filtro.filtrar(100 + (5 if i % 2 else -5), i * 0.033) for i in range(60)]
    assert max(valores[30:]) - min(valores[30:]) < 6  # el temblor de ±5 se reduce mucho
