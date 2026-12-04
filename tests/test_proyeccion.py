"""Modo pantalla solo con la mano: proyección, calibración, estela, recorte y descarga del
modelo de segmentación (sin cámara ni pantalla)."""
import hashlib
import io
import math

import numpy as np
import pytest

from motor import segmentacion
from motor.modo_pantalla import ControlPuntero, a_pantalla, zona_activa, zona_util
from motor.proyeccion import Calibrador, Estela, caja, escala_uniforme, proyectar
from utilidades import mano_sintetica

OPCIONES = {"suavizado": 0.0, "margen": 0.2, "clic_derecho": True, "scroll": True, "zona": None}


def mano(x=0.5, y=0.5):
    m = mano_sintetica(("pulgar", "indice", "corazon", "anular", "menique"))
    return [(x + px, y - py, pz) for px, py, pz in m]


# ---------- Zona y proyección ----------

def test_zona_calibrada_manda_y_una_invalida_se_ignora():
    assert zona_activa(OPCIONES) == zona_util(0.2)
    assert zona_activa({**OPCIONES, "zona": [0.1, 0.2, 0.7, 0.8]}) == (0.1, 0.2, 0.7, 0.8)
    assert zona_activa({**OPCIONES, "zona": [0.1, 0.2, 0.15, 0.8]}) == zona_util(0.2)   # demasiado estrecha


def test_la_mano_proyectada_va_donde_el_puntero():
    zona = (0.2, 0.1, 0.8, 0.7)
    puntos = mano(0.5, 0.6)
    px = proyectar(puntos, zona, 1920, 1080)
    esperado = a_pantalla(puntos[5][0], puntos[5][1], 1920, 1080, zona)
    assert math.dist(px[5][:2], esperado) < 1.5


def test_la_proyeccion_conserva_la_forma_aunque_la_zona_no_sea_como_la_pantalla():
    """Zona cuadrada en una pantalla panorámica: la mano no se estira a lo ancho."""
    puntos = mano()
    aspecto = 16 / 9
    px = proyectar(puntos, (0.2, 0.2, 0.6, 0.6), 1920, 1080, aspecto)
    ancho_cam = (puntos[17][0] - puntos[5][0]) * aspecto     # en "altos" de imagen
    alto_cam = puntos[0][1] - puntos[9][1]
    ancho_px, alto_px = px[17][0] - px[5][0], px[0][1] - px[9][1]
    assert abs(ancho_px / alto_px - ancho_cam / alto_cam) < 1e-6


def test_tamano_y_espejo_giran_alrededor_del_nudillo():
    zona = (0.2, 0.1, 0.8, 0.7)
    puntos = mano()
    normal = proyectar(puntos, zona, 1000, 800)
    doble = proyectar(puntos, zona, 1000, 800, tamano=2.0)
    reves = proyectar(puntos, zona, 1000, 800, espejo=False)
    assert normal[5][:2] == doble[5][:2] == reves[5][:2]
    assert math.isclose(doble[8][1] - doble[5][1], 2 * (normal[8][1] - normal[5][1]))
    assert math.isclose(reves[17][0] - reves[5][0], -(normal[17][0] - normal[5][0]))


def test_escala_y_caja():
    assert escala_uniforme((0, 0, 1, 1), 1600, 900, 16 / 9) == pytest.approx(900)
    assert caja([(10, 20, 0), (30, 5, 0)], margen=2) == (8, 3, 32, 22)


def test_el_puntero_usa_la_zona_calibrada():
    """Con una zona calibrada, la mano en su esquina lleva el puntero a la esquina."""
    zona = [0.3, 0.3, 0.7, 0.7]
    control = ControlPuntero(1000, 800, {**OPCIONES, "zona": zona})
    puntos = [(0.5, 0.5)] * 21
    puntos[5] = puntos[3] = puntos[4] = puntos[7] = puntos[8] = (0.3, 0.3)   # nudillo y yemas en la esquina
    lectura = {"puntos": puntos, "mundo": mano_sintetica(("indice", "corazon", "anular", "menique", "pulgar")),
               "mano": "derecha"}
    eventos = []
    for i in range(10):
        eventos += control.actualizar(lectura, i * 0.05)
    movimientos = [e for e in eventos if e[0] == "mover"]
    assert movimientos and movimientos[-1][1:] == (0, 0)


# ---------- Calibración ----------

def calibrar(calibrador, punto, desde, segundos=1.2, paso=1 / 30):
    t, estado = desde, None
    while t < desde + segundos:
        estado = calibrador.actualizar(punto, t)
        t += paso
    return estado, t


def test_calibrar_con_cuatro_esquinas():
    c = Calibrador(0.0)
    estado, t = calibrar(c, (0.25, 0.2), 0.0)
    assert estado["paso"] == 1 and estado["esquina"] == "arriba_derecha"
    # Mientras sigue en la primera esquina no cuenta como segunda
    estado, t = calibrar(c, (0.25, 0.2), t)
    assert estado["paso"] == 1
    estado, t = calibrar(c, (0.78, 0.22), t)
    estado, t = calibrar(c, (0.75, 0.7), t)
    assert estado["paso"] == 3 and estado["esquina"] == "abajo_izquierda"
    estado, t = calibrar(c, (0.27, 0.68), t)
    assert estado["estado"] == "terminado"
    assert estado["zona"] == pytest.approx((0.25, 0.2, 0.78, 0.7))


def test_calibrar_exige_quietud_y_sin_mano_no_avanza():
    c = Calibrador(0.0)
    t = 0.0
    for i in range(60):   # temblando mucho: nunca se queda quieta
        c.actualizar((0.3 + 0.05 * (i % 2), 0.3), t)
        t += 1 / 30
    assert c.paso == 0
    for _ in range(60):
        estado = c.actualizar(None, t)
        t += 1 / 30
    assert c.paso == 0 and estado["progreso"] == 0.0


def test_calibracion_se_cancela_si_tarda_demasiado():
    c = Calibrador(0.0)
    assert c.actualizar((0.5, 0.5), Calibrador.LIMITE + 1)["estado"] == "cancelado"


# ---------- Estela ----------

def test_estela_olvida_lo_viejo():
    e = Estela(duracion=0.3)
    for i in range(20):
        e.anadir(i * 0.05, i, 0)
    recorrido = e.recorrido(19 * 0.05)
    assert len(recorrido) <= 7
    assert recorrido[-1][2] == 1.0 and all(0 <= v <= 1 for *_, v in recorrido)


# ---------- Recorte de la mano ----------

def test_componer_recorta_solo_la_mano_y_desvanece_la_muneca():
    rgb = np.full((480, 640, 3), 200, np.uint8)
    puntos = [(0.5 + x * 2, 0.55 - y * 2) for x, y, _ in mano_sintetica(("indice", "corazon", "anular", "menique"))]
    rgba, (x0, y0, x1, y1) = segmentacion.componer(rgb, None, puntos)
    assert rgba.shape[2] == 4 and max(rgba.shape[:2]) <= segmentacion.LADO_RECORTE
    assert 0 <= x0 < 0.5 < x1 <= 1 and 0 <= y0 < y1 <= 1
    alto, ancho = rgba.shape[:2]
    alfa = rgba[:, :, 3]

    def en(x, y):   # punto normalizado de la imagen -> alfa del recorte
        return alfa[int((y - y0) / (y1 - y0) * alto), int((x - x0) / (x1 - x0) * ancho)]
    assert en(*puntos[9][:2]) > 200                              # palma: opaca
    assert alfa[0, 0] == 0 and alfa[-1, -1] == 0                 # esquinas: transparentes
    muneca, nudillo = np.array(puntos[0][:2]), np.array(puntos[9][:2])
    debajo = muneca - 0.4 * (nudillo - muneca)
    assert en(*debajo) < 30                                      # el brazo se desvanece


def test_componer_con_mascara_de_persona_quita_el_fondo():
    rgb = np.full((480, 640, 3), 200, np.uint8)
    puntos = [(0.5 + x * 2, 0.55 - y * 2) for x, y, _ in mano_sintetica(("indice",))]
    persona = np.zeros((180, 320), np.float32)   # nadie: todo fondo
    rgba, _ = segmentacion.componer(rgb, persona, puntos)
    assert rgba[:, :, 3].max() == 0


# ---------- Descarga verificada ----------

class Respuesta(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_descarga_con_huella_correcta(tmp_path, monkeypatch):
    datos = b"modelo de prueba"
    monkeypatch.setattr(segmentacion, "SHA256_MODELO", hashlib.sha256(datos).hexdigest())
    progreso = []
    ruta = segmentacion.descargar_modelo(progreso.append, tmp_path / "m.tflite", lambda url, timeout: Respuesta(datos))
    assert ruta.read_bytes() == datos and progreso and segmentacion.modelo_listo(ruta)


def test_descarga_con_huella_incorrecta_no_deja_nada(tmp_path):
    tmp_path = tmp_path / "modelos"
    ruta = tmp_path / "m.tflite"
    with pytest.raises(segmentacion.ErrorModelo):
        segmentacion.descargar_modelo(None, ruta, lambda url, timeout: Respuesta(b"otra cosa"))
    assert not ruta.exists() and not list(tmp_path.iterdir())


def test_descarga_sin_red(tmp_path):
    tmp_path = tmp_path / "modelos"
    def sin_red(url, timeout):
        raise OSError("sin conexión")
    with pytest.raises(segmentacion.ErrorModelo):
        segmentacion.descargar_modelo(None, tmp_path / "m.tflite", sin_red)
    assert not list(tmp_path.iterdir())
