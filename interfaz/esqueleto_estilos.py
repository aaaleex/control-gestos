"""Dibujo del esqueleto de la mano en seis estilos (Apariencia → Esqueleto).

    huesos   cápsulas que se estrechan hacia la punta y articulaciones redondas
    lineas   líneas finas y puntos pequeños
    neon     líneas con resplandor, como un tubo de neón
    red      puntos marcados unidos por conexiones finas (también entre las bases)
    malla    la palma triangulada y translúcida, con los dedos en línea
    minimo   solo las yemas y las articulaciones clave (muñeca y bases), sin líneas

Opciones (nucleo/esqueleto_temas.py): color único, degradado, por dedo, según la
profundidad o según la velocidad; grosor; tamaño y forma de las articulaciones (círculo,
anillo, rombo); yemas destacadas; opacidad; resplandor.

Se usa igual en la vista previa de la cámara (interfaz/componentes/esqueleto.py) y en el
modo pantalla. Los puntos llegan en píxeles con z también en píxeles (negativa = más cerca
de la cámara); los segmentos se pintan del más lejano al más cercano.
"""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from interfaz.tema.estado import TEMA
from motor import mano_modelo
from nucleo import esqueleto_temas

ESTILOS = [("huesos", "Huesos"), ("lineas", "Líneas finas"), ("neon", "Neón con brillo"),
           ("red", "Puntos y conexiones"), ("malla", "Malla"), ("minimo", "Mínimo")]
POR_DEFECTO = dict(esqueleto_temas.POR_DEFECTO)

# Conexiones: los dedos desde su base; la palma por las bases y la muñeca
DEDOS = {d: c for d, c in mano_modelo.CADENAS.items()}
PALMA = [(0, 1), (0, 5), (5, 9), (9, 13), (13, 17), (0, 17)]
RED_EXTRA = [(1, 5), (2, 5), (5, 13), (9, 17), (0, 9), (0, 13)]
TRIANGULOS = [(0, 1, 5), (0, 5, 9), (0, 9, 13), (0, 13, 17), (1, 2, 5)]
YEMAS = (4, 8, 12, 16, 20)
CLAVE = (0, 1, 5, 9, 13, 17)          # articulaciones clave (estilo mínimo)
# Giro de tono por dedo (pequeño: los dedos se distinguen sin parecer un arcoíris)
TONO_DEDO = {"pulgar": -18, "indice": -9, "corazon": 0, "anular": 9, "menique": 18}
DEDO_DE = {i: d for d, c in DEDOS.items() for i in c}
DEDO_DE[0] = "corazon"

_actuales = dict(POR_DEFECTO)   # las de la configuración (las pone la aplicación)


def poner_actuales(opciones):
    """Las opciones elegidas en Apariencia (se usan en todas las vistas)."""
    global _actuales
    _actuales = esqueleto_temas.normalizar(opciones)


def opciones_actuales(color=None):
    """Las opciones de ahora; `color` es el de la mano si no se ha elegido uno."""
    op = dict(_actuales)
    if not op["color"]:
        op["color"] = QColor(color or TEMA.acento).name()
    return op


def _mezclar(a, b, t):
    t = max(0.0, min(1.0, t))
    return QColor.fromRgbF(a.redF() + (b.redF() - a.redF()) * t, a.greenF() + (b.greenF() - a.greenF()) * t,
                           a.blueF() + (b.blueF() - a.blueF()) * t)


def _girar(color, grados):
    h, s, l, _ = color.getHslF()
    if h < 0 or s < 0.15:
        return QColor.fromHslF(0, 0, max(0.0, min(1.0, l + grados / 220)))
    # Luminosidad mínima: un azul muy oscuro no se ve sobre fondos oscuros
    return QColor.fromHslF((h + grados / 360) % 1.0, s, max(0.55, l))


def colores(pts, op, velocidades=None):
    """Color de cada uno de los 21 puntos según el modo de color."""
    c1, c2 = QColor(op["color"] or TEMA.acento), QColor(op["color2"] or "#ffffff")
    modo = op["color_modo"]
    p = mano_modelo.palma(pts)
    if modo == "unico":
        return [c1] * 21
    if modo == "dedo":
        return [_girar(c1, TONO_DEDO[DEDO_DE[i]]) for i in range(21)]
    if modo == "degradado":   # de la muñeca (color 1) a las yemas (color 2)
        orden = {0: 0.0}
        for cadena in DEDOS.values():
            for k, i in enumerate(cadena):
                orden[i] = (k + 1) / len(cadena)
        return [_mezclar(c1, c2, orden[i]) for i in range(21)]
    if modo == "profundidad":   # lo más cercano a la cámara con el color 1
        z0 = sum(pts[i][2] for i in CLAVE) / len(CLAVE)
        return [_mezclar(c1, c2, 0.5 + (pts[i][2] - z0) / (1.2 * p)) for i in range(21)]
    # velocidad: quieto, color 1; rápido (3 palmas por segundo o más), color 2
    v = velocidades or [0.0] * 21
    return [_mezclar(c1, c2, v[i] / (3.0 * p)) for i in range(21)]


def _ancho_profundidad(z, z0, p):
    """Más grueso lo que está más cerca de la cámara (con moderación)."""
    return max(0.75, min(1.35, 1.0 - (z - z0) / (2.5 * p)))


def _articulacion(p, centro, radio, color, forma, borde):
    if radio <= 0.3:
        return
    if forma == "anillo":
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(color, max(1.0, radio * 0.45)))
        p.drawEllipse(centro, radio * 0.85, radio * 0.85)
        return
    p.setPen(QPen(borde, max(0.8, radio * 0.22)))
    p.setBrush(color)
    if forma == "rombo":
        r = radio * 1.15
        p.drawPolygon(QPolygonF([centro + QPointF(0, -r), centro + QPointF(r, 0), centro + QPointF(0, r),
                                 centro + QPointF(-r, 0)]))
    else:
        p.drawEllipse(centro, radio, radio)


def _segmento(p, a, b, ancho_a, ancho_b, color, ahusado):
    """Hueso de a a b. Con `ahusado`, una cápsula que se estrecha (de ancho_a a ancho_b)."""
    if not ahusado or abs(ancho_a - ancho_b) < 0.3:
        p.setPen(QPen(color, (ancho_a + ancho_b) / 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(a, b)
        return
    dx, dy = b.x() - a.x(), b.y() - a.y()
    d = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / d, dx / d
    ra, rb = ancho_a / 2, ancho_b / 2
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPolygon(QPolygonF([QPointF(a.x() + nx * ra, a.y() + ny * ra), QPointF(b.x() + nx * rb, b.y() + ny * rb),
                             QPointF(b.x() - nx * rb, b.y() - ny * rb), QPointF(a.x() - nx * ra, a.y() - ny * ra)]))
    p.drawEllipse(a, ra, ra)
    p.drawEllipse(b, rb, rb)


def pintar(p, pts, op=None, opacidad=1.0, velocidades=None, escala_minima=1.0):
    """Dibuja el esqueleto. `pts`: 21 (x, y, z) en píxeles del pintor (z también)."""
    if not pts or len(pts) < 21:
        return
    op = esqueleto_temas.normalizar(op or opciones_actuales())
    if not op["color"]:
        op["color"] = QColor(TEMA.acento).name()
    alfa = max(0.0, min(1.0, opacidad * op["opacidad"]))
    if alfa <= 0.01:
        return
    estilo = op["estilo"]
    palma = mano_modelo.palma(pts)
    xy = [QPointF(x, y) for x, y, *_ in pts]
    z = [pt[2] if len(pt) > 2 else 0.0 for pt in pts]
    z0 = sum(z[i] for i in CLAVE) / len(CLAVE)
    cols = colores(pts, op, velocidades)
    base = max(1.2 * escala_minima, palma * 0.075) * op["grosor"]
    if estilo == "lineas":
        base = max(1.0 * escala_minima, palma * 0.03) * op["grosor"]
    brillo = 0.0 if TEMA.reducida else op["brillo"]
    oscuro = QColor(0, 0, 0, 80)

    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setOpacity(p.opacity() * alfa)

    # Segmentos (huesos) con su profundidad, para pintarlos del más lejano al más cercano
    segmentos = []
    if estilo != "minimo":
        conexiones = [(c[k], c[k + 1]) for c in DEDOS.values() for k in range(len(c) - 1)] + PALMA
        if estilo == "red":
            conexiones += RED_EXTRA
        for a, b in conexiones:
            segmentos.append(((z[a] + z[b]) / 2, a, b))
        segmentos.sort(reverse=True)   # z mayor = más lejos: primero

    # Malla: la palma triangulada y translúcida
    if estilo == "malla":
        for tri in TRIANGULOS:
            color = QColor(cols[tri[1]])
            color.setAlphaF(0.22)
            p.setPen(QPen(QColor(cols[tri[1]]).lighter(130), max(0.8, base * 0.25)))
            p.setBrush(color)
            p.drawPolygon(QPolygonF([xy[i] for i in tri]))

    # Resplandor (neón y brillo): la misma forma, ancha y transparente, por debajo
    if brillo > 0 and segmentos:
        for capa, (extra, opac) in enumerate(((3.2, 0.10), (1.8, 0.22))):
            for _, a, b in segmentos:
                color = QColor(cols[b])
                color.setAlphaF(opac * brillo * (1.6 if estilo == "neon" else 1.0))
                p.setPen(QPen(color, base * extra * (1.5 if estilo == "neon" else 1.0), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(xy[a], xy[b])

    # Huesos
    for _, a, b in segmentos:
        fa = _ancho_profundidad(z[a], z0, palma)
        fb = _ancho_profundidad(z[b], z0, palma)
        es_palma = (a, b) in PALMA or (a, b) in RED_EXTRA
        if estilo == "huesos":
            ancho_a, ancho_b = base * fa, base * fb * (0.62 if b in YEMAS else 0.85)
            if es_palma:
                ancho_a = ancho_b = base * 0.45
        elif estilo == "neon":
            ancho_a = ancho_b = base * 0.55 * (fa + fb) / 2
        elif estilo in ("red", "malla"):
            ancho_a = ancho_b = max(0.8, base * 0.28)
        else:   # líneas finas
            ancho_a = ancho_b = base * (fa + fb) / 2
        color = QColor(cols[b])
        if estilo == "neon":
            color = _mezclar(color, QColor("#ffffff"), 0.45)
        if estilo == "huesos" and not es_palma:   # un filo oscuro casi invisible: se lee sobre claro
            _segmento(p, xy[a], xy[b], ancho_a + 1.6, ancho_b + 1.6, oscuro, True)
        if es_palma and estilo == "huesos":
            color.setAlphaF(0.75)
        _segmento(p, xy[a], xy[b], ancho_a, ancho_b, color, estilo == "huesos")

    # Articulaciones
    tamano = op["articulacion"]
    if tamano > 0:
        blanco = QColor(255, 255, 255, 235)
        for i in range(21):
            es_yema = i in YEMAS
            if estilo == "minimo" and not (es_yema or i in CLAVE):
                continue
            f = _ancho_profundidad(z[i], z0, palma)
            if estilo == "huesos":
                radio = base * 0.42 * f
            elif estilo == "lineas":
                radio = base * 0.9 * f
            elif estilo == "red":
                radio = base * 0.55 * f
            elif estilo == "minimo":
                radio = base * 0.55 * f
            else:
                radio = base * 0.38 * f
            radio *= tamano
            color = QColor(cols[i])
            if es_yema and op["yemas"]:
                radio *= 1.45
                if brillo > 0:
                    halo = QColor(cols[i])
                    halo.setAlphaF(0.25 * brillo)
                    p.setPen(Qt.NoPen)
                    p.setBrush(halo)
                    p.drawEllipse(xy[i], radio * 2.2, radio * 2.2)
            elif estilo in ("huesos", "malla", "neon"):
                color = blanco if estilo != "neon" else _mezclar(color, QColor("#ffffff"), 0.6)
            _articulacion(p, xy[i], radio, color, op["forma"], oscuro)
    p.restore()
