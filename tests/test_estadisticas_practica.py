"""Estadísticas locales y modo práctica."""
import random
import time

from servicios.estadisticas import Estadisticas
from servicios.practica import PUNTOS_BASE, PUNTOS_RACHA, Practica


def test_estadisticas_cuentan_y_se_guardan(tmp_path):
    ruta = tmp_path / "estadisticas.json"
    e = Estadisticas(ruta)
    momento = time.mktime((2026, 12, 2, 9, 30, 0, 0, 0, -1))
    for _ in range(3):
        e.registrar_uso("pulgar", "Pulgar arriba", momento)
    e.registrar_uso("puno", "Puño", momento + 3600)
    e.registrar_fallo("pulgar")
    e.guardar()
    otra = Estadisticas(ruta)
    assert otra.total() == 4
    assert otra.mas_usados() == [("Pulgar arriba", 3, 1), ("Puño", 1, 0)]
    assert otra.por_hora()[9] == 3 and otra.por_hora()[10] == 1
    assert otra.hora_favorita() == 9
    assert abs(otra.tasa_aciertos() - 0.75) < 1e-9
    assert otra.hoy(momento) == 4
    assert otra.ultimos_dias(3, momento)[-1] == ("02/12", 4)


def test_estadisticas_vacias_o_rotas(tmp_path):
    ruta = tmp_path / "e.json"
    ruta.write_text("{roto", encoding="utf-8")
    e = Estadisticas(ruta)
    assert e.total() == 0 and e.tasa_aciertos() is None and e.hora_favorita() is None
    e.registrar_practica(True, 4)
    assert e.datos["practica"] == {"aciertos": 1, "fallos": 0, "mejor_racha": 4}


def gestos(*ids, activo=True):
    return [{"id": i, "nombre": i, "activo": activo} for i in ids]


def test_practica_puntos_y_racha():
    p = Practica(gestos("a", "b", "c"), random.Random(1))
    objetivo = p.empezar()
    assert p.gesto_hecho(objetivo["id"]) == ("acierto", PUNTOS_BASE)
    segundo = p.siguiente()
    assert segundo["id"] != objetivo["id"]   # no repite el mismo seguido
    assert p.gesto_hecho(segundo["id"]) == ("acierto", PUNTOS_BASE + PUNTOS_RACHA)
    p.siguiente()
    otro = next(g["id"] for g in p.gestos if g["id"] != p.objetivo["id"])
    assert p.gesto_hecho(otro) == ("fallo", 0)
    assert p.racha == 0 and p.mejor_racha == 2 and p.aciertos == 2 and p.fallos == 1


def test_practica_sin_gestos_activos():
    p = Practica(gestos("a", activo=False))
    assert p.empezar() is None
    assert p.gesto_hecho("a") == (None, 0)
