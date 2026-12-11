"""Tutorial de primera vez: lógica sin pantalla (servicios/tutorial.py, sistema/camara_windows.py)."""
import copy

import pytest

from motor.poses_sinteticas import lectura as lectura_sintetica
from nucleo import config as configuracion
from servicios import tutorial as t
from sistema import camara_windows as cw

PASO = 1 / 30


def config():
    return configuracion.completar(copy.deepcopy(configuracion.POR_DEFECTO))


def mano(alto=0.4, centro=(0.5, 0.55)):
    return lectura_sintetica("abierta", centro=centro, alto_mano=alto, aspecto=16 / 9)


# ---------- Pasos y progreso ----------

def test_pasos_en_orden_y_perfil_antes_de_practicar():
    assert t.CLAVES[0] == "bienvenida" and t.CLAVES[-1] == "final"
    assert t.CLAVES.index("perfil") < t.CLAVES.index("gestos") < t.CLAVES.index("prueba")
    assert t.CON_CAMARA <= set(t.CLAVES)


def test_progreso_por_defecto_y_configuraciones_antiguas():
    c = config()
    assert c["interfaz"]["tutorial_progreso"] == t.PROGRESO_VACIO
    viejo = {"tutorial_visto": True}            # configuración de antes: sin la clave
    assert t.progreso(viejo) == t.PROGRESO_VACIO
    assert not t.se_puede_reanudar(viejo)
    assert t.progreso({"tutorial_progreso": "basura"}) == t.PROGRESO_VACIO
    assert t.progreso({"tutorial_progreso": {"paso": "no_existe"}})["paso"] == ""


def test_guardar_reanudar_y_borrar_el_progreso():
    interfaz = config()["interfaz"]
    t.guardar_progreso(interfaz, "bienvenida", "", [])
    assert not t.se_puede_reanudar(interfaz)
    t.guardar_progreso(interfaz, "gestos", "musica", ["pulgar_arriba"])
    assert t.se_puede_reanudar(interfaz)
    assert t.progreso(interfaz) == {"paso": "gestos", "perfil": "musica", "aprendidos": ["pulgar_arriba"]}
    t.guardar_progreso(interfaz, "final", "musica", [])
    assert not t.se_puede_reanudar(interfaz)
    t.borrar_progreso(interfaz)
    assert t.progreso(interfaz)["paso"] == ""


def test_la_configuracion_guardada_conserva_el_progreso(tmp_path):
    c = config()
    t.guardar_progreso(c["interfaz"], "luz", "", [])
    configuracion.guardar(c)
    assert t.progreso(configuracion.cargar()["interfaz"])["paso"] == "luz"


# ---------- Luz, distancia y avance solo ----------

def test_estado_de_la_luz():
    assert t.estado_luz(None) == (None, 0.0)
    assert t.estado_luz({"brillo": 120, "avisos": []})[0] == "bien"
    assert t.estado_luz({"brillo": 30, "avisos": ["oscura"]})[0] == "oscura"
    assert t.estado_luz({"brillo": 240, "avisos": ["quemada"]})[0] == "quemada"
    estado, nivel = t.estado_luz({"brillo": 150, "avisos": ["contraluz", "borrosa"]})
    assert estado == "contraluz" and 0 < nivel < 1


def test_estado_de_la_distancia():
    assert t.estado_distancia(None)[0] == "sin_mano"
    assert t.estado_distancia(mano(0.12))[0] == "lejos"
    assert t.estado_distancia(mano(0.40))[0] == "bien"
    assert t.estado_distancia(mano(1.0))[0] == "cerca"
    assert t.estado_distancia(mano(0.7, (0.5, 0.2)))[0] == "cortada"
    assert t.estado_distancia(mano(0.12))[1] < t.estado_distancia(mano(0.4))[1] < t.estado_distancia(mano(1.0))[1]


def test_avanza_solo_cuando_todo_esta_bien_un_rato_seguido():
    estable = t.Estabilidad(1.5)
    ahora = 0.0
    assert not estable.actualizar(True, ahora)
    ahora += 1.0
    assert not estable.actualizar(True, ahora)
    ahora += 0.1
    assert not estable.actualizar(False, ahora)        # un corte: vuelve a empezar
    for _ in range(14):
        ahora += 0.1
        assert not estable.actualizar(True, ahora)
    assert 0.8 < estable.fraccion(ahora) < 1
    ahora += 0.2
    assert estable.actualizar(True, ahora)


# ---------- Lecciones ----------

def test_cada_perfil_ensena_un_gesto_quieto_y_uno_de_movimiento():
    c = config()
    for perfil in t.LECCIONES:
        gestos = t.lecciones_de(perfil, c)
        assert 2 <= len(gestos) <= 3
        assert any(g["tipo"] == "pose" for g in gestos), perfil
        assert any(g["tipo"] == "movimiento" for g in gestos), perfil
        assert all(g["activo"] for g in gestos)
    # Las copias no tocan la configuración (los gestos siguen como estaban)
    assert not configuracion.buscar_gesto(c, "victoria")["activo"]


def test_mantener_una_pose_llena_el_anillo_y_se_consigue():
    c = config()
    gesto = t.copia_para_practicar(configuracion.buscar_gesto(c, "pulgar_arriba"))
    leccion = t.Leccion(gesto, c["deteccion"], 0.0)
    ahora, progresos, hecho = 0.0, [], False
    while ahora < 2 and not hecho:
        ahora += PASO
        hecho = leccion.actualizar(mano(), {"Thumb_Up": 0.9}, ahora)
        progresos.append(leccion.progreso)
    assert hecho and leccion.hecho
    assert progresos[-1] == 1.0
    assert any(0.2 < p < 0.9 for p in progresos)
    assert progresos[:-1] == sorted(progresos[:-1])     # solo sube mientras se mantiene
    assert not leccion.actualizar(mano(), {"Thumb_Up": 0.9}, ahora + 1)   # una sola vez


def test_soltar_la_pose_vacia_el_anillo():
    c = config()
    gesto = t.copia_para_practicar(configuracion.buscar_gesto(c, "pulgar_arriba"))
    leccion = t.Leccion(gesto, c["deteccion"], 0.0)
    for i in range(6):
        leccion.actualizar(mano(), {"Thumb_Up": 0.9}, i * PASO)
    assert leccion.progreso > 0
    leccion.actualizar(mano(), {"Open_Palm": 0.9}, 0.6)
    assert leccion.progreso == 0.0


def test_deslizar_se_consigue_moviendo_la_mano():
    c = config()
    gesto = t.copia_para_practicar(configuracion.buscar_gesto(c, "deslizar_derecha"))
    leccion = t.Leccion(gesto, c["deteccion"], 0.0)
    ahora, x, hecho, progresos = 0.0, 0.2, False, []
    while x < 0.9 and not hecho:
        ahora += PASO
        x += 0.04
        hecho = leccion.actualizar(mano(0.3, (x, 0.5)), {"Open_Palm": 0.9}, ahora)
        progresos.append(leccion.progreso)
    assert hecho
    assert any(0.1 < p < 0.95 for p in progresos)


def test_deslizar_al_reves_no_vale():
    c = config()
    gesto = t.copia_para_practicar(configuracion.buscar_gesto(c, "deslizar_derecha"))
    leccion = t.Leccion(gesto, c["deteccion"], 0.0)
    ahora, x = 0.0, 0.9
    while x > 0.2:
        ahora += PASO
        x -= 0.04
        assert not leccion.actualizar(mano(0.3, (x, 0.5)), {"Open_Palm": 0.9}, ahora)
    assert leccion.progreso == 0.0


def test_atascado_da_pistas_concretas_y_luego_ofrece_saltar():
    c = config()
    gesto = t.copia_para_practicar(configuracion.buscar_gesto(c, "pulgar_arriba"))
    leccion = t.Leccion(gesto, c["deteccion"], 0.0)
    leccion.actualizar(mano(), {"Open_Palm": 0.9}, 1.0)
    assert leccion.pista is None and not leccion.atascado(1.0)
    leccion.actualizar(mano(), {"Open_Palm": 0.9}, t.AYUDA_TRAS + 0.1)
    assert leccion.pista == "Thumb_Up" and leccion.pista in t.PISTAS
    assert not leccion.ofrecer_saltar(t.AYUDA_TRAS + 0.1)
    leccion.actualizar(mano(0.1), {"Open_Palm": 0.9}, t.AYUDA_TRAS + 0.5)
    assert leccion.pista == "lejos"
    leccion.actualizar(mano(1.0), {}, t.AYUDA_TRAS + 0.6)
    assert leccion.pista == "cerca"
    leccion.actualizar(None, {}, t.AYUDA_TRAS + 0.7)
    assert leccion.pista == "sin_mano"
    assert leccion.ofrecer_saltar(t.SALTAR_TRAS + 0.1)


def test_pistas_de_secuencia_y_de_movimiento():
    c = config()
    secuencia = t.Leccion(t.copia_para_practicar(configuracion.buscar_gesto(c, "open_palm__closed_fist")),
                          c["deteccion"], 0.0)
    secuencia.actualizar(mano(), {"Open_Palm": 0.9}, t.AYUDA_TRAS + 1)
    assert secuencia.pista == "secuencia" and secuencia.progreso == 0.5
    deslizar = t.Leccion(t.copia_para_practicar(configuracion.buscar_gesto(c, "deslizar_derecha")),
                         c["deteccion"], 0.0)
    deslizar.actualizar(mano(0.3), {"Open_Palm": 0.9}, t.AYUDA_TRAS + 1)
    assert deslizar.pista == "movimiento"


def test_el_curso_avanza_salta_y_recuerda_lo_aprendido():
    c = config()
    gestos = t.lecciones_de("musica", c)
    curso = t.Curso(gestos, c["deteccion"], 0.0)
    assert curso.actual["id"] == "pulgar_arriba"
    ahora = 0.0
    while not curso.actualizar(mano(), {"Thumb_Up": 0.9}, ahora):
        ahora += PASO
    assert curso.aprendidos == ["pulgar_arriba"]
    curso.siguiente(ahora)
    assert curso.actual["id"] == "victoria"
    curso.siguiente(ahora, saltar=True)
    assert curso.saltados == ["victoria"] and curso.actual["id"] == "deslizar_derecha"
    curso.siguiente(ahora, saltar=True)
    assert curso.terminado and curso.actual is None and curso.leccion is None
    # Al volver, empieza por el primero que falta
    otra = t.Curso(gestos, c["deteccion"], 0.0, aprendidos=["pulgar_arriba", "no_existe"])
    assert otra.aprendidos == ["pulgar_arriba"] and otra.actual["id"] == "victoria"


def test_el_escenario_reconoce_los_gestos_del_perfil_sin_ejecutar_nada(monkeypatch):
    from nucleo import acciones
    monkeypatch.setattr(acciones, "ejecutar", lambda accion: pytest.fail("¡se ha ejecutado una acción!"))
    c = config()
    escenario = t.Escenario(t.lecciones_de("musica", c), c["deteccion"])
    ahora, vistos = 0.0, []
    for _ in range(40):
        ahora += PASO
        vistos += escenario.actualizar(mano(), {"Victory": 0.9}, ahora)
    assert [g["id"] for g in vistos] == ["victoria"]


def test_perfil_actual():
    from servicios import presets
    c = config()
    assert t.perfil_actual(c) == "ninguno"
    presets.aplicar(c, "presentaciones")
    assert t.perfil_actual(c) == "presentaciones"


def test_como_se_hace_cada_gesto_de_las_lecciones():
    c = config()
    for perfil in t.LECCIONES:
        for gesto in t.lecciones_de(perfil, c):
            assert t.como_se_hace(gesto) in t.COMO_SE_HACE.values()


# ---------- Primeros pasos ----------

def test_primeros_pasos_por_defecto_ocultos_y_sin_romper_lo_antiguo():
    assert config()["interfaz"]["primeros_pasos"]["visible"] is False
    assert t.primeros_pasos({}) == t.PRIMEROS_PASOS_VACIO
    assert t.primeros_pasos({"primeros_pasos": {"hechos": ["no_existe", "crear_gesto"]}})["hechos"] == ["crear_gesto"]


def test_primeros_pasos_se_marcan_solos_y_se_ocultan_al_completarlos():
    interfaz = config()["interfaz"]
    t.mostrar_primeros_pasos(interfaz)
    assert t.primeros_pasos(interfaz)["visible"]
    assert t.marcar_paso(interfaz, "probar_gesto")
    assert not t.marcar_paso(interfaz, "probar_gesto")       # ya estaba
    assert not t.marcar_paso(interfaz, "inventado")
    assert t.marcar_paso(interfaz, "estadisticas")
    assert t.primeros_pasos(interfaz)["visible"]
    assert t.marcar_paso(interfaz, "crear_gesto")
    assert not t.primeros_pasos(interfaz)["visible"]
    t.mostrar_primeros_pasos(interfaz)                        # repetir el tutorial: no vuelve
    assert not t.primeros_pasos(interfaz)["visible"]


def test_cerrar_primeros_pasos_es_para_siempre():
    interfaz = config()["interfaz"]
    t.mostrar_primeros_pasos(interfaz)
    t.cerrar_primeros_pasos(interfaz)
    t.mostrar_primeros_pasos(interfaz)
    assert not t.primeros_pasos(interfaz)["visible"]


# ---------- Cámara en Windows ----------

def test_diagnostico_de_la_camara():
    assert cw.diagnosticar("No se pudo abrir la cámara 0", True, [], 1) == "privacidad"
    assert cw.diagnosticar("No se pudo abrir la cámara 0", False, ["Zoom"], 1) == "en_uso"
    assert cw.diagnosticar("No se pudo abrir la cámara 0", False, [], 0) == "sin_camara"
    assert cw.diagnosticar("La cámara envía imagen negra: ¿está tapada?", False, [], 1) == "negra"
    assert cw.diagnosticar("La cámara ha dejado de enviar imagen", False, [], 1) == "sin_imagen"
    assert cw.diagnosticar("No se pudo abrir la cámara 1", False, [], None) == "otra"


def test_que_programa_tiene_la_camara():
    entradas = [("C:#Program Files#Zoom#bin#Zoom.exe", 133, 0),
                ("MSTeams_8wekyb3d8bbwe", 120, 0),
                ("C:#Users#ana#AppData#Local#Programs#Python#Python312#python.exe", 130, 0),   # nosotros
                ("C:#Program Files#Google#Chrome#Application#chrome.exe", 100, 110),             # ya la soltó
                ("C:#Apps#Grabador.exe", 99, 0)]
    assert cw.en_uso(entradas) == ["Zoom", "Microsoft Teams", "Grabador"]


def test_nombres_de_programas():
    assert cw.nombre_programa("C:#Program Files#Microsoft Office#root#Office16#lync.exe") == "lync"
    assert cw.nombre_programa("Microsoft.WindowsCamera_8wekyb3d8bbwe") == "Cámara de Windows"
    assert cw.nombre_programa("5319275A.WhatsAppDesktop_cv1g1gvanyjgm") == "WhatsApp"
