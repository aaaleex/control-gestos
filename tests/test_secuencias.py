"""Pruebas de la lógica de secuencias. No necesitan cámara.

Ejecutar con:  .venv\\Scripts\\python.exe -m pytest
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from motor.secuencias import DetectorSecuencias

PALMA, PUNO, NADA = "Open_Palm", "Closed_Fist", "None"
SECUENCIAS = {(PALMA, PUNO): "minimizar", (PUNO, PALMA): "restaurar"}
PASO = 0.05  # 20 fotogramas por segundo


def nuevo_detector():
    return DetectorSecuencias(SECUENCIAS, tiempo_estable=0.15, tiempo_max_cambio=1.0,
                              pausa_tras_accion=1.0, tiempo_sin_mano=0.3)


class Simulador:
    """Alimenta el detector fotograma a fotograma y recoge las acciones."""

    def __init__(self, detector):
        self.detector = detector
        self.t = 0.0
        self.acciones = []

    def ver(self, gesto, segundos):
        for _ in range(round(segundos / PASO)):
            accion = self.detector.actualizar(gesto, self.t)
            if accion:
                self.acciones.append(accion)
            self.t += PASO
        return self


def test_palma_a_puno_minimiza():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(PUNO, 0.5)
    assert s.acciones == ["minimizar"]


def test_puno_a_palma_restaura():
    s = Simulador(nuevo_detector()).ver(PUNO, 0.5).ver(PALMA, 0.5)
    assert s.acciones == ["restaurar"]


def test_pose_suelta_no_dispara():
    s = Simulador(nuevo_detector()).ver(PUNO, 3)
    assert s.acciones == []


def test_pose_inicial_demasiado_breve_no_cuenta():
    # La palma solo dura 0.1 s, menos que el tiempo estable
    s = Simulador(nuevo_detector()).ver(PALMA, 0.1).ver(PUNO, 0.5)
    assert s.acciones == []


def test_pose_final_demasiado_breve_no_cuenta():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(PUNO, 0.1).ver(NADA, 0.5)
    assert s.acciones == []


def test_fotogramas_none_en_medio_se_toleran():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(NADA, 0.3).ver(PUNO, 0.5)
    assert s.acciones == ["minimizar"]


def test_cambio_demasiado_lento_no_dispara():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(NADA, 1.5).ver(PUNO, 0.5)
    assert s.acciones == []


def test_mano_desaparece_reinicia_secuencia():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(None, 0.5).ver(PUNO, 0.5)
    assert s.acciones == []


def test_parpadeo_breve_de_la_mano_no_reinicia():
    # Perder la mano 0.1 s (un par de fotogramas) no debe romper el gesto
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(None, 0.1).ver(PUNO, 0.5)
    assert s.acciones == ["minimizar"]


def test_otra_pose_en_medio_rompe_la_secuencia():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver("Thumb_Up", 0.5).ver(PUNO, 0.5)
    assert s.acciones == []


def test_pausa_evita_disparos_repetidos():
    # Palma -> puño -> palma muy rápido: el segundo cambio cae dentro de la pausa
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(PUNO, 0.3).ver(PALMA, 0.5)
    assert s.acciones == ["minimizar"]


def test_tras_la_pausa_se_puede_encadenar():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(PUNO, 1.5).ver(PALMA, 0.5)
    assert s.acciones == ["minimizar", "restaurar"]


def test_mantener_la_pose_final_no_repite_la_accion():
    s = Simulador(nuevo_detector()).ver(PALMA, 0.5).ver(PUNO, 5)
    assert s.acciones == ["minimizar"]
