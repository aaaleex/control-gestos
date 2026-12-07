"""Búsqueda, categorías y reordenar de la pantalla Gestos."""
import copy

from nucleo import acciones
from nucleo import config as configuracion
from servicios import lista_gestos as lg


def gestos():
    c = configuracion.completar(copy.deepcopy(configuracion.POR_DEFECTO))
    return c["gestos"]


def test_buscar_por_nombre_accion_o_descripcion():
    lista = gestos()
    assert {g["id"] for g in lg.filtrar(lista, "pulgar arriba")} >= {"pulgar_arriba"}
    por_accion = lg.filtrar(lista, "SILENCIAR")
    assert por_accion
    assert all("silenc" in f"{g['nombre']} {acciones.nombre_accion(g['accion'])}".lower() for g in por_accion)
    assert lg.filtrar(lista, "no existe ningún gesto así") == []


def test_categorias():
    lista = gestos()
    assert all(g["tipo"] == "movimiento" for g in lg.filtrar(lista, categoria="movimiento"))
    assert all(g["activo"] for g in lg.filtrar(lista, categoria="activos"))
    assert lg.filtrar(lista, categoria="mios") == []   # todos son predefinidos
    lista[0]["predefinido"] = False
    assert lg.filtrar(lista, categoria="mios") == [lista[0]]


def test_por_revisar_solo_si_hay():
    lista = gestos()
    assert "revisar" not in dict(lg.categorias_visibles(lista))
    lista[0]["revisar"] = True
    assert "revisar" in dict(lg.categorias_visibles(lista))


def test_mover_cambia_el_orden_en_la_misma_lista():
    lista = gestos()
    misma = lista
    primero, tercero = lista[0]["id"], lista[2]["id"]
    assert lg.mover(lista, tercero, primero)
    assert lista is misma
    assert [g["id"] for g in lista[:2]] == [tercero, primero]
    assert lg.mover(lista, tercero, None)
    assert lista[-1]["id"] == tercero
    assert not lg.mover(lista, "no_existe", primero)
    assert len(lista) == len(gestos())


def test_descripcion():
    lista = gestos()
    sec = next(g for g in lista if g["tipo"] == "secuencia")
    assert "→" in lg.descripcion(sec)


def test_subtitulo_de_la_chuleta_no_repite_el_nombre():
    pulgar = next(g for g in gestos() if g["id"] == "pulgar_arriba")
    assert lg.subtitulo_chuleta("Pulgar arriba", pulgar) == "Pulgar arriba · Pose mantenida"
    secuencia = next(g for g in gestos() if g["tipo"] == "secuencia" and g["nombre"] == lg.descripcion(g))
    assert lg.subtitulo_chuleta(secuencia["nombre"], secuencia) == f"{secuencia['nombre']} · Secuencia"
    movimiento = next(g for g in gestos() if g["tipo"] == "movimiento")
    assert lg.subtitulo_chuleta(movimiento["nombre"], movimiento) == (
        f"{movimiento['nombre']} · {lg.descripcion(movimiento)}")
