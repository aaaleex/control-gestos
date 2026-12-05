"""Dos manos: lateralidad, gestos de una mano con dos en pantalla y gestos de las dos a la vez.

Sin cámara: manos sintéticas pasadas por motor/manos.Procesador, el mismo camino que el
hilo de cámara.
"""
import pytest

from utilidades import DETECCION, gesto, lectura, mano_sintetica

from motor import dos_manos
from motor import personalizados as pers
from motor.manos import Procesador, asignar_manos, lateralidad

FPS = 30
TODOS = ("pulgar", "indice", "corazon", "anular", "menique")
VICTORIA = ("indice", "corazon")
INDICE = ("indice",)
PUNO = ()


def mano(lado, dedos, x, y=0.5, tamano=0.12):
    """Lectura de una mano. La izquierda es el reflejo de la derecha (como en la realidad)."""
    mundo = mano_sintetica(dedos)
    if lado == "izquierda":
        mundo = [(-px, py, pz) for px, py, pz in mundo]
    return lectura(mundo=mundo, x=x, y=y, tamano=tamano, mano=lado)


def escena(segundos, izquierda=None, derecha=None, desde=0.0):
    """Fotogramas [(t, {mano: lectura})]. izquierda/derecha: función avance(0-1) ->
    (dedos, x, y), o None si esa mano no se ve."""
    fotogramas = []
    n = round(segundos * FPS)
    for i in range(n + 1):
        avance = i / n
        lecturas = {}
        for lado, funcion in (("izquierda", izquierda), ("derecha", derecha)):
            if funcion is not None:
                dedos, x, y = funcion(avance)
                lecturas[lado] = mano(lado, dedos, x, y)
        fotogramas.append((desde + i / FPS, lecturas))
    return fotogramas


def quieta(dedos, x, y=0.5):
    return lambda avance: (dedos, x, y)


def recorrido(dedos, desde_x, hasta_x, y=0.5, quieto=0.25):
    """La mano quieta un rato, se mueve de desde_x a hasta_x y se queda quieta otra vez."""
    def funcion(avance):
        t = min(1.0, max(0.0, (avance - quieto) / (1 - 2 * quieto)))
        return dedos, desde_x + (hasta_x - desde_x) * t, y
    return funcion


def disparos(gestos, fotogramas):
    procesador = Procesador(gestos, dict(DETECCION))
    disparados = []
    for t, lecturas in fotogramas:
        disparados += procesador.procesar(lecturas, t)["disparados"]
    return disparados


def pose(id, pose_nombre, lado="cualquiera", **campos):
    return gesto(id, "pose", pose=pose_nombre, mano=lado, tiempo_mantenido=0.3, **campos)


# ---------- Lateralidad ----------

def test_la_lateralidad_no_depende_del_orden_de_deteccion():
    a, b = {"n": "a"}, {"n": "b"}
    assert asignar_manos([("derecha", 0.9, a), ("izquierda", 0.8, b)]) == {"derecha": a, "izquierda": b}
    a, b = {"n": "a"}, {"n": "b"}
    assert asignar_manos([("izquierda", 0.8, b), ("derecha", 0.9, a)]) == {"derecha": a, "izquierda": b}


def test_si_las_dos_dicen_ser_la_misma_mano_la_menos_segura_pasa_a_la_otra():
    a, b = {"n": "a"}, {"n": "b"}
    manos = asignar_manos([("derecha", 0.6, a), ("derecha", 0.9, b)])
    assert manos["derecha"] is b and manos["izquierda"] is a
    assert a["mano"] == "izquierda"


def test_la_lateralidad_se_invierte_si_la_imagen_no_esta_volteada():
    assert lateralidad("Left") == "izquierda" and lateralidad("Right") == "derecha"
    assert lateralidad("Left", volteada=False) == "derecha"
    assert lateralidad("Right", volteada=False) == "izquierda"


# ---------- Gestos de una mano ----------

def test_una_sola_mano_en_pantalla_sigue_funcionando_con_cualquiera_de_las_dos():
    g = pose("v", "Victory")
    assert disparos([g], escena(1.0, derecha=quieta(VICTORIA, 0.6))) == ["v"]
    assert disparos([g], escena(1.0, izquierda=quieta(VICTORIA, 0.4))) == ["v"]


def test_dos_manos_haciendo_lo_mismo_no_disparan_dos_veces():
    g = pose("v", "Victory")
    fotogramas = escena(3.0, izquierda=quieta(VICTORIA, 0.3), derecha=quieta(VICTORIA, 0.7))
    assert disparos([g], fotogramas) == ["v"]   # 3 s mantenidas: una sola vez (no "repetir")


def test_la_otra_mano_no_repite_el_gesto_aunque_llegue_mas_tarde():
    g = pose("v", "Victory", pausa=0.5)
    # La derecha hace Victoria; luego aparece la izquierda haciendo también Victoria
    fotogramas = escena(1.0, derecha=quieta(VICTORIA, 0.7))
    fotogramas += escena(2.0, izquierda=quieta(VICTORIA, 0.3), derecha=quieta(VICTORIA, 0.7), desde=1.05)
    assert disparos([g], fotogramas) == ["v"]


def test_un_gesto_de_la_mano_izquierda_solo_lo_hace_la_izquierda():
    g = pose("v", "Victory", lado="izquierda")
    assert disparos([g], escena(1.0, derecha=quieta(VICTORIA, 0.6))) == []
    assert disparos([g], escena(1.0, izquierda=quieta(PUNO, 0.3), derecha=quieta(VICTORIA, 0.7))) == []
    assert disparos([g], escena(1.0, izquierda=quieta(VICTORIA, 0.3), derecha=quieta(PUNO, 0.7))) == ["v"]


def test_cada_mano_tiene_sus_propias_secuencias():
    """Palma -> puño con la derecha mientras la izquierda está quieta con otra pose."""
    g = gesto("s", "secuencia", desde="Open_Palm", hasta="Closed_Fist")
    derecha = lambda avance: (TODOS if avance < 0.5 else PUNO, 0.7, 0.5)   # noqa: E731
    assert disparos([g], escena(1.6, izquierda=quieta(INDICE, 0.3), derecha=derecha)) == ["s"]


def test_un_movimiento_personalizado_con_la_otra_mano_en_pantalla():
    """Grabado con una mano; al hacerlo, la otra mano está a la vista (quieta)."""
    seguidor = pers.Seguidor(segundos=5)
    for t, lecturas in escena(1.5, derecha=recorrido(INDICE, 0.5, 0.8)):
        seguidor.anadir(t, lecturas["derecha"])
    muestra, duracion = pers.muestra_movimiento(seguidor, t, 5)
    g = gesto("barrido", "movimiento", personalizado=True, muestras=[muestra] * 5, duracion=duracion)
    con_otra = escena(1.5, izquierda=quieta(TODOS, 0.2), derecha=recorrido(INDICE, 0.5, 0.8))
    assert disparos([g], con_otra) == ["barrido"]
    # La izquierda haciendo el mismo recorrido con el índice también vale (mano "cualquiera"),
    # pero la izquierda con la palma abierta, no
    assert disparos([g], escena(1.5, izquierda=recorrido(INDICE, 0.2, 0.5), derecha=quieta(PUNO, 0.8))) == ["barrido"]
    assert disparos([g], escena(1.5, izquierda=recorrido(TODOS, 0.2, 0.5), derecha=quieta(PUNO, 0.8))) == []


# ---------- Las dos manos a la vez ----------

def test_pose_predefinida_con_las_dos_manos():
    g = pose("dos_palmas", "Open_Palm", lado="ambas")
    assert disparos([g], escena(1.0, izquierda=quieta(TODOS, 0.3), derecha=quieta(TODOS, 0.7))) == ["dos_palmas"]
    assert disparos([g], escena(1.0, derecha=quieta(TODOS, 0.7))) == []                          # una sola
    assert disparos([g], escena(1.0, izquierda=quieta(PUNO, 0.3), derecha=quieta(TODOS, 0.7))) == []


def test_el_gesto_de_dos_manos_gana_y_no_se_dispara_tambien_el_de_una():
    una = pose("palma", "Open_Palm")
    dos = pose("dos_palmas", "Open_Palm", lado="ambas")
    fotogramas = escena(2.0, izquierda=quieta(TODOS, 0.3), derecha=quieta(TODOS, 0.7))
    assert disparos([una, dos], fotogramas) == ["dos_palmas"]


def test_pose_personalizada_de_dos_manos_comprueba_cada_mano():
    muestra = dos_manos.pose_doble(mano("izquierda", INDICE, 0.3), mano("derecha", TODOS, 0.7))
    g = gesto("mezcla", "pose", personalizado=True, mano="ambas", pose="custom:mezcla",
              muestras=[muestra] * 5, tiempo_mantenido=0.3)
    assert disparos([g], escena(1.0, izquierda=quieta(INDICE, 0.3), derecha=quieta(TODOS, 0.7))) == ["mezcla"]
    # Las formas cambiadas de mano no valen
    assert disparos([g], escena(1.0, izquierda=quieta(TODOS, 0.3), derecha=quieta(INDICE, 0.7))) == []
    detalle = {}
    viva = dos_manos.pose_doble(mano("izquierda", PUNO, 0.3), mano("derecha", TODOS, 0.7))
    assert dos_manos.parecido_pose(viva, [muestra], detalle) == 0.0
    assert detalle["dedos"] == [["izquierda", "indice"]]


def grabar_dos(izquierda, derecha, segundos=1.5):
    seguidor = dos_manos.SeguidorDos(segundos=5)
    for t, lecturas in escena(segundos, izquierda=izquierda, derecha=derecha):
        seguidor.anadir(t, lecturas["izquierda"], lecturas["derecha"])
    return dos_manos.muestra_movimiento(seguidor, t, 5)


def gesto_juntar():
    """Grabado: las dos manos con la palma abierta se acercan (de 0,2/0,8 a 0,4/0,6)."""
    muestras, duraciones = [], []
    for i in range(5):
        muestra, duracion = grabar_dos(recorrido(TODOS, 0.2, 0.4 + 0.005 * i), recorrido(TODOS, 0.8, 0.6 - 0.005 * i),
                                       segundos=1.4 + 0.1 * i)
        muestras.append(muestra)
        duraciones.append(duracion)
    g = gesto("juntar", "movimiento", personalizado=True, mano="ambas", muestras=muestras,
              duracion=sum(duraciones) / 5)
    sugeridos = pers.umbrales_sugeridos(muestras)
    g.update(umbral_forma=sugeridos["forma"], umbral_recorrido=sugeridos["recorrido"])
    return g


def test_movimiento_de_dos_manos_que_se_acercan():
    g = gesto_juntar()
    assert disparos([g], escena(1.5, izquierda=recorrido(TODOS, 0.2, 0.4), derecha=recorrido(TODOS, 0.8, 0.6))) == ["juntar"]


def test_movimiento_de_dos_manos_que_se_separan_no_vale():
    g = gesto_juntar()
    assert disparos([g], escena(1.5, izquierda=recorrido(TODOS, 0.4, 0.2), derecha=recorrido(TODOS, 0.6, 0.8))) == []


def test_movimiento_de_dos_manos_en_paralelo_no_vale():
    """Las dos a la derecha a la vez: la izquierda hace lo grabado, la derecha no, y la
    distancia entre ellas no cambia."""
    g = gesto_juntar()
    assert disparos([g], escena(1.5, izquierda=recorrido(TODOS, 0.2, 0.4), derecha=recorrido(TODOS, 0.6, 0.8))) == []


def test_movimiento_de_dos_manos_con_otra_forma_no_vale():
    g = gesto_juntar()
    assert disparos([g], escena(1.5, izquierda=recorrido(PUNO, 0.2, 0.4), derecha=recorrido(TODOS, 0.8, 0.6))) == []
    assert disparos([g], escena(1.5, izquierda=recorrido(TODOS, 0.2, 0.4), derecha=recorrido(INDICE, 0.8, 0.6))) == []


def test_movimiento_de_dos_manos_con_una_sola_mano_no_vale():
    g = gesto_juntar()
    assert disparos([g], escena(1.5, derecha=recorrido(TODOS, 0.8, 0.6))) == []


def test_movimiento_de_dos_manos_puntuaciones_por_separado():
    g = gesto_juntar()
    seguidor = dos_manos.SeguidorDos()
    evaluacion = None
    for t, lecturas in escena(1.5, izquierda=recorrido(TODOS, 0.4, 0.2), derecha=recorrido(TODOS, 0.6, 0.8)):
        seguidor.anadir(t, lecturas["izquierda"], lecturas["derecha"])
        evaluacion = dos_manos.evaluar_movimiento(g, seguidor, t) or evaluacion
    assert evaluacion["forma"] >= evaluacion["umbral_forma"]        # la forma sí coincide
    assert evaluacion["recorrido"] < evaluacion["umbral_recorrido"]  # el movimiento, no
    assert evaluacion["relacion"] < 0.5                              # se separan en vez de acercarse


def test_calidad_de_muestras_de_dos_manos():
    buenas = [grabar_dos(recorrido(TODOS, 0.2, 0.4), recorrido(TODOS, 0.8, 0.6), segundos=1.3 + 0.1 * i)[0]
              for i in range(4)]
    mala = grabar_dos(recorrido(TODOS, 0.4, 0.2), recorrido(TODOS, 0.6, 0.8))[0]   # se separan
    assert pers.muestra_rara(buenas + [mala], "movimiento") == 4
    assert pers.muestra_rara(buenas, "movimiento") is None


# ---------- Rendimiento ----------

@pytest.mark.rendimiento
def test_procesado_con_dos_manos():
    """Con dos manos se procesa el doble de manos: el coste añadido sigue siendo pequeño
    frente a los 33 ms de un fotograma a 30 FPS."""
    from herramientas.medir_procesado import medir
    base = min(medir(personalizados=False, manos=1)["media_ms"] for _ in range(2))
    dos = min(medir(manos=2)["media_ms"] for _ in range(2))
    assert dos - base < 6.0, (dos, base)


# ---------- Guardar, importar y elegir mano ----------

def test_exportar_e_importar_gestos_de_dos_manos():
    import json
    from nucleo import config as configuracion
    from nucleo import intercambio
    pose_dos = dos_manos.pose_doble(mano("izquierda", INDICE, 0.3), mano("derecha", TODOS, 0.7))
    g_pose = gesto("mezcla", "pose", personalizado=True, mano="ambas", pose="custom:mezcla", muestras=[pose_dos] * 5)
    g_mov = gesto_juntar()
    config = configuracion.completar(json.loads(json.dumps(configuracion.POR_DEFECTO)))
    datos = json.loads(json.dumps(intercambio.exportar([g_pose, g_mov])))
    intercambio.importar(datos, config)
    importados = {g["nombre"]: g for g in config["gestos"] if g.get("personalizado")}
    assert importados["mezcla"]["mano"] == "ambas" and importados["juntar"]["mano"] == "ambas"
    assert importados["juntar"]["muestras"] == g_mov["muestras"]
    # Muestras de dos manos con la mano cambiada a mano en el archivo: vuelve a "ambas"
    datos["gestos"][0]["mano"] = "derecha"
    assert intercambio._limpiar(datos["gestos"][0])["mano"] == "ambas"
    # Una muestra de dos manos rota (le falta una mano): se descarta el gesto
    datos["gestos"][0]["muestras"][0] = {"izquierda": datos["gestos"][0]["muestras"][0]["izquierda"]}
    assert intercambio._limpiar(datos["gestos"][0]) is None


def test_que_manos_admite_cada_gesto():
    from servicios.lista_gestos import mano_no_permitida
    assert mano_no_permitida(pose("v", "Victory"), "ambas") is None
    assert mano_no_permitida(gesto("s", "secuencia", desde="Open_Palm", hasta="Closed_Fist"), "ambas")
    una = gesto("p", "pose", personalizado=True, pose="custom:p",
                muestras=[pers.normalizar_pose(mano_sintetica(INDICE), "derecha")])
    assert mano_no_permitida(una, "ambas") and mano_no_permitida(una, "izquierda") is None
    dos = gesto_juntar()
    assert mano_no_permitida(dos, "derecha") and mano_no_permitida(dos, "ambas") is None


def test_las_poses_de_dos_manos_no_se_ofrecen_en_las_secuencias():
    import json
    from nucleo import config as configuracion
    config = configuracion.completar(json.loads(json.dumps(configuracion.POR_DEFECTO)))
    pose_dos = dos_manos.pose_doble(mano("izquierda", INDICE, 0.3), mano("derecha", TODOS, 0.7))
    config["gestos"].append(configuracion.completar_gesto(
        gesto("mezcla", "pose", personalizado=True, mano="ambas", pose="custom:mezcla", muestras=[pose_dos] * 5)))
    assert "custom:mezcla" not in configuracion.poses_disponibles(config)
