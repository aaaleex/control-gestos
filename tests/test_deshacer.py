"""Deshacer la última acción reversible (sin pulsar teclas de verdad)."""
from nucleo import acciones
from servicios import deshacer as d


class Reloj:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


class VentanasFalsas:
    def __init__(self):
        self.puestas = []
        self.maxim = False

    def activa(self):
        return 1234

    def maximizada(self, v):
        return self.maxim

    def poner(self, v, estado):
        self.puestas.append((v, estado))


def nuevo():
    hechas = []
    reloj = Reloj()
    ventanas = VentanasFalsas()
    return d.Deshacer(lambda a: hechas.append(a["tipo"]) or "hecho", ventanas, reloj), hechas, reloj, ventanas


def test_las_contrarias_existen_en_acciones():
    for tipo, contraria in d.CONTRARIAS.items():
        assert tipo in acciones.ACCIONES and contraria in acciones.ACCIONES, tipo
    assert d.DE_VENTANA <= set(acciones.ACCIONES)


def test_deshacer_ejecuta_la_contraria():
    u, hechas, reloj, _ = nuevo()
    assert u.registrar({"tipo": "siguiente_cancion"}, "deslizar_derecha")
    texto, gesto, rapido = u.deshacer()
    assert hechas == ["cancion_anterior"] and gesto == "deslizar_derecha" and rapido
    assert u.deshacer() is None   # solo una vez


def test_repeticiones_se_agrupan():
    u, hechas, reloj, _ = nuevo()
    for _ in range(4):
        u.registrar({"tipo": "subir_volumen"})
        reloj.t += 0.4
    assert "4 veces" in u.descripcion()
    u.deshacer()
    assert hechas == ["bajar_volumen"] * 4


def test_no_reversible_borra_lo_anterior():
    u, hechas, reloj, _ = nuevo()
    u.registrar({"tipo": "subir_volumen"})
    assert not u.registrar({"tipo": "captura_pantalla"})
    assert not u.disponible() and u.deshacer() is None


def test_caduca():
    u, hechas, reloj, _ = nuevo()
    u.registrar({"tipo": "zoom_mas"})
    reloj.t += d.CADUCA + 1
    assert not u.disponible() and u.deshacer() is None and hechas == []


def test_acciones_sin_efecto_no_se_deshacen():
    u, hechas, reloj, _ = nuevo()
    assert not u.registrar({"tipo": "subir_volumen"}, resultado=None)


def test_ventana_vuelve_a_su_estado():
    u, hechas, reloj, ventanas = nuevo()
    contexto = u.antes_de_ejecutar({"tipo": "minimizar_ventana_actual"})
    u.registrar({"tipo": "minimizar_ventana_actual"}, contexto=contexto)
    reloj.t += 10   # más de 5 s: no cuenta como fallo
    texto, _, rapido = u.deshacer()
    assert ventanas.puestas == [(1234, "normal")] and not rapido and hechas == []
