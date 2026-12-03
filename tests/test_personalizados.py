"""Pruebas de los gestos personalizados: comparar poses y trayectorias (sin cámara)."""
import math

from utilidades import Simulador, gesto, lectura, mano_sintetica

from motor import personalizados as p

TODOS = ("pulgar", "indice", "corazon", "anular", "menique")


def pose(estirados=(), mano="derecha", escala=1.0, desplazamiento=(0, 0, 0), pellizco=False):
    dx, dy, dz = desplazamiento
    mundo = [(x * escala + dx, y * escala + dy, z * escala + dz)
             for x, y, z in mano_sintetica(estirados, pellizco)]
    if mano == "izquierda":
        mundo = [(-x, y, z) for x, y, z in mundo]  # la izquierda es el reflejo de la derecha
    return p.normalizar_pose(mundo, mano)


# ---------- Poses ----------

def test_la_misma_pose_se_parece_aunque_cambie_tamano_y_posicion():
    muestra = pose(("indice", "corazon"))
    otra = pose(("indice", "corazon"), escala=0.6, desplazamiento=(0.1, -0.2, 0.3))
    assert p.parecido_pose(otra, [muestra]) > 0.99


def test_la_mano_izquierda_vale_para_una_pose_grabada_con_la_derecha():
    assert p.parecido_pose(pose(("pulgar",), mano="izquierda"), [pose(("pulgar",))]) > 0.99


def test_poses_distintas_no_se_parecen():
    assert p.parecido_pose(pose(TODOS), [pose()]) < 0.3                     # palma / puño
    assert p.parecido_pose(pose(("pulgar",)), [pose()]) < 0.5               # pulgar / puño
    assert p.parecido_pose(pose(("indice",)), [pose(("indice", "corazon"))]) < 0.5


def test_se_compara_con_la_muestra_mas_parecida():
    muestras = [pose(TODOS), pose(("indice", "corazon"))]
    assert p.parecido_pose(pose(("indice", "corazon")), muestras) > 0.99


def test_media_de_poses():
    a, b = pose(), pose(TODOS)
    media = p.media_poses([a, b])
    assert math.isclose(media[8][1], (a[8][1] + b[8][1]) / 2)


# ---------- Trayectorias ----------

def circulo(radio=1.5, n=40, centro=(0, 0), vueltas=1.0):
    cx, cy = centro
    return [(cx + radio * math.cos(2 * math.pi * vueltas * i / n),
             cy + radio * math.sin(2 * math.pi * vueltas * i / n)) for i in range(n + 1)]


def linea(dx, dy, n=20):
    return [(dx * i / n, dy * i / n) for i in range(n + 1)]


def test_trayectoria_sin_movimiento_no_vale():
    assert p.normalizar_trayectoria([(0, 0), (0.05, 0.02), (0.1, 0)]) is None


def test_un_circulo_se_parece_a_otro_mas_grande_y_en_otro_sitio():
    a = p.normalizar_trayectoria(circulo())
    b = p.normalizar_trayectoria(circulo(radio=3, centro=(5, 2)))
    assert p.parecido_trayectoria(b, [a]) > 0.9


def test_la_velocidad_no_importa():
    lento = p.normalizar_trayectoria(circulo(n=80))
    rapido = p.normalizar_trayectoria(circulo(n=15))
    assert p.parecido_trayectoria(rapido, [lento]) > 0.85


def test_quedarse_quieto_al_principio_y_al_final_no_importa():
    con_pausas = [(1.5, 0)] * 15 + circulo() + [(1.5, 0)] * 15
    assert p.parecido_trayectoria(p.normalizar_trayectoria(con_pausas),
                                  [p.normalizar_trayectoria(circulo())]) > 0.95


def test_un_circulo_no_se_parece_a_una_linea():
    assert p.parecido_trayectoria(p.normalizar_trayectoria(linea(3, 0)),
                                  [p.normalizar_trayectoria(circulo())]) < 0.3


def test_lineas_en_sentidos_opuestos_no_se_parecen():
    assert p.parecido_trayectoria(p.normalizar_trayectoria(linea(3, 0)),
                                  [p.normalizar_trayectoria(linea(-3, 0))]) < 0.3


def test_remuestrear_da_siempre_el_mismo_numero_de_puntos():
    assert len(p.remuestrear(linea(3, 0, n=5))) == p.PUNTOS_TRAYECTORIA
    assert len(p.remuestrear(circulo(n=200))) == p.PUNTOS_TRAYECTORIA


# ---------- Avisos de parecido ----------

def personal(id, tipo, muestras):
    return gesto(id, tipo, personalizado=True, muestras=muestras, pose=f"custom:{id}")


def test_avisa_si_una_pose_nueva_se_parece_a_otra_personalizada():
    viejo = personal("viejo", "pose", [pose(("indice", "corazon"))])
    nuevo = personal("nuevo", "pose", [pose(("indice", "corazon"), escala=0.9)])
    distinto = personal("distinto", "pose", [pose(TODOS)])
    avisos = p.parecidos(nuevo, [viejo, distinto])
    assert [nombre for nombre, _ in avisos] == ["viejo"]


def test_avisa_si_se_parece_a_un_predefinido():
    nuevo = personal("nuevo", "pose", [pose(("indice", "corazon"))])
    avisos = p.parecidos(nuevo, [], ["Victory", "Victory", "Victory", "None", "Victory"],
                         {"Victory": "Victoria"})
    assert avisos == [("Victoria", 0.8)]


def test_avisa_si_un_movimiento_es_un_deslizamiento_recto():
    nuevo = personal("nuevo", "movimiento", [p.normalizar_trayectoria(linea(3, 0))])
    assert p.parecidos(nuevo, [])[0][0] == "Deslizar a la derecha"


def test_un_circulo_no_avisa_de_deslizamiento():
    nuevo = personal("nuevo", "movimiento", [p.normalizar_trayectoria(circulo())])
    assert p.parecidos(nuevo, []) == []


# ---------- Calidad de las muestras ----------

def test_consistencia_detecta_la_muestra_rara():
    buenas = [pose(("indice", "corazon"), escala=e) for e in (1.0, 0.9, 1.1)]
    rara = pose(TODOS)
    puntuaciones = p.consistencia(buenas + [rara], "pose")
    assert min(puntuaciones) == puntuaciones[3] < 0.3
    assert all(x > 0.9 for x in puntuaciones[:3])


def test_sensibilidad_recomendada():
    assert p.sensibilidad_recomendada([0.95, 0.9, 0.92]) == 0.2       # muestras muy parecidas: exigente
    assert p.sensibilidad_recomendada([0.6, 0.7]) == 0.5               # muestras variadas: más sensible
    assert p.sensibilidad_recomendada([0.95, 0.9], parecido_otros=0.85) == 0.1  # hay otro parecido


# ---------- En directo, con el detector ----------

def test_puntuar_en_directo_una_pose_personalizada():
    g = personal("dos", "pose", [pose(("indice", "corazon"))])
    lec = lectura(mundo=mano_sintetica(("indice", "corazon")))
    puntuacion = p.puntuar(lec, [g], p.Seguidor(), 0.0)
    assert puntuacion["custom:dos"] > 0.99


def test_el_detector_dispara_una_pose_personalizada():
    g = personal("dos", "pose", [pose(("indice", "corazon"))])
    g["tiempo_mantenido"] = 0.3
    s = Simulador([g]).ver({"custom:dos": 0.95}, 0.5)
    assert s.disparados == ["dos"]


def test_el_detector_dispara_un_movimiento_personalizado():
    g = personal("circulo", "movimiento", [p.normalizar_trayectoria(circulo())])
    s = Simulador([g]).ver({}, 0.5).ver({"custom:circulo": 0.9}, 0.1)
    assert s.disparados == ["circulo"]


def test_un_movimiento_solo_cuenta_al_terminarlo():
    """Medio círculo en marcha no se reconoce; el círculo entero, al pararse la mano, sí."""
    def fotogramas():
        for i in range(60):  # 30 fps: 0,2 s quieto, círculo de 1 s, y quieto otra vez
            t = i / 30
            angulo = max(0.0, min(1.0, (t - 0.2) / 1.0)) * 2 * math.pi
            yield t, lectura(x=0.5 + 0.15 * math.cos(angulo), y=0.5 + 0.15 * math.sin(angulo), tamano=0.1)

    grabacion = p.Seguidor()
    for t, lec in fotogramas():
        grabacion.anadir(t, lec)
    muestra, duracion = p.muestra_movimiento(grabacion, t, 3.0)
    g = personal("circulo", "movimiento", [muestra])
    g["duracion"] = duracion
    seguidor = p.Seguidor()
    vistos = []
    for t, lec in fotogramas():
        seguidor.anadir(t, lec)
        if p.puntuar(lec, [g], seguidor, t)["custom:circulo"] >= 0.5:
            vistos.append(t)
    assert vistos and vistos[0] > 1.2  # después de completar el círculo (termina a 1,2 s)


def test_seguidor_mide_en_tamanos_de_mano():
    seguidor = p.Seguidor()
    for i in range(5):
        seguidor.anadir(i * 0.1, lectura(x=0.5 + 0.03 * i, tamano=0.1))
    recorrido = seguidor.ultimos(1.0, 0.4)
    assert math.isclose(recorrido[-1][0] - recorrido[0][0], 1.2, rel_tol=1e-6)  # 0,12 / 0,1
