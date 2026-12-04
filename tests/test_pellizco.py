"""Pellizco robusto (motor/pellizco.py) con puntos sintéticos: medida 3D entre yemas, fuerza
continua, máquina de estados con histéresis, descartes (puño, canto, poca confianza,
temblor), oclusión, movimiento rápido, distancia a la cámara, estabilización del puntero,
calibración y el test de 20 pellizcos."""
import math
import random

import pytest

from motor import pellizco as pz
from motor.modo_pantalla import ControlPuntero
from motor.poses_sinteticas import _girar, con_apertura, lectura, pose

PASO = 1 / 30
OPCIONES = {"suavizado": 0.0, "margen": 0.2, "clic_derecho": False, "scroll": False, "zona": None}


def lectura_apertura(a, **campos):
    """Mano con el pulgar y el índice a una apertura a (0 = pellizco, 1 = mano abierta)."""
    return lectura(con_apertura(a), **campos)


def recorrer(motor, aperturas, t=0.0, repetir=3, **campos):
    eventos = []
    for a in aperturas:
        for _ in range(repetir):
            eventos += motor.actualizar(lectura_apertura(a, **campos) if a is not None else None, t)
            t += PASO
    return [e[0] for e in eventos if e[0] != "pellizco_mantenido"], t


# ---------- Medida ----------

def test_la_medida_no_depende_de_la_distancia_a_la_camara():
    cerca = pz.distancia_yemas(lectura("pellizco", alto_mano=0.8))[0]
    lejos = pz.distancia_yemas(lectura("pellizco", alto_mano=0.15))[0]
    assert cerca == pytest.approx(lejos)
    # Ni del tamaño real de la mano (una mano más pequeña da la misma medida)
    mundo = [(x * 0.8, y * 0.8, z * 0.8) for x, y, z in pose("pellizco")]
    assert pz.distancia_yemas({"mundo": mundo})[0] == pytest.approx(cerca)


def test_la_medida_3d_aguanta_el_giro_de_la_mano():
    recta = pz.distancia_yemas(lectura("pellizco"))[0]
    girada = pz.distancia_yemas(lectura(_girar(pose("pellizco"), guinada=50, cabeceo=25)))[0]
    assert girada == pytest.approx(recta, abs=1e-6)


def test_respaldo_2d_sin_puntos_3d():
    datos = lectura("abierta")
    d, metodo = pz.distancia_yemas({**datos, "mundo": None})
    assert metodo == "2d" and d > 0.7
    d, metodo = pz.distancia_yemas({**lectura("pellizco"), "mundo": None})
    assert d < 0.3


def test_la_fuerza_va_de_0_a_1_y_crece_al_cerrar():
    fuerzas = [pz.fuerza(pz.distancia_yemas(lectura_apertura(a))[0]) for a in (1.0, 0.75, 0.5, 0.25, 0.0)]
    assert fuerzas == sorted(fuerzas)
    assert fuerzas[0] < 0.1 and fuerzas[-1] > 0.9


def test_el_punto_de_contacto_esta_entre_las_yemas_no_en_las_puntas():
    datos = lectura("pellizco")
    x, y = pz.punto_contacto(datos["puntos"])
    puntas = ((datos["puntos"][4][0] + datos["puntos"][8][0]) / 2, (datos["puntos"][4][1] + datos["puntos"][8][1]) / 2)
    assert 0 < math.dist((x, y), puntas) < 0.03


# ---------- Máquina de estados ----------

def test_pellizcar_y_soltar_dan_inicio_y_fin():
    motor = pz.Pellizco()
    tipos, _ = recorrer(motor, [1.0, 1.0, 0.0, 0.0, 1.0, 1.0])
    assert tipos == ["pellizco_inicio", "pellizco_fin"]


def test_pasa_por_acercando_antes_del_pellizco():
    motor = pz.Pellizco()
    estados = []
    t = 0.0
    for a in [1.0] * 4 + [0.6] * 6 + [0.0] * 6:
        motor.actualizar(lectura_apertura(a), t)
        estados.append(motor.estado)
        t += PASO
    assert estados[0] == "abierto" and "acercando" in estados and estados[-1] == "mantenido"
    assert estados.index("acercando") < estados.index("mantenido")


def test_entre_los_dos_umbrales_no_rebota():
    motor = pz.Pellizco()
    tipos, t = recorrer(motor, [1.0, 0.0, 0.0])
    assert tipos == ["pellizco_inicio"]
    # Ruido entre los umbrales de soltar y de entrar: sigue pellizcado
    tipos, t = recorrer(motor, [0.25, 0.35, 0.3, 0.38, 0.28], t)
    assert tipos == [] and motor.pellizcando
    tipos, t = recorrer(motor, [0.9], t)
    assert tipos == ["pellizco_fin"]


def test_un_roce_brevisimo_no_cuenta():
    motor = pz.Pellizco()
    tipos, t = recorrer(motor, [1.0])
    tipos, t = recorrer(motor, [0.0], t, repetir=1)      # un solo fotograma: < confirmar
    tipos2, _ = recorrer(motor, [1.0], t)
    assert tipos + tipos2 == []


def test_reacciona_en_menos_de_100_ms():
    """Desde el primer fotograma con los dedos juntos hasta el clic: 2 fotogramas a 30 fps
    (67 ms). El aro ya se cierra en el mismo fotograma (fuerza al momento)."""
    motor = pz.Pellizco()
    _, t = recorrer(motor, [1.0])
    inicio = t
    for i in range(10):
        eventos = motor.actualizar(lectura_apertura(0.0), t)
        if i == 0:
            assert motor.fuerza > 0.9
        if any(e[0] == "pellizco_inicio" for e in eventos):
            break
        t += PASO
    assert t - inicio < 0.1


def test_eventos_mantenido_durante_el_pellizco():
    motor = pz.Pellizco()
    eventos = []
    t = 0.0
    for a in [1.0] * 3 + [0.0] * 10:
        eventos += motor.actualizar(lectura_apertura(a), t)
        t += PASO
    mantenidos = [e for e in eventos if e[0] == "pellizco_mantenido"]
    assert len(mantenidos) >= 5 and mantenidos[-1][2] > mantenidos[0][2]


# ---------- Falsos positivos ----------

def test_el_puno_no_es_un_pellizco():
    motor = pz.Pellizco()
    eventos = []
    for i in range(30):
        eventos += motor.actualizar(lectura("puno"), i * PASO)
    assert not [e for e in eventos if e[0] == "pellizco_inicio"] and motor.motivo == "puno"


def test_con_poca_confianza_no_empieza():
    motor = pz.Pellizco()
    tipos, _ = recorrer(motor, [1.0, 0.0, 0.0], confianza=0.4)
    assert tipos == [] and motor.motivo == "confianza"


def test_de_canto_no_empieza():
    motor = pz.Pellizco()
    canto = lectura(_girar(pose("pellizco"), guinada=88))
    assert pz.de_canto(canto["mundo"]) < pz.CANTO
    eventos = []
    for i in range(20):
        eventos += motor.actualizar(canto, i * PASO)
    assert not [e for e in eventos if e[0] == "pellizco_inicio"] and motor.motivo == "canto"


def test_puntos_que_tiemblan_no_disparan():
    motor = pz.Pellizco()
    azar = random.Random(3)
    eventos = []
    for i in range(60):   # salta entre abierto y medio cerrado sin parar (puntos malos)
        a = 0.9 if i % 2 else azar.uniform(0.15, 0.3)
        eventos += motor.actualizar(lectura_apertura(a), i * PASO)
    assert not [e for e in eventos if e[0] == "pellizco_inicio"]


def test_con_ruido_normal_se_detecta_igual():
    motor = pz.Pellizco()
    azar = random.Random(7)
    eventos = []
    t = 0.0
    for a in [1.0] * 10 + [0.0] * 12 + [1.0] * 10:
        datos = lectura_apertura(a)
        datos["mundo"] = [(x + azar.gauss(0, 0.0015), y + azar.gauss(0, 0.0015), z + azar.gauss(0, 0.0015))
                          for x, y, z in datos["mundo"]]
        eventos += motor.actualizar(datos, t)
        t += PASO
    tipos = [e[0] for e in eventos if e[0] != "pellizco_mantenido"]
    assert tipos == ["pellizco_inicio", "pellizco_fin"]


def test_cambios_de_distancia_a_la_camara_no_disparan():
    motor = pz.Pellizco()
    eventos = []
    for i in range(60):   # mano abierta acercándose y alejándose mucho
        alto = 0.15 + 0.6 * (0.5 + 0.5 * math.sin(i / 6))
        eventos += motor.actualizar(lectura("abierta", alto_mano=alto), i * PASO)
    assert not [e for e in eventos if e[0] == "pellizco_inicio"]


# ---------- Oclusión ----------

def test_oclusion_breve_mantiene_el_pellizco():
    motor = pz.Pellizco()
    tipos, t = recorrer(motor, [1.0, 0.0, 0.0])
    tipos2, t = recorrer(motor, [None], t, repetir=5)     # ~0,17 s sin mano
    tipos3, t = recorrer(motor, [0.0, 0.0], t)
    assert tipos == ["pellizco_inicio"] and tipos2 == [] and tipos3 == [] and motor.pellizcando


def test_oclusion_larga_suelta():
    motor = pz.Pellizco()
    _, t = recorrer(motor, [1.0, 0.0, 0.0])
    tipos, _ = recorrer(motor, [None], t, repetir=12)     # 0,4 s
    assert tipos == ["pellizco_fin"]


# ---------- Puntero ----------

def test_el_puntero_se_frena_al_acercar_los_dedos_y_se_congela_al_confirmar():
    e = pz.Estabilizador(umbral=14)
    e.actualizar((0, 0), 0.0, False)
    libre = e.actualizar((100, 0), 0.0, False)[0]
    e2 = pz.Estabilizador(umbral=14)
    e2.actualizar((0, 0), 0.0, False)
    frenado = e2.actualizar((100, 0), 0.95, False)[0]
    assert libre == 100 and frenado < 25
    # Confirmado: congelado en su sitio aunque la mano se mueva un poco al cerrar
    fijo = e2.actualizar((frenado + 10, 5), 1.0, True)
    assert fijo == e2.congelado
    # Si se mueve de verdad, empieza el arrastre: el puntero se mueve lo mismo que la mano
    # desde que se confirmó (sin saltar al sitio de la mano)
    x, y = e2.actualizar((frenado + 10 + 80, 5), 1.0, True)
    assert (x - fijo[0], y - fijo[1]) == pytest.approx((80, 0)) and e2.arrastrando


def simular(control, aperturas, t=0.0, x=0.5, hasta=None, repetir=3):
    eventos = []
    n = len(aperturas) * repetir
    i = 0
    for a in aperturas:
        for _ in range(repetir):
            xi = x + ((hasta - x) * i / max(1, n - 1) if hasta is not None else 0)
            datos = lectura(con_apertura(a), centro=(xi, 0.55)) if a is not None else None
            eventos += control.actualizar(datos, t)
            t += PASO
            i += 1
    return eventos, t


def test_control_hace_clic_donde_pellizcas():
    control = ControlPuntero(1920, 1080, dict(OPCIONES))
    eventos, t = simular(control, [1.0] * 4)
    antes = control.posicion
    eventos, t = simular(control, [0.6, 0.3, 0.0, 0.0, 0.0], t)
    tipos = [e[0] for e in eventos if e[0] != "mover"]
    assert tipos == ["pulsar"]
    # Cerrar los dedos apenas mueve el puntero (se frena y luego se congela)
    assert math.dist(control.posicion, antes) < 25


def test_control_movimiento_rapido_sin_pellizcar_no_hace_clic():
    control = ControlPuntero(1920, 1080, dict(OPCIONES))
    eventos, _ = simular(control, [1.0] * 30, x=0.25, hasta=0.75, repetir=1)
    assert not [e for e in eventos if e[0] in ("pulsar", "soltar")]
    assert len([e for e in eventos if e[0] == "mover"]) > 15


def test_control_arrastra_y_suelta():
    control = ControlPuntero(1920, 1080, dict(OPCIONES))
    _, t = simular(control, [1.0] * 4)
    _, t = simular(control, [0.0] * 4, t)
    eventos, t = simular(control, [0.0] * 10, t, x=0.5, hasta=0.7)
    assert control.estado == "arrastrando" and [e for e in eventos if e[0] == "mover"]
    eventos, _ = simular(control, [1.0] * 4, t, x=0.7)
    assert [e[0] for e in eventos if e[0] != "mover"] == ["soltar"]


def test_preparado_para_otros_dedos():
    motor = pz.Pellizco("corazon")
    datos = lectura("abierta")
    datos["mundo"] = list(datos["mundo"])
    datos["mundo"][4] = datos["mundo"][12]   # pulgar en la punta del corazón
    eventos = []
    for i in range(10):
        eventos += motor.actualizar(datos, i * PASO)
    assert eventos and eventos[0][0] == "pellizco_inicio"
    assert set(pz.DEDOS) == {"indice", "corazon", "anular", "menique"}


# ---------- Calibración ----------

def calibrar(c, valores, t=0.0):
    estado = None
    for d in valores:
        estado = c.actualizar(d, t)
        t += PASO
    return estado, t


def test_calibrar_con_mano_abierta_y_tres_pellizcos():
    c = pz.CalibradorPellizco(0.0)
    estado, t = calibrar(c, [0.92] * 40)
    assert estado["paso"] == "pellizcar"
    for minimo in (0.2, 0.16, 0.22):
        estado, t = calibrar(c, [0.92] * 5 + [0.4, minimo, minimo, 0.4] + [0.92] * 5, t)
    assert estado["estado"] == "terminado"
    r = estado["resultado"]
    assert r["pellizco_abierto"] == pytest.approx(0.92, abs=0.01) and r["pellizco_cerrado"] == pytest.approx(0.2)


def test_calibrar_exige_quietud_y_diferencia():
    c = pz.CalibradorPellizco(0.0)
    estado, _ = calibrar(c, [0.6 + 0.15 * (i % 2) for i in range(60)])
    assert estado["paso"] == "abrir"
    c = pz.CalibradorPellizco(0.0)
    estado, t = calibrar(c, [0.48] * 40)
    for _ in range(3):   # pellizcos que casi no cierran: 0,48 -> 0,235
        estado, t = calibrar(c, [0.48] * 3 + [0.235] * 3 + [0.48] * 3, t)
    assert estado["estado"] == "fallido" and estado["resultado"] is None


def test_calibrar_se_cancela_si_tarda():
    c = pz.CalibradorPellizco(0.0)
    assert c.actualizar(0.9, pz.CalibradorPellizco.LIMITE + 1)["estado"] == "cancelado"


# ---------- Test de 20 pellizcos ----------

def test_prueba_cuenta_detectados_perdidos_y_falsos():
    prueba = pz.PruebaPellizco(0.0)
    t = 0.0
    for i in range(20):
        detectado = i != 3       # el 4.º intento no llega a confirmarse
        prueba.actualizar(0.9, [("pellizco_inicio", t)] if detectado else [], t, latencia=0.07)
        t += 0.2
        prueba.actualizar(0.1, [], t)
        t += 0.2
    r = prueba.resumen(t)
    assert r["fase"] == "libre" and r["detectados"] == 19 and r["perdidos"] == 1
    prueba.actualizar(0.0, [("pellizco_inicio", t)], t)   # un falso clic mientras se mueve
    r = prueba.actualizar(0.0, [], t + 31)
    assert r["fase"] == "terminado" and r["falsos"] == 1 and r["latencia"] == pytest.approx(0.07)
