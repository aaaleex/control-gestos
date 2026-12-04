"""Tema Liquid Glass (tokens, presets, importar/exportar, colores) y movimiento líquido y
calidad automática. Sin cámara ni pantalla."""
import copy

import pytest

from motor.liquido import CalidadAutomatica, MovimientoLiquido, calidad_elegida
from nucleo import config as configuracion
from nucleo import tema_cristal as tc


# ---------- Tokens y presets ----------

def test_normalizar_rellena_y_recorta():
    m = tc.normalizar({"desenfoque": 7, "tinte": "rojo", "calidad": "ultra", "captura": 0, "brillo": "x"})
    assert m["desenfoque"] == 1.0                       # recortado al máximo
    assert m["tinte"] == tc.MATERIAL_POR_DEFECTO["tinte"]   # color no válido
    assert m["calidad"] == "auto" and m["captura"] is False
    assert m["brillo"] == tc.NUMEROS["brillo"][0]
    assert set(m) == set(tc.MATERIAL_POR_DEFECTO)


def test_todos_los_presets_son_validos():
    for nombre in tc.PRESETS:
        m = tc.con_preset(nombre)
        assert m == tc.normalizar(m)
    assert {"Cristal claro", "Cristal oscuro", "Ámbar", "Aurora", "Océano", "Rosa", "Monocromo"} <= set(tc.PRESETS)


def test_guardar_y_duplicar_sin_pisar_nombres():
    cfg = copy.deepcopy(tc.CONFIG_POR_DEFECTO)
    assert tc.duplicar(cfg, "Ámbar") == "Ámbar (copia)"
    assert tc.duplicar(cfg, "Ámbar") == "Ámbar (copia 2)"
    assert cfg["propios"]["Ámbar (copia)"]["tinte"] == tc.PRESETS["Ámbar"]["tinte"]
    nombre = tc.guardar_propio(cfg, "  Mío  ", {"tinte": "#123456"})
    assert nombre == "Mío" and cfg["preset"] == "Mío" and tc.con_preset("Mío", cfg["propios"])["tinte"] == "#123456"


def test_exportar_e_importar_ida_y_vuelta():
    m = tc.con_preset("Aurora")
    nombre, importado = tc.importar(tc.exportar("Aurora", m))
    assert nombre == "Aurora" and importado == m


@pytest.mark.parametrize("texto", ["", "{", "[]", '{"tipo": "otro", "material": {}}', '{"tipo": "control-gestos/tema-cristal"}'])
def test_importar_rechaza_lo_que_no_es_un_tema(texto):
    with pytest.raises(ValueError):
        tc.importar(texto)


# ---------- Colores ----------

def test_colores_independientes_y_heredados():
    m = tc.normalizar({"tinte": "#336699", "auto_modo": False})
    assert tc.colores(m) == {"mano": "#336699", "puntero": "#336699", "interfaz": ""}
    m.update(color_puntero="#ff0000", color_interfaz="#00ff00")
    assert tc.colores(m) == {"mano": "#336699", "puntero": "#ff0000", "interfaz": "#00ff00"}


def test_modo_automatico_aclara_y_oscurece():
    m = tc.normalizar({"tinte": "#3366cc", "auto_modo": True})
    claro, oscuro = tc.tinte_efectivo(m, "claro"), tc.tinte_efectivo(m, "oscuro")
    assert tc.luminancia(claro) > tc.luminancia("#3366cc") > tc.luminancia(oscuro)


def test_animacion_del_color_es_lenta_y_vuelve():
    m = tc.normalizar({"tinte": "#3366cc", "auto_modo": False, "animar_color": True})
    assert tc.tinte_efectivo(m, ahora=0.0) == tc.tinte_efectivo(m, ahora=30.0)   # periodo de 30 s
    assert tc.tinte_efectivo(m, ahora=7.5) != tc.tinte_efectivo(m, ahora=0.0)


def test_adaptativo_toma_el_color_del_fondo():
    m = tc.normalizar({"origen": "adaptativo", "auto_modo": False})
    assert tc.tinte_efectivo(m, color_fondo="#aa3344") == "#aa3344"
    gris_con_azul = [(128, 128, 128)] * 90 + [(20, 80, 230)] * 10
    r, g, b = tc._hex_a_rgb(tc.color_dominante(gris_con_azul))
    assert b > r and b > g                              # gana el color vivo, no el gris


def test_tinte_segun_fondo_mantiene_la_legibilidad():
    assert tc.luminancia(tc.tinte_segun_fondo("#88aaff", 0.95)) < tc.luminancia("#88aaff")
    assert tc.luminancia(tc.tinte_segun_fondo("#88aaff", 0.05)) > tc.luminancia("#88aaff")


def test_sincronizar_lleva_los_colores_a_la_mano_el_puntero_y_la_interfaz():
    cfg = copy.deepcopy(configuracion.POR_DEFECTO)
    cfg["cristal"]["material"].update(color_mano="#111111", color_puntero="#222222", color_interfaz="#333333")
    assert tc.sincronizar(cfg) is True
    assert cfg["modo_pantalla"]["tinte"] == "#111111"
    assert cfg["modo_pantalla"]["puntero"]["color"] == "#222222"
    assert cfg["interfaz"]["color_propio"] == "#333333"
    assert tc.sincronizar(cfg) is False                 # nada nuevo en la interfaz


def test_sin_captura_no_hay_refraccion():
    m = tc.normalizar({"captura": False})
    assert tc.uniformes(m, "alto")["fuerza"] == 0.0
    assert tc.uniformes(tc.normalizar({}), "medio")["dispersion"] == 0.0   # medio: sin dispersión


# ---------- Movimiento líquido ----------

def mano(dx=0.0):
    return [(100 + dx + 5 * i, 300 - 10 * i) for i in range(21)]


def test_sin_retardo_no_cambia_nada():
    mov = MovimientoLiquido()
    mov.aplicar(mano(), 1 / 60, 0.0, 1.0)
    assert mov.aplicar(mano(50), 1 / 60, 0.0, 1.0) == mano(50)


def test_al_moverse_las_puntas_van_detras_y_luego_alcanzan():
    mov = MovimientoLiquido()
    mov.aplicar(mano(), 1 / 60, 0.08, 1.0)
    salida = mov.aplicar(mano(60), 1 / 60, 0.08, 1.0)
    retraso_muneca = 160 - salida[0][0]
    retraso_punta = (160 + 5 * 20) - salida[20][0]
    assert retraso_punta > retraso_muneca > 0           # se estira: la punta va más tarde
    for _ in range(120):                                # quieta 2 s: recupera la forma
        salida = mov.aplicar(mano(60), 1 / 60, 0.08, 1.0)
    assert all(abs(a[0] - b[0]) < 0.5 for a, b in zip(salida, mano(60)))


# ---------- Calidad automática ----------

def pasar(calidad, fps, segundos, t=0.0):
    for _ in range(int(segundos * fps)):
        t += 1 / fps
        calidad.fotograma(1 / fps, t)
    return t


def test_baja_si_los_fps_caen_y_sube_con_calma():
    c = CalidadAutomatica("alto")
    t = pasar(c, 20, 1.0)
    assert c.calidad == "alto"                          # aún no: espera un poco
    t = pasar(c, 20, 1.5, t)
    assert c.calidad == "medio"
    t = pasar(c, 60, 4.0, t)
    assert c.calidad == "medio"                         # sube despacio, sin vaivenes
    pasar(c, 60, 6.0, t)
    assert c.calidad == "alto"


def test_las_pausas_no_bajan_la_calidad():
    c = CalidadAutomatica("alto")
    for i in range(10):
        c.fotograma(2.0, i * 2.0)                       # oculta o sin mano
    assert c.calidad == "alto"


def test_calidad_elegida():
    auto = CalidadAutomatica("medio")
    assert calidad_elegida("auto", auto, False) == "medio"
    assert calidad_elegida("alto", auto, False) == "alto"
    assert calidad_elegida("alto", auto, True) == "bajo"    # transparencia reducida: opaca
