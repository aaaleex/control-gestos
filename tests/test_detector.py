"""Pruebas del detector de gestos (pose, secuencia, movimiento). No necesitan cámara.

Ejecutar con:  .venv\\Scripts\\python.exe -m pytest
"""
from utilidades import Simulador, gesto

PALMA, PUNO = {"Open_Palm": 0.9}, {"Closed_Fist": 0.9}
NADA = {}  # hay mano, pero ninguna pose clara
PULGAR = {"Thumb_Up": 0.9}


def secuencias():
    return [
        gesto("minimizar", "secuencia", desde="Open_Palm", hasta="Closed_Fist",
              tiempo_mantenido=0.15, pausa=1.0),
        gesto("restaurar", "secuencia", desde="Closed_Fist", hasta="Open_Palm",
              tiempo_mantenido=0.15, pausa=1.0),
    ]


# ---------- Secuencias (las mismas reglas que en la versión 1) ----------

def test_palma_a_puno_minimiza():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(PUNO, 0.5).disparados == ["minimizar"]


def test_puno_a_palma_restaura():
    assert Simulador(secuencias()).ver(PUNO, 0.5).ver(PALMA, 0.5).disparados == ["restaurar"]


def test_pose_suelta_no_dispara_una_secuencia():
    assert Simulador(secuencias()).ver(PUNO, 3).disparados == []


def test_pose_inicial_demasiado_breve_no_cuenta():
    assert Simulador(secuencias()).ver(PALMA, 0.1).ver(PUNO, 0.5).disparados == []


def test_pose_final_demasiado_breve_no_cuenta():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(PUNO, 0.1).ver(NADA, 0.5).disparados == []


def test_fotogramas_sin_pose_en_medio_se_toleran():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(NADA, 0.3).ver(PUNO, 0.5).disparados == ["minimizar"]


def test_cambio_demasiado_lento_no_dispara():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(NADA, 1.5).ver(PUNO, 0.5).disparados == []


def test_mano_desaparece_reinicia_secuencia():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(None, 0.5).ver(PUNO, 0.5).disparados == []


def test_parpadeo_breve_de_la_mano_no_reinicia():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(None, 0.1).ver(PUNO, 0.5).disparados == ["minimizar"]


def test_otra_pose_en_medio_rompe_la_secuencia():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(PULGAR, 0.5).ver(PUNO, 0.5).disparados == []


def test_pausa_evita_disparos_repetidos():
    s = Simulador(secuencias()).ver(PALMA, 0.5).ver(PUNO, 0.3).ver(PALMA, 0.5)
    assert s.disparados == ["minimizar"]


def test_tras_la_pausa_se_puede_encadenar():
    s = Simulador(secuencias()).ver(PALMA, 0.5).ver(PUNO, 1.5).ver(PALMA, 0.5)
    assert s.disparados == ["minimizar", "restaurar"]


def test_mantener_la_pose_final_no_repite_la_accion():
    assert Simulador(secuencias()).ver(PALMA, 0.5).ver(PUNO, 5).disparados == ["minimizar"]


def test_secuencia_desactivada_no_dispara():
    gestos = secuencias()
    gestos[0]["activo"] = False
    assert Simulador(gestos).ver(PALMA, 0.5).ver(PUNO, 0.5).disparados == []


def test_cambios_en_un_gesto_se_aplican_al_momento():
    gestos = secuencias()
    gestos[1]["activo"] = False  # solo nos interesa minimizar
    s = Simulador(gestos)
    gestos[0]["activo"] = False
    s.ver(PALMA, 0.5).ver(PUNO, 0.5)
    gestos[0]["activo"] = True
    s.ver(PALMA, 0.5).ver(PUNO, 0.5)
    assert s.disparados == ["minimizar"]


# ---------- Poses mantenidas ----------

def test_pose_mantenida_dispara_tras_su_tiempo():
    s = Simulador([gesto("volumen", "pose", pose="Thumb_Up", tiempo_mantenido=0.5)])
    s.ver(PULGAR, 0.4)
    assert s.disparados == []
    s.ver(PULGAR, 0.2)
    assert s.disparados == ["volumen"]


def test_pose_mantenida_dispara_una_sola_vez():
    s = Simulador([gesto("volumen", "pose", pose="Thumb_Up", tiempo_mantenido=0.3)]).ver(PULGAR, 4)
    assert s.disparados == ["volumen"]


def test_soltar_y_repetir_la_pose_vuelve_a_disparar():
    s = Simulador([gesto("volumen", "pose", pose="Thumb_Up", tiempo_mantenido=0.3, pausa=0.5)])
    s.ver(PULGAR, 0.6).ver(NADA, 0.6).ver(PULGAR, 0.6)
    assert s.disparados == ["volumen", "volumen"]


def test_pose_con_repetir_se_repite_mientras_se_mantiene():
    s = Simulador([gesto("volumen", "pose", pose="Thumb_Up", tiempo_mantenido=0.3,
                         pausa=0.5, repetir=True)])
    s.ver(PULGAR, 1.85)  # dispara a 0,3 s y luego cada 0,5 s: 0,3 · 0,8 · 1,3 · 1,8
    assert s.disparados == ["volumen"] * 4


def test_secuencia_tiene_prioridad_sobre_la_pose_que_la_forma():
    gestos = secuencias() + [gesto("pose_palma", "pose", pose="Open_Palm", tiempo_mantenido=0.3)]
    s = Simulador(gestos).ver(PALMA, 0.6).ver(PUNO, 0.5)
    assert s.disparados == ["minimizar"]


def test_pose_de_una_secuencia_sigue_funcionando_si_se_mantiene_mucho():
    gestos = secuencias() + [gesto("pose_palma", "pose", pose="Open_Palm", tiempo_mantenido=0.3)]
    assert Simulador(gestos).ver(PALMA, 1.2).disparados == ["pose_palma"]


def test_accion_delicada_exige_mantener_mas_tiempo():
    g = gesto("bloquear", "pose", pose="Thumb_Up", tiempo_mantenido=0.3, accion={"tipo": "bloquear_equipo"})
    s = Simulador([g], delicadas={"bloquear_equipo"}).ver(PULGAR, 1.0)
    assert s.disparados == []
    s.ver(PULGAR, 0.5)
    assert s.disparados == ["bloquear"]


def test_distingue_mano_izquierda_y_derecha():
    g = gesto("solo_izq", "pose", pose="Thumb_Up", tiempo_mantenido=0.3, mano="izquierda")
    s = Simulador([g]).ver(PULGAR, 1, mano="derecha")
    assert s.disparados == []
    s.ver(NADA, 0.2, mano="izquierda").ver(PULGAR, 1, mano="izquierda")
    assert s.disparados == ["solo_izq"]


def test_sensibilidad_baja_ignora_poses_dudosas():
    dudoso = {"Thumb_Up": 0.55}
    exigente = gesto("exigente", "pose", pose="Thumb_Up", tiempo_mantenido=0.3, sensibilidad=0.3)
    sensible = gesto("sensible", "pose", pose="Thumb_Up", tiempo_mantenido=0.3, sensibilidad=0.6)
    assert Simulador([exigente]).ver(dudoso, 1).disparados == []
    assert Simulador([sensible]).ver(dudoso, 1).disparados == ["sensible"]


def test_tras_un_gesto_otro_espera_la_pausa():
    gestos = [gesto("a", "pose", pose="Thumb_Up", tiempo_mantenido=0.3, pausa=1.0),
              gesto("b", "pose", pose="Victory", tiempo_mantenido=0.3)]
    s = Simulador(gestos).ver(PULGAR, 0.4).ver({"Victory": 0.9}, 0.5)
    assert s.disparados == ["a"]  # la victoria empezó durante la pausa: hay que repetirla


# ---------- Movimiento ----------

def deslizar(direccion):
    return [gesto(f"deslizar_{direccion}", "movimiento", movimiento=direccion)]


def test_deslizar_a_la_derecha():
    # tamaño de mano 0,15: 2 manos = 0,3 de imagen; a 1,2 por segundo se recorre en 0,25 s
    s = Simulador(deslizar("derecha")).ver(NADA, 0.4, movimiento=(1.2, 0))
    assert s.disparados == ["deslizar_derecha"]


def test_deslizar_hacia_arriba():
    s = Simulador(deslizar("arriba")).ver(NADA, 0.4, movimiento=(0, -1.2))
    assert s.disparados == ["deslizar_arriba"]


def test_movimiento_en_otra_direccion_no_cuenta():
    assert Simulador(deslizar("izquierda")).ver(NADA, 0.4, movimiento=(1.2, 0)).disparados == []


def test_movimiento_lento_no_cuenta():
    assert Simulador(deslizar("derecha")).ver(NADA, 2, movimiento=(0.2, 0)).disparados == []


def test_movimiento_en_diagonal_no_cuenta():
    assert Simulador(deslizar("derecha")).ver(NADA, 0.4, movimiento=(1.2, 1.0)).disparados == []


def test_un_deslizamiento_dispara_una_sola_vez():
    s = Simulador(deslizar("derecha")).ver(NADA, 0.8, movimiento=(1.2, 0))
    assert s.disparados == ["deslizar_derecha"]
