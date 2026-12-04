"""Seguimiento estable (motor/seguimiento.py) con secuencias de puntos sintéticas: ruido,
pérdida y recuperación de la mano, saltos bruscos e interpolación para dibujar."""
import random

import numpy as np

from motor.seguimiento import (POR_DEFECTO, Diagnostico, Estabilizador, EstabilizadorMano, FiltroUnEuro,
                               Interpolador, es_salto_imposible, longitudes_huesos)
from utilidades import mano_sintetica

PASO = 1 / 30


def lectura_desde(mundo, x=0.5, y=0.5, escala=2.0, seguridad=0.95):
    """Lectura con los puntos de la imagen sacados del "mundo" (mano de frente a la cámara)."""
    puntos = [(x + px * escala, y - py * escala) for px, py, _ in mundo]
    return {"puntos": puntos, "z": [pz * escala for *_, pz in mundo], "mundo": [tuple(p) for p in mundo],
            "mano": "derecha", "seguridad": seguridad, "aspecto": 4 / 3}


def mano_abierta():
    return mano_sintetica(("pulgar", "indice", "corazon", "anular", "menique"))


def con_ruido(lectura, sigma, rng):
    ruidosa = dict(lectura)
    ruidosa["puntos"] = [(x + rng.gauss(0, sigma), y + rng.gauss(0, sigma)) for x, y in lectura["puntos"]]
    return ruidosa


# ---------- Filtro One Euro ----------

def test_filtro_quita_el_temblor_con_la_mano_quieta():
    rng = random.Random(1)
    filtro = FiltroUnEuro(corte_minimo=1.0, beta=10.0)
    crudos, filtrados = [], []
    for i in range(90):
        x = np.array([[0.5 + rng.gauss(0, 0.004), 0.5 + rng.gauss(0, 0.004), 0.0]])
        crudos.append(x[0, 0])
        filtrados.append(filtro.filtrar(x, i * PASO)[0, 0])
    # Tras estabilizarse, el temblor baja a menos de la mitad
    assert np.std(filtrados[30:]) < 0.5 * np.std(crudos[30:])


def test_filtro_sigue_un_movimiento_rapido_sin_quedarse_atras():
    filtro = FiltroUnEuro(corte_minimo=1.0, beta=10.0)
    for i in range(30):   # 1 s cruzando media imagen
        x = 0.2 + 0.5 * i / 29
        salida = filtro.filtrar(np.array([[x, 0.5, 0.0]]), i * PASO)[0, 0]
    assert abs(salida - 0.7) < 0.04   # menos de un 4 % de la imagen de retraso


def test_filtro_no_deforma_la_mano():
    """Todos los puntos de una mano que se traslada se suavizan igual: la forma se conserva."""
    filtro = FiltroUnEuro()
    base = np.array(lectura_desde(mano_abierta())["puntos"])
    for i in range(20):
        desplazada = base + [0.01 * i, 0.0]
        salida = filtro.filtrar(np.c_[desplazada, np.zeros(21)], i * PASO)[:, :2]
    forma = salida - salida[0]
    assert np.allclose(forma, base - base[0], atol=1e-6)


# ---------- Saltos imposibles ----------

def test_longitudes_y_salto_imposible():
    normal = longitudes_huesos(mano_abierta())
    assert not es_salto_imposible(normal, normal)
    assert not es_salto_imposible(normal * 1.2, normal)        # un 20 %: ruido normal
    estirada = normal.copy()
    estirada[7] *= 3                                           # la punta del índice "vuela"
    assert es_salto_imposible(estirada, normal)
    raros = normal.copy()
    raros[[1, 5, 9]] *= 1.7                                    # tres huesos raros a la vez
    assert es_salto_imposible(raros, normal)


def deformada(mundo):
    """La misma mano con la punta del índice disparada lejos (como un fotograma malo)."""
    m = [list(p) for p in mundo]
    m[8] = [m[8][0] + 0.2, m[8][1] + 0.2, 0.0]
    return m


def test_salto_brusco_se_descarta_y_se_usa_el_ultimo_bueno():
    e = EstabilizadorMano()
    buena = lectura_desde(mano_abierta())
    for i in range(5):
        para_gestos, esqueleto, evento = e.actualizar(buena, i * PASO)
        assert evento is None
    mala = lectura_desde(deformada(mano_abierta()))
    para_gestos, esqueleto, evento = e.actualizar(mala, 5 * PASO)
    assert evento == "rechazado"
    assert para_gestos is buena                     # los gestos no ven el fotograma malo
    assert esqueleto["puntos"][8][0] < 0.5 + 0.2    # el dibujo tampoco
    # Vuelve la mano buena: se acepta enseguida
    _, _, evento = e.actualizar(buena, 6 * PASO)
    assert evento is None


def test_si_la_forma_nueva_se_mantiene_se_acepta():
    """Varios fotogramas seguidos con la misma forma "rara": no era un salto, es la mano de
    verdad (p. ej. otra persona). Se acepta tras unos pocos."""
    e = EstabilizadorMano()
    for i in range(5):
        e.actualizar(lectura_desde(mano_abierta()), i * PASO)
    nueva = lectura_desde(deformada(mano_abierta()))
    eventos = [e.actualizar(nueva, (5 + i) * PASO)[2] for i in range(6)]
    assert eventos[:3] == ["rechazado"] * 3
    assert eventos[3:] == [None] * 3


def test_rechazo_desactivable():
    e = EstabilizadorMano({**POR_DEFECTO, "rechazar_saltos": False})
    e.actualizar(lectura_desde(mano_abierta()), 0)
    assert e.actualizar(lectura_desde(deformada(mano_abierta())), PASO)[2] is None


# ---------- Pérdida y recuperación ----------

def test_perdida_corta_mantiene_la_pose_con_fundido():
    e = EstabilizadorMano()
    buena = lectura_desde(mano_abierta())
    for i in range(10):
        e.actualizar(buena, i * PASO)
    visto = 9 * PASO
    opacidades = []
    for i in range(1, 5):   # unos fotogramas sin mano (< 0,3 s)
        para_gestos, esqueleto, evento = e.actualizar(None, visto + i * PASO)
        assert para_gestos is None and evento is None   # los gestos sí saben que no hay mano
        opacidades.append(esqueleto["opacidad"])
    assert all(a > b for a, b in zip(opacidades, opacidades[1:]))   # se va desvaneciendo
    assert 0 < opacidades[-1] < 1
    # Vuelve: opacidad completa otra vez y sin evento de pérdida
    _, esqueleto, evento = e.actualizar(buena, visto + 5 * PASO)
    assert esqueleto["opacidad"] == 1.0 and evento is None


def test_perdida_larga_avisa_una_vez_y_empieza_de_cero():
    e = EstabilizadorMano()
    e.actualizar(lectura_desde(mano_abierta()), 0)
    eventos = [e.actualizar(None, i * PASO)[2] for i in range(1, 20)]
    assert eventos.count("perdida") == 1
    assert e.actualizar(None, 1.0) == (None, None, None)
    # Al volver, empieza de cero (sin arrastrar el suavizado de antes)
    lejos = lectura_desde(mano_abierta(), x=0.2)
    _, esqueleto, _ = e.actualizar(lejos, 1.1)
    assert esqueleto["puntos"][0][0] == lejos["puntos"][0][0]


def test_ruido_no_provoca_rechazos_ni_perdidas():
    rng = random.Random(7)
    e = Estabilizador()
    diagnostico = Diagnostico()
    base = lectura_desde(mano_abierta())
    for i in range(150):
        ruidosa = con_ruido(base, 0.003, rng)
        ruidosa["mundo"] = [tuple(np.array(p) + np.random.default_rng(i).normal(0, 0.0015, 3)) for p in base["mundo"]]
        lecturas, esqueletos, eventos = e.procesar({"derecha": ruidosa}, i * PASO)
        diagnostico.fotograma(i * PASO, 0.02, lecturas, eventos)
        assert "derecha" in lecturas and len(esqueletos) == 1
    assert diagnostico.rechazados == 0 and diagnostico.perdidas == 0


# ---------- Interpolador ----------

def esqueleto(x, opacidad=1.0, mano="derecha"):
    return {"mano": mano, "puntos": [(x, 0.5, 0.0)] * 21, "opacidad": opacidad, "confianza": 0.9}


def test_interpolador_va_de_una_pose_a_la_siguiente_sin_saltos():
    i = Interpolador()
    i.anadir([esqueleto(0.2)], 0.0)
    i.anadir([esqueleto(0.3)], PASO)
    # Justo al llegar, todavía se ve la anterior; a mitad de intervalo, la mitad del camino
    assert abs(i.en(PASO)[0]["puntos"][0][0] - 0.2) < 1e-6
    assert abs(i.en(PASO * 1.5)[0]["puntos"][0][0] - 0.25) < 0.01
    assert abs(i.en(PASO * 2)[0]["puntos"][0][0] - 0.3) < 1e-6
    assert not i.animando(PASO * 2.5)


def test_interpolador_desvanece_la_mano_que_se_va_y_aparece_la_nueva():
    i = Interpolador()
    i.anadir([esqueleto(0.2)], 0.0)
    i.anadir([esqueleto(0.2)], PASO)
    i.anadir([esqueleto(0.6, mano="izquierda")], 2 * PASO)
    mitad = {e["mano"]: e["opacidad"] for e in i.en(2.5 * PASO)}
    assert 0.3 < mitad["derecha"] < 0.7 and 0.3 < mitad["izquierda"] < 0.7
    final = {e["mano"] for e in i.en(3 * PASO)}
    assert final == {"izquierda"}


def test_interpolador_tras_un_hueco_largo_no_barre_desde_la_pose_vieja():
    i = Interpolador()
    i.anadir([esqueleto(0.2)], 0.0)
    i.anadir([esqueleto(0.8)], 2.0)   # la vista estuvo oculta: llega una pose muy lejana
    e = i.en(2.0)[0] if i.en(2.0) else None
    assert e is None or abs(e["puntos"][0][0] - 0.8) < 1e-6   # aparece donde está, con fundido


# ---------- Diagnóstico ----------

def test_diagnostico_resume_cada_segundo():
    d = Diagnostico()
    lectura = {"derecha": {"seguridad": 0.8}}
    for n in range(30):
        d.fotograma(n * PASO, 0.04, lectura if n % 2 else {}, ["perdida"] if n == 10 else [])
        assert d.resumen(n * PASO) is None
    r = d.resumen(1.0)
    assert 29 <= r["fps"] <= 31
    assert abs(r["latencia_ms"] - 40) < 1
    assert abs(r["confianza"] - 0.8) < 1e-9
    assert r["perdidas"] == 1 and abs(r["con_mano"] - 0.5) < 0.01
