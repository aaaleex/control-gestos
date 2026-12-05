"""Gestos personalizados de movimiento: tienen que coincidir la FORMA de la mano y el RECORRIDO.

Sin cámara: las manos son sintéticas (tests/utilidades.py) y se mueven por la imagen
fotograma a fotograma, igual que las procesaría el hilo de cámara.
"""
import math

import pytest

from utilidades import gesto, lectura, mano_sintetica

from motor import personalizados as pers
from motor.detector import Detector
from motor.suavizado import Suavizador

FPS = 30
TODOS = ("pulgar", "indice", "corazon", "anular", "menique")
INDICE = ("indice",)
PUNO = ()


def rotar(mundo, grados):
    """Gira la mano en el plano de la imagen (alrededor de la muñeca)."""
    a = math.radians(grados)
    c, s = math.cos(a), math.sin(a)
    return [(x * c - y * s, x * s + y * c, z) for x, y, z in mundo]


def fotogramas(forma, recorrido, segundos=0.8, quieto=0.4, escala=1.0, rotacion=0.0,
               desplazamiento=(0.0, 0.0), mano="derecha"):
    """Lecturas (t, lectura) de una mano con `forma` que hace `recorrido`.

    forma: dedos estirados, o una función t(0-1) -> dedos estirados (si cambia por el camino).
    recorrido: función t(0-1) -> (x, y) en la imagen. Antes y después, la mano está quieta.
    escala: tamaño de la mano en la imagen (más cerca de la cámara = más grande).
    """
    lecturas = []
    total = quieto + segundos + quieto
    for i in range(round(total * FPS) + 1):
        t = i / FPS
        avance = min(1.0, max(0.0, (t - quieto) / segundos))
        x, y = recorrido(avance)
        x = 0.5 + (x - 0.5) * escala + desplazamiento[0]
        y = 0.5 + (y - 0.5) * escala + desplazamiento[1]
        dedos = forma(avance) if callable(forma) else forma
        mundo = rotar(mano_sintetica(dedos), rotacion)
        if mano == "izquierda":
            mundo = [(-px, py, pz) for px, py, pz in mundo]
        lecturas.append((t, lectura(mundo=mundo, x=x, y=y, tamano=0.12 * escala, mano=mano)))
    return lecturas


def a_la_derecha(t):
    return 0.3 + 0.4 * t, 0.5


def hacia_abajo(t):
    return 0.5, 0.3 + 0.4 * t


def grabar(forma, recorrido=a_la_derecha, **opciones):
    """Graba una muestra como lo hace el asistente: pasa las lecturas por un Seguidor."""
    seguidor = pers.Seguidor(segundos=5.0)
    lecturas = fotogramas(forma, recorrido, **opciones)
    for t, lec in lecturas:
        seguidor.anadir(t, lec)
    muestra = pers.muestra_movimiento(seguidor, lecturas[-1][0], 5.0)
    assert muestra is not None
    return muestra


def gesto_grabado(forma, recorrido=a_la_derecha, n=5):
    """Gesto de movimiento grabado con n muestras algo distintas entre sí (como de verdad)."""
    muestras, duraciones = [], []
    for i in range(n):
        muestra, duracion = grabar(forma, recorrido, escala=0.9 + 0.05 * i, segundos=0.7 + 0.05 * i)
        muestras.append(muestra)
        duraciones.append(duracion)
    g = gesto("mi_gesto", "movimiento", personalizado=True, muestras=muestras,
              duracion=sum(duraciones) / n)
    # Como el asistente: umbrales calculados con las muestras
    sugeridos = pers.umbrales_sugeridos(muestras)
    g.update(umbral_forma=sugeridos["forma"], umbral_recorrido=sugeridos["recorrido"])
    return g


def disparos(g, lecturas):
    """Pasa las lecturas por el mismo camino que el hilo de cámara. Devuelve los disparos."""
    detector = Detector([g], {"tiempo_estable": 0.15, "tiempo_max_cambio": 1.0,
                              "tiempo_sin_mano": 0.3, "extra_delicadas": 1.0})
    seguidor, suavizador, disparados = pers.Seguidor(), Suavizador(), []
    for t, lec in lecturas:
        seguidor.anadir(t, lec)
        poses = suavizador.actualizar(pers.puntuar(lec, [g], seguidor, t))
        disparados += detector.actualizar(lec, poses, t)
        if detector.disparo_reciente:
            seguidor.vaciar()
    return disparados


# ---------- El fallo original ----------

def test_gesto_con_el_indice_no_se_activa_con_el_puno():
    """Grabado con el índice estirado; un puño haciendo el mismo recorrido NO debe activarlo."""
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(INDICE, a_la_derecha)) == ["mi_gesto"]   # con el índice, sí
    assert disparos(g, fotogramas(PUNO, a_la_derecha)) == []               # con el puño, no


def test_gesto_con_el_indice_no_se_activa_con_la_palma_abierta():
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(TODOS, a_la_derecha)) == []


# ---------- Criterio 2: tolera posición, distancia, giro ligero y velocidad ----------

def test_se_activa_en_otra_zona_de_la_imagen():
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(INDICE, a_la_derecha, desplazamiento=(-0.15, 0.25))) == ["mi_gesto"]


def test_se_activa_mas_lejos_y_mas_cerca_de_la_camara():
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(INDICE, a_la_derecha, escala=0.6)) == ["mi_gesto"]   # lejos
    assert disparos(g, fotogramas(INDICE, a_la_derecha, escala=1.5)) == ["mi_gesto"]   # cerca


def test_se_activa_con_la_mano_algo_girada():
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(INDICE, a_la_derecha, rotacion=15)) == ["mi_gesto"]
    assert disparos(g, fotogramas(INDICE, a_la_derecha, rotacion=-20)) == ["mi_gesto"]


def test_un_giro_grande_ya_no_es_la_misma_forma():
    """El índice apuntando hacia abajo no es "el índice hacia arriba girado un poco"."""
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(INDICE, a_la_derecha, rotacion=180)) == []


def test_se_activa_mas_deprisa_o_mas_despacio():
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(INDICE, a_la_derecha, segundos=0.45)) == ["mi_gesto"]
    assert disparos(g, fotogramas(INDICE, a_la_derecha, segundos=1.3)) == ["mi_gesto"]


def test_espejo_coherente_entre_manos():
    """Grabado con la derecha y hecho con la izquierda (mano "cualquiera"): la forma se
    compara reflejada y el recorrido en pantalla, así que "a la derecha" sigue siendo a la
    derecha y el índice sigue siendo el índice."""
    g = gesto_grabado(("pulgar", "indice"))   # una "L": no es simétrica
    assert disparos(g, fotogramas(("pulgar", "indice"), a_la_derecha, mano="izquierda")) == ["mi_gesto"]
    assert disparos(g, fotogramas(PUNO, a_la_derecha, mano="izquierda")) == []


# ---------- Criterio 3: forma y recorrido tienen que coincidir los dos ----------

def test_forma_correcta_con_recorrido_distinto_no_lo_activa():
    g = gesto_grabado(INDICE)
    assert disparos(g, fotogramas(INDICE, hacia_abajo)) == []


def test_recorrido_correcto_con_forma_distinta_no_lo_activa():
    g = gesto_grabado(INDICE)
    for otra in (PUNO, TODOS, ("indice", "corazon"), ("menique",)):
        assert disparos(g, fotogramas(otra, a_la_derecha)) == [], otra


def test_cada_parte_tiene_su_puntuacion_y_su_umbral():
    """La evaluación dice cuál de las dos falla (es lo que enseña la pantalla de prueba)."""
    g = gesto_grabado(INDICE)

    def evaluar(forma, recorrido):
        seguidor = pers.Seguidor()
        resultado = None
        for t, lec in fotogramas(forma, recorrido):
            seguidor.anadir(t, lec)
            resultado = pers.evaluar_movimiento(g, seguidor, t) or resultado
        return resultado

    bien = evaluar(INDICE, a_la_derecha)
    assert bien["forma"] >= bien["umbral_forma"] and bien["recorrido"] >= bien["umbral_recorrido"]
    mal_recorrido = evaluar(INDICE, hacia_abajo)
    assert mal_recorrido["forma"] >= mal_recorrido["umbral_forma"]
    assert mal_recorrido["recorrido"] < mal_recorrido["umbral_recorrido"]
    mala_forma = evaluar(TODOS, a_la_derecha)
    assert mala_forma["forma"] < mala_forma["umbral_forma"]
    assert mala_forma["recorrido"] >= mala_forma["umbral_recorrido"]


def test_un_dedo_al_reves_descarta_el_gesto_aunque_el_resto_se_parezca():
    """Comprobación estricta: grabado con índice y corazón; con solo el índice, el corazón
    está cerrado cuando tenía que estar estirado."""
    muestra, _ = grabar(("indice", "corazon"))
    seguidor = pers.Seguidor()
    lecturas = fotogramas(INDICE, a_la_derecha)
    for t, lec in lecturas:
        seguidor.anadir(t, lec)
    trayectoria, formas, _ = pers._tramo(seguidor, 5.0, lecturas[-1][0])
    resultado = pers.comparar_movimiento(trayectoria, formas, [muestra])
    assert resultado["dedos"] == ["corazon"]
    assert resultado["forma"] == 0.0
    assert resultado["recorrido"] > 0.9   # el recorrido sí coincide


def test_la_forma_se_compara_en_cada_instante():
    """Grabado abriendo la mano a mitad de camino (puño -> palma): hacerlo todo el rato con
    la palma, o todo el rato con el puño, no vale; abriéndola, sí."""
    def abrir(t):
        return PUNO if t < 0.5 else TODOS

    g = gesto_grabado(abrir)
    assert disparos(g, fotogramas(abrir, a_la_derecha)) == ["mi_gesto"]
    assert disparos(g, fotogramas(TODOS, a_la_derecha)) == []
    assert disparos(g, fotogramas(PUNO, a_la_derecha)) == []


# ---------- Criterio 4: muestras mal grabadas ----------

def test_detecta_una_muestra_grabada_con_otra_forma():
    muestras = [grabar(INDICE, escala=e)[0] for e in (0.9, 1.0, 1.1, 1.2)]
    muestras.insert(2, grabar(TODOS)[0])   # una con la palma abierta, por error
    assert pers.muestra_rara(muestras, "movimiento") == 2


def test_detecta_una_muestra_con_otro_recorrido():
    muestras = [grabar(INDICE, escala=e)[0] for e in (0.9, 1.0, 1.1, 1.2)]
    muestras.append(grabar(INDICE, hacia_abajo)[0])
    assert pers.muestra_rara(muestras, "movimiento") == 4


def test_muestras_buenas_sin_avisos_y_resumen_de_calidad():
    muestras = [grabar(INDICE, escala=e)[0] for e in (0.9, 1.0, 1.1, 1.2, 0.8)]
    assert pers.muestra_rara(muestras, "movimiento") is None
    resumen = pers.resumen_calidad(muestras, "movimiento")
    assert resumen["buenas"] == resumen["total"] == 5
    assert resumen["forma"] > 0.9 and resumen["recorrido"] > 0.9


# ---------- Umbrales automáticos ----------

def test_umbrales_sugeridos_avisan_si_se_confunde_con_otro_gesto():
    nuevo = [grabar(INDICE, escala=e)[0] for e in (0.9, 1.0, 1.1, 1.2, 0.8)]
    igual = gesto("viejo", "movimiento", personalizado=True, muestras=[grabar(INDICE)[0]])
    distinto = gesto("otro", "movimiento", personalizado=True, muestras=[grabar(TODOS)[0]])
    sugeridos = pers.umbrales_sugeridos(nuevo, [igual, distinto])
    assert [nombre for nombre, *_ in sugeridos["confusiones"]] == ["viejo"]
    sin_conflicto = pers.umbrales_sugeridos(nuevo, [distinto])
    assert sin_conflicto["confusiones"] == []
    assert 0.3 <= sin_conflicto["forma"] <= 0.8 and 0.3 <= sin_conflicto["recorrido"] <= 0.8


def test_umbrales_sugeridos_tienen_en_cuenta_los_gestos_de_fondo():
    nuevo = [grabar(INDICE, escala=e)[0] for e in (0.9, 1.0, 1.1, 1.2, 0.8)]
    fondo = [grabar(INDICE, escala=1.05)[0]]   # p. ej. un movimiento que haces sin querer
    assert pers.umbrales_sugeridos(nuevo, fondo=fondo)["confusiones"]


def test_la_sensibilidad_mueve_los_dos_umbrales():
    g = gesto("g", "movimiento", personalizado=True, umbral_forma=0.6, umbral_recorrido=0.5)
    g["sensibilidad"] = 0.5
    assert pers.umbrales(g) == (0.6, 0.5)
    g["sensibilidad"] = 0.9
    forma, recorrido = pers.umbrales(g)
    assert forma < 0.6 and recorrido < 0.5


# ---------- Compatibilidad ----------

def test_los_movimientos_del_metodo_antiguo_se_marcan_y_desactivan_sin_borrarlos():
    antiguo = gesto("viejo", "movimiento", personalizado=True, muestras=[[[0, 0], [1, 0]]])
    vacio = gesto("vacio", "movimiento", personalizado=True, muestras=[])
    nuevo = gesto_grabado(INDICE)
    pose = gesto("pose", "pose", personalizado=True, muestras=[[[0, 0, 0]] * 21], pose="custom:pose")
    marcados = pers.marcar_antiguos([antiguo, vacio, nuevo, pose])
    assert marcados == [antiguo, vacio]
    assert antiguo["metodo_antiguo"] and not antiguo["activo"]
    assert antiguo["muestras"] == [[[0, 0], [1, 0]]]       # no se borra nada
    assert not nuevo.get("metodo_antiguo") and nuevo["activo"]
    assert not pose.get("metodo_antiguo")
    # Un gesto antiguo no se puntúa (no puede dispararse)
    antiguo["activo"] = True
    assert disparos(antiguo, fotogramas(INDICE, a_la_derecha)) == []


def test_las_poses_personalizadas_tambien_comprueban_los_dedos():
    con_dos = pers.normalizar_pose(mano_sintetica(("indice", "corazon")), "derecha")
    solo_indice = pers.normalizar_pose(mano_sintetica(INDICE), "derecha")
    detalle = {}
    assert pers.parecido_pose(solo_indice, [con_dos], detalle) == 0.0
    assert detalle["dedos"] == ["corazon"]
    assert pers.parecido_pose(con_dos, [con_dos]) > 0.99


def test_pose_algo_girada_sigue_valiendo():
    muestra = pers.normalizar_pose(mano_sintetica(("indice", "corazon")), "derecha")
    girada = pers.normalizar_pose(rotar(mano_sintetica(("indice", "corazon")), 20), "derecha")
    assert pers.parecido_pose(girada, [muestra]) > 0.95


# ---------- Criterio 5: el procesado por fotograma no se dispara ----------

@pytest.mark.rendimiento
def test_procesado_por_fotograma_rapido():
    """Lo que añaden los gestos personalizados (4 movimientos y 2 poses) al procesado de cada
    fotograma tiene que ser poco frente a los 33 ms de un fotograma a 30 FPS (MediaPipe ya
    gasta 15-30 ms). Se resta una referencia medida en el mismo momento, porque los ms
    absolutos dependen de lo ocupado que esté el PC. Ver herramientas/medir_procesado.py."""
    from herramientas.medir_procesado import medir
    base = min(medir(personalizados=False)["media_ms"] for _ in range(2))
    con = min(medir()["media_ms"] for _ in range(2))
    assert con - base < 3.0, (con, base)
