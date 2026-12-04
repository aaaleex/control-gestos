"""Pruebas del modo pantalla (puntero con la mano), sin cámara ni ratón real."""
import math

from utilidades import lectura, mano_sintetica

from motor.modo_pantalla import ControlPuntero, FiltroUnEuro, a_pantalla, zona_util

OPCIONES = {"suavizado": 0.0, "margen": 0.2, "clic_derecho": True, "scroll": True}
TODOS = ("pulgar", "indice", "corazon", "anular", "menique")
ABIERTA = mano_sintetica(TODOS)
PELLIZCO = mano_sintetica(("corazon", "anular", "menique"), pellizco=True)
PUNO = mano_sintetica()
DOS_DEDOS = mano_sintetica(("indice", "corazon"))
PASO = 0.033


def casi_pellizco():
    """Pulgar acercándose a la punta del índice, pero sin llegar a pulsar."""
    mundo = list(PELLIZCO)
    tamano = math.dist(mundo[0], mundo[9])
    x, y, z = mundo[8]
    mundo[4] = (x, y, z - 0.6 * tamano)   # hacia la cámara: cerca, pero por debajo del clic
    return mundo


def con_corazon_pellizcado():
    """Pulgar tocando la punta del corazón (el índice estirado, lejos)."""
    mundo = list(ABIERTA)
    mundo[4] = mundo[12]
    return mundo


class Simulador:
    def __init__(self, opciones=None):
        self.control = ControlPuntero(1000, 800, dict(opciones or OPCIONES))
        self.t = 0.0
        self.eventos = []

    def ver(self, mundo, segundos=0.3, x=0.5, y=0.4, hasta=None):
        pasos = max(1, round(segundos / PASO))
        for i in range(pasos):
            if hasta:  # moverse en línea recta hasta (x2, y2)
                xi = x + (hasta[0] - x) * i / max(1, pasos - 1)
                yi = y + (hasta[1] - y) * i / max(1, pasos - 1)
            else:
                xi, yi = x, y
            lec = None if mundo is None else lectura(mundo=mundo, x=xi, y=yi)
            self.eventos += self.control.actualizar(lec, self.t)
            self.t += PASO
        return self

    def tipos(self):
        return [e[0] for e in self.eventos if e[0] != "mover"]

    def movimientos(self, desde=0):
        return [e for e in self.eventos[desde:] if e[0] == "mover"]


def test_zona_util_deja_sitio_abajo_para_la_muneca():
    x0, y0, x1, y1 = zona_util(0.2)
    assert (x0, x1) == (0.2, 0.8) and y0 < 0.2 and y1 < 0.8


def test_mapeo_llega_a_las_esquinas():
    x0, y0, x1, y1 = zona_util(0.2)
    assert a_pantalla(x0, y0, 1000, 800, 0.2) == (0, 0)
    assert a_pantalla(x1, y1, 1000, 800, 0.2) == (999, 799)
    assert a_pantalla(0.99, 0.01, 1000, 800, 0.2) == (999, 0)  # fuera de la zona: borde


def test_el_puntero_sigue_al_nudillo_del_indice():
    s = Simulador().ver(ABIERTA, 0.6, x=0.5, y=0.4)
    _, x, y = s.movimientos()[-1]
    esperado = a_pantalla(0.5, 0.4, 1000, 800, 0.2)
    assert abs(x - esperado[0]) < 5 and abs(y - esperado[1]) < 5


def test_pellizcar_pulsa_y_abrir_suelta():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.3).ver(ABIERTA, 0.3)
    assert s.tipos() == ["pulsar", "soltar"]


def test_un_toque_brevisimo_no_hace_clic():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, PASO).ver(ABIERTA, 0.3)
    assert s.tipos() == []


def test_al_acercar_los_dedos_el_puntero_va_mas_despacio():
    """Con los dedos casi juntos (a punto de hacer clic) el puntero recorre mucho menos que
    con la mano abierta: no se desvía del sitio donde vas a pellizcar."""
    libre = Simulador().ver(ABIERTA, 0.3)
    x0 = libre.control.posicion[0]
    libre.ver(ABIERTA, 0.3, x=0.5, hasta=(0.6, 0.4))
    recorrido_libre = libre.control.posicion[0] - x0
    s = Simulador().ver(ABIERTA, 0.3).ver(casi_pellizco(), 0.2)
    x0 = s.control.posicion[0]
    s.ver(casi_pellizco(), 0.3, x=0.5, hasta=(0.6, 0.4))  # la mano se mueve, pero va a hacer clic
    assert s.tipos() == [] and s.control.estado == "apuntando" and s.control.cercania > 0.3
    assert abs(s.control.posicion[0] - x0) < 0.5 * recorrido_libre


def test_un_clic_con_algo_de_temblor_no_arrastra():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.2)
    antes = len(s.eventos)
    s.ver(PELLIZCO, 0.3, x=0.5, hasta=(0.505, 0.4))  # se mueve un poquito (pocos píxeles)
    assert s.movimientos(antes) == [] and s.control.estado == "pulsado"


def test_arrastrar_mueve_con_el_boton_pulsado():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.2).ver(PELLIZCO, 0.6, x=0.4, y=0.4, hasta=(0.6, 0.4))
    assert s.control.estado == "arrastrando"
    s.ver(ABIERTA, 0.3, x=0.6)
    tipos = [e[0] for e in s.eventos]
    pulsar, soltar = tipos.index("pulsar"), tipos.index("soltar")
    movimientos = [e for e in s.eventos[pulsar:soltar] if e[0] == "mover"]
    assert movimientos[-1][1] - movimientos[0][1] > 200


def test_tras_un_clic_el_puntero_se_queda_quieto_un_momento():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.2).ver(ABIERTA, 0.1)
    antes = len(s.eventos)
    s.ver(ABIERTA, 0.1, x=0.5, hasta=(0.55, 0.4))
    assert s.movimientos(antes) == []  # quieto para poder hacer doble clic en el mismo sitio


def test_perder_la_mano_un_instante_no_suelta_el_arrastre():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.3).ver(None, 0.15).ver(PELLIZCO, 0.2)
    assert s.tipos() == ["pulsar"]


def test_perder_la_mano_mucho_rato_suelta_el_boton():
    s = Simulador().ver(ABIERTA).ver(PELLIZCO, 0.3).ver(None, 0.6)
    assert s.tipos() == ["pulsar", "soltar"]


def test_puno_pausa_el_puntero():
    s = Simulador().ver(ABIERTA).ver(PUNO, 0.5)
    antes = len(s.eventos)
    s.ver(PUNO, 0.5, x=0.4, hasta=(0.7, 0.6))
    assert s.movimientos(antes) == [] and s.control.estado == "pausa" and s.tipos() == []


def test_pulgar_y_corazon_hacen_un_solo_clic_derecho():
    s = Simulador().ver(ABIERTA).ver(con_corazon_pellizcado(), 1.0).ver(ABIERTA, 0.3)
    assert s.tipos() == ["clic_derecho"]


def test_clic_derecho_se_puede_desactivar():
    s = Simulador({**OPCIONES, "clic_derecho": False}).ver(ABIERTA).ver(con_corazon_pellizcado(), 1.0)
    assert s.tipos() == []


def test_scroll_joystick_con_dos_dedos():
    s = Simulador().ver(ABIERTA).ver(DOS_DEDOS, 0.3, y=0.5)
    s.ver(DOS_DEDOS, 1.0, y=0.5, hasta=(0.5, 0.3))  # subir la mano
    arriba = sum(e[1] for e in s.eventos if e[0] == "scroll")
    assert arriba >= 3 and s.control.estado == "scroll"


def test_scroll_con_poco_movimiento_no_hace_nada():
    s = Simulador().ver(ABIERTA).ver(DOS_DEDOS, 0.3, y=0.5).ver(DOS_DEDOS, 1.0, y=0.5, hasta=(0.5, 0.48))
    assert not [e for e in s.eventos if e[0] == "scroll"]


def test_scroll_se_puede_desactivar():
    s = Simulador({**OPCIONES, "scroll": False}).ver(DOS_DEDOS, 0.3, y=0.5)
    s.ver(DOS_DEDOS, 1.0, y=0.5, hasta=(0.5, 0.3))
    assert not [e for e in s.eventos if e[0] == "scroll"]


def test_filtro_suaviza_el_temblor():
    filtro = FiltroUnEuro(1.0, 0.0)
    valores = [filtro.filtrar(100 + (5 if i % 2 else -5), i * PASO) for i in range(60)]
    assert max(valores[30:]) - min(valores[30:]) < 6
